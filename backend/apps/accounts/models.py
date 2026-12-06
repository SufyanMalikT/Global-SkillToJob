import uuid

from django.conf import settings
from django.contrib.auth.models import AbstractUser, BaseUserManager
from django.core.exceptions import ValidationError
from django.core.validators import MaxValueValidator, MinValueValidator
from django.db import models
from django.utils.translation import gettext_lazy as _

from apps.common.models import TimeStampedUUIDModel


class UserManager(BaseUserManager):
    """Custom manager for email-authenticated User model with UUID primary keys."""

    use_in_migrations = True

    def _create_user(self, email: str, password: str | None, **extra_fields):
        if not email:
            raise ValueError('The Email field must be set.')

        normalized_email = self.normalize_email(email).strip().lower()
        user = self.model(email=normalized_email, **extra_fields)
        user.set_password(password)
        user.save(using=self._db)
        return user

    def create_user(self, email: str, password: str | None = None, **extra_fields):
        extra_fields.setdefault('is_staff', False)
        extra_fields.setdefault('is_superuser', False)
        extra_fields.setdefault('role', self.model.Role.CANDIDATE)
        return self._create_user(email, password, **extra_fields)

    def create_superuser(self, email: str, password: str | None = None, **extra_fields):
        extra_fields.setdefault('is_staff', True)
        extra_fields.setdefault('is_superuser', True)
        extra_fields.setdefault('is_active', True)
        extra_fields.setdefault('role', self.model.Role.ADMIN)

        if extra_fields.get('is_staff') is not True:
            raise ValueError('Superuser must have is_staff=True.')
        if extra_fields.get('is_superuser') is not True:
            raise ValueError('Superuser must have is_superuser=True.')

        return self._create_user(email, password, **extra_fields)


class User(AbstractUser):
    """Custom User model using UUID primary key and email as the login identifier."""

    class Role(models.TextChoices):
        CANDIDATE = 'CANDIDATE', _('Candidate')
        EMPLOYER = 'EMPLOYER', _('Employer')
        ADMIN = 'ADMIN', _('Admin')

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    username = None
    email = models.EmailField(_('email address'), unique=True)
    role = models.CharField(
        max_length=20,
        choices=Role.choices,
        default=Role.CANDIDATE,
        db_index=True,
    )
    updated_at = models.DateTimeField(auto_now=True)

    USERNAME_FIELD = 'email'
    REQUIRED_FIELDS = []

    objects = UserManager()

    class Meta:
        ordering = ['-date_joined']

    def __str__(self) -> str:
        return self.email


class CandidateProfile(TimeStampedUUIDModel):
    """Primary professional profile for a CANDIDATE user."""

    class Visibility(models.TextChoices):
        PUBLIC = 'PUBLIC', _('Public')
        EMPLOYERS_ONLY = 'EMPLOYERS_ONLY', _('Employers Only')
        PRIVATE = 'PRIVATE', _('Private')

    class AvailabilityStatus(models.TextChoices):
        OPEN_TO_OPPORTUNITIES = 'OPEN_TO_OPPORTUNITIES', _('Open to Opportunities')
        ACTIVELY_LOOKING = 'ACTIVELY_LOOKING', _('Actively Looking')
        NOT_AVAILABLE = 'NOT_AVAILABLE', _('Not Available')

    user = models.OneToOneField(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name='candidate_profile',
    )
    headline = models.CharField(max_length=160, blank=True)
    bio = models.TextField(blank=True)
    location = models.CharField(max_length=120, blank=True)
    visibility = models.CharField(
        max_length=20,
        choices=Visibility.choices,
        default=Visibility.PUBLIC,
        db_index=True,
    )
    years_of_experience = models.PositiveSmallIntegerField(
        null=True,
        blank=True,
        validators=[MaxValueValidator(60)],
    )
    availability_status = models.CharField(
        max_length=30,
        choices=AvailabilityStatus.choices,
        default=AvailabilityStatus.OPEN_TO_OPPORTUNITIES,
    )
    github_url = models.URLField(blank=True)
    linkedin_url = models.URLField(blank=True)
    portfolio_url = models.URLField(blank=True)

    class Meta:
        ordering = ['-updated_at']

    def __str__(self) -> str:
        return f'CandidateProfile({self.user.email})'


class Education(TimeStampedUUIDModel):
    """Education history record belonging to a CandidateProfile."""

    candidate_profile = models.ForeignKey(
        CandidateProfile,
        on_delete=models.CASCADE,
        related_name='educations',
    )
    institution = models.CharField(max_length=200)
    degree = models.CharField(max_length=150)
    field_of_study = models.CharField(max_length=150, blank=True)
    start_date = models.DateField()
    end_date = models.DateField(null=True, blank=True)
    is_ongoing = models.BooleanField(default=False)
    description = models.TextField(blank=True)

    class Meta:
        ordering = ['-start_date', '-created_at']

    def clean(self) -> None:
        super().clean()
        if self.is_ongoing and self.end_date is not None:
            raise ValidationError({'end_date': 'Ongoing education cannot have an end date.'})
        if not self.is_ongoing and self.end_date is None:
            raise ValidationError(
                {'end_date': 'End date is required unless education is ongoing.'}
            )
        if self.start_date and self.end_date and self.end_date < self.start_date:
            raise ValidationError({'end_date': 'End date cannot be earlier than start date.'})

    def __str__(self) -> str:
        return f'{self.degree} at {self.institution}'


