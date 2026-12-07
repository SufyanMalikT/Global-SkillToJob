from django.contrib import admin

from .models import (
    Assessment,
    AssessmentAttempt,
    AssessmentTask,
    AttemptResponse,
    EvaluationCriterion,
)


@admin.register(Assessment)
class AssessmentAdmin(admin.ModelAdmin):
    list_display = (
        'title',
        'difficulty',
        'status',
        'duration_minutes',
        'max_attempts',
        'passing_score',
        'created_by',
        'published_at',
    )
    list_filter = ('status', 'difficulty')
    search_fields = ('title', 'slug', 'description')
    filter_horizontal = ('skills',)
    readonly_fields = ('id', 'created_at', 'updated_at', 'published_at', 'archived_at')


@admin.register(AssessmentTask)
class AssessmentTaskAdmin(admin.ModelAdmin):
    list_display = ('assessment', 'order', 'title', 'task_type', 'points')
    list_filter = ('task_type',)
    search_fields = ('title', 'prompt', 'assessment__title')
    readonly_fields = ('id', 'created_at', 'updated_at')


@admin.register(EvaluationCriterion)
class EvaluationCriterionAdmin(admin.ModelAdmin):
    list_display = ('task', 'order', 'title', 'max_points')
    search_fields = ('title', 'description', 'task__title')
    readonly_fields = ('id', 'created_at', 'updated_at')


@admin.register(AssessmentAttempt)
class AssessmentAttemptAdmin(admin.ModelAdmin):
    list_display = (
        'assessment',
        'candidate',
        'attempt_number',
        'status',
        'started_at',
        'expires_at',
    )
    list_filter = ('status',)
    search_fields = ('assessment__title', 'candidate__email')
    readonly_fields = ('id', 'created_at', 'updated_at')


@admin.register(AttemptResponse)
class AttemptResponseAdmin(admin.ModelAdmin):
    list_display = ('attempt', 'task', 'selected_option_id', 'last_saved_at')
    search_fields = ('attempt__candidate__email', 'task__title')
    readonly_fields = ('id', 'created_at', 'updated_at', 'last_saved_at')
