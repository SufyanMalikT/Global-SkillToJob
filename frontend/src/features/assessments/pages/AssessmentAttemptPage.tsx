import { useCallback, useEffect, useMemo, useState } from 'react';
import { Link, useNavigate, useParams } from 'react-router-dom';
import { Badge } from '../../../components/ui/Badge';
import { Button } from '../../../components/ui/Button';
import { Card } from '../../../components/ui/Card';
import { Skeleton } from '../../../components/ui/Skeleton';
import { inputClassName, labelClassName } from '../../../components/ui/formStyles';
import { AuthApiError } from '../../auth/authApi';
import {
  getCandidateAssessment,
  getCandidateAttempt,
  listCandidateAttempts,
  saveAttemptResponse,
} from '../assessmentsApi';
import { DifficultyBadge, TaskTypeBadge } from '../components/AssessmentBadges';
import { ConfirmDialog } from '../components/ConfirmDialog';
import type {
  AssessmentAttempt,
  AttemptResponse,
  CandidateAssessmentDetail,
  CandidateTask,
} from '../types';

interface LocalTaskDraft {
  response_text: string;
  selected_option_id: string;
}

function formatRemainingSeconds(totalSeconds: number): string {
  const clamped = Math.max(0, Math.floor(totalSeconds));
  const hours = Math.floor(clamped / 3600);
  const minutes = Math.floor((clamped % 3600) / 60);
  const seconds = clamped % 60;
  const pad = (n: number) => String(n).padStart(2, '0');
  if (hours > 0) {
    return `${pad(hours)}:${pad(minutes)}:${pad(seconds)}`;
  }
  return `${pad(minutes)}:${pad(seconds)}`;
}

export function AssessmentAttemptPage() {
  const { id: assessmentId, attemptId: routeAttemptId } = useParams<{
    id: string;
    attemptId?: string;
  }>();
  const navigate = useNavigate();

  const [assessment, setAssessment] = useState<CandidateAssessmentDetail | null>(null);
  const [attempt, setAttempt] = useState<AssessmentAttempt | null>(null);
  const [activeTaskIndex, setActiveTaskIndex] = useState(0);

  const [savedByTaskId, setSavedByTaskId] = useState<Record<string, AttemptResponse>>({});
  const [draftsByTaskId, setDraftsByTaskId] = useState<Record<string, LocalTaskDraft>>({});

  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [saving, setSaving] = useState(false);
  const [saveError, setSaveError] = useState<string | null>(null);
  const [saveMessage, setSaveMessage] = useState<string | null>(null);

  const [remainingSeconds, setRemainingSeconds] = useState<number>(0);
  const [leaveDialogOpen, setLeaveDialogOpen] = useState(false);

  const hydrateAttemptData = useCallback(
    (loadedAssessment: CandidateAssessmentDetail, loadedAttempt: AssessmentAttempt) => {
      setAssessment(loadedAssessment);
      setAttempt(loadedAttempt);

      const savedMap: Record<string, AttemptResponse> = {};
      const draftsMap: Record<string, LocalTaskDraft> = {};

      for (const task of loadedAssessment.tasks) {
        draftsMap[task.id] = { response_text: '', selected_option_id: '' };
      }
      for (const response of loadedAttempt.responses) {
        savedMap[response.task_id] = response;
        draftsMap[response.task_id] = {
          response_text: response.response_text ?? '',
          selected_option_id: response.selected_option_id ?? '',
        };
      }

      setSavedByTaskId(savedMap);
      setDraftsByTaskId(draftsMap);
      setRemainingSeconds(
        Math.max(0, Math.floor((Date.parse(loadedAttempt.expires_at) - Date.now()) / 1000)),
      );
    },
    [],
  );

  useEffect(() => {
    let active = true;

    const loadWorkspace = async () => {
      if (!assessmentId) {
        if (active) {
          setError('Assessment identifier is missing.');
          setLoading(false);
        }
        return;
      }

      try {
        const loadedAssessment = await getCandidateAssessment(assessmentId);
        let loadedAttempt: AssessmentAttempt | null = null;

        if (routeAttemptId) {
          loadedAttempt = await getCandidateAttempt(routeAttemptId);
        } else if (loadedAssessment.active_attempt_id) {
          loadedAttempt = await getCandidateAttempt(loadedAssessment.active_attempt_id);
        } else {
          const attempts = await listCandidateAttempts(assessmentId);
          loadedAttempt =
            attempts.find((item) => item.status === 'IN_PROGRESS') ?? attempts[0] ?? null;
        }

        if (!active) {
          return;
        }

        if (!loadedAttempt || loadedAttempt.assessment !== loadedAssessment.id) {
          setError('No matching attempt found for this assessment. Start an attempt first.');
          setAssessment(loadedAssessment);
          setAttempt(null);
        } else {
          setError(null);
          hydrateAttemptData(loadedAssessment, loadedAttempt);
        }
      } catch (err) {
        if (!active) {
          return;
        }
        if (err instanceof AuthApiError) {
          setError(err.message);
        } else {
          setError('Unable to load the assessment attempt workspace.');
        }
      } finally {
        if (active) {
          setLoading(false);
        }
      }
    };

    void loadWorkspace();
    return () => {
      active = false;
    };
  }, [assessmentId, routeAttemptId, hydrateAttemptData]);

  const isExpired = attempt?.status === 'EXPIRED' || (attempt !== null && remainingSeconds <= 0);

  useEffect(() => {
    if (!attempt || attempt.status !== 'IN_PROGRESS') {
      return;
    }
    const updateTimer = () => {
      const diff = Math.max(0, Math.floor((Date.parse(attempt.expires_at) - Date.now()) / 1000));
      setRemainingSeconds(diff);
    };
    updateTimer();
    const intervalId = window.setInterval(updateTimer, 1000);
    return () => window.clearInterval(intervalId);
  }, [attempt]);

  const dirtyTaskIds = useMemo(() => {
    if (!assessment) {
      return new Set<string>();
    }
    const dirty = new Set<string>();
    for (const task of assessment.tasks) {
      const draft = draftsByTaskId[task.id] ?? { response_text: '', selected_option_id: '' };
      const saved = savedByTaskId[task.id];
      const savedText = saved?.response_text ?? '';
      const savedOpt = saved?.selected_option_id ?? '';
      if (draft.response_text !== savedText || draft.selected_option_id !== savedOpt) {
        dirty.add(task.id);
      }
    }
    return dirty;
  }, [assessment, draftsByTaskId, savedByTaskId]);

  const hasUnsavedChanges = dirtyTaskIds.size > 0;

  useEffect(() => {
    if (!attempt || isExpired || !hasUnsavedChanges) {
      return;
    }
    const handleBeforeUnload = (event: BeforeUnloadEvent) => {
      event.preventDefault();
      event.returnValue = '';
    };
    window.addEventListener('beforeunload', handleBeforeUnload);
    return () => window.removeEventListener('beforeunload', handleBeforeUnload);
  }, [attempt, isExpired, hasUnsavedChanges]);

  const tasks: CandidateTask[] = assessment?.tasks ?? [];
  const activeTask = tasks[activeTaskIndex] ?? null;
  const activeDraft = activeTask
    ? (draftsByTaskId[activeTask.id] ?? { response_text: '', selected_option_id: '' })
    : { response_text: '', selected_option_id: '' };

  const updateDraft = (taskId: string, patch: Partial<LocalTaskDraft>) => {
    setSaveError(null);
    setSaveMessage(null);
    setDraftsByTaskId((prev) => ({
      ...prev,
      [taskId]: {
        ...(prev[taskId] ?? { response_text: '', selected_option_id: '' }),
        ...patch,
      },
    }));
  };

  const handleSaveTask = async (task: CandidateTask) => {
    if (!attempt || isExpired) {
      return;
    }
    const draft = draftsByTaskId[task.id] ?? { response_text: '', selected_option_id: '' };
    setSaving(true);
    setSaveError(null);
    setSaveMessage(null);

    try {
      const saved = await saveAttemptResponse(attempt.id, {
        task_id: task.id,
        response_text: task.task_type === 'MULTIPLE_CHOICE' ? '' : draft.response_text,
        selected_option_id: task.task_type === 'MULTIPLE_CHOICE' ? draft.selected_option_id : '',
      });

      setSavedByTaskId((prev) => ({
        ...prev,
        [task.id]: saved,
      }));
      setDraftsByTaskId((prev) => ({
        ...prev,
        [task.id]: {
          response_text: saved.response_text ?? '',
          selected_option_id: saved.selected_option_id ?? '',
        },
      }));
      setSaveMessage(`Progress saved for "${task.title}".`);
    } catch (err) {
      if (err instanceof AuthApiError) {
        setSaveError(err.message);
        if (err.status === 400 && err.message.toLowerCase().includes('expired')) {
          try {
            const refreshed = await getCandidateAttempt(attempt.id);
            setAttempt(refreshed);
            setRemainingSeconds(0);
          } catch {
            // Keep existing error banner visible if refresh fails
          }
        }
      } else {
        setSaveError('Failed to save your response. Please try again.');
      }
    } finally {
      setSaving(false);
    }
  };

  const handleExitAttemptClick = () => {
    if (!isExpired && (hasUnsavedChanges || attempt?.status === 'IN_PROGRESS')) {
      setLeaveDialogOpen(true);
      return;
    }
    navigate(`/assessments/${assessmentId ?? ''}`);
  };

  if (loading) {
    return (
      <div className="space-y-6">
        <Skeleton className="h-8 w-72" />
        <Card className="space-y-4 p-6">
          <Skeleton className="h-6 w-1/2" />
          <Skeleton className="h-32 w-full" />
        </Card>
      </div>
    );
  }

  if (error || !assessment || !attempt) {
    return (
      <div className="space-y-4">
        <Link
          to={assessmentId ? `/assessments/${assessmentId}` : '/assessments'}
          className="inline-flex items-center text-sm font-medium text-accent-bright hover:underline"
        >
          &larr; Back to Assessment
        </Link>
        <Card className="border-status-danger/40 bg-status-danger/10 p-6" role="alert">
          <p className="text-sm font-medium text-rose-200">
            {error ?? 'Unable to open attempt workspace.'}
          </p>
        </Card>
      </div>
    );
  }

  return (
    <div className="space-y-6">
      <Card className="p-5 sm:p-6">
        <div className="flex flex-wrap items-center justify-between gap-4">
          <div>
            <div className="flex flex-wrap items-center gap-2">
              <p className="font-mono text-xs tracking-widest text-accent-bright uppercase">
                Attempt #{attempt.attempt_number}
              </p>
              <DifficultyBadge difficulty={assessment.difficulty} />
              <Badge variant={isExpired ? 'self-reported' : 'evidence'}>
                {isExpired ? 'Expired' : 'In Progress'}
              </Badge>
            </div>
            <h1 className="mt-1.5 text-xl font-bold tracking-tight text-ink-primary sm:text-2xl">
              {assessment.title}
            </h1>
          </div>

          <div className="flex flex-wrap items-center gap-3">
            <div
              className={`rounded-[var(--radius-control)] border px-3.5 py-2 text-right ${
                isExpired
                  ? 'border-status-danger/40 bg-status-danger/10'
                  : 'border-line-subtle bg-canvas/80'
              }`}
            >
              <span className="block font-mono text-[10px] tracking-wider text-ink-muted uppercase">
                Time Remaining
              </span>
              <span
                data-testid="attempt-timer"
                className="font-mono text-base font-bold text-ink-primary"
              >
                {isExpired ? '00:00' : formatRemainingSeconds(remainingSeconds)}
              </span>
            </div>

            <Button variant="secondary" size="sm" onClick={handleExitAttemptClick}>
              Exit Attempt
            </Button>
          </div>
        </div>

        <p className="mt-4 rounded-[var(--radius-control)] border border-line-subtle bg-canvas/60 px-3.5 py-2.5 text-xs text-ink-secondary">
          Work-in-progress saving is enabled. Use{' '}
          <span className="font-semibold text-ink-primary">Save Progress</span> to persist your
          responses; final assessment submission and evaluation workflows will be unlocked in an
          upcoming milestone.
        </p>
      </Card>

      {isExpired && (
        <Card
          className="border-status-self-reported/40 bg-status-self-reported/10 p-4"
          role="alert"
        >
          <p className="text-sm font-medium text-amber-200">
            This attempt timer has expired. Saved responses remain visible in read-only mode.
          </p>
        </Card>
      )}

      <div className="grid grid-cols-1 gap-6 lg:grid-cols-12">
        <aside className="lg:col-span-4">
          <Card className="p-4">
            <div className="flex items-center justify-between gap-2">
              <h2 className="font-mono text-xs tracking-wider text-ink-muted uppercase">
                Assessment Tasks
              </h2>
              <span className="font-mono text-xs text-ink-secondary">
                {Object.keys(savedByTaskId).length}/{tasks.length} saved
              </span>
            </div>

            <nav aria-label="Assessment task navigation" className="mt-3 space-y-2">
              {tasks.map((task, idx) => {
                const isSelected = idx === activeTaskIndex;
                const isDirty = dirtyTaskIds.has(task.id);
                const isSaved = Boolean(savedByTaskId[task.id]);

                return (
                  <button
                    key={task.id}
                    type="button"
                    aria-current={isSelected ? 'step' : undefined}
                    onClick={() => {
                      setActiveTaskIndex(idx);
                      setSaveMessage(null);
                      setSaveError(null);
                    }}
                    className={`w-full rounded-[var(--radius-control)] border p-3 text-left transition-colors ${
                      isSelected
                        ? 'border-accent-bright bg-elevated text-ink-primary'
                        : 'border-line-subtle bg-canvas/40 text-ink-secondary hover:bg-elevated/60 hover:text-ink-primary'
                    }`}
                  >
                    <div className="flex items-center justify-between gap-2">
                      <span className="font-mono text-xs font-semibold text-accent-bright">
                        Task {task.order}
                      </span>
                      <span className="font-mono text-[11px] text-ink-muted">
                        {isDirty ? 'Unsaved' : isSaved ? 'Saved' : `${task.points} pts`}
                      </span>
                    </div>
                    <p className="mt-1 text-sm font-medium text-ink-primary">{task.title}</p>
                  </button>
                );
              })}
            </nav>
          </Card>
        </aside>

        <section className="lg:col-span-8">
          {activeTask ? (
            <Card className="p-6">
              <div className="flex flex-wrap items-center justify-between gap-2">
                <div className="flex flex-wrap items-center gap-2">
                  <span className="font-mono text-xs font-semibold text-accent-bright">
                    Task {activeTaskIndex + 1} of {tasks.length}
                  </span>
                  <TaskTypeBadge taskType={activeTask.task_type} />
                </div>
                <Badge variant="neutral">{activeTask.points} pts</Badge>
              </div>

              <h2 className="mt-3 text-xl font-semibold text-ink-primary">{activeTask.title}</h2>
              <p className="mt-2 whitespace-pre-line text-sm leading-relaxed text-ink-secondary">
                {activeTask.prompt}
              </p>

              {activeTask.criteria.length > 0 && (
                <div className="mt-5 rounded-[var(--radius-control)] border border-line-subtle bg-canvas/50 p-4">
                  <p className="font-mono text-[11px] text-ink-muted uppercase">
                    Evaluation Criteria
                  </p>
                  <ul className="mt-2 space-y-1.5">
                    {activeTask.criteria.map((criterion) => (
                      <li
                        key={criterion.id}
                        className="flex items-start justify-between gap-3 text-xs text-ink-secondary"
                      >
                        <span>
                          <span className="font-medium text-ink-primary">{criterion.title}</span>
                          {criterion.description ? ` — ${criterion.description}` : ''}
                        </span>
                        <span className="shrink-0 font-mono text-ink-muted">
                          {criterion.max_points} pts
                        </span>
                      </li>
                    ))}
                  </ul>
                </div>
              )}

              <div className="mt-6">
                {activeTask.task_type === 'MULTIPLE_CHOICE' ? (
                  <fieldset disabled={isExpired} className="space-y-2.5">
                    <legend className={labelClassName}>Select one option</legend>
                    <div className="mt-2 space-y-2.5">
                      {activeTask.options.map((option) => {
                        const checked = activeDraft.selected_option_id === option.id;
                        return (
                          <label
                            key={option.id}
                            className={`flex cursor-pointer items-start gap-3 rounded-[var(--radius-control)] border p-3.5 text-sm transition-colors ${
                              checked
                                ? 'border-accent-bright bg-accent-primary/10 text-ink-primary'
                                : 'border-line-subtle bg-canvas/60 text-ink-secondary hover:border-line-strong'
                            }`}
                          >
                            <input
                              type="radio"
                              name={`task-${activeTask.id}`}
                              value={option.id}
                              checked={checked}
                              disabled={isExpired}
                              onChange={() =>
                                updateDraft(activeTask.id, { selected_option_id: option.id })
                              }
                              className="mt-0.5 accent-cyan-400"
                            />
                            <span>{option.text}</span>
                          </label>
                        );
                      })}
                    </div>
                  </fieldset>
                ) : activeTask.task_type === 'SHORT_ANSWER' ? (
                  <div>
                    <label htmlFor={`response-${activeTask.id}`} className={labelClassName}>
                      Short Answer Response
                    </label>
                    <input
                      id={`response-${activeTask.id}`}
                      type="text"
                      disabled={isExpired}
                      value={activeDraft.response_text}
                      onChange={(event) =>
                        updateDraft(activeTask.id, { response_text: event.target.value })
                      }
                      placeholder="Enter your concise answer..."
                      className={`mt-1.5 ${inputClassName}`}
                    />
                  </div>
                ) : (
                  <div>
                    <label htmlFor={`response-${activeTask.id}`} className={labelClassName}>
                      Practical Response
                    </label>
                    <textarea
                      id={`response-${activeTask.id}`}
                      rows={8}
                      disabled={isExpired}
                      value={activeDraft.response_text}
                      onChange={(event) =>
                        updateDraft(activeTask.id, { response_text: event.target.value })
                      }
                      placeholder="Write your practical solution, reasoning, or implementation notes..."
                      className={`mt-1.5 ${inputClassName}`}
                    />
                  </div>
                )}
              </div>

              {saveError && (
                <div
                  role="alert"
                  className="mt-4 rounded-[var(--radius-control)] border border-status-danger/40 bg-status-danger/10 px-4 py-2.5 text-sm text-rose-200"
                >
                  {saveError}
                </div>
              )}

              {saveMessage && (
                <div
                  role="status"
                  className="mt-4 rounded-[var(--radius-control)] border border-status-verified/40 bg-status-verified/10 px-4 py-2.5 text-sm text-emerald-200"
                >
                  {saveMessage}
                </div>
              )}

              <div className="mt-6 flex flex-wrap items-center justify-between gap-3 border-t border-line-subtle pt-5">
                <div className="flex items-center gap-2">
                  <Button
                    variant="secondary"
                    size="sm"
                    disabled={activeTaskIndex === 0}
                    onClick={() => {
                      setActiveTaskIndex((idx) => Math.max(0, idx - 1));
                      setSaveMessage(null);
                      setSaveError(null);
                    }}
                  >
                    Previous Task
                  </Button>
                  <Button
                    variant="secondary"
                    size="sm"
                    disabled={activeTaskIndex >= tasks.length - 1}
                    onClick={() => {
                      setActiveTaskIndex((idx) => Math.min(tasks.length - 1, idx + 1));
                      setSaveMessage(null);
                      setSaveError(null);
                    }}
                  >
                    Next Task
                  </Button>
                </div>

                <Button
                  variant="primary"
                  disabled={isExpired || saving}
                  onClick={() => void handleSaveTask(activeTask)}
                >
                  {saving ? 'Saving Progress...' : 'Save Progress'}
                </Button>
              </div>
            </Card>
          ) : (
            <Card className="p-6">
              <p className="text-sm text-ink-secondary">This assessment has no tasks configured.</p>
            </Card>
          )}
        </section>
      </div>

      <ConfirmDialog
        open={leaveDialogOpen}
        title="Leave active assessment attempt?"
        description={
          hasUnsavedChanges
            ? 'You have unsaved changes on this attempt. Save progress first or confirm leaving without saving your latest edits.'
            : 'Your attempt timer will keep running while you are away. You can resume until the timer expires.'
        }
        confirmLabel="Leave Attempt"
        cancelLabel="Stay in Attempt"
        confirmVariant="danger"
        onCancel={() => setLeaveDialogOpen(false)}
        onConfirm={() => {
          setLeaveDialogOpen(false);
          navigate(`/assessments/${assessmentId ?? ''}`);
        }}
      />
    </div>
  );
}
