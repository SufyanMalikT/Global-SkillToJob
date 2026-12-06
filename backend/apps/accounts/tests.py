import uuid

from django.contrib.auth import get_user_model
from django.urls import reverse
from rest_framework import status
from rest_framework.test import APITestCase

User = get_user_model()


class AuthenticationTests(APITestCase):
    """Test suite for custom User model and JWT authentication endpoints."""

    def setUp(self):
        self.register_url = reverse('accounts:register')
        self.login_url = reverse('accounts:login')
        self.refresh_url = reverse('accounts:refresh')
        self.logout_url = reverse('accounts:logout')
        self.me_url = reverse('accounts:me')
        self.strong_password = 'Str0ng!PassValue99'

    def _register_user(
        self,
        email: str = 'candidate@example.com',
        password: str | None = None,
        first_name: str = 'Ada',
        last_name: str = 'Lovelace',
        role: str | None = None,
    ):
        payload = {
            'email': email,
            'password': password or self.strong_password,
            'first_name': first_name,
            'last_name': last_name,
        }
        if role is not None:
            payload['role'] = role
        return self.client.post(self.register_url, payload, format='json')

    def test_uuid_primary_key_and_superuser_manager(self):
        candidate = User.objects.create_user(
            email='Candidate@Example.com',
            password=self.strong_password,
            first_name='Ada',
            last_name='Lovelace',
        )
        self.assertIsInstance(candidate.id, uuid.UUID)
        self.assertEqual(candidate.email, 'candidate@example.com')
        self.assertEqual(candidate.role, User.Role.CANDIDATE)
        self.assertFalse(candidate.is_staff)
        self.assertFalse(candidate.is_superuser)

        admin_user = User.objects.create_superuser(
            email='admin@example.com',
            password=self.strong_password,
        )
        self.assertIsInstance(admin_user.id, uuid.UUID)
        self.assertEqual(admin_user.role, User.Role.ADMIN)
        self.assertTrue(admin_user.is_staff)
        self.assertTrue(admin_user.is_superuser)

    def test_successful_registration_default_candidate_and_employer(self):
        response = self._register_user(email='User.One@Example.com')
        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        self.assertIn('user', response.data)
        self.assertIn('tokens', response.data)
        self.assertIn('access', response.data['tokens'])
        self.assertIn('refresh', response.data['tokens'])
        self.assertNotIn('password', response.data['user'])
        self.assertEqual(response.data['user']['email'], 'user.one@example.com')
        self.assertEqual(response.data['user']['role'], User.Role.CANDIDATE)

        user = User.objects.get(email='user.one@example.com')
        self.assertIsInstance(user.id, uuid.UUID)
        self.assertFalse(user.is_staff)
        self.assertFalse(user.is_superuser)

        employer_response = self._register_user(
            email='employer@example.com',
            first_name='Grace',
            last_name='Hopper',
            role=User.Role.EMPLOYER,
        )
        self.assertEqual(employer_response.status_code, status.HTTP_201_CREATED)
        self.assertEqual(employer_response.data['user']['role'], User.Role.EMPLOYER)

    def test_registration_rejects_admin_self_assignment(self):
        response = self._register_user(
            email='wannabe-admin@example.com',
            role=User.Role.ADMIN,
        )
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn('role', response.data)
        self.assertFalse(User.objects.filter(email='wannabe-admin@example.com').exists())

    def test_duplicate_email_registration_rejected(self):
        first = self._register_user(email='dup@example.com')
        self.assertEqual(first.status_code, status.HTTP_201_CREATED)

        second = self._register_user(email='DUP@Example.com')
        self.assertEqual(second.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn('email', second.data)

    def test_invalid_email_rejected(self):
        response = self._register_user(email='not-an-email')
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn('email', response.data)

    def test_missing_required_fields_rejected(self):
        response = self.client.post(self.register_url, {}, format='json')
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        for field in ('email', 'password', 'first_name', 'last_name'):
            self.assertIn(field, response.data)

    def test_weak_password_validation_rejected(self):
        response = self._register_user(email='weak@example.com', password='123')
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn('password', response.data)

    def test_successful_login(self):
        self._register_user(email='login@example.com')
        response = self.client.post(
            self.login_url,
            {'email': 'LOGIN@Example.com', 'password': self.strong_password},
            format='json',
        )
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data['user']['email'], 'login@example.com')
        self.assertIn('access', response.data['tokens'])
        self.assertIn('refresh', response.data['tokens'])

    def test_invalid_login_credentials_rejected(self):
        self._register_user(email='valid@example.com')

        wrong_pw = self.client.post(
            self.login_url,
            {'email': 'valid@example.com', 'password': 'WrongPassword123!'},
            format='json',
        )
        self.assertEqual(wrong_pw.status_code, status.HTTP_401_UNAUTHORIZED)

        unknown_user = self.client.post(
            self.login_url,
            {'email': 'nobody@example.com', 'password': self.strong_password},
            format='json',
        )
        self.assertEqual(unknown_user.status_code, status.HTTP_401_UNAUTHORIZED)

    def test_jwt_refresh_and_rotation(self):
        reg = self._register_user(email='refresh@example.com')
        old_refresh = reg.data['tokens']['refresh']

        refresh_resp = self.client.post(
            self.refresh_url,
            {'refresh': old_refresh},
            format='json',
        )
        self.assertEqual(refresh_resp.status_code, status.HTTP_200_OK)
        self.assertIn('access', refresh_resp.data)
        self.assertIn('refresh', refresh_resp.data)

        # Rotated old refresh token should now be blacklisted
        reuse_resp = self.client.post(
            self.refresh_url,
            {'refresh': old_refresh},
            format='json',
        )
        self.assertEqual(reuse_resp.status_code, status.HTTP_401_UNAUTHORIZED)

    def test_logout_and_token_blacklisting(self):
        reg = self._register_user(email='logout@example.com')
        access = reg.data['tokens']['access']
        refresh = reg.data['tokens']['refresh']

        self.client.credentials(HTTP_AUTHORIZATION=f'Bearer {access}')
        logout_resp = self.client.post(self.logout_url, {'refresh': refresh}, format='json')
        self.assertEqual(logout_resp.status_code, status.HTTP_200_OK)

        # Blacklisted refresh token cannot be used to obtain new access tokens
        self.client.credentials()
        refresh_resp = self.client.post(self.refresh_url, {'refresh': refresh}, format='json')
        self.assertEqual(refresh_resp.status_code, status.HTTP_401_UNAUTHORIZED)

    def test_authenticated_profile_retrieval(self):
        reg = self._register_user(email='me@example.com', first_name='Alan', last_name='Turing')
        access = reg.data['tokens']['access']

        self.client.credentials(HTTP_AUTHORIZATION=f'Bearer {access}')
        response = self.client.get(self.me_url)
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data['email'], 'me@example.com')
        self.assertEqual(response.data['first_name'], 'Alan')
        self.assertEqual(response.data['last_name'], 'Turing')
        self.assertEqual(response.data['role'], User.Role.CANDIDATE)
        self.assertNotIn('password', response.data)

    def test_unauthenticated_access_rejected(self):
        self.assertEqual(self.client.get(self.me_url).status_code, status.HTTP_401_UNAUTHORIZED)
        self.assertEqual(
            self.client.patch(self.me_url, {'first_name': 'Hacker'}, format='json').status_code,
            status.HTTP_401_UNAUTHORIZED,
        )
        self.assertEqual(
            self.client.post(self.logout_url, {'refresh': 'dummy'}, format='json').status_code,
            status.HTTP_401_UNAUTHORIZED,
        )

    def test_profile_update_restrictions_and_role_modification_prevention(self):
        reg = self._register_user(email='profile@example.com', first_name='Old', last_name='Name')
        access = reg.data['tokens']['access']
        self.client.credentials(HTTP_AUTHORIZATION=f'Bearer {access}')

        response = self.client.patch(
            self.me_url,
            {
                'first_name': 'New',
                'last_name': 'Updated',
                'email': 'changed@example.com',
                'role': User.Role.ADMIN,
                'is_staff': True,
                'is_superuser': True,
            },
            format='json',
        )
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data['first_name'], 'New')
        self.assertEqual(response.data['last_name'], 'Updated')
        self.assertEqual(response.data['email'], 'profile@example.com')
        self.assertEqual(response.data['role'], User.Role.CANDIDATE)

        user = User.objects.get(email='profile@example.com')
        self.assertEqual(user.first_name, 'New')
        self.assertEqual(user.last_name, 'Updated')
        self.assertEqual(user.role, User.Role.CANDIDATE)
        self.assertFalse(user.is_staff)
        self.assertFalse(user.is_superuser)
