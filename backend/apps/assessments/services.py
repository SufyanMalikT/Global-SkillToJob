from datetime import timedelta

from django.contrib.auth import get_user_model
from django.core.exceptions import ValidationError as DjangoValidationError
from django.db import IntegrityError, transaction
from django.db.models import Max
from django.utils import timezone
from rest_framework.exceptions import NotFound, ValidationError

from .models import (
    Assessment,
    AssessmentAttempt,
    AssessmentTask,
    AttemptResponse,
)

User = get_user_model()


def ensure_assessment_structure_mutable(
    assessment: Assessment,
    *,
    action_label: str = 'modify',
) -> None:
    """Enforce assessment integrity: lock structural edits once archived or attempts exist."""
    if assessment.status == Assessment.Status.ARCHIVED:
        raise ValidationError(
            {'detail': f'Archived assessments cannot be {action_label}d.'}
        )
    if assessment.attempts.exists():
        raise ValidationError(
            {
                'detail': (
                    f'Cannot {action_label} an assessment once candidate attempts exist. '
                    'Archive the assessment instead.'
                )
            }
        )


def ensure_assessment_deletable(assessment: Assessment) -> None:
    """Prevent deleting assessments with candidate attempts or live published visibility."""
    if assessment.attempts.exists():
        raise ValidationError(
            {
                'detail': (
                    'Assessments with existing candidate attempts cannot be deleted. '
                    'Archive the assessment instead.'
                )
            }
        )
    if assessment.status == Assessment.Status.PUBLISHED:
        raise ValidationError(
            {'detail': 'Published assessments must be archived before deletion.'}
        )


def ensure_task_deletable(task: AssessmentTask) -> None:
    """Prevent deleting tasks once attempts exist or removing the last task of a published assessment."""
    assessment = task.assessment
    ensure_assessment_structure_mutable(assessment, action_label='modify')
    if (
        assessment.status == Assessment.Status.PUBLISHED
        and assessment.tasks.count() <= 1
    ):
        raise ValidationError(
            {'detail': 'A published assessment must retain at least one task.'}
        )


def publish_assessment(assessment: Assessment) -> Assessment:
    """Transition a draft assessment to PUBLISHED after checking task prerequisites."""
    if assessment.status == Assessment.Status.PUBLISHED:
        raise ValidationError({'status': 'Assessment is already published.'})
    if assessment.status == Assessment.Status.ARCHIVED:
        raise ValidationError({'status': 'Archived assessments cannot be published.'})
    if not assessment.tasks.exists():
        raise ValidationError(
            {'detail': 'Assessment must contain at least one task before publishing.'}
        )

    assessment.status = Assessment.Status.PUBLISHED
    assessment.published_at = timezone.now()
    assessment.save(update_fields=['status', 'published_at', 'updated_at'])
    return assessment


def archive_assessment(assessment: Assessment) -> Assessment:
    """Transition an assessment to ARCHIVED so candidates can no longer discover or start it."""
    if assessment.status == Assessment.Status.ARCHIVED:
        raise ValidationError({'status': 'Assessment is already archived.'})

    assessment.status = Assessment.Status.ARCHIVED
    assessment.archived_at = timezone.now()
    assessment.save(update_fields=['status', 'archived_at', 'updated_at'])
    return assessment


def expire_stale_attempts(candidate, assessment: Assessment | None = None) -> int:
    """Mark any candidate IN_PROGRESS attempts whose deadline has passed as EXPIRED."""
    qs = AssessmentAttempt.objects.filter(
        candidate=candidate,
        status=AssessmentAttempt.Status.IN_PROGRESS,
        expires_at__lte=timezone.now(),
    )
    if assessment is not None:
        qs = qs.filter(assessment=assessment)
    return qs.update(status=AssessmentAttempt.Status.EXPIRED, updated_at=timezone.now())


@transaction.atomic
def start_assessment_attempt(candidate, assessment_id) -> AssessmentAttempt:
    """Create a new timed IN_PROGRESS attempt for a published assessment."""
    # Lock candidate user row to serialize concurrent start requests for the same candidate.
    User.objects.select_for_update().get(pk=candidate.pk)

    assessment = (
        Assessment.objects.select_for_update()
        .filter(pk=assessment_id, status=Assessment.Status.PUBLISHED)
        .first()
    )
    if assessment is None:
        raise NotFound('Published assessment not found.')

    expire_stale_attempts(candidate, assessment)

    active_attempt = AssessmentAttempt.objects.filter(
        candidate=candidate,
        assessment=assessment,
        status=AssessmentAttempt.Status.IN_PROGRESS,
    ).first()
    if active_attempt is not None:
        raise ValidationError(
            {
                'detail': 'You already have an active attempt in progress for this assessment.',
                'active_attempt_id': str(active_attempt.id),
            }
        )

    attempts_qs = AssessmentAttempt.objects.filter(candidate=candidate, assessment=assessment)
    attempts_used = attempts_qs.count()
    if attempts_used >= assessment.max_attempts:
        raise ValidationError(
            {'detail': 'Maximum number of attempts reached for this assessment.'}
        )

    latest_number = attempts_qs.aggregate(max_num=Max('attempt_number'))['max_num'] or 0
    now = timezone.now()
    expires_at = now + timedelta(minutes=assessment.duration_minutes)

    try:
        # Use an inner savepoint so catching IntegrityError does not taint the outer transaction.
        with transaction.atomic():
            attempt = AssessmentAttempt.objects.create(
                assessment=assessment,
                candidate=candidate,
                attempt_number=latest_number + 1,
                status=AssessmentAttempt.Status.IN_PROGRESS,
                started_at=now,
                expires_at=expires_at,
            )
    except IntegrityError as exc:
        raise ValidationError(
            {'detail': 'Unable to start attempt because an active attempt already exists.'}
        ) from exc

    return attempt


def save_attempt_response(
    candidate,
    attempt_id,
    task: AssessmentTask,
    response_text: str = '',
    selected_option_id: str = '',
) -> AttemptResponse:
    """Save or update a candidate's work-in-progress response for a task in an active attempt."""
    is_expired_or_inactive = False

    with transaction.atomic():
        attempt = (
            AssessmentAttempt.objects.select_for_update()
            .select_related('assessment')
            .filter(pk=attempt_id, candidate=candidate)
            .first()
        )
        if attempt is None:
            raise NotFound('Assessment attempt not found.')

        if (
            attempt.status == AssessmentAttempt.Status.IN_PROGRESS
            and timezone.now() >= attempt.expires_at
        ):
            attempt.status = AssessmentAttempt.Status.EXPIRED
            attempt.save(update_fields=['status', 'updated_at'])
            is_expired_or_inactive = True
        elif attempt.status != AssessmentAttempt.Status.IN_PROGRESS:
            is_expired_or_inactive = True

        if not is_expired_or_inactive:
            if task.assessment_id != attempt.assessment_id:
                raise ValidationError(
                    {'task_id': 'This task does not belong to the attempt assessment.'}
                )

            response_obj, created = AttemptResponse.objects.get_or_create(
                attempt=attempt,
                task=task,
            )
            if task.task_type == AssessmentTask.TaskType.MULTIPLE_CHOICE:
                response_obj.selected_option_id = selected_option_id.strip()
                response_obj.response_text = ''
            else:
                response_obj.response_text = response_text
                response_obj.selected_option_id = ''

            try:
                response_obj.full_clean()
            except DjangoValidationError as exc:
                if created:
                    raise ValidationError(exc.message_dict) from exc
                raise ValidationError(exc.message_dict) from exc

            response_obj.save()
            return response_obj

    # Raised outside transaction.atomic() so the EXPIRED transition above persists.
    raise ValidationError(
        {'detail': 'This attempt has expired and can no longer be modified.'}
    )
