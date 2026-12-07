from django.urls import include, path
from rest_framework.routers import DefaultRouter

from .views import (
    AdminAssessmentViewSet,
    AdminCriterionViewSet,
    AdminTaskViewSet,
    AttemptResponseView,
    CandidateAssessmentViewSet,
    CandidateAttemptViewSet,
)

admin_router = DefaultRouter()
admin_router.register('assessments', AdminAssessmentViewSet, basename='admin-assessment')

candidate_assessment_router = DefaultRouter()
candidate_assessment_router.register(
    'assessments',
    CandidateAssessmentViewSet,
    basename='candidate-assessment',
)

candidate_attempt_router = DefaultRouter()
candidate_attempt_router.register(
    'attempts',
    CandidateAttemptViewSet,
    basename='candidate-attempt',
)

task_list_create = AdminTaskViewSet.as_view({'get': 'list', 'post': 'create'})
task_detail = AdminTaskViewSet.as_view(
    {'get': 'retrieve', 'put': 'update', 'patch': 'partial_update', 'delete': 'destroy'}
)

criterion_list_create = AdminCriterionViewSet.as_view({'get': 'list', 'post': 'create'})
criterion_detail = AdminCriterionViewSet.as_view(
    {'get': 'retrieve', 'put': 'update', 'patch': 'partial_update', 'delete': 'destroy'}
)

urlpatterns = [
    path('admin/', include(admin_router.urls)),
    path(
        'admin/assessments/<uuid:assessment_pk>/tasks/',
        task_list_create,
        name='admin-assessment-task-list',
    ),
    path(
        'admin/assessments/<uuid:assessment_pk>/tasks/<uuid:pk>/',
        task_detail,
        name='admin-assessment-task-detail',
    ),
    path(
        'admin/assessments/<uuid:assessment_pk>/tasks/<uuid:task_pk>/criteria/',
        criterion_list_create,
        name='admin-task-criterion-list',
    ),
    path(
        'admin/assessments/<uuid:assessment_pk>/tasks/<uuid:task_pk>/criteria/<uuid:pk>/',
        criterion_detail,
        name='admin-task-criterion-detail',
    ),
    path('', include(candidate_assessment_router.urls)),
    path('', include(candidate_attempt_router.urls)),
    path(
        'attempts/<uuid:attempt_pk>/responses/',
        AttemptResponseView.as_view(),
        name='candidate-attempt-responses',
    ),
]
