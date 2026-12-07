from rest_framework import serializers

from apps.accounts.models import Skill

from .models import (
    Assessment,
    AssessmentAttempt,
    AssessmentTask,
    AttemptResponse,
    EvaluationCriterion,
)


class SkillSummarySerializer(serializers.ModelSerializer):
    """Lightweight read-only representation of an accounts.Skill linked to an assessment."""

    class Meta:
        model = Skill
        fields = ('id', 'name', 'category')
        read_only_fields = fields


class AdminCriterionSerializer(serializers.ModelSerializer):
    """Admin serializer for EvaluationCriterion records attached to an AssessmentTask."""

    class Meta:
        model = EvaluationCriterion
        fields = (
            'id',
            'task',
            'title',
            'description',
            'max_points',
            'order',
            'created_at',
            'updated_at',
        )
        read_only_fields = ('id', 'task', 'created_at', 'updated_at')

    def validate_title(self, value: str) -> str:
        cleaned = value.strip()
        if not cleaned:
            raise serializers.ValidationError('Criterion title cannot be blank.')
        return cleaned

    def validate(self, attrs: dict) -> dict:
        task = self.context.get('task') or (self.instance.task if self.instance else None)
        order = attrs.get('order', self.instance.order if self.instance else 1)
        if task is not None and order is not None:
            qs = EvaluationCriterion.objects.filter(task=task, order=order)
            if self.instance:
                qs = qs.exclude(pk=self.instance.pk)
            if qs.exists():
                raise serializers.ValidationError(
                    {'order': 'A criterion with this order already exists on this task.'}
                )
        return attrs


class AdminTaskSerializer(serializers.ModelSerializer):
    """Admin serializer for AssessmentTask including configuration and answer keys."""

    criteria = AdminCriterionSerializer(many=True, read_only=True)

    class Meta:
        model = AssessmentTask
        fields = (
            'id',
            'assessment',
            'title',
            'prompt',
            'task_type',
            'order',
            'points',
            'config',
            'criteria',
            'created_at',
            'updated_at',
        )
        read_only_fields = ('id', 'assessment', 'criteria', 'created_at', 'updated_at')

    def validate_title(self, value: str) -> str:
        cleaned = value.strip()
        if not cleaned:
            raise serializers.ValidationError('Task title cannot be blank.')
        return cleaned

    def validate_prompt(self, value: str) -> str:
        cleaned = value.strip()
        if not cleaned:
            raise serializers.ValidationError('Task prompt cannot be blank.')
        return cleaned

    def validate(self, attrs: dict) -> dict:
        assessment = self.context.get('assessment') or (
            self.instance.assessment if self.instance else None
        )
        task_type = attrs.get(
            'task_type',
            self.instance.task_type if self.instance else AssessmentTask.TaskType.PRACTICAL_TEXT,
        )
        config = attrs.get(
            'config',
            self.instance.config if self.instance else {},
        )
        order = attrs.get('order', self.instance.order if self.instance else 1)

        if config is None:
            config = {}
        if not isinstance(config, dict):
            raise serializers.ValidationError({'config': 'Task config must be a JSON object.'})

        if task_type == AssessmentTask.TaskType.MULTIPLE_CHOICE:
            options = config.get('options')
            if not isinstance(options, list) or len(options) < 2:
                raise serializers.ValidationError(
                    {'config': 'Multiple choice tasks require at least two options.'}
                )
            normalized_options = []
            seen_ids: set[str] = set()
            for option in options:
                if not isinstance(option, dict):
                    raise serializers.ValidationError(
                        {'config': 'Each option must be an object with id and text.'}
                    )
                opt_id = str(option.get('id', '')).strip()
                opt_text = str(option.get('text', '')).strip()
                if not opt_id or not opt_text:
                    raise serializers.ValidationError(
                        {'config': 'Each option must contain non-empty id and text.'}
                    )
                if opt_id in seen_ids:
                    raise serializers.ValidationError(
                        {'config': 'Option IDs must be unique within a task.'}
                    )
                seen_ids.add(opt_id)
                normalized_options.append({'id': opt_id, 'text': opt_text})

            correct_option_id = str(config.get('correct_option_id', '')).strip()
            if not correct_option_id or correct_option_id not in seen_ids:
                raise serializers.ValidationError(
                    {'config': 'correct_option_id must match one of the configured option IDs.'}
                )

            attrs['config'] = {
                **config,
                'options': normalized_options,
                'correct_option_id': correct_option_id,
            }
        else:
            attrs['config'] = config

        if assessment is not None and order is not None:
            qs = AssessmentTask.objects.filter(assessment=assessment, order=order)
            if self.instance:
                qs = qs.exclude(pk=self.instance.pk)
            if qs.exists():
                raise serializers.ValidationError(
                    {'order': 'A task with this order already exists on this assessment.'}
                )

        return attrs


class AdminAssessmentListSerializer(serializers.ModelSerializer):
    """Admin summary serializer for listing assessments."""

    skills = SkillSummarySerializer(many=True, read_only=True)
    skill_ids = serializers.PrimaryKeyRelatedField(
        queryset=Skill.objects.all(),
        many=True,
        write_only=True,
        source='skills',
        required=False,
    )
    task_count = serializers.IntegerField(source='tasks.count', read_only=True)
    attempt_count = serializers.IntegerField(source='attempts.count', read_only=True)

    class Meta:
        model = Assessment
        fields = (
            'id',
            'title',
            'slug',
            'description',
            'instructions',
            'skills',
            'skill_ids',
            'difficulty',
            'duration_minutes',
            'max_attempts',
            'passing_score',
            'status',
            'task_count',
            'attempt_count',
            'published_at',
            'archived_at',
            'created_at',
            'updated_at',
        )
        read_only_fields = (
            'id',
            'slug',
            'status',
            'task_count',
            'attempt_count',
            'published_at',
            'archived_at',
            'created_at',
            'updated_at',
        )

    def validate_title(self, value: str) -> str:
        cleaned = value.strip()
        if not cleaned:
            raise serializers.ValidationError('Assessment title cannot be blank.')
        return cleaned

    def validate_description(self, value: str) -> str:
        cleaned = value.strip()
        if not cleaned:
            raise serializers.ValidationError('Assessment description cannot be blank.')
        return cleaned


class AdminAssessmentDetailSerializer(AdminAssessmentListSerializer):
    """Admin detail serializer including nested tasks and rubric criteria."""

    tasks = AdminTaskSerializer(many=True, read_only=True)

    class Meta(AdminAssessmentListSerializer.Meta):
        fields = AdminAssessmentListSerializer.Meta.fields + ('tasks',)


class CandidateCriterionSerializer(serializers.ModelSerializer):
    """Candidate-facing rubric criterion serializer."""

    class Meta:
        model = EvaluationCriterion
        fields = ('id', 'title', 'description', 'max_points', 'order')
        read_only_fields = fields


class CandidateTaskSerializer(serializers.ModelSerializer):
    """Candidate-facing task serializer strictly excluding answer keys."""

    options = serializers.SerializerMethodField()
    criteria = CandidateCriterionSerializer(many=True, read_only=True)

    class Meta:
        model = AssessmentTask
        fields = ('id', 'title', 'prompt', 'task_type', 'order', 'points', 'options', 'criteria')
        read_only_fields = fields

    def get_options(self, obj: AssessmentTask) -> list[dict[str, str]]:
        if obj.task_type != AssessmentTask.TaskType.MULTIPLE_CHOICE:
            return []
        raw_options = obj.config.get('options', [])
        sanitized = []
        for opt in raw_options:
            if isinstance(opt, dict) and 'id' in opt and 'text' in opt:
                sanitized.append({'id': str(opt['id']), 'text': str(opt['text'])})
        return sanitized


class CandidateAssessmentListSerializer(serializers.ModelSerializer):
    """Candidate-facing summary serializer for published assessments."""

    skills = SkillSummarySerializer(many=True, read_only=True)
    task_count = serializers.IntegerField(source='tasks.count', read_only=True)
    attempts_used = serializers.SerializerMethodField()
    active_attempt_id = serializers.SerializerMethodField()

    class Meta:
        model = Assessment
        fields = (
            'id',
            'title',
            'slug',
            'description',
            'skills',
            'difficulty',
            'duration_minutes',
            'max_attempts',
            'passing_score',
            'status',
            'task_count',
            'attempts_used',
            'active_attempt_id',
            'published_at',
        )
        read_only_fields = fields

    def _get_candidate_attempts(self, obj: Assessment) -> list[AssessmentAttempt]:
        attempts_by_assessment = self.context.get('attempts_by_assessment')
        if attempts_by_assessment is not None:
            return attempts_by_assessment.get(obj.id, [])
        request = self.context.get('request')
        if request and request.user.is_authenticated:
            return list(obj.attempts.filter(candidate=request.user))
        return []

    def get_attempts_used(self, obj: Assessment) -> int:
        return len(self._get_candidate_attempts(obj))

    def get_active_attempt_id(self, obj: Assessment) -> str | None:
        for attempt in self._get_candidate_attempts(obj):
            if attempt.status == AssessmentAttempt.Status.IN_PROGRESS and not attempt.is_expired_now:
                return str(attempt.id)
        return None


