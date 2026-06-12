from django.db import models
from apps.courses.models import TeachingAssignment
from apps.students.models import Student

class Attendance(models.Model):
    STATUS = (
        ('present', '出勤'),
        ('late', '迟到'),
        ('absent', '缺勤'),
        ('leave', '请假'),
    )
    assignment = models.ForeignKey(TeachingAssignment, on_delete=models.CASCADE, verbose_name='教学任务')
    student = models.ForeignKey(Student, on_delete=models.CASCADE, verbose_name='学生')
    date = models.DateField('日期')
    status = models.CharField('状态', max_length=10, choices=STATUS)
    remark = models.CharField('备注', max_length=200, blank=True, null=True)

    class Meta:
        verbose_name = '考勤记录'
        verbose_name_plural = verbose_name
        unique_together = ('assignment', 'student', 'date')

    def __str__(self):
        return f"{self.student.name} {self.date} {self.get_status_display()}"