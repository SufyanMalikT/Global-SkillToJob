from django.conf import settings
from django.core.exceptions import ValidationError
from django.core.validators import MaxValueValidator, MinValueValidator
from django.db import models
from django.db.models import Q
from django.utils import timezone
from django.utils.text import slugify
from django.utils.translation import gettext_lazy as _

from apps.common.models import TimeStampedUUIDModel


class Assessment(TimeStampedUUIDModel):
    """Structured practical skill assessment authored by administrators."""

    class Difficulty(models.TextChoices):
        BEGINNER = 'BEGINNER', _('Beginner')
        INTERMEDIATE = 'INTERMEDIATE', _('Intermediate')
        ADVANCED = 'ADVANCED', _('Advanced')
        EXPERT = 'EXPERT', _('Expert')

    class Status(models.TextChoices):
        DRAFT = 'DRAFT', _('Draft')
        PUBLISHED = 'PUBLISHED', _('Published')
        ARCHIVED = 'ARCHIVED', _('Archived')

    title = models.CharField(max_length=200)
    slug = models.SlugField(max_length=220, unique=True, blank=True)
    description = models.TextField()
    instructions = models.TextField(blank=True)
    skills = models.ManyToManyField(
        'accounts.Skill',
        related_name='assessments',
        blank=True,
    )
    difficulty = models.CharField(
        max_length=20,
        choices=Difficulty.choices,
        default=Difficulty.INTERMEDIATE,
        db_index=True,
    )
    duration_minutes = models.PositiveIntegerField(
        default=30,
        validators=[MinValueValidator(1), MaxValueValidator(480)],
    )
    max_attempts = models.PositiveSmallIntegerField(
        default=3,
        validators=[MinValueValidator(1), MaxValueValidator(20)],
    )
    passing_score = models.PositiveSmallIntegerField(
        default=70,
        validators=[MinValueValidator(1), MaxValueValidator(100)],
    )
    status = models.CharField(
        max_length=20,
        choices=Status.choices,
        default=Status.DRAFT,
        db_index=True,
    )
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='created_assessments',
    )
    published_at = models.DateTimeField(null=True, blank=True)
    archived_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ['-created_at']

    def clean(self) -> None:
        super().clean()
        if self.title:
            self.title = self.title.strip()
        if not self.title:
            raise ValidationError({'title': 'Assessment title cannot be blank.'})
        if self.description:
            self.description = self.description.strip()
        if not self.description:
            raise ValidationError({'description': 'Assessment description cannot be blank.'})

    def _generate_unique_slug(self) -> str:
        base_slug = slugify(self.title)[:200] or 'assessment'
        candidate_slug = base_slug
        counter = 2
        while (
            Assessment.objects.filter(slug=candidate_slug)
            .exclude(pk=self.pk)
            .exists()
        ):
            suffix = f'-{counter}'
            candidate_slug = f'{base_slug[: 220 - len(suffix)]}{suffix}'
            counter += 1
        return candidate_slug

    def save(self, *args, **kwargs):
        if not self.slug:
            self.slug = self._generate_unique_slug()
        super().save(*args, **kwargs)

    def __str__(self) -> str:
        return f'{self.title} [{self.status}]'


class AssessmentTask(TimeStampedUUIDModel):
    """Individual task or question inside an Assessment."""

    class TaskType(models.TextChoices):
        MULTIPLE_CHOICE = 'MULTIPLE_CHOICE', _('Multiple Choice')
        SHORT_ANSWER = 'SHORT_ANSWER', _('Short Answer')
        PRACTICAL_TEXT = 'PRACTICAL_TEXT', _('Practical Text')

    assessment = models.ForeignKey(
        Assessment,
        on_delete=models.CASCADE,
        related_name='tasks',
    )
    title = models.CharField(max_length=200)
    prompt = models.TextField()
    task_type = models.CharField(
        max_length=30,
        choices=TaskType.choices,
        default=TaskType.PRACTICAL_TEXT,
    )
    order = models.PositiveIntegerField(default=1, validators=[MinValueValidator(1)])
    points = models.PositiveIntegerField(
        default=10,
        validators=[MinValueValidator(1), MaxValueValidator(1000)],
    )
    config = models.JSONField(default=dict, blank=True)

    class Meta:
        ordering = ['order', 'created_at']
        constraints = [
            models.UniqueConstraint(
                fields=['assessment', 'order'],
                name='unique_task_order_per_assessment',
            ),
        ]

    def clean(self) -> None:
        super().clean()
        if self.title:
            self.title = self.title.strip()
        if not self.title:
            raise ValidationError({'title': 'Task title cannot be blank.'})
        if self.prompt:
            self.prompt = self.prompt.strip()
        if not self.prompt:
            raise ValidationError({'prompt': 'Task prompt cannot be blank.'})

        if self.config is None:
            self.config = {}
        if not isinstance(self.config, dict):
            raise ValidationError({'config': 'Task configuration must be a JSON object.'})

        if self.task_type == self.TaskType.MULTIPLE_CHOICE:
            options = self.config.get('options')
            if not isinstance(options, list) or len(options) < 2:
                raise ValidationError(
                    {'config': 'Multiple choice tasks require at least two options.'}
                )
            seen_ids: set[str] = set()
            for option in options:
                if not isinstance(option, dict):
                    raise ValidationError({'config': 'Each option must be an object with id and text.'})
                option_id = str(option.get('id', '')).strip()
                option_text = str(option.get('text', '')).strip()
                if not option_id or not option_text:
                    raise ValidationError({'config': 'Each option must include non-empty id and text.'})
                if option_id in seen_ids:
                    raise ValidationError({'config': 'Option IDs must be unique within a task.'})
                seen_ids.add(option_id)

            correct_option_id = str(self.config.get('correct_option_id', '')).strip()
            if not correct_option_id or correct_option_id not in seen_ids:
                raise ValidationError(
                    {'config': 'correct_option_id must match one of the configured options.'}
                )

    def __str__(self) -> str:
        return f'{self.assessment.title} - #{self.order} {self.title}'


