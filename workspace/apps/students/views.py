from rest_framework import viewsets, status
from rest_framework.decorators import action
from rest_framework.response import Response
from rest_framework.permissions import IsAuthenticated
from django.db import transaction
import openpyxl
from io import BytesIO

from .models import Department, Major, Class, Student
from .serializers import (
    DepartmentSerializer, MajorSerializer, ClassSerializer,
    StudentSerializer, StudentImportSerializer
)
from apps.users.permissions import IsAdminUser
from rest_framework.filters import SearchFilter, OrderingFilter

class DepartmentViewSet(viewsets.ModelViewSet):
    queryset = Department.objects.all()
    serializer_class = DepartmentSerializer
    permission_classes = [IsAuthenticated, IsAdminUser]

class MajorViewSet(viewsets.ModelViewSet):
    queryset = Major.objects.all()
    serializer_class = MajorSerializer
    permission_classes = [IsAuthenticated, IsAdminUser]
    filterset_fields = ['department']

class ClassViewSet(viewsets.ModelViewSet):
    queryset = Class.objects.all()
    serializer_class = ClassSerializer
    permission_classes = [IsAuthenticated, IsAdminUser]
    filterset_fields = ['major', 'grade']

class StudentViewSet(viewsets.ModelViewSet):
    queryset = Student.objects.select_related('user', 'class_group').all()
    serializer_class = StudentSerializer
    permission_classes = [IsAuthenticated]
    filterset_fields = ['class_group', 'status', 'enrollment_year']
    search_fields = ['student_id', 'name', 'user__username']
    ordering_fields = ['student_id', 'name', 'enrollment_year']

    def get_queryset(self):
        qs = super().get_queryset()
        user = self.request.user
        if user.role == 'student':
            return qs.filter(user=user)
        elif user.role == 'teacher':
            # 教师只能查看自己班级的学生
            return qs.filter(class_group__head_teacher=user)
        # admin can see all
        return qs

    def perform_create(self, serializer):
        # 自动生成学号：入学年份+院系代码+序号 (简化)
        # 此处假设数据中class_group已提供，可取major.department.code
        class_id = self.request.data.get('class_group')
        if not class_id:
            raise serializers.ValidationError('必须指定班级')
        try:
            _class = Class.objects.get(pk=class_id)
        except Class.DoesNotExist:
            raise serializers.ValidationError('班级不存在')
        dept_code = _class.major.department.code
        year = self.request.data.get('enrollment_year', _class.grade)
        # 简单递增序号
        last = Student.objects.filter(student_id__startswith=f"{year}{dept_code}").order_by('-student_id').first()
        if last:
            seq = int(last.student_id[-3:]) + 1
        else:
            seq = 1
        student_id = f"{year}{dept_code}{seq:03d}"
        serializer.save(student_id=student_id)

    @action(detail=False, methods=['post'], permission_classes=[IsAuthenticated, IsAdminUser])
    def import_excel(self, request):
        """批量导入学生Excel"""
        serializer = StudentImportSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        file = serializer.validated_data['file']
        wb = openpyxl.load_workbook(file)
        ws = wb.active
        errors = []
        success_count = 0
        # 假设表头：姓名, 性别, 身份证, 班级ID, 联系方式, 监护人
        for row in ws.iter_rows(min_row=2, values_only=True):
            try:
                name, gender, id_card, class_id, contact, guardian = row
                if not name:
                    continue
                # 创建用户
                user = User.objects.create_user(
                    username=f"stu_{name}{id_card[:6] if id_card else ''}",
                    password='default123',  # 生产环境应随机生成并通知
                    role='student'
                )
                _class = Class.objects.get(pk=class_id)
                Student.objects.create(
                    user=user,
                    name=name,
                    gender='M' if gender in ('男','M') else 'F',
                    id_card=id_card,
                    class_group=_class,
                    enrollment_year=_class.grade,
                    contact=contact,
                    guardian_info=guardian
                )
                success_count += 1
            except Exception as e:
                errors.append(f'第{row[0].row}行错误: {str(e)}')
        return Response({
            'success': success_count,
            'errors': errors
        })

    @action(detail=False, methods=['get'], permission_classes=[IsAuthenticated])
    def export_excel(self, request):
        """导出学生列表为Excel"""
        import openpyxl
        from django.http import HttpResponse
        wb = openpyxl.Workbook()
        ws = wb.active
        ws.append(['学号', '姓名', '性别', '班级', '学籍状态', '联系方式'])
        for student in self.get_queryset():
            ws.append([
                student.student_id, student.name,
                '男' if student.gender=='M' else '女',
                student.class_group.name if student.class_group else '',
                student.get_status_display(),
                student.contact
            ])
        buffer = BytesIO()
        wb.save(buffer)
        buffer.seek(0)
        response = HttpResponse(buffer, content_type='application/vnd.openxmlformats-officedocument.spreadsheetml.sheet')
        response['Content-Disposition'] = 'attachment; filename=students.xlsx'
        return response