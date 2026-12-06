from django.contrib.auth import authenticate, get_user_model
from django.contrib.auth.password_validation import validate_password
from django.core.exceptions import ValidationError as DjangoValidationError
from rest_framework import serializers
from rest_framework.exceptions import AuthenticationFailed
from rest_framework_simplejwt.exceptions import TokenError
from rest_framework_simplejwt.tokens import RefreshToken

User = get_user_model()


class UserSerializer(serializers.ModelSerializer):
    """Read-only representation of authenticated user details."""

    class Meta:
        model = User
        fields = (
            'id',
            'email',
            'first_name',
            'last_name',
            'role',
            'is_active',
            'date_joined',
        )
        read_only_fields = fields


class RegisterSerializer(serializers.ModelSerializer):
    """Validates public account registration (CANDIDATE or EMPLOYER roles only)."""

    PUBLIC_ROLES = (User.Role.CANDIDATE, User.Role.EMPLOYER)

    email = serializers.EmailField(required=True)
    password = serializers.CharField(write_only=True, required=True, style={'input_type': 'password'})
    first_name = serializers.CharField(required=True, allow_blank=False, max_length=150)
    last_name = serializers.CharField(required=True, allow_blank=False, max_length=150)
    role = serializers.ChoiceField(
        choices=User.Role.choices,
        default=User.Role.CANDIDATE,
        required=False,
    )

    class Meta:
        model = User
        fields = ('email', 'password', 'first_name', 'last_name', 'role')

    def validate_email(self, value: str) -> str:
        normalized = User.objects.normalize_email(value).strip().lower()
        if User.objects.filter(email=normalized).exists():
            raise serializers.ValidationError('A user with this email address already exists.')
        return normalized

    def validate_role(self, value: str) -> str:
        if value not in self.PUBLIC_ROLES:
            raise serializers.ValidationError(
                'Self-registration is only permitted for CANDIDATE or EMPLOYER roles.'
            )
        return value

    def validate_first_name(self, value: str) -> str:
        cleaned = value.strip()
        if not cleaned:
            raise serializers.ValidationError('First name cannot be blank.')
        return cleaned

    def validate_last_name(self, value: str) -> str:
        cleaned = value.strip()
        if not cleaned:
            raise serializers.ValidationError('Last name cannot be blank.')
        return cleaned

    def validate(self, attrs: dict) -> dict:
        candidate_user = User(
            email=attrs.get('email', ''),
            first_name=attrs.get('first_name', ''),
            last_name=attrs.get('last_name', ''),
            role=attrs.get('role', User.Role.CANDIDATE),
        )
        try:
            validate_password(attrs['password'], user=candidate_user)
        except DjangoValidationError as exc:
            raise serializers.ValidationError({'password': list(exc.messages)}) from exc
        return attrs

    def create(self, validated_data: dict):
        return User.objects.create_user(
            email=validated_data['email'],
            password=validated_data['password'],
            first_name=validated_data['first_name'],
            last_name=validated_data['last_name'],
            role=validated_data.get('role', User.Role.CANDIDATE),
        )


class LoginSerializer(serializers.Serializer):
    """Authenticates user by email and password and issues JWT tokens."""

    email = serializers.EmailField(required=True)
    password = serializers.CharField(write_only=True, required=True, style={'input_type': 'password'})

    def validate(self, attrs: dict) -> dict:
        email = User.objects.normalize_email(attrs.get('email', '')).strip().lower()
        password = attrs.get('password', '')

        user = authenticate(request=self.context.get('request'), email=email, password=password)
        if user is None:
            raise AuthenticationFailed('Invalid email or password.')
        if not user.is_active:
            raise AuthenticationFailed('This account is inactive.')

        refresh = RefreshToken.for_user(user)
        return {
            'user': user,
            'tokens': {
                'refresh': str(refresh),
                'access': str(refresh.access_token),
            },
        }


class LogoutSerializer(serializers.Serializer):
    """Validates and blacklists a JWT refresh token on logout."""

    refresh = serializers.CharField(required=True)

    def validate_refresh(self, value: str) -> str:
        if not value.strip():
            raise serializers.ValidationError('Refresh token is required.')
        return value

    def save(self, **kwargs) -> None:
        try:
            token = RefreshToken(self.validated_data['refresh'])
            token.blacklist()
        except TokenError as exc:
            raise serializers.ValidationError({'refresh': 'Token is invalid or expired.'}) from exc


class ProfileUpdateSerializer(serializers.ModelSerializer):
    """Allows updating only permitted profile fields (first_name and last_name)."""

    first_name = serializers.CharField(required=False, allow_blank=False, max_length=150)
    last_name = serializers.CharField(required=False, allow_blank=False, max_length=150)

    class Meta:
        model = User
        fields = ('first_name', 'last_name')

    def validate_first_name(self, value: str) -> str:
        cleaned = value.strip()
        if not cleaned:
            raise serializers.ValidationError('First name cannot be blank.')
        return cleaned

    def validate_last_name(self, value: str) -> str:
        cleaned = value.strip()
        if not cleaned:
            raise serializers.ValidationError('Last name cannot be blank.')
        return cleaned
