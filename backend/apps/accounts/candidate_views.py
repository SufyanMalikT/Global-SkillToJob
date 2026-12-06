from rest_framework import mixins, status, viewsets
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from .candidate_serializers import (
    CandidateProfileSerializer,
    CandidateSkillSerializer,
    CertificationSerializer,
    EducationSerializer,
    SkillSerializer,
    WorkExperienceSerializer,
)
from .models import (
    CandidateProfile,
    CandidateSkill,
    Certification,
    Education,
    Skill,
    WorkExperience,
)
from .permissions import IsCandidate


class CandidateProfileView(APIView):
    """Retrieve or update the authenticated candidate's primary profile."""

    permission_classes = (IsCandidate,)

    def _get_profile(self, user):
        profile, _ = CandidateProfile.objects.get_or_create(user=user)
        return profile

    def get(self, request):
        profile = self._get_profile(request.user)
        return Response(CandidateProfileSerializer(profile).data, status=status.HTTP_200_OK)

    def patch(self, request):
        profile = self._get_profile(request.user)
        serializer = CandidateProfileSerializer(profile, data=request.data, partial=True)
        serializer.is_valid(raise_exception=True)
        serializer.save()
        return Response(serializer.data, status=status.HTTP_200_OK)


class BaseCandidateOwnedViewSet(viewsets.ModelViewSet):
    """Base ViewSet scoping CRUD operations strictly to the authenticated candidate's profile."""

    permission_classes = (IsCandidate,)

    def _get_profile(self):
        profile, _ = CandidateProfile.objects.get_or_create(user=self.request.user)
        return profile

    def get_queryset(self):
        return self.queryset.filter(candidate_profile__user=self.request.user)

    def perform_create(self, serializer):
        serializer.save(candidate_profile=self._get_profile())


class EducationViewSet(BaseCandidateOwnedViewSet):
    queryset = Education.objects.all()
    serializer_class = EducationSerializer


class WorkExperienceViewSet(BaseCandidateOwnedViewSet):
    queryset = WorkExperience.objects.all()
    serializer_class = WorkExperienceSerializer


class CandidateSkillViewSet(BaseCandidateOwnedViewSet):
    queryset = CandidateSkill.objects.select_related('skill').all()
    serializer_class = CandidateSkillSerializer

    def get_serializer_context(self):
        context = super().get_serializer_context()
        if self.request.user.is_authenticated:
            context['candidate_profile'] = self._get_profile()
        return context


class CertificationViewSet(BaseCandidateOwnedViewSet):
    queryset = Certification.objects.all()
    serializer_class = CertificationSerializer


class SkillCatalogViewSet(
    mixins.ListModelMixin,
    mixins.CreateModelMixin,
    viewsets.GenericViewSet,
):
    """Reusable skill catalog readable by authenticated users and extensible by candidates."""

    queryset = Skill.objects.all()
    serializer_class = SkillSerializer

    def get_permissions(self):
        if self.action == 'create':
            return [IsCandidate()]
        return [IsAuthenticated()]

    def get_queryset(self):
        qs = super().get_queryset()
        search = self.request.query_params.get('search')
        category = self.request.query_params.get('category')
        if search:
            qs = qs.filter(name__icontains=search.strip())
        if category:
            qs = qs.filter(category__iexact=category.strip())
        return qs