class WorkExperience(TimeStampedUUIDModel):
    """Work experience record belonging to a CandidateProfile."""

    class EmploymentType(models.TextChoices):
        FULL_TIME = 'FULL_TIME', _('Full-time')
        PART_TIME = 'PART_TIME', _('Part-time')
        CONTRACT = 'CONTRACT', _('Contract')
        INTERNSHIP = 'INTERNSHIP', _('Internship')
        FREELANCE = 'FREELANCE', _('Freelance')

    candidate_profile = models.ForeignKey(
        CandidateProfile,
        on_delete=models.CASCADE,
        related_name='experiences',
    )
    company = models.CharField(max_length=200)
    position = models.CharField(max_length=150)
    employment_type = models.CharField(
        max_length=30,
        choices=EmploymentType.choices,
        default=EmploymentType.FULL_TIME,
    )
    start_date = models.DateField()
    end_date = models.DateField(null=True, blank=True)
    is_current = models.BooleanField(default=False)
    description = models.TextField(blank=True)

    class Meta:
        ordering = ['-start_date', '-created_at']

    def clean(self) -> None:
        super().clean()
        if self.is_current and self.end_date is not None:
            raise ValidationError({'end_date': 'Current employment cannot have an end date.'})
        if not self.is_current and self.end_date is None:
            raise ValidationError(
                {'end_date': 'End date is required unless this is your current role.'}
            )
        if self.start_date and self.end_date and self.end_date < self.start_date:
            raise ValidationError({'end_date': 'End date cannot be earlier than start date.'})

    def __str__(self) -> str:
        return f'{self.position} at {self.company}'


class Skill(TimeStampedUUIDModel):
    """Reusable skill catalog entry."""

    name = models.CharField(max_length=100, unique=True)
    category = models.CharField(max_length=80, db_index=True)
    description = models.TextField(blank=True)

    class Meta:
        ordering = ['category', 'name']

    def clean(self) -> None:
        super().clean()
        if self.name:
            self.name = self.name.strip()
        if self.category:
            self.category = self.category.strip()

    def __str__(self) -> str:
        return f'{self.name} ({self.category})'


class CandidateSkill(TimeStampedUUIDModel):
    """Candidate-skill association. Self-reported skills start unverified."""

    class ProficiencyLevel(models.TextChoices):
        BEGINNER = 'BEGINNER', _('Beginner')
        INTERMEDIATE = 'INTERMEDIATE', _('Intermediate')
        ADVANCED = 'ADVANCED', _('Advanced')
        EXPERT = 'EXPERT', _('Expert')

    candidate_profile = models.ForeignKey(
        CandidateProfile,
        on_delete=models.CASCADE,
        related_name='skills',
    )
    skill = models.ForeignKey(
        Skill,
        on_delete=models.PROTECT,
        related_name='candidate_skills',
    )
    proficiency_level = models.CharField(
        max_length=20,
        choices=ProficiencyLevel.choices,
        default=ProficiencyLevel.INTERMEDIATE,
    )
    years_of_experience = models.DecimalField(
        max_digits=4,
        decimal_places=1,
        null=True,
        blank=True,
        validators=[MinValueValidator(0), MaxValueValidator(60)],
    )
    # Self-reported skills must remain distinguishable from assessment-verified skills.
    # Candidates cannot set or modify this flag.
    is_verified = models.BooleanField(default=False, editable=False)

    class Meta:
        ordering = ['skill__category', 'skill__name']
        constraints = [
            models.UniqueConstraint(
                fields=['candidate_profile', 'skill'],
                name='unique_candidate_skill',
            ),
        ]

    def __str__(self) -> str:
        status_label = 'verified' if self.is_verified else 'self-reported'
        return f'{self.candidate_profile.user.email} - {self.skill.name} ({status_label})'


class Certification(TimeStampedUUIDModel):
    """Certification or external credential belonging to a CandidateProfile."""

    candidate_profile = models.ForeignKey(
        CandidateProfile,
        on_delete=models.CASCADE,
        related_name='certifications',
    )
    name = models.CharField(max_length=200)
    issuing_organization = models.CharField(max_length=200)
    issue_date = models.DateField()
    expiration_date = models.DateField(null=True, blank=True)
    credential_url = models.URLField(blank=True)

    class Meta:
        ordering = ['-issue_date', '-created_at']

    def clean(self) -> None:
        super().clean()
        if self.issue_date and self.expiration_date and self.expiration_date < self.issue_date:
            raise ValidationError(
                {'expiration_date': 'Expiration date cannot be earlier than issue date.'}
            )

    def __str__(self) -> str:
        return f'{self.name} ({self.issuing_organization})'
