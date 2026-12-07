from django.contrib import admin
from django.urls import include, path
from rest_framework.routers import DefaultRouter

from apps.accounts.candidate_views import SkillCatalogViewSet

skills_router = DefaultRouter()
skills_router.register('skills', SkillCatalogViewSet, basename='skill')

urlpatterns = [
    path('admin/', admin.site.urls),
    path('api/v1/auth/', include('apps.accounts.urls')),
    path('api/v1/candidate/', include('apps.accounts.candidate_urls')),
    path('api/v1/', include(skills_router.urls)),
    path('api/v1/', include('apps.assessments.urls')),
]
