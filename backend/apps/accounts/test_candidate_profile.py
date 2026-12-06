from datetime import date

from django.contrib.auth import get_user_model
from django.core.exceptions import ValidationError
from django.db import IntegrityError
from django.urls import reverse
from rest_framework import status
from rest_framework.test import APITestCase

from .models import (
    CandidateProfile,
    CandidateSkill,
    Certification,
    Education,
    Skill,
    WorkExperience,
)

User = get_user_model()


class CandidateProfileModelTests(APITestCase):
    """Model-level tests for CandidateProfile, Education, WorkExperience, Skill, and Certification."""

    def setUp(self):
        self.user = User.objects.create_user(
            email='model-cand@example.com',
            password='Str0ng!Password1',
            first_name='Ada',
            last_name='Lovelace',
            role=User.Role.CANDIDATE,
        )
        self.profile = CandidateProfile.objects.create(
            user=self.user,
            headline='Backend Engineer',
            location='London',
        )

    def test_one_to_one_profile_constraint(self):
        with self.assertRaises(IntegrityError):
            CandidateProfile.objects.create(user=self.user, headline='Duplicate')

    def test_education_validation(self):
        invalid_range = Education(
            candidate_profile=self.profile,
            institution='Oxford',
            degree='BSc',
            start_date=date(2022, 9, 1),
            end_date=date(2021, 6, 1),
            is_ongoing=False,
        )
        with self.assertRaises(ValidationError):
            invalid_range.full_clean()

        ongoing_with_end = Education(
            candidate_profile=self.profile,
            institution='Oxford',
            degree='MSc',
            start_date=date(2024, 9, 1),
            end_date=date(2026, 6, 1),
            is_ongoing=True,
        )
        with self.assertRaises(ValidationError):
            ongoing_with_end.full_clean()

    def test_experience_validation(self):
        current_with_end = WorkExperience(
            candidate_profile=self.profile,
            company='Acme Corp',
            position='Engineer',
            start_date=date(2024, 1, 1),
            end_date=date(2025, 1, 1),
            is_current=True,
        )
        with self.assertRaises(ValidationError):
            current_with_end.full_clean()

    def test_duplicate_candidate_skill_prevented(self):
        skill = Skill.objects.create(name='Python', category='Backend')
        cs = CandidateSkill.objects.create(
            candidate_profile=self.profile,
            skill=skill,
            proficiency_level=CandidateSkill.ProficiencyLevel.ADVANCED,
        )
        self.assertFalse(cs.is_verified)

        with self.assertRaises(IntegrityError):
            CandidateSkill.objects.create(
                candidate_profile=self.profile,
                skill=skill,
                proficiency_level=CandidateSkill.ProficiencyLevel.EXPERT,
            )


class CandidateProfileAPITests(APITestCase):
    """API tests for candidate profile, CRUD sub-resources, ownership, and verification guards."""

    def setUp(self):
        self.candidate_a = User.objects.create_user(
            email='cand-a@example.com',
            password='Str0ng!Password1',
            first_name='Alice',
            last_name='Builder',
            role=User.Role.CANDIDATE,
        )
        self.candidate_b = User.objects.create_user(
            email='cand-b@example.com',
            password='Str0ng!Password1',
            first_name='Bob',
            last_name='Maker',
            role=User.Role.CANDIDATE,
        )
        self.employer = User.objects.create_user(
            email='employer@example.com',
            password='Str0ng!Password1',
            first_name='Eve',
            last_name='Recruiter',
            role=User.Role.EMPLOYER,
        )
        self.skill_python = Skill.objects.create(name='Python', category='Backend')
        self.skill_react = Skill.objects.create(name='React', category='Frontend')

        self.profile_url = reverse('candidate:profile')
        self.edu_list_url = reverse('candidate:education-list')
        self.exp_list_url = reverse('candidate:experience-list')
        self.skill_list_url = reverse('candidate:candidate-skill-list')
        self.cert_list_url = reverse('candidate:certification-list')
        self.catalog_url = reverse('skill-list')

    def test_unauthenticated_and_non_candidate_access_rejected(self):
        self.assertEqual(self.client.get(self.profile_url).status_code, status.HTTP_401_UNAUTHORIZED)
        self.assertEqual(self.client.get(self.catalog_url).status_code, status.HTTP_401_UNAUTHORIZED)

        self.client.force_authenticate(user=self.employer)
        self.assertEqual(self.client.get(self.profile_url).status_code, status.HTTP_403_FORBIDDEN)
        self.assertEqual(self.client.get(self.edu_list_url).status_code, status.HTTP_403_FORBIDDEN)
        self.assertEqual(
            self.client.post(
                self.catalog_url,
                {'name': 'Go', 'category': 'Backend'},
                format='json',
            ).status_code,
            status.HTTP_403_FORBIDDEN,
        )

    def test_candidate_profile_get_and_patch(self):
        self.client.force_authenticate(user=self.candidate_a)

        res = self.client.get(self.profile_url)
        self.assertEqual(res.status_code, status.HTTP_200_OK)
        self.assertEqual(res.data['email'], 'cand-a@example.com')
        self.assertEqual(res.data['first_name'], 'Alice')

        patch_res = self.client.patch(
            self.profile_url,
            {
                'headline': 'Full-Stack Django & React Developer',
                'bio': 'Building verifiable systems.',
                'location': 'Remote',
                'visibility': CandidateProfile.Visibility.EMPLOYERS_ONLY,
                'years_of_experience': 4,
                'github_url': 'https://github.com/alice',
                'linkedin_url': 'https://linkedin.com/in/alice',
                'portfolio_url': 'https://alice.dev',
            },
            format='json',
        )
        self.assertEqual(patch_res.status_code, status.HTTP_200_OK)
        self.assertEqual(patch_res.data['headline'], 'Full-Stack Django & React Developer')
        self.assertEqual(patch_res.data['visibility'], CandidateProfile.Visibility.EMPLOYERS_ONLY)

    def test_education_crud_and_ownership_isolation(self):
        self.client.force_authenticate(user=self.candidate_a)

        invalid_res = self.client.post(
            self.edu_list_url,
            {
                'institution': 'MIT',
                'degree': 'BSc',
                'start_date': '2023-09-01',
                'end_date': '2022-05-01',
                'is_ongoing': False,
            },
            format='json',
        )
        self.assertEqual(invalid_res.status_code, status.HTTP_400_BAD_REQUEST)

        create_res = self.client.post(
            self.edu_list_url,
            {
                'institution': 'MIT',
                'degree': 'BSc Computer Science',
                'field_of_study': 'Computer Science',
                'start_date': '2023-09-01',
                'is_ongoing': True,
            },
            format='json',
        )
        self.assertEqual(create_res.status_code, status.HTTP_201_CREATED)
        edu_id = create_res.data['id']

        # Candidate B cannot view, update, or delete Candidate A's education record
        self.client.force_authenticate(user=self.candidate_b)
        detail_url = reverse('candidate:education-detail', args=[edu_id])
        self.assertEqual(self.client.get(detail_url).status_code, status.HTTP_404_NOT_FOUND)
        self.assertEqual(
            self.client.patch(detail_url, {'degree': 'Hacked'}, format='json').status_code,
            status.HTTP_404_NOT_FOUND,
        )
        self.assertEqual(self.client.delete(detail_url).status_code, status.HTTP_404_NOT_FOUND)

        # Candidate A can update and delete
        self.client.force_authenticate(user=self.candidate_a)
        upd_res = self.client.patch(detail_url, {'degree': 'MSc CS'}, format='json')
        self.assertEqual(upd_res.status_code, status.HTTP_200_OK)
        self.assertEqual(upd_res.data['degree'], 'MSc CS')
        self.assertEqual(self.client.delete(detail_url).status_code, status.HTTP_204_NO_CONTENT)

    def test_work_experience_crud_and_validation(self):
        self.client.force_authenticate(user=self.candidate_a)

        bad_res = self.client.post(
            self.exp_list_url,
            {
                'company': 'Acme',
                'position': 'Developer',
                'start_date': '2024-01-01',
                'is_current': False,
            },
            format='json',
        )
        self.assertEqual(bad_res.status_code, status.HTTP_400_BAD_REQUEST)

        create_res = self.client.post(
            self.exp_list_url,
            {
                'company': 'Acme',
                'position': 'Software Engineer',
                'employment_type': WorkExperience.EmploymentType.FULL_TIME,
                'start_date': '2024-01-01',
                'is_current': True,
                'description': 'Built APIs.',
            },
            format='json',
        )
        self.assertEqual(create_res.status_code, status.HTTP_201_CREATED)
        exp_id = create_res.data['id']

        detail_url = reverse('candidate:experience-detail', args=[exp_id])
        patch_res = self.client.patch(
            detail_url,
            {'is_current': False, 'end_date': '2025-02-01'},
            format='json',
        )
        self.assertEqual(patch_res.status_code, status.HTTP_200_OK)
        self.assertFalse(patch_res.data['is_current'])

    def test_skill_catalog_candidate_skills_duplicate_and_verified_rejection(self):
        self.client.force_authenticate(user=self.candidate_a)

        # Create a catalog skill and verify case-insensitive duplicate prevention
        cat_res = self.client.post(
            self.catalog_url,
            {'name': 'PostgreSQL', 'category': 'Database'},
            format='json',
        )
        self.assertEqual(cat_res.status_code, status.HTTP_201_CREATED)

        dup_cat = self.client.post(
            self.catalog_url,
            {'name': 'postgresql', 'category': 'Database'},
            format='json',
        )
        self.assertEqual(dup_cat.status_code, status.HTTP_400_BAD_REQUEST)

        # Reject attempt to self-assign is_verified=True
        verified_attempt = self.client.post(
            self.skill_list_url,
            {
                'skill_id': str(self.skill_python.id),
                'proficiency_level': CandidateSkill.ProficiencyLevel.EXPERT,
                'is_verified': True,
            },
            format='json',
        )
        self.assertEqual(verified_attempt.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn('is_verified', verified_attempt.data)

        # Valid self-reported skill creation
        create_res = self.client.post(
            self.skill_list_url,
            {
                'skill_id': str(self.skill_python.id),
                'proficiency_level': CandidateSkill.ProficiencyLevel.ADVANCED,
                'years_of_experience': '3.5',
            },
            format='json',
        )
        self.assertEqual(create_res.status_code, status.HTTP_201_CREATED)
        self.assertFalse(create_res.data['is_verified'])
        cs_id = create_res.data['id']

        # Duplicate candidate-skill prevented
        dup_res = self.client.post(
            self.skill_list_url,
            {
                'skill_id': str(self.skill_python.id),
                'proficiency_level': CandidateSkill.ProficiencyLevel.EXPERT,
            },
            format='json',
        )
        self.assertEqual(dup_res.status_code, status.HTTP_400_BAD_REQUEST)

        # Reject PATCH attempting to set is_verified=True
        detail_url = reverse('candidate:candidate-skill-detail', args=[cs_id])
        patch_verified = self.client.patch(detail_url, {'is_verified': True}, format='json')
        self.assertEqual(patch_verified.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertFalse(CandidateSkill.objects.get(pk=cs_id).is_verified)

    def test_certification_crud_and_date_validation(self):
        self.client.force_authenticate(user=self.candidate_a)

        bad_cert = self.client.post(
            self.cert_list_url,
            {
                'name': 'AWS SAA',
                'issuing_organization': 'AWS',
                'issue_date': '2025-05-01',
                'expiration_date': '2024-05-01',
            },
            format='json',
        )
        self.assertEqual(bad_cert.status_code, status.HTTP_400_BAD_REQUEST)

        good_cert = self.client.post(
            self.cert_list_url,
            {
                'name': 'AWS SAA',
                'issuing_organization': 'AWS',
                'issue_date': '2025-01-01',
                'expiration_date': '2028-01-01',
                'credential_url': 'https://aws.amazon.com/verification/123',
            },
            format='json',
        )
        self.assertEqual(good_cert.status_code, status.HTTP_201_CREATED)
        self.assertEqual(Certification.objects.count(), 1)
