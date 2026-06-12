import random
from django.core.management.base import BaseCommand
from django.utils import timezone
from apps.users.models import User
from apps.students.models import Department, Major, Class, Student
from apps.courses.models import Semester, Course, TeachingAssignment
from apps.grades.models import Grade

class Command(BaseCommand):
    help = '插入初始测试数据'

    def handle(self, *args, **options):
        # 创建院系
        dept, _ = Department.objects.get_or_create(name='计算机科学与技术学院', code='CS')
        major, _ = Major.objects.get_or_create(department=dept, name='软件工程', code='SE')

        # 创建用户
        admin = User.objects.create_user(username='admin', password='admin123', role='admin')
        teacher = User.objects.create_user(username='teacher1', password='teacher123', role='teacher', first_name='张老师')
        stu_user = User.objects.create_user(username='student1', password='student123', role='student', first_name='小明')
        # 班主任
        head_teacher = User.objects.create_user(username='head_teacher', password='teacher123', role='teacher', first_name='李主任')

        # 班级
        class_2024, _ = Class.objects.get_or_create(
            major=major, name='软件2401', grade='2024',
            head_teacher=head_teacher
        )

        # 学生
        Student.objects.get_or_create(
            student_id='2024CS001',
            defaults={
                'user': stu_user,
                'name': '小明',
                'gender': 'M',
                'enrollment_year': 2024,
                'class_group': class_2024,
                'status': 'enrolled'
            }
        )

        # 学期
        semester, _ = Semester.objects.get_or_create(
            name='2024-2025-1',
            defaults={
                'start_date': '2024-09-01',
                'end_date': '2025-01-15',
                'is_current': True
            }
        )

        # 课程
        course, _ = Course.objects.get_or_create(
            code='CS101',
            defaults={
                'name': 'Python程序设计',
                'credit': 3.0,
                'hours': 48,
                'category': 'required',
                'department': dept
            }
        )

        # 教学任务
        assignment, _ = TeachingAssignment.objects.get_or_create(
            semester=semester,
            course=course,
            class_group=class_2024,
            defaults={'teacher': teacher}
        )

        # 成绩示例
        student = Student.objects.get(student_id='2024CS001')
        Grade.objects.get_or_create(
            assignment=assignment,
            student=student,
            grade_type='final',
            defaults={
                'score_type': 'numeric',
                'score': 85,
                'status': 'submitted',
                'submitted_by': teacher,
                'submitted_at': timezone.now()
            }
        )

        self.stdout.write(self.style.SUCCESS('测试数据创建成功！'))