from django.db import models
from apps.courses.models import TeachingAssignment
from apps.users.models import User
from apps.students.models import Student

class Grade(models.Model):
    GRADE_TYPES = (
        ('final', '期末'),
        ('makeup', '补考'),
        ('retake', '重修'),
    )
    SCORE_TYPE_CHOICES = (
        ('numeric', '百分制'),
        ('level', '五级制'),
    )
    assignment = models.ForeignKey(TeachingAssignment, on_delete=models.CASCADE, verbose_name='教学任务')
    student = models.ForeignKey(Student, on_delete=models.CASCADE, verbose_name='学生')
    grade_type = models.CharField('成绩类型', max_length=10, choices=GRADE_TYPES, default='final')
    score_type = models.CharField('分数类型', max_length=10, choices=SCORE_TYPE_CHOICES, default='numeric')
    score = models.DecimalField('分数', max_digits=5, decimal_places=2, null=True, blank=True)
    level = models.CharField('等级', max_length=10, blank=True, null=True)  # 优秀、良好等
    status = models.CharField('状态', max_length=10, 
                              choices=(('draft','暂存'),('submitted','已提交'),('locked','已锁定')),
                              default='draft')
    submitted_by = models.ForeignKey(User, on_delete=models.SET_NULL, null=True, related_name='submitted_grades')
    submitted_at = models.DateTimeField(null=True, blank=True)
    remark = models.CharField('备注', max_length=200, blank=True, null=True)

    class Meta:
        verbose_name = '成绩'
        verbose_name_plural = verbose_name
        unique_together = ('assignment', 'student', 'grade_type')  # 同一学生同一教学任务同一类型唯一

    def __str__(self):
        return f"{self.student.name} - {self.assignment.course.name} - {self.score}"