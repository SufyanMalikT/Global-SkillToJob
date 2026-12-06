from django.urls import include, path
from rest_framework.routers import DefaultRouter

from .candidate_views import (
    CandidateProfileView,
    CandidateSkillViewSet,
    CertificationViewSet,
    EducationViewSet,
    WorkExperienceViewSet,
)

app_name = 'candidate'

router = DefaultRouter()
router.register('educations', EducationViewSet, basename='education')
router.register('experiences', WorkExperienceViewSet, basename='experience')
router.register('skills', CandidateSkillViewSet, basename='candidate-skill')
router.register('certifications', CertificationViewSet, basename='certification')

urlpatterns = [
    path('profile/', CandidateProfileView.as_view(), name='profile'),
    path('', include(router.urls)),
]
