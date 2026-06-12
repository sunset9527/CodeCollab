from django.db import models
from apps.users.models import User
from apps.students.models import Class

class Semester(models.Model):
    name = models.CharField('学期名称', max_length=20, unique=True)
    start_date = models.DateField('开始日期')
    end_date = models.DateField('结束日期')
    is_current = models.BooleanField('是否当前学期', default=False)

    class Meta:
        verbose_name = '学期'
        verbose_name_plural = verbose_name
        ordering = ['-start_date']

    def __str__(self):
        return self.name

    def save(self, *args, **kwargs):
        if self.is_current:
            # 确保只有一个当前学期
            Semester.objects.exclude(pk=self.pk).update(is_current=False)
        super().save(*args, **kwargs)

class Course(models.Model):
    CATEGORY_CHOICES = (
        ('required', '必修'),
        ('elective', '选修'),
    )
    code = models.CharField('课程编号', max_length=20, unique=True)
    name = models.CharField('课程名称', max_length=100)
    credit = models.DecimalField('学分', max_digits=3, decimal_places=1)
    hours = models.IntegerField('学时')
    category = models.CharField('课程性质', max_length=10, choices=CATEGORY_CHOICES, default='required')
    department = models.ForeignKey(
        'students.Department', on_delete=models.SET_NULL, null=True, verbose_name='开设院系'
    )

    class Meta:
        verbose_name = '课程'
        verbose_name_plural = verbose_name

    def __str__(self):
        return f"{self.code} {self.name}"

class TeachingAssignment(models.Model):
    semester = models.ForeignKey(Semester, on_delete=models.CASCADE, verbose_name='学期')
    course = models.ForeignKey(Course, on_delete=models.CASCADE, verbose_name='课程')
    teacher = models.ForeignKey(
        User, on_delete=models.CASCADE, limit_choices_to={'role': 'teacher'}, verbose_name='授课教师'
    )
    class_group = models.ForeignKey(Class, on_delete=models.CASCADE, verbose_name='班级')
    # 可选：教室、时间等，此处简化

    class Meta:
        verbose_name = '教学任务'
        verbose_name_plural = verbose_name
        unique_together = ('semester', 'course', 'class_group')  # 同一学期同一课程一个班级只能一个老师？可根据业务调整

    def __str__(self):
        return f"{self.semester.name} {self.course.name} {self.class_group.name}"