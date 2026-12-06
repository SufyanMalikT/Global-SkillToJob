from django.contrib import admin
from django.contrib.auth.admin import UserAdmin as BaseUserAdmin
from django.utils.translation import gettext_lazy as _

from .models import (
    CandidateProfile,
    CandidateSkill,
    Certification,
    Education,
    Skill,
    User,
    WorkExperience,
)


@admin.register(User)
class UserAdmin(BaseUserAdmin):
    """Django Admin configuration for email-based User model."""

    ordering = ('-date_joined',)
    list_display = ('email', 'first_name', 'last_name', 'role', 'is_active', 'is_staff', 'date_joined')
    list_filter = ('role', 'is_active', 'is_staff', 'is_superuser')
    search_fields = ('email', 'first_name', 'last_name')
    readonly_fields = ('id', 'date_joined', 'last_login', 'updated_at')

    fieldsets = (
        (None, {'fields': ('id', 'email', 'password')}),
        (_('Personal info'), {'fields': ('first_name', 'last_name', 'role')}),
        (
            _('Permissions'),
            {
                'fields': (
                    'is_active',
                    'is_staff',
                    'is_superuser',
                    'groups',
                    'user_permissions',
                ),
            },
        ),
        (_('Important dates'), {'fields': ('last_login', 'date_joined', 'updated_at')}),
    )

    add_fieldsets = (
        (
            None,
            {
                'classes': ('wide',),
                'fields': (
                    'email',
                    'first_name',
                    'last_name',
                    'role',
                    'password1',
                    'password2',
                    'is_active',
                    'is_staff',
                ),
            },
        ),
    )


@admin.register(CandidateProfile)
class CandidateProfileAdmin(admin.ModelAdmin):
    list_display = ('user', 'headline', 'location', 'visibility', 'availability_status')
    list_filter = ('visibility', 'availability_status')
    search_fields = ('user__email', 'headline', 'location')


@admin.register(Education)
class EducationAdmin(admin.ModelAdmin):
    list_display = ('candidate_profile', 'institution', 'degree', 'start_date', 'is_ongoing')
    list_filter = ('is_ongoing',)
    search_fields = ('institution', 'degree', 'field_of_study')


@admin.register(WorkExperience)
class WorkExperienceAdmin(admin.ModelAdmin):
    list_display = ('candidate_profile', 'company', 'position', 'employment_type', 'is_current')
    list_filter = ('employment_type', 'is_current')
    search_fields = ('company', 'position')


@admin.register(Skill)
class SkillAdmin(admin.ModelAdmin):
    list_display = ('name', 'category', 'created_at')
    list_filter = ('category',)
    search_fields = ('name', 'category')


@admin.register(CandidateSkill)
class CandidateSkillAdmin(admin.ModelAdmin):
    list_display = ('candidate_profile', 'skill', 'proficiency_level', 'is_verified')
    list_filter = ('proficiency_level', 'is_verified')
    readonly_fields = ('is_verified',)


@admin.register(Certification)
class CertificationAdmin(admin.ModelAdmin):
    list_display = ('candidate_profile', 'name', 'issuing_organization', 'issue_date')
    search_fields = ('name', 'issuing_organization')