class CandidateAssessmentDetailSerializer(CandidateAssessmentListSerializer):
    """Candidate-facing assessment detail including instructions and sanitized tasks."""

    tasks = CandidateTaskSerializer(many=True, read_only=True)

    class Meta(CandidateAssessmentListSerializer.Meta):
        fields = CandidateAssessmentListSerializer.Meta.fields + ('instructions', 'tasks')


class AttemptResponseSerializer(serializers.ModelSerializer):
    """Serializer representing a saved AttemptResponse."""

    task_id = serializers.UUIDField(source='task.id', read_only=True)

    class Meta:
        model = AttemptResponse
        fields = (
            'id',
            'attempt',
            'task_id',
            'response_text',
            'selected_option_id',
            'last_saved_at',
            'created_at',
            'updated_at',
        )
        read_only_fields = fields


class AttemptResponseWriteSerializer(serializers.Serializer):
    """Input validation serializer for saving a work-in-progress task response."""

    task_id = serializers.UUIDField()
    response_text = serializers.CharField(required=False, allow_blank=True, default='')
    selected_option_id = serializers.CharField(
        required=False,
        allow_blank=True,
        max_length=100,
        default='',
    )

    def validate(self, attrs: dict) -> dict:
        attempt: AssessmentAttempt = self.context['attempt']
        task_id = attrs['task_id']
        task = AssessmentTask.objects.filter(pk=task_id, assessment=attempt.assessment).first()
        if task is None:
            raise serializers.ValidationError(
                {'task_id': 'Task does not exist in this attempt assessment.'}
            )

        selected_option_id = (attrs.get('selected_option_id') or '').strip()
        response_text = attrs.get('response_text') or ''

        if task.task_type == AssessmentTask.TaskType.MULTIPLE_CHOICE:
            if not selected_option_id:
                raise serializers.ValidationError(
                    {'selected_option_id': 'Please select an option for this multiple choice task.'}
                )
            if response_text.strip():
                raise serializers.ValidationError(
                    {'response_text': 'Multiple choice tasks do not accept free-text responses.'}
                )
            valid_ids = {
                str(opt.get('id', '')).strip()
                for opt in task.config.get('options', [])
                if isinstance(opt, dict)
            }
            if selected_option_id not in valid_ids:
                raise serializers.ValidationError(
                    {'selected_option_id': 'Selected option is not valid for this task.'}
                )
        else:
            if selected_option_id:
                raise serializers.ValidationError(
                    {'selected_option_id': 'Only multiple choice tasks accept selected_option_id.'}
                )
            if not response_text.strip():
                raise serializers.ValidationError(
                    {'response_text': 'Response text cannot be blank.'}
                )
            if (
                task.task_type == AssessmentTask.TaskType.SHORT_ANSWER
                and len(response_text.strip()) > 1000
            ):
                raise serializers.ValidationError(
                    {'response_text': 'Short answer responses cannot exceed 1000 characters.'}
                )

        attrs['task'] = task
        attrs['response_text'] = response_text
        attrs['selected_option_id'] = selected_option_id
        return attrs


class AssessmentAttemptSerializer(serializers.ModelSerializer):
    """Serializer for candidate assessment attempts including saved responses."""

    assessment_title = serializers.CharField(source='assessment.title', read_only=True)
    responses = AttemptResponseSerializer(many=True, read_only=True)

    class Meta:
        model = AssessmentAttempt
        fields = (
            'id',
            'assessment',
            'assessment_title',
            'candidate',
            'attempt_number',
            'status',
            'started_at',
            'expires_at',
            'responses',
            'created_at',
            'updated_at',
        )
        read_only_fields = fields