class EvaluationCriterion(TimeStampedUUIDModel):
    """Structured rubric criterion attached to an AssessmentTask."""

    task = models.ForeignKey(
        AssessmentTask,
        on_delete=models.CASCADE,
        related_name='criteria',
    )
    title = models.CharField(max_length=200)
    description = models.TextField(blank=True)
    max_points = models.PositiveIntegerField(
        default=5,
        validators=[MinValueValidator(1), MaxValueValidator(1000)],
    )
    order = models.PositiveIntegerField(default=1, validators=[MinValueValidator(1)])

    class Meta:
        ordering = ['order', 'created_at']
        verbose_name_plural = 'evaluation criteria'
        constraints = [
            models.UniqueConstraint(
                fields=['task', 'order'],
                name='unique_criterion_order_per_task',
            ),
        ]

    def clean(self) -> None:
        super().clean()
        if self.title:
            self.title = self.title.strip()
        if not self.title:
            raise ValidationError({'title': 'Criterion title cannot be blank.'})

    def __str__(self) -> str:
        return f'{self.task.title} - {self.title} ({self.max_points} pts)'


class AssessmentAttempt(TimeStampedUUIDModel):
    """Candidate attempt session for a published Assessment."""

    class Status(models.TextChoices):
        IN_PROGRESS = 'IN_PROGRESS', _('In Progress')
        EXPIRED = 'EXPIRED', _('Expired')

    assessment = models.ForeignKey(
        Assessment,
        on_delete=models.CASCADE,
        related_name='attempts',
    )
    candidate = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name='assessment_attempts',
    )
    attempt_number = models.PositiveSmallIntegerField(validators=[MinValueValidator(1)])
    status = models.CharField(
        max_length=20,
        choices=Status.choices,
        default=Status.IN_PROGRESS,
        db_index=True,
    )
    started_at = models.DateTimeField(default=timezone.now)
    expires_at = models.DateTimeField()

    class Meta:
        ordering = ['-started_at', '-created_at']
        constraints = [
            models.UniqueConstraint(
                fields=['candidate', 'assessment', 'attempt_number'],
                name='unique_attempt_number_per_candidate_assessment',
            ),
            models.UniqueConstraint(
                fields=['candidate', 'assessment'],
                condition=Q(status='IN_PROGRESS'),
                name='unique_active_attempt_per_candidate_assessment',
            ),
        ]

    def clean(self) -> None:
        super().clean()
        if self.started_at and self.expires_at and self.expires_at <= self.started_at:
            raise ValidationError({'expires_at': 'Attempt expiration must be after start time.'})

    @property
    def is_expired_now(self) -> bool:
        return self.status == self.Status.EXPIRED or timezone.now() >= self.expires_at

    def __str__(self) -> str:
        return (
            f'{self.candidate.email} - {self.assessment.title} '
            f'(Attempt #{self.attempt_number}, {self.status})'
        )


class AttemptResponse(TimeStampedUUIDModel):
    """Saved candidate work-in-progress response for a single AssessmentTask in an attempt."""

    attempt = models.ForeignKey(
        AssessmentAttempt,
        on_delete=models.CASCADE,
        related_name='responses',
    )
    task = models.ForeignKey(
        AssessmentTask,
        on_delete=models.CASCADE,
        related_name='responses',
    )
    response_text = models.TextField(blank=True)
    selected_option_id = models.CharField(max_length=100, blank=True)
    last_saved_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['task__order', 'created_at']
        constraints = [
            models.UniqueConstraint(
                fields=['attempt', 'task'],
                name='unique_response_per_task_attempt',
            ),
        ]

    def clean(self) -> None:
        super().clean()
        if self.attempt_id and self.task_id and self.task.assessment_id != self.attempt.assessment_id:
            raise ValidationError({'task': 'Task does not belong to this attempt assessment.'})

        if self.task_id:
            if self.task.task_type == AssessmentTask.TaskType.MULTIPLE_CHOICE:
                if not self.selected_option_id:
                    raise ValidationError(
                        {'selected_option_id': 'Please select an option for this multiple choice task.'}
                    )
                if self.response_text:
                    raise ValidationError(
                        {'response_text': 'Multiple choice tasks do not accept free-text responses.'}
                    )
                valid_ids = {
                    str(option.get('id', '')).strip()
                    for option in self.task.config.get('options', [])
                    if isinstance(option, dict)
                }
                if self.selected_option_id not in valid_ids:
                    raise ValidationError(
                        {'selected_option_id': 'Selected option is not valid for this task.'}
                    )
            else:
                if self.selected_option_id:
                    raise ValidationError(
                        {'selected_option_id': 'Only multiple choice tasks accept selected_option_id.'}
                    )
                if not self.response_text or not self.response_text.strip():
                    raise ValidationError(
                        {'response_text': 'Response text cannot be blank.'}
                    )
                if (
                    self.task.task_type == AssessmentTask.TaskType.SHORT_ANSWER
                    and len(self.response_text.strip()) > 1000
                ):
                    raise ValidationError(
                        {'response_text': 'Short answer responses cannot exceed 1000 characters.'}
                    )

    def __str__(self) -> str:
        return f'Response({self.attempt_id}, task={self.task_id})'
