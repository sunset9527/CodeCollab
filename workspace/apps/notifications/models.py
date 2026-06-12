from django.db import models
from apps.users.models import User

class Notification(models.Model):
    title = models.CharField('标题', max_length=100)
    content = models.TextField('内容')
    publisher = models.ForeignKey(User, on_delete=models.CASCADE, verbose_name='发布者')
    created_at = models.DateTimeField(auto_now_add=True)
    target_roles = models.CharField('目标角色', max_length=50, blank=True, null=True,
                                    help_text='逗号分隔: admin,teacher,student，留空为全部')
    is_published = models.BooleanField('是否发布', default=True)

    class Meta:
        verbose_name = '通知公告'
        verbose_name_plural = verbose_name
        ordering = ['-created_at']

    def __str__(self):
        return self.title