from django.conf import settings
from rest_framework.permissions import BasePermission


class IsTeacher(BasePermission):
    def has_permission(self, request, view):
        u = request.user
        return bool(u and u.is_authenticated and u.is_teacher_user())


class IsStudent(BasePermission):
    def has_permission(self, request, view):
        u = request.user
        return bool(u and u.is_authenticated and u.is_student_user())


class IsStudentOrService(BasePermission):
    """Student login ya FastAPI ki service key."""
    def has_permission(self, request, view):
        key = request.headers.get("X-Service-Key")
        if key and key == settings.SERVICE_API_KEY:
            return True
        u = request.user
        return bool(u and u.is_authenticated and u.is_student_user())