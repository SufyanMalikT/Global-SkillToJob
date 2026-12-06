from rest_framework import serializers

from .models import (
    CandidateProfile,
    CandidateSkill,
    Certification,
    Education,
    Skill,
    WorkExperience,
)


class CandidateProfileSerializer(serializers.ModelSerializer):
    """Serializer for CandidateProfile, reading identity fields from User without duplication."""

    first_name = serializers.CharField(source='user.first_name', read_only=True)
    last_name = serializers.CharField(source='user.last_name', read_only=True)
    email = serializers.EmailField(source='user.email', read_only=True)

    class Meta:
        model = CandidateProfile
        fields = (
            'id',
            'first_name',
            'last_name',
            'email',
            'headline',
            'bio',
            'location',
            'visibility',
            'years_of_experience',
            'availability_status',
            'github_url',
            'linkedin_url',
            'portfolio_url',
            'created_at',
            'updated_at',
        )
        read_only_fields = ('id', 'first_name', 'last_name', 'email', 'created_at', 'updated_at')


class EducationSerializer(serializers.ModelSerializer):
    """Serializer for candidate education history with date and ongoing validation."""

    class Meta:
        model = Education
        fields = (
            'id',
            'institution',
            'degree',
            'field_of_study',
            'start_date',
            'end_date',
            'is_ongoing',
            'description',
            'created_at',
            'updated_at',
        )
        read_only_fields = ('id', 'created_at', 'updated_at')

    def validate(self, attrs: dict) -> dict:
        is_ongoing = attrs.get(
            'is_ongoing',
            self.instance.is_ongoing if self.instance else False,
        )
        start_date = attrs.get(
            'start_date',
            self.instance.start_date if self.instance else None,
        )
        end_date = attrs.get(
            'end_date',
            self.instance.end_date if self.instance else None,
        )

        if is_ongoing and end_date is not None:
            raise serializers.ValidationError(
                {'end_date': 'Ongoing education cannot have an end date.'}
            )
        if not is_ongoing and end_date is None:
            raise serializers.ValidationError(
                {'end_date': 'End date is required unless education is ongoing.'}
            )
        if start_date and end_date and end_date < start_date:
            raise serializers.ValidationError(
                {'end_date': 'End date cannot be earlier than start date.'}
            )
        return attrs


class WorkExperienceSerializer(serializers.ModelSerializer):
    """Serializer for candidate work experience with date and current-role validation."""

    class Meta:
        model = WorkExperience
        fields = (
            'id',
            'company',
            'position',
            'employment_type',
            'start_date',
            'end_date',
            'is_current',
            'description',
            'created_at',
            'updated_at',
        )
        read_only_fields = ('id', 'created_at', 'updated_at')

    def validate(self, attrs: dict) -> dict:
        is_current = attrs.get(
            'is_current',
            self.instance.is_current if self.instance else False,
        )
        start_date = attrs.get(
            'start_date',
            self.instance.start_date if self.instance else None,
        )
        end_date = attrs.get(
            'end_date',
            self.instance.end_date if self.instance else None,
        )

        if is_current and end_date is not None:
            raise serializers.ValidationError(
                {'end_date': 'Current employment cannot have an end date.'}
            )
        if not is_current and end_date is None:
            raise serializers.ValidationError(
                {'end_date': 'End date is required unless this is your current role.'}
            )
        if start_date and end_date and end_date < start_date:
            raise serializers.ValidationError(
                {'end_date': 'End date cannot be earlier than start date.'}
            )
        return attrs


class SkillSerializer(serializers.ModelSerializer):
    """Serializer for the reusable skill catalog."""

    class Meta:
        model = Skill
        fields = ('id', 'name', 'category', 'description', 'created_at')
        read_only_fields = ('id', 'created_at')

    def validate_name(self, value: str) -> str:
        cleaned = value.strip()
        if not cleaned:
            raise serializers.ValidationError('Skill name cannot be blank.')
        qs = Skill.objects.filter(name__iexact=cleaned)
        if self.instance:
            qs = qs.exclude(pk=self.instance.pk)
        if qs.exists():
            raise serializers.ValidationError('A skill with this name already exists.')
        return cleaned

    def validate_category(self, value: str) -> str:
        cleaned = value.strip()
        if not cleaned:
            raise serializers.ValidationError('Category cannot be blank.')
        return cleaned


class CandidateSkillSerializer(serializers.ModelSerializer):
    """Serializer for self-reported candidate skills. Verification status is read-only."""

    skill = SkillSerializer(read_only=True)
    skill_id = serializers.PrimaryKeyRelatedField(
        queryset=Skill.objects.all(),
        source='skill',
        write_only=True,
    )

    class Meta:
        model = CandidateSkill
        fields = (
            'id',
            'skill',
            'skill_id',
            'proficiency_level',
            'years_of_experience',
            'is_verified',
            'created_at',
            'updated_at',
        )
        read_only_fields = ('id', 'skill', 'is_verified', 'created_at', 'updated_at')

    def validate(self, attrs: dict) -> dict:
        if 'is_verified' in self.initial_data:
            raise serializers.ValidationError(
                {'is_verified': 'Verification status cannot be self-assigned.'}
            )

        candidate_profile = self.context.get('candidate_profile')
        skill = attrs.get('skill', self.instance.skill if self.instance else None)
        if candidate_profile and skill:
            qs = CandidateSkill.objects.filter(
                candidate_profile=candidate_profile,
                skill=skill,
            )
            if self.instance:
                qs = qs.exclude(pk=self.instance.pk)
            if qs.exists():
                raise serializers.ValidationError(
                    {'skill_id': 'This skill has already been added to your profile.'}
                )
        return attrs


class CertificationSerializer(serializers.ModelSerializer):
    """Serializer for candidate certifications with issue/expiration date validation."""

    class Meta:
        model = Certification
        fields = (
            'id',
            'name',
            'issuing_organization',
            'issue_date',
            'expiration_date',
            'credential_url',
            'created_at',
            'updated_at',
        )
        read_only_fields = ('id', 'created_at', 'updated_at')

    def validate(self, attrs: dict) -> dict:
        issue_date = attrs.get(
            'issue_date',
            self.instance.issue_date if self.instance else None,
        )
        expiration_date = attrs.get(
            'expiration_date',
            self.instance.expiration_date if self.instance else None,
        )
        if issue_date and expiration_date and expiration_date < issue_date:
            raise serializers.ValidationError(
                {'expiration_date': 'Expiration date cannot be earlier than issue date.'}
            )
        return attrs
