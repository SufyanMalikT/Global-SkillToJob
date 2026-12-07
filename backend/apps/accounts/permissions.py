from django.contrib.auth import get_user_model
from rest_framework.permissions import BasePermission

User = get_user_model()


class IsCandidate(BasePermission):
    """Allow access only to authenticated users with the CANDIDATE role."""

    message = 'Only candidate accounts can access or modify candidate profile resources.'

    def has_permission(self, request, view) -> bool:
        return bool(
            request.user
            and request.user.is_authenticated
            and request.user.role == User.Role.CANDIDATE
        )


class IsAdmin(BasePermission):
    """Allow access only to authenticated users with the application ADMIN role."""

    message = 'Only administrator accounts can manage assessments.'

    def has_permission(self, request, view) -> bool:
        return bool(
            request.user
            and request.user.is_authenticated
            and request.user.role == User.Role.ADMIN
        )
