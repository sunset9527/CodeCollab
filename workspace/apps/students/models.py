from django.db import models
from django.core.exceptions import ValidationError
from apps.users.models import User

class Department(models.Model):
    name = models.CharField('院系名称', max_length=50, unique=True)
    code = models.CharField('院系代码', max_length=10, unique=True)

    class Meta:
        verbose_name = '院系'
        verbose_name_plural = verbose_name

    def __str__(self):
        return f"{self.code} - {self.name}"

class Major(models.Model):
    department = models.ForeignKey(Department, on_delete=models.CASCADE, verbose_name='所属院系')
    name = models.CharField('专业名称', max_length=50)
    code = models.CharField('专业代码', max_length=20, unique=True)

    class Meta:
        verbose_name = '专业'
        verbose_name_plural = verbose_name

    def __str__(self):
        return f"{self.code} {self.name}"

class Class(models.Model):
    major = models.ForeignKey(Major, on_delete=models.CASCADE, verbose_name='所属专业')
    name = models.CharField('班级名称', max_length=50)
    grade = models.CharField('年级', max_length=4, help_text='入学年份，如2024')
    head_teacher = models.ForeignKey(
        User, on_delete=models.SET_NULL, null=True, blank=True,
        limit_choices_to={'role': 'teacher'}, verbose_name='班主任'
    )

    class Meta:
        verbose_name = '班级'
        verbose_name_plural = verbose_name
        unique_together = ('major', 'name', 'grade')

    def __str__(self):
        return f"{self.grade}{self.name}"

class Student(models.Model):
    ENROLLMENT_STATUS = (
        ('enrolled', '在读'),
        ('suspended', '休学'),
        ('graduated', '毕业'),
        ('expelled', '开除'),
    )
    student_id = models.CharField('学号', max_length=20, unique=True, db_index=True)
    user = models.OneToOneField(User, on_delete=models.CASCADE, related_name='student_profile')
    name = models.CharField('姓名', max_length=30)
    gender = models.CharField('性别', max_length=2, choices=(('M','男'),('F','女')))
    id_card = models.CharField('身份证号', max_length=18, blank=True, null=True)
    enrollment_year = models.IntegerField('入学年份')
    class_group = models.ForeignKey(Class, on_delete=models.SET_NULL, null=True, verbose_name='班级')
    contact = models.CharField('联系方式', max_length=20, blank=True, null=True)
    guardian_info = models.TextField('监护人信息', blank=True, null=True)
    status = models.CharField('学籍状态', max_length=10, choices=ENROLLMENT_STATUS, default='enrolled')
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = '学生信息'
        verbose_name_plural = verbose_name
        ordering = ['student_id']

    def __str__(self):
        return f"{self.student_id} - {self.name}"

    def clean(self):
        # 学号唯一已由字段属性保证，此处可加规则校验
        super().clean()