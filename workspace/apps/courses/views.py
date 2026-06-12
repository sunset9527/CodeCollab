from rest_framework import viewsets, permissions
from .models import Semester, Course, TeachingAssignment
from .serializers import SemesterSerializer, CourseSerializer, TeachingAssignmentSerializer
from apps.users.permissions import IsAdminUser

class SemesterViewSet(viewsets.ModelViewSet):
    queryset = Semester.objects.all()
    serializer_class = SemesterSerializer
    permission_classes = [permissions.IsAuthenticated, IsAdminUser]

class CourseViewSet(viewsets.ModelViewSet):
    queryset = Course.objects.all()
    serializer_class = CourseSerializer
    permission_classes = [permissions.IsAuthenticated, IsAdminUser]
    filterset_fields = ['category', 'department']

class TeachingAssignmentViewSet(viewsets.ModelViewSet):
    queryset = TeachingAssignment.objects.all()
    serializer_class = TeachingAssignmentSerializer
    permission_classes = [permissions.IsAuthenticated]
    filterset_fields = ['semester', 'teacher', 'course', 'class_group']

    def get_queryset(self):
        qs = super().get_queryset()
        user = self.request.user
        if user.role == 'teacher':
            return qs.filter(teacher=user)
        elif user.role == 'student':
            # 学生只能看到自己班级的教学任务
            if hasattr(user, 'student_profile'):
                return qs.filter(class_group=user.student_profile.class_group)
            return qs.none()
        return qs