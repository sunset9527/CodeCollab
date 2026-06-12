from rest_framework import viewsets, status, permissions
from rest_framework.decorators import action
from rest_framework.response import Response
from django.utils import timezone
from .models import Grade
from .serializers import GradeSerializer, GradeSubmitSerializer
from apps.users.permissions import IsAdminUser

class GradeViewSet(viewsets.ModelViewSet):
    queryset = Grade.objects.all()
    serializer_class = GradeSerializer
    permission_classes = [permissions.IsAuthenticated]
    filterset_fields = ['assignment', 'student', 'grade_type', 'status']

    def get_queryset(self):
        qs = super().get_queryset()
        user = self.request.user
        if user.role == 'student':
            return qs.filter(student__user=user)
        elif user.role == 'teacher':
            return qs.filter(assignment__teacher=user)
        # admin can see all
        return qs

    def perform_create(self, serializer):
        # 设置暂存状态、提交人
        serializer.save(status='draft', submitted_by=self.request.user)

    @action(detail=False, methods=['post'], permission_classes=[permissions.IsAuthenticated])
    def submit(self, request):
        """教师批量提交暂存成绩"""
        if request.user.role != 'teacher':
            return Response({'detail': '只有教师可以提交成绩'}, status=status.HTTP_403_FORBIDDEN)
        serializer = GradeSubmitSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        grade_ids = serializer.validated_data['grade_ids']
        grades = Grade.objects.filter(pk__in=grade_ids, assignment__teacher=request.user, status='draft')
        now = timezone.now()
        updated = grades.update(status='submitted', submitted_at=now)
        return Response({'detail': f'成功提交 {updated} 条成绩'})

    @action(detail=False, methods=['post'], permission_classes=[IsAdminUser])
    def lock(self, request):
        """管理员批量锁定成绩"""
        serializer = GradeSubmitSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        grade_ids = serializer.validated_data['grade_ids']
        # 仅允许锁定已提交的成绩
        updated = Grade.objects.filter(pk__in=grade_ids, status='submitted').update(status='locked')
        return Response({'detail': f'成功锁定 {updated} 条成绩'})

    @action(detail=False, methods=['get'])
    def my_grades(self, request):
        """学生查看自己的成绩（按学期汇总）"""
        user = request.user
        if user.role != 'student':
            return Response({'detail': '仅学生可访问'}, status=403)
        grades = Grade.objects.filter(student__user=user, status='locked').select_related('assignment__semester')
        serializer = self.get_serializer(grades, many=True)
        return Response(serializer.data)