import threading
from datetime import timedelta

from django.contrib.auth import get_user_model
from django.db import connections
from django.test import TransactionTestCase
from django.urls import reverse
from django.utils import timezone
from rest_framework import status
from rest_framework.exceptions import ValidationError as DRFValidationError
from rest_framework.test import APITestCase

from apps.accounts.models import Skill

from .models import (
    Assessment,
    AssessmentAttempt,
    AssessmentTask,
    AttemptResponse,
    EvaluationCriterion,
)
from .services import save_attempt_response, start_assessment_attempt

User = get_user_model()


class AssessmentEngineAPITests(APITestCase):
    """Comprehensive API and business-rule tests for the M5 Assessment Engine."""

    def setUp(self):
        self.admin = User.objects.create_user(
            email='admin@skilltojob.dev',
            password='StrongPassword123!',
            first_name='Ada',
            last_name='Admin',
            role=User.Role.ADMIN,
        )
        self.candidate = User.objects.create_user(
            email='candidate@skilltojob.dev',
            password='StrongPassword123!',
            first_name='Carl',
            last_name='Candidate',
            role=User.Role.CANDIDATE,
        )
        self.other_candidate = User.objects.create_user(
            email='other@skilltojob.dev',
            password='StrongPassword123!',
            first_name='Olga',
            last_name='Other',
            role=User.Role.CANDIDATE,
        )
        self.employer = User.objects.create_user(
            email='employer@skilltojob.dev',
            password='StrongPassword123!',
            first_name='Eve',
            last_name='Employer',
            role=User.Role.EMPLOYER,
        )

        self.skill_python = Skill.objects.create(name='Python', category='Backend')
        self.skill_sql = Skill.objects.create(name='PostgreSQL', category='Database')

    def _create_sample_draft(self) -> Assessment:
        assessment = Assessment.objects.create(
            title='Backend API Design Challenge',
            description='Design and reason through resilient REST endpoints.',
            instructions='Answer each task carefully within the allotted time window.',
            difficulty=Assessment.Difficulty.INTERMEDIATE,
            duration_minutes=45,
            max_attempts=2,
            passing_score=75,
            created_by=self.admin,
        )
        assessment.skills.add(self.skill_python, self.skill_sql)
        return assessment

    def _add_sample_tasks(self, assessment: Assessment) -> tuple[AssessmentTask, AssessmentTask]:
        mcq_task = AssessmentTask.objects.create(
            assessment=assessment,
            title='Idempotent HTTP Methods',
            prompt='Which HTTP status code best indicates a newly created resource?',
            task_type=AssessmentTask.TaskType.MULTIPLE_CHOICE,
            order=1,
            points=20,
            config={
                'options': [
                    {'id': 'opt-200', 'text': '200 OK'},
                    {'id': 'opt-201', 'text': '201 Created'},
                    {'id': 'opt-204', 'text': '204 No Content'},
                ],
                'correct_option_id': 'opt-201',
            },
        )
        practical_task = AssessmentTask.objects.create(
            assessment=assessment,
            title='Pagination Architecture',
            prompt='Explain how you prevent N+1 queries on paginated assessment endpoints.',
            task_type=AssessmentTask.TaskType.PRACTICAL_TEXT,
            order=2,
            points=30,
        )
        EvaluationCriterion.objects.create(
            task=practical_task,
            title='Query Optimization',
            description='Mentions select_related or prefetch_related cleanly.',
            max_points=15,
            order=1,
        )
        return mcq_task, practical_task

    # --- Role Permissions ---

    def test_unauthenticated_requests_rejected(self):
        response = self.client.get(reverse('admin-assessment-list'))
        self.assertEqual(response.status_code, status.HTTP_401_UNAUTHORIZED)

        response = self.client.get(reverse('candidate-assessment-list'))
        self.assertEqual(response.status_code, status.HTTP_401_UNAUTHORIZED)

    def test_non_admin_cannot_manage_assessments(self):
        for non_admin in (self.candidate, self.employer):
            self.client.force_authenticate(user=non_admin)
            res = self.client.get(reverse('admin-assessment-list'))
            self.assertEqual(res.status_code, status.HTTP_403_FORBIDDEN)

            res = self.client.post(
                reverse('admin-assessment-list'),
                {'title': 'Hack', 'description': 'Unauthorized'},
                format='json',
            )
            self.assertEqual(res.status_code, status.HTTP_403_FORBIDDEN)

    def test_employer_cannot_access_candidate_assessment_discovery_or_attempts(self):
        self.client.force_authenticate(user=self.employer)
        res = self.client.get(reverse('candidate-assessment-list'))
        self.assertEqual(res.status_code, status.HTTP_403_FORBIDDEN)

        res = self.client.get(reverse('candidate-attempt-list'))
        self.assertEqual(res.status_code, status.HTTP_403_FORBIDDEN)

    # --- Admin Lifecycle & Validation ---

    def test_admin_create_update_task_criteria_publish_and_archive(self):
        self.client.force_authenticate(user=self.admin)

        create_res = self.client.post(
            reverse('admin-assessment-list'),
            {
                'title': 'Django ORM Mastery',
                'description': 'Demonstrate query optimization and transactional safety.',
                'instructions': 'Provide clear architectural reasoning.',
                'skill_ids': [str(self.skill_python.id), str(self.skill_sql.id)],
                'difficulty': Assessment.Difficulty.ADVANCED,
                'duration_minutes': 60,
                'max_attempts': 3,
                'passing_score': 80,
            },
            format='json',
        )
        self.assertEqual(create_res.status_code, status.HTTP_201_CREATED)
        assessment_id = create_res.data['id']
        self.assertEqual(create_res.data['status'], Assessment.Status.DRAFT)
        self.assertEqual(len(create_res.data['skills']), 2)

        # Cannot publish without at least one task
        publish_empty_res = self.client.post(
            reverse('admin-assessment-publish', kwargs={'pk': assessment_id})
        )
        self.assertEqual(publish_empty_res.status_code, status.HTTP_400_BAD_REQUEST)

        # Add MCQ task
        task_res = self.client.post(
            reverse('admin-assessment-task-list', kwargs={'assessment_pk': assessment_id}),
            {
                'title': 'Transaction Isolation',
                'prompt': 'Which helper locks selected rows until commit?',
                'task_type': AssessmentTask.TaskType.MULTIPLE_CHOICE,
                'order': 1,
                'points': 25,
                'config': {
                    'options': [
                        {'id': 'a', 'text': 'select_for_update()'},
                        {'id': 'b', 'text': 'only()'},
                    ],
                    'correct_option_id': 'a',
                },
            },
            format='json',
        )
        self.assertEqual(task_res.status_code, status.HTTP_201_CREATED)
        task_id = task_res.data['id']

        # Add Evaluation Criterion
        crit_res = self.client.post(
            reverse(
                'admin-task-criterion-list',
                kwargs={'assessment_pk': assessment_id, 'task_pk': task_id},
            ),
            {
                'title': 'Correct lock primitive',
                'description': 'Selects row locking method.',
                'max_points': 25,
                'order': 1,
            },
            format='json',
        )
        self.assertEqual(crit_res.status_code, status.HTTP_201_CREATED)

        # Publish succeeds now
        publish_res = self.client.post(
            reverse('admin-assessment-publish', kwargs={'pk': assessment_id})
        )
        self.assertEqual(publish_res.status_code, status.HTTP_200_OK)
        self.assertEqual(publish_res.data['status'], Assessment.Status.PUBLISHED)
        self.assertIsNotNone(publish_res.data['published_at'])
        self.assertEqual(len(publish_res.data['tasks']), 1)
        self.assertEqual(len(publish_res.data['tasks'][0]['criteria']), 1)

        # Archive succeeds
        archive_res = self.client.post(
            reverse('admin-assessment-archive', kwargs={'pk': assessment_id})
        )
        self.assertEqual(archive_res.status_code, status.HTTP_200_OK)
        self.assertEqual(archive_res.data['status'], Assessment.Status.ARCHIVED)

    def test_admin_invalid_assessment_and_mcq_config_rejected(self):
        self.client.force_authenticate(user=self.admin)

        bad_assessment = self.client.post(
            reverse('admin-assessment-list'),
            {
                'title': '   ',
                'description': 'Missing title',
                'duration_minutes': 0,
                'passing_score': 150,
            },
            format='json',
        )
        self.assertEqual(bad_assessment.status_code, status.HTTP_400_BAD_REQUEST)

        draft = self._create_sample_draft()

        # Invalid MCQ: fewer than 2 options & invalid correct_option_id
        bad_task = self.client.post(
            reverse('admin-assessment-task-list', kwargs={'assessment_pk': draft.id}),
            {
                'title': 'Broken MCQ',
                'prompt': 'Pick one',
                'task_type': AssessmentTask.TaskType.MULTIPLE_CHOICE,
                'order': 1,
                'points': 10,
                'config': {
                    'options': [{'id': 'a', 'text': 'Only option'}],
                    'correct_option_id': 'nonexistent',
                },
            },
            format='json',
        )
        self.assertEqual(bad_task.status_code, status.HTTP_400_BAD_REQUEST)

    # --- Candidate Discovery & Security ---

    def test_candidate_sees_only_published_assessments_and_never_sees_answer_keys(self):
        draft = self._create_sample_draft()
        self._add_sample_tasks(draft)

        published = Assessment.objects.create(
            title='PostgreSQL Indexing Lab',
            description='Optimize composite B-tree and partial indexes.',
            instructions='Read carefully.',
            difficulty=Assessment.Difficulty.ADVANCED,
            duration_minutes=30,
            max_attempts=3,
            passing_score=70,
            status=Assessment.Status.PUBLISHED,
            published_at=timezone.now(),
            created_by=self.admin,
        )
        published.skills.add(self.skill_sql)
        self._add_sample_tasks(published)

        archived = Assessment.objects.create(
            title='Legacy Assessment',
            description='Retired check.',
            difficulty=Assessment.Difficulty.BEGINNER,
            status=Assessment.Status.ARCHIVED,
            archived_at=timezone.now(),
            created_by=self.admin,
        )

        self.client.force_authenticate(user=self.candidate)

        list_res = self.client.get(reverse('candidate-assessment-list'))
        self.assertEqual(list_res.status_code, status.HTTP_200_OK)
        self.assertEqual(list_res.data['count'], 1)
        self.assertEqual(list_res.data['results'][0]['id'], str(published.id))

        # Filtering by skill and search
        search_res = self.client.get(
            reverse('candidate-assessment-list'),
            {'search': 'Indexing', 'skill': str(self.skill_sql.id), 'difficulty': 'ADVANCED'},
        )
        self.assertEqual(search_res.status_code, status.HTTP_200_OK)
        self.assertEqual(search_res.data['count'], 1)

        # Draft & archived hidden from candidate detail
        self.assertEqual(
            self.client.get(
                reverse('candidate-assessment-detail', kwargs={'pk': draft.id})
            ).status_code,
            status.HTTP_404_NOT_FOUND,
        )
        self.assertEqual(
            self.client.get(
                reverse('candidate-assessment-detail', kwargs={'pk': archived.id})
            ).status_code,
            status.HTTP_404_NOT_FOUND,
        )

        # Detail payload excludes answer key
        detail_res = self.client.get(
            reverse('candidate-assessment-detail', kwargs={'pk': published.id})
        )
        self.assertEqual(detail_res.status_code, status.HTTP_200_OK)
        mcq_data = detail_res.data['tasks'][0]
        self.assertNotIn('config', mcq_data)
        self.assertNotIn('correct_option_id', str(detail_res.data))
        self.assertEqual(len(mcq_data['options']), 3)

    # --- Attempts, Concurrency Rules, Expiration & Responses ---

    def test_candidate_start_attempt_save_response_expiration_and_limits(self):
        published = self._create_sample_draft()
        published.status = Assessment.Status.PUBLISHED
        published.published_at = timezone.now()
        published.save()
        mcq_task, practical_task = self._add_sample_tasks(published)

        self.client.force_authenticate(user=self.candidate)

        # Start attempt #1
        start_res = self.client.post(
            reverse('candidate-assessment-start', kwargs={'pk': published.id})
        )
        self.assertEqual(start_res.status_code, status.HTTP_201_CREATED)
        attempt_id = start_res.data['id']
        self.assertEqual(start_res.data['attempt_number'], 1)
        self.assertEqual(start_res.data['status'], AssessmentAttempt.Status.IN_PROGRESS)

        # Cannot start duplicate IN_PROGRESS attempt
        dup_res = self.client.post(
            reverse('candidate-assessment-start', kwargs={'pk': published.id})
        )
        self.assertEqual(dup_res.status_code, status.HTTP_400_BAD_REQUEST)

        # Save MCQ response and update practical response
        save_mcq = self.client.put(
            reverse('candidate-attempt-responses', kwargs={'attempt_pk': attempt_id}),
            {'task_id': str(mcq_task.id), 'selected_option_id': 'opt-201'},
            format='json',
        )
        self.assertEqual(save_mcq.status_code, status.HTTP_200_OK)
        self.assertEqual(save_mcq.data['selected_option_id'], 'opt-201')

        # Reject invalid MCQ option ID
        bad_opt = self.client.put(
            reverse('candidate-attempt-responses', kwargs={'attempt_pk': attempt_id}),
            {'task_id': str(mcq_task.id), 'selected_option_id': 'opt-999'},
            format='json',
        )
        self.assertEqual(bad_opt.status_code, status.HTTP_400_BAD_REQUEST)

        save_text = self.client.put(
            reverse('candidate-attempt-responses', kwargs={'attempt_pk': attempt_id}),
            {
                'task_id': str(practical_task.id),
                'response_text': 'Use select_related and prefetch_related with DRF pagination.',
            },
            format='json',
        )
        self.assertEqual(save_text.status_code, status.HTTP_200_OK)

        # Upsert updates existing row without duplicating
        save_text_2 = self.client.put(
            reverse('candidate-attempt-responses', kwargs={'attempt_pk': attempt_id}),
            {
                'task_id': str(practical_task.id),
                'response_text': 'Updated answer using select_related + prefetch_related.',
            },
            format='json',
        )
        self.assertEqual(save_text_2.status_code, status.HTTP_200_OK)
        self.assertEqual(AttemptResponse.objects.filter(attempt_id=attempt_id).count(), 2)

        # Cross-candidate isolation
        self.client.force_authenticate(user=self.other_candidate)
        self.assertEqual(
            self.client.get(
                reverse('candidate-attempt-detail', kwargs={'pk': attempt_id})
            ).status_code,
            status.HTTP_404_NOT_FOUND,
        )
        self.assertEqual(
            self.client.put(
                reverse('candidate-attempt-responses', kwargs={'attempt_pk': attempt_id}),
                {'task_id': str(mcq_task.id), 'selected_option_id': 'opt-200'},
                format='json',
            ).status_code,
            status.HTTP_404_NOT_FOUND,
        )

        # Back to original candidate: simulate timeout expiration
        self.client.force_authenticate(user=self.candidate)
        AssessmentAttempt.objects.filter(pk=attempt_id).update(
            expires_at=timezone.now() - timedelta(minutes=1)
        )

        expired_save = self.client.put(
            reverse('candidate-attempt-responses', kwargs={'attempt_pk': attempt_id}),
            {'task_id': str(mcq_task.id), 'selected_option_id': 'opt-200'},
            format='json',
        )
        self.assertEqual(expired_save.status_code, status.HTTP_400_BAD_REQUEST)

        # Starting attempt #2 succeeds now that attempt #1 expired
        start_2_res = self.client.post(
            reverse('candidate-assessment-start', kwargs={'pk': published.id})
        )
        self.assertEqual(start_2_res.status_code, status.HTTP_201_CREATED)
        self.assertEqual(start_2_res.data['attempt_number'], 2)

        # Expire attempt #2 and confirm max_attempts (2) prevents attempt #3
        AssessmentAttempt.objects.filter(pk=start_2_res.data['id']).update(
            expires_at=timezone.now() - timedelta(minutes=1)
        )
        start_3_res = self.client.post(
            reverse('candidate-assessment-start', kwargs={'pk': published.id})
        )
        self.assertEqual(start_3_res.status_code, status.HTTP_400_BAD_REQUEST)

    def test_candidate_cannot_start_draft_assessment(self):
        draft = self._create_sample_draft()
        self._add_sample_tasks(draft)
        self.client.force_authenticate(user=self.candidate)

        res = self.client.post(reverse('candidate-assessment-start', kwargs={'pk': draft.id}))
        self.assertEqual(res.status_code, status.HTTP_404_NOT_FOUND)

    def test_candidate_answer_keys_and_grading_never_exposed_across_all_endpoints(self):
        published = self._create_sample_draft()
        published.status = Assessment.Status.PUBLISHED
        published.published_at = timezone.now()
        published.save()
        mcq_task, _ = self._add_sample_tasks(published)

        self.client.force_authenticate(user=self.candidate)

        # Candidate blocked from admin detail, task, and criterion endpoints
        self.assertEqual(
            self.client.get(
                reverse('admin-assessment-detail', kwargs={'pk': published.id})
            ).status_code,
            status.HTTP_403_FORBIDDEN,
        )
        self.assertEqual(
            self.client.get(
                reverse('admin-assessment-task-list', kwargs={'assessment_pk': published.id})
            ).status_code,
            status.HTTP_403_FORBIDDEN,
        )
        self.assertEqual(
            self.client.get(
                reverse(
                    'admin-task-criterion-list',
                    kwargs={'assessment_pk': published.id, 'task_pk': mcq_task.id},
                )
            ).status_code,
            status.HTTP_403_FORBIDDEN,
        )

        # Inspect every candidate endpoint payload
        list_res = self.client.get(reverse('candidate-assessment-list'))
        detail_res = self.client.get(
            reverse('candidate-assessment-detail', kwargs={'pk': published.id})
        )
        start_res = self.client.post(
            reverse('candidate-assessment-start', kwargs={'pk': published.id})
        )
        attempt_id = start_res.data['id']
        put_resp = self.client.put(
            reverse('candidate-attempt-responses', kwargs={'attempt_pk': attempt_id}),
            {'task_id': str(mcq_task.id), 'selected_option_id': 'opt-201'},
            format='json',
        )
        get_resp = self.client.get(
            reverse('candidate-attempt-responses', kwargs={'attempt_pk': attempt_id})
        )
        attempt_list = self.client.get(reverse('candidate-attempt-list'))
        attempt_detail = self.client.get(
            reverse('candidate-attempt-detail', kwargs={'pk': attempt_id})
        )

        forbidden_markers = ('correct_option_id', 'is_correct', 'awarded_points', 'score_awarded')
        for res in (list_res, detail_res, start_res, put_resp, get_resp, attempt_list, attempt_detail):
            serialized = str(res.data)
            for marker in forbidden_markers:
                self.assertNotIn(marker, serialized)

    def test_published_assessment_integrity_policy_when_attempts_exist_or_published(self):
        published = self._create_sample_draft()
        mcq_task = AssessmentTask.objects.create(
            assessment=published,
            title='Single Required Task',
            prompt='Explain transactions.',
            task_type=AssessmentTask.TaskType.PRACTICAL_TEXT,
            order=1,
            points=20,
        )
        criterion = EvaluationCriterion.objects.create(
            task=mcq_task,
            title='Clarity',
            description='Clear steps',
            max_points=10,
            order=1,
        )
        published.status = Assessment.Status.PUBLISHED
        published.published_at = timezone.now()
        published.save()

        self.client.force_authenticate(user=self.admin)

        # Published assessment cannot be deleted directly without archiving
        self.assertEqual(
            self.client.delete(
                reverse('admin-assessment-detail', kwargs={'pk': published.id})
            ).status_code,
            status.HTTP_400_BAD_REQUEST,
        )

        # Published assessment cannot lose its last remaining task
        self.assertEqual(
            self.client.delete(
                reverse(
                    'admin-assessment-task-detail',
                    kwargs={'assessment_pk': published.id, 'pk': mcq_task.id},
                )
            ).status_code,
            status.HTTP_400_BAD_REQUEST,
        )

        # Candidate starts an attempt
        self.client.force_authenticate(user=self.candidate)
        start_res = self.client.post(
            reverse('candidate-assessment-start', kwargs={'pk': published.id})
        )
        self.assertEqual(start_res.status_code, status.HTTP_201_CREATED)

        # Admin attempts to mutate assessment, skills, tasks, criteria, or delete -> all blocked
        self.client.force_authenticate(user=self.admin)
        self.assertEqual(
            self.client.patch(
                reverse('admin-assessment-detail', kwargs={'pk': published.id}),
                {'duration_minutes': 90, 'skill_ids': []},
                format='json',
            ).status_code,
            status.HTTP_400_BAD_REQUEST,
        )
        self.assertEqual(
            self.client.post(
                reverse('admin-assessment-task-list', kwargs={'assessment_pk': published.id}),
                {
                    'title': 'Extra Task',
                    'prompt': 'Should be blocked',
                    'task_type': AssessmentTask.TaskType.SHORT_ANSWER,
                    'order': 2,
                    'points': 10,
                },
                format='json',
            ).status_code,
            status.HTTP_400_BAD_REQUEST,
        )
        self.assertEqual(
            self.client.patch(
                reverse(
                    'admin-assessment-task-detail',
                    kwargs={'assessment_pk': published.id, 'pk': mcq_task.id},
                ),
                {'points': 50},
                format='json',
            ).status_code,
            status.HTTP_400_BAD_REQUEST,
        )
        self.assertEqual(
            self.client.patch(
                reverse(
                    'admin-task-criterion-detail',
                    kwargs={
                        'assessment_pk': published.id,
                        'task_pk': mcq_task.id,
                        'pk': criterion.id,
                    },
                ),
                {'max_points': 25},
                format='json',
            ).status_code,
            status.HTTP_400_BAD_REQUEST,
        )
        self.assertEqual(
            self.client.delete(
                reverse(
                    'admin-task-criterion-detail',
                    kwargs={
                        'assessment_pk': published.id,
                        'task_pk': mcq_task.id,
                        'pk': criterion.id,
                    },
                )
            ).status_code,
            status.HTTP_400_BAD_REQUEST,
        )

        # Archiving remains permitted even with existing attempts
        archive_res = self.client.post(
            reverse('admin-assessment-archive', kwargs={'pk': published.id})
        )
        self.assertEqual(archive_res.status_code, status.HTTP_200_OK)
        self.assertEqual(archive_res.data['status'], Assessment.Status.ARCHIVED)

        # Archived assessment with attempts still cannot be deleted or mutated
        self.assertEqual(
            self.client.delete(
                reverse('admin-assessment-detail', kwargs={'pk': published.id})
            ).status_code,
            status.HTTP_400_BAD_REQUEST,
        )

    def test_response_validation_cross_assessment_blank_and_expiration_persistence(self):
        assess_a = self._create_sample_draft()
        assess_a.status = Assessment.Status.PUBLISHED
        assess_a.published_at = timezone.now()
        assess_a.save()
        mcq_a, practical_a = self._add_sample_tasks(assess_a)
        short_a = AssessmentTask.objects.create(
            assessment=assess_a,
            title='Short Question',
            prompt='Name one isolation level.',
            task_type=AssessmentTask.TaskType.SHORT_ANSWER,
            order=3,
            points=10,
        )

        assess_b = Assessment.objects.create(
            title='Other Assessment',
            description='Unrelated tasks',
            status=Assessment.Status.PUBLISHED,
            published_at=timezone.now(),
            created_by=self.admin,
        )
        task_b = AssessmentTask.objects.create(
            assessment=assess_b,
            title='Foreign Task',
            prompt='Belongs to assessment B',
            task_type=AssessmentTask.TaskType.SHORT_ANSWER,
            order=1,
            points=10,
        )

        self.client.force_authenticate(user=self.candidate)
        attempt_res = self.client.post(
            reverse('candidate-assessment-start', kwargs={'pk': assess_a.id})
        )
        attempt_id = attempt_res.data['id']

        # Task from another assessment rejected
        self.assertEqual(
            self.client.put(
                reverse('candidate-attempt-responses', kwargs={'attempt_pk': attempt_id}),
                {'task_id': str(task_b.id), 'response_text': 'Valid text'},
                format='json',
            ).status_code,
            status.HTTP_400_BAD_REQUEST,
        )

        # Empty MCQ option or text sent to MCQ rejected
        self.assertEqual(
            self.client.put(
                reverse('candidate-attempt-responses', kwargs={'attempt_pk': attempt_id}),
                {'task_id': str(mcq_a.id), 'selected_option_id': ''},
                format='json',
            ).status_code,
            status.HTTP_400_BAD_REQUEST,
        )
        self.assertEqual(
            self.client.put(
                reverse('candidate-attempt-responses', kwargs={'attempt_pk': attempt_id}),
                {
                    'task_id': str(mcq_a.id),
                    'selected_option_id': 'opt-201',
                    'response_text': 'Not allowed on MCQ',
                },
                format='json',
            ).status_code,
            status.HTTP_400_BAD_REQUEST,
        )

        # Blank text, overlong short answer, or option ID on text task rejected
        self.assertEqual(
            self.client.put(
                reverse('candidate-attempt-responses', kwargs={'attempt_pk': attempt_id}),
                {'task_id': str(practical_a.id), 'response_text': '   '},
                format='json',
            ).status_code,
            status.HTTP_400_BAD_REQUEST,
        )
        self.assertEqual(
            self.client.put(
                reverse('candidate-attempt-responses', kwargs={'attempt_pk': attempt_id}),
                {'task_id': str(short_a.id), 'response_text': 'x' * 1001},
                format='json',
            ).status_code,
            status.HTTP_400_BAD_REQUEST,
        )
        self.assertEqual(
            self.client.put(
                reverse('candidate-attempt-responses', kwargs={'attempt_pk': attempt_id}),
                {
                    'task_id': str(short_a.id),
                    'response_text': 'Serializable',
                    'selected_option_id': 'opt-201',
                },
                format='json',
            ).status_code,
            status.HTTP_400_BAD_REQUEST,
        )

        # Direct service-level race across expires_at commits EXPIRED status while raising ValidationError
        AssessmentAttempt.objects.filter(pk=attempt_id).update(
            expires_at=timezone.now() - timedelta(seconds=1)
        )
        with self.assertRaises(DRFValidationError):
            save_attempt_response(
                candidate=self.candidate,
                attempt_id=attempt_id,
                task=practical_a,
                response_text='Late submission',
            )
        refreshed = AssessmentAttempt.objects.get(pk=attempt_id)
        self.assertEqual(refreshed.status, AssessmentAttempt.Status.EXPIRED)


class AssessmentConcurrencyTests(TransactionTestCase):
    """Transaction-aware PostgreSQL concurrency tests for attempt creation and limits."""

    def setUp(self):
        self.admin = User.objects.create_user(
            email='conc_admin@skilltojob.dev',
            password='StrongPassword123!',
            first_name='Con',
            last_name='Admin',
            role=User.Role.ADMIN,
        )
        self.candidate = User.objects.create_user(
            email='conc_cand@skilltojob.dev',
            password='StrongPassword123!',
            first_name='Con',
            last_name='Candidate',
            role=User.Role.CANDIDATE,
        )
        self.assessment = Assessment.objects.create(
            title='Concurrency Assessment',
            description='Tests row locking and partial unique constraint.',
            duration_minutes=20,
            max_attempts=1,
            status=Assessment.Status.PUBLISHED,
            published_at=timezone.now(),
            created_by=self.admin,
        )
        AssessmentTask.objects.create(
            assessment=self.assessment,
            title='Task 1',
            prompt='Explain atomic transactions.',
            task_type=AssessmentTask.TaskType.PRACTICAL_TEXT,
            order=1,
            points=10,
        )

    def test_simultaneous_start_requests_create_single_attempt_and_preserve_limits(self):
        barrier = threading.Barrier(2)
        results: list[tuple[str, object]] = []
        lock = threading.Lock()

        def worker():
            connections.close_all()
            try:
                barrier.wait(timeout=5)
                attempt = start_assessment_attempt(self.candidate, self.assessment.id)
                with lock:
                    results.append(('ok', attempt.attempt_number))
            except Exception as exc:
                with lock:
                    results.append(('err', type(exc).__name__))
            finally:
                connections.close_all()

        t1 = threading.Thread(target=worker)
        t2 = threading.Thread(target=worker)
        t1.start()
        t2.start()
        t1.join(timeout=10)
        t2.join(timeout=10)

        self.assertEqual(len(results), 2)
        successes = [r for r in results if r[0] == 'ok']
        failures = [r for r in results if r[0] == 'err']
        self.assertEqual(len(successes), 1)
        self.assertEqual(successes[0][1], 1)
        self.assertEqual(len(failures), 1)
        self.assertEqual(
            AssessmentAttempt.objects.filter(
                candidate=self.candidate,
                assessment=self.assessment,
            ).count(),
            1,
        )

        # Expiring the only allowed attempt cannot allow bypassing max_attempts=1
        AssessmentAttempt.objects.filter(
            candidate=self.candidate,
            assessment=self.assessment,
        ).update(
            status=AssessmentAttempt.Status.EXPIRED,
            expires_at=timezone.now() - timedelta(minutes=1),
        )
        with self.assertRaises(DRFValidationError):
            start_assessment_attempt(self.candidate, self.assessment.id)
        self.assertEqual(
            AssessmentAttempt.objects.filter(
                candidate=self.candidate,
                assessment=self.assessment,
            ).count(),
            1,
        )
