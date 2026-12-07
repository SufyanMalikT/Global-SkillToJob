import { render, screen, waitFor } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { MemoryRouter, Route, Routes } from 'react-router-dom';
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import { setTokens } from '../../auth/tokenStorage';
import { AssessmentAttemptPage } from '../pages/AssessmentAttemptPage';
import { AssessmentDetailPage } from '../pages/AssessmentDetailPage';
import { AssessmentDiscoveryPage } from '../pages/AssessmentDiscoveryPage';
import type {
  AssessmentAttempt,
  CandidateAssessmentDetail,
  CandidateAssessmentSummary,
} from '../types';

function jsonResponse(body: unknown, status = 200): Response {
  return new Response(JSON.stringify(body), {
    status,
    headers: { 'Content-Type': 'application/json' },
  });
}

describe('Candidate Assessment Flows', () => {
  const fetchMock = vi.fn<typeof fetch>();

  const assessmentSummary: CandidateAssessmentSummary = {
    id: 'assess-1',
    title: 'Backend API Architecture',
    slug: 'backend-api-architecture',
    description: 'Demonstrate REST pagination and transactional integrity.',
    skills: [{ id: 'skill-1', name: 'Python', category: 'Backend' }],
    difficulty: 'INTERMEDIATE',
    duration_minutes: 45,
    max_attempts: 3,
    passing_score: 75,
    status: 'PUBLISHED',
    task_count: 2,
    attempts_used: 0,
    active_attempt_id: null,
    published_at: '2026-12-07T00:00:00Z',
  };

  const assessmentDetail: CandidateAssessmentDetail = {
    ...assessmentSummary,
    instructions: 'Complete all practical and multiple choice tasks carefully.',
    tasks: [
      {
        id: 'task-1',
        title: 'HTTP Status Selection',
        prompt: 'Which status code confirms resource creation?',
        task_type: 'MULTIPLE_CHOICE',
        order: 1,
        points: 20,
        options: [
          { id: 'opt-200', text: '200 OK' },
          { id: 'opt-201', text: '201 Created' },
        ],
        criteria: [],
      },
      {
        id: 'task-2',
        title: 'Query Optimization',
        prompt: 'Describe how to eliminate N+1 queries in DRF ViewSets.',
        task_type: 'PRACTICAL_TEXT',
        order: 2,
        points: 30,
        options: [],
        criteria: [
          {
            id: 'crit-1',
            title: 'ORM Eager Loading',
            description: 'Explains select_related and prefetch_related.',
            max_points: 15,
            order: 1,
          },
        ],
      },
    ],
  };

  const activeAttempt: AssessmentAttempt = {
    id: 'attempt-1',
    assessment: 'assess-1',
    assessment_title: 'Backend API Architecture',
    candidate: 'cand-1',
    attempt_number: 1,
    status: 'IN_PROGRESS',
    started_at: new Date().toISOString(),
    expires_at: new Date(Date.now() + 40 * 60 * 1000).toISOString(),
    responses: [],
    created_at: new Date().toISOString(),
    updated_at: new Date().toISOString(),
  };

  beforeEach(() => {
    vi.stubGlobal('fetch', fetchMock);
    fetchMock.mockReset();
    setTokens({ access: 'valid-access', refresh: 'valid-refresh' });
  });

  afterEach(() => {
    vi.unstubAllGlobals();
  });

  it('discovers published assessments, supports search and filters, and handles empty/error states', async () => {
    const user = userEvent.setup();
    let failNext = true;

    fetchMock.mockImplementation(async (input) => {
      const url = String(input);
      if (url.includes('/v1/skills/')) {
        return jsonResponse([
          { id: 'skill-1', name: 'Python', category: 'Backend', description: '' },
        ]);
      }
      if (url.includes('/v1/assessments/')) {
        if (failNext) {
          return jsonResponse({ detail: 'Service unavailable' }, 503);
        }
        if (url.includes('search=Nonexistent')) {
          return jsonResponse({ count: 0, next: null, previous: null, results: [] });
        }
        return jsonResponse({
          count: 1,
          next: null,
          previous: null,
          results: [assessmentSummary],
        });
      }
      return jsonResponse({ detail: 'Unhandled' }, 500);
    });

    render(
      <MemoryRouter>
        <AssessmentDiscoveryPage />
      </MemoryRouter>,
    );

    expect(await screen.findByRole('alert')).toHaveTextContent('Service unavailable');
    failNext = false;

    await user.click(screen.getByRole('button', { name: 'Retry' }));
    expect(await screen.findByText('Backend API Architecture')).toBeInTheDocument();
    expect(screen.getByText('45 min')).toBeInTheDocument();

    await user.selectOptions(screen.getByLabelText('Difficulty'), 'INTERMEDIATE');
    await waitFor(() => {
      expect(fetchMock).toHaveBeenCalledWith(
        expect.stringContaining('difficulty=INTERMEDIATE'),
        expect.anything(),
      );
    });

    await user.type(screen.getByLabelText('Search assessments'), 'Nonexistent');
    await user.click(screen.getByRole('button', { name: 'Search' }));
    expect(await screen.findByText('No assessments found')).toBeInTheDocument();
  });

  it('renders assessment detail and starts a new attempt', async () => {
    const user = userEvent.setup();

    fetchMock.mockImplementation(async (input, init) => {
      const url = String(input);
      const method = (init?.method ?? 'GET').toUpperCase();

      if (url.endsWith('/v1/assessments/assess-1/') && method === 'GET') {
        return jsonResponse(assessmentDetail);
      }
      if (url.endsWith('/v1/assessments/assess-1/start/') && method === 'POST') {
        return jsonResponse(activeAttempt, 201);
      }
      if (url.endsWith('/v1/attempts/attempt-1/') && method === 'GET') {
        return jsonResponse(activeAttempt);
      }
      return jsonResponse({ detail: 'Unhandled' }, 500);
    });

    render(
      <MemoryRouter initialEntries={['/assessments/assess-1']}>
        <Routes>
          <Route path="/assessments/:id" element={<AssessmentDetailPage />} />
          <Route path="/assessments/:id/attempt/:attemptId" element={<AssessmentAttemptPage />} />
        </Routes>
      </MemoryRouter>,
    );

    expect(await screen.findByText('Backend API Architecture')).toBeInTheDocument();
    expect(screen.getByText(/Complete all practical/)).toBeInTheDocument();
    expect(screen.getByText('ORM Eager Loading')).toBeInTheDocument();

    await user.click(screen.getByRole('button', { name: 'Start Assessment' }));

    expect(await screen.findByText('Attempt #1')).toBeInTheDocument();
    expect(screen.getByRole('heading', { name: 'HTTP Status Selection' })).toBeInTheDocument();
  });

  it('saves MCQ and practical responses, navigates tasks, and confirms exiting an active attempt', async () => {
    const user = userEvent.setup();

    fetchMock.mockImplementation(async (input, init) => {
      const url = String(input);
      const method = (init?.method ?? 'GET').toUpperCase();

      if (url.endsWith('/v1/assessments/assess-1/') && method === 'GET') {
        return jsonResponse(assessmentDetail);
      }
      if (url.endsWith('/v1/attempts/attempt-1/') && method === 'GET') {
        return jsonResponse(activeAttempt);
      }
      if (url.endsWith('/v1/attempts/attempt-1/responses/') && method === 'PUT') {
        const body = JSON.parse(String(init?.body)) as {
          task_id: string;
          response_text?: string;
          selected_option_id?: string;
        };
        return jsonResponse({
          id: `resp-${body.task_id}`,
          attempt: 'attempt-1',
          task_id: body.task_id,
          response_text: body.response_text ?? '',
          selected_option_id: body.selected_option_id ?? '',
          last_saved_at: new Date().toISOString(),
          created_at: new Date().toISOString(),
          updated_at: new Date().toISOString(),
        });
      }
      return jsonResponse({ detail: 'Unhandled' }, 500);
    });

    render(
      <MemoryRouter initialEntries={['/assessments/assess-1/attempt/attempt-1']}>
        <Routes>
          <Route path="/assessments/:id" element={<div>Detail destination</div>} />
          <Route path="/assessments/:id/attempt/:attemptId" element={<AssessmentAttemptPage />} />
        </Routes>
      </MemoryRouter>,
    );

    expect(
      await screen.findByRole('heading', { name: 'HTTP Status Selection' }),
    ).toBeInTheDocument();

    // Select MCQ option and save progress
    await user.click(screen.getByRole('radio', { name: '201 Created' }));
    await user.click(screen.getByRole('button', { name: 'Save Progress' }));

    expect(await screen.findByRole('status')).toHaveTextContent(
      'Progress saved for "HTTP Status Selection".',
    );

    // Move to Task 2, type practical response, save progress
    await user.click(screen.getByRole('button', { name: 'Next Task' }));
    expect(screen.getByRole('heading', { name: 'Query Optimization' })).toBeInTheDocument();

    await user.type(
      screen.getByLabelText('Practical Response'),
      'Use prefetch_related for nested skills and criteria.',
    );
    await user.click(screen.getByRole('button', { name: 'Save Progress' }));

    expect(await screen.findByRole('status')).toHaveTextContent(
      'Progress saved for "Query Optimization".',
    );

    // Click Exit Attempt -> opens confirmation dialog
    await user.click(screen.getByRole('button', { name: 'Exit Attempt' }));
    expect(screen.getByText('Leave active assessment attempt?')).toBeInTheDocument();

    await user.click(screen.getByRole('button', { name: 'Leave Attempt' }));
    expect(await screen.findByText('Detail destination')).toBeInTheDocument();
  });

  it('disables inputs and displays read-only alert when attempt has expired', async () => {
    const expiredAttempt: AssessmentAttempt = {
      ...activeAttempt,
      status: 'EXPIRED',
      expires_at: new Date(Date.now() - 60 * 1000).toISOString(),
    };

    fetchMock.mockImplementation(async (input) => {
      const url = String(input);
      if (url.endsWith('/v1/assessments/assess-1/')) {
        return jsonResponse(assessmentDetail);
      }
      if (url.endsWith('/v1/attempts/attempt-1/')) {
        return jsonResponse(expiredAttempt);
      }
      return jsonResponse({ detail: 'Unhandled' }, 500);
    });

    render(
      <MemoryRouter initialEntries={['/assessments/assess-1/attempt/attempt-1']}>
        <Routes>
          <Route path="/assessments/:id/attempt/:attemptId" element={<AssessmentAttemptPage />} />
        </Routes>
      </MemoryRouter>,
    );

    expect(await screen.findByRole('alert')).toHaveTextContent('This attempt timer has expired');
    expect(screen.getByRole('button', { name: 'Save Progress' })).toBeDisabled();
  });

  it('derives timer from server expires_at without resetting and transitions cleanly when save rejects as expired', async () => {
    const user = userEvent.setup();
    const tenMinutesLeftAttempt: AssessmentAttempt = {
      ...activeAttempt,
      expires_at: new Date(Date.now() + 10 * 60 * 1000).toISOString(),
    };
    const expiredCopy: AssessmentAttempt = {
      ...tenMinutesLeftAttempt,
      status: 'EXPIRED',
    };
    let attemptExpiredOnServer = false;

    fetchMock.mockImplementation(async (input, init) => {
      const url = String(input);
      const method = (init?.method ?? 'GET').toUpperCase();

      if (url.endsWith('/v1/assessments/assess-1/') && method === 'GET') {
        return jsonResponse(assessmentDetail);
      }
      if (url.endsWith('/v1/attempts/attempt-1/') && method === 'GET') {
        return jsonResponse(attemptExpiredOnServer ? expiredCopy : tenMinutesLeftAttempt);
      }
      if (url.endsWith('/v1/attempts/attempt-1/responses/') && method === 'PUT') {
        attemptExpiredOnServer = true;
        return jsonResponse(
          { detail: 'This attempt has expired and can no longer be modified.' },
          400,
        );
      }
      return jsonResponse({ detail: 'Unhandled' }, 500);
    });

    render(
      <MemoryRouter initialEntries={['/assessments/assess-1/attempt/attempt-1']}>
        <Routes>
          <Route path="/assessments/:id/attempt/:attemptId" element={<AssessmentAttemptPage />} />
        </Routes>
      </MemoryRouter>,
    );

    const timer = await screen.findByTestId('attempt-timer');
    // Server expires_at is ~10 minutes, NOT full 45:00 duration
    expect(timer.textContent).toMatch(/^09:\d{2}|10:00$/);

    await user.click(screen.getByRole('radio', { name: '201 Created' }));
    await user.click(screen.getByRole('button', { name: 'Save Progress' }));

    expect(screen.queryByRole('status')).not.toBeInTheDocument();
    const alerts = await screen.findAllByRole('alert');
    expect(alerts.some((el) => el.textContent?.includes('This attempt has expired'))).toBe(true);
    expect(screen.getByRole('button', { name: 'Save Progress' })).toBeDisabled();
  });
});
