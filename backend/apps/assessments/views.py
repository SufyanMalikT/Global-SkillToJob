from uuid import UUID

from django.db.models import Q
from django.shortcuts import get_object_or_404
from rest_framework import mixins, status, viewsets
from rest_framework.decorators import action
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.accounts.permissions import IsAdmin, IsCandidate
from apps.common.pagination import StandardResultsSetPagination

from .models import (
    Assessment,
    AssessmentAttempt,
    AssessmentTask,
    AttemptResponse,
    EvaluationCriterion,
)
from .serializers import (
    AdminAssessmentDetailSerializer,
    AdminAssessmentListSerializer,
    AdminCriterionSerializer,
    AdminTaskSerializer,
    AssessmentAttemptSerializer,
    AttemptResponseSerializer,
    AttemptResponseWriteSerializer,
    CandidateAssessmentDetailSerializer,
    CandidateAssessmentListSerializer,
)
from .services import (
    archive_assessment,
    ensure_assessment_deletable,
    ensure_assessment_structure_mutable,
    ensure_task_deletable,
    expire_stale_attempts,
    publish_assessment,
    save_attempt_response,
    start_assessment_attempt,
)


class AdminAssessmentViewSet(viewsets.ModelViewSet):
    """Administrator CRUD and lifecycle endpoints for structured assessments."""

    permission_classes = (IsAdmin,)
    pagination_class = StandardResultsSetPagination

    def get_queryset(self):
        qs = Assessment.objects.prefetch_related('skills', 'tasks__criteria').all()
        status_filter = self.request.query_params.get('status')
        difficulty = self.request.query_params.get('difficulty')
        search = self.request.query_params.get('search')

        if status_filter:
            qs = qs.filter(status__iexact=status_filter.strip())
        if difficulty:
            qs = qs.filter(difficulty__iexact=difficulty.strip())
        if search:
            term = search.strip()
            qs = qs.filter(Q(title__icontains=term) | Q(description__icontains=term))
        return qs

    def get_serializer_class(self):
        if self.action in ('list', 'create'):
            return AdminAssessmentListSerializer
        return AdminAssessmentDetailSerializer

    def perform_create(self, serializer):
        serializer.save(created_by=self.request.user)

    def perform_update(self, serializer):
        ensure_assessment_structure_mutable(serializer.instance, action_label='modify')
        serializer.save()

    def perform_destroy(self, instance):
        ensure_assessment_deletable(instance)
        instance.delete()

    @action(detail=True, methods=['post'])
    def publish(self, request, pk=None):
        assessment = self.get_object()
        updated = publish_assessment(assessment)
        return Response(
            AdminAssessmentDetailSerializer(updated).data,
            status=status.HTTP_200_OK,
        )

    @action(detail=True, methods=['post'])
    def archive(self, request, pk=None):
        assessment = self.get_object()
        updated = archive_assessment(assessment)
        return Response(
            AdminAssessmentDetailSerializer(updated).data,
            status=status.HTTP_200_OK,
        )


class AdminTaskViewSet(viewsets.ModelViewSet):
    """Administrator CRUD endpoints for tasks nested under an Assessment."""

    permission_classes = (IsAdmin,)
    serializer_class = AdminTaskSerializer

    def _get_assessment(self) -> Assessment:
        return get_object_or_404(Assessment, pk=self.kwargs['assessment_pk'])

    def get_queryset(self):
        assessment = self._get_assessment()
        return AssessmentTask.objects.filter(assessment=assessment).prefetch_related('criteria')

    def get_serializer_context(self):
        context = super().get_serializer_context()
        if 'assessment_pk' in self.kwargs:
            context['assessment'] = self._get_assessment()
        return context

    def perform_create(self, serializer):
        assessment = self._get_assessment()
        ensure_assessment_structure_mutable(assessment, action_label='modify')
        serializer.save(assessment=assessment)

    def perform_update(self, serializer):
        ensure_assessment_structure_mutable(
            serializer.instance.assessment,
            action_label='modify',
        )
        serializer.save()

    def perform_destroy(self, instance):
        ensure_task_deletable(instance)
        instance.delete()


class AdminCriterionViewSet(viewsets.ModelViewSet):
    """Administrator CRUD endpoints for EvaluationCriterion nested under a task."""

    permission_classes = (IsAdmin,)
    serializer_class = AdminCriterionSerializer

    def _get_task(self) -> AssessmentTask:
        return get_object_or_404(
            AssessmentTask,
            pk=self.kwargs['task_pk'],
            assessment_id=self.kwargs['assessment_pk'],
        )

    def get_queryset(self):
        task = self._get_task()
        return EvaluationCriterion.objects.filter(task=task)

    def get_serializer_context(self):
        context = super().get_serializer_context()
        if 'task_pk' in self.kwargs and 'assessment_pk' in self.kwargs:
            context['task'] = self._get_task()
        return context

    def perform_create(self, serializer):
        task = self._get_task()
        ensure_assessment_structure_mutable(task.assessment, action_label='modify')
        serializer.save(task=task)

    def perform_update(self, serializer):
        ensure_assessment_structure_mutable(
            serializer.instance.task.assessment,
            action_label='modify',
        )
        serializer.save()

    def perform_destroy(self, instance):
        ensure_assessment_structure_mutable(
            instance.task.assessment,
            action_label='modify',
        )
        instance.delete()


class CandidateAssessmentViewSet(
    mixins.ListModelMixin,
    mixins.RetrieveModelMixin,
    viewsets.GenericViewSet,
):
    """Candidate-only discovery, instruction view, and attempt initiation for published assessments."""

    permission_classes = (IsCandidate,)
    pagination_class = StandardResultsSetPagination

    def get_queryset(self):
        qs = (
            Assessment.objects.filter(status=Assessment.Status.PUBLISHED)
            .prefetch_related('skills', 'tasks__criteria')
            .distinct()
        )
        search = self.request.query_params.get('search')
        difficulty = self.request.query_params.get('difficulty')
        skill_param = self.request.query_params.get('skill')

        if search:
            term = search.strip()
            qs = qs.filter(
                Q(title__icontains=term)
                | Q(description__icontains=term)
                | Q(skills__name__icontains=term)
            )
        if difficulty:
            qs = qs.filter(difficulty__iexact=difficulty.strip())
        if skill_param:
            raw_skill = skill_param.strip()
            try:
                skill_uuid = UUID(raw_skill)
                qs = qs.filter(skills__id=skill_uuid)
            except ValueError:
                qs = qs.filter(skills__name__iexact=raw_skill)
        return qs

    def get_serializer_class(self):
        if self.action == 'retrieve':
            return CandidateAssessmentDetailSerializer
        return CandidateAssessmentListSerializer

    def get_serializer_context(self):
        context = super().get_serializer_context()
        if self.request.user.is_authenticated:
            expire_stale_attempts(self.request.user)
            attempts_by_assessment: dict = {}
            for attempt in AssessmentAttempt.objects.filter(candidate=self.request.user):
                attempts_by_assessment.setdefault(attempt.assessment_id, []).append(attempt)
            context['attempts_by_assessment'] = attempts_by_assessment
        return context

    @action(detail=True, methods=['post'])
    def start(self, request, pk=None):
        attempt = start_assessment_attempt(request.user, pk)
        return Response(
            AssessmentAttemptSerializer(attempt).data,
            status=status.HTTP_201_CREATED,
        )


class CandidateAttemptViewSet(
    mixins.ListModelMixin,
    mixins.RetrieveModelMixin,
    viewsets.GenericViewSet,
):
    """Candidate-scoped viewset to inspect own attempts and saved responses."""

    permission_classes = (IsCandidate,)
    serializer_class = AssessmentAttemptSerializer

    def get_queryset(self):
        expire_stale_attempts(self.request.user)
        qs = (
            AssessmentAttempt.objects.filter(candidate=self.request.user)
            .select_related('assessment')
            .prefetch_related('responses__task')
        )
        assessment_id = self.request.query_params.get('assessment')
        if assessment_id:
            qs = qs.filter(assessment_id=assessment_id)
        return qs


class AttemptResponseView(APIView):
    """Retrieve or save work-in-progress task responses for a candidate's active attempt."""

    permission_classes = (IsCandidate,)

    def _get_attempt(self, request, attempt_pk) -> AssessmentAttempt:
        expire_stale_attempts(request.user)
        return get_object_or_404(
            AssessmentAttempt.objects.select_related('assessment'),
            pk=attempt_pk,
            candidate=request.user,
        )

    def get(self, request, attempt_pk):
        attempt = self._get_attempt(request, attempt_pk)
        responses = AttemptResponse.objects.filter(attempt=attempt).select_related('task')
        return Response(
            AttemptResponseSerializer(responses, many=True).data,
            status=status.HTTP_200_OK,
        )

    def _upsert_response(self, request, attempt_pk):
        attempt = self._get_attempt(request, attempt_pk)
        if attempt.status != AssessmentAttempt.Status.IN_PROGRESS:
            return Response(
                {'detail': 'This attempt has expired and can no longer be modified.'},
                status=status.HTTP_400_BAD_REQUEST,
            )
        serializer = AttemptResponseWriteSerializer(
            data=request.data,
            context={'attempt': attempt},
        )
        serializer.is_valid(raise_exception=True)
        saved = save_attempt_response(
            candidate=request.user,
            attempt_id=attempt.id,
            task=serializer.validated_data['task'],
            response_text=serializer.validated_data.get('response_text', ''),
            selected_option_id=serializer.validated_data.get('selected_option_id', ''),
        )
        return Response(
            AttemptResponseSerializer(saved).data,
            status=status.HTTP_200_OK,
        )

    def post(self, request, attempt_pk):
        return self._upsert_response(request, attempt_pk)

    def put(self, request, attempt_pk):
        return self._upsert_response(request, attempt_pk)
