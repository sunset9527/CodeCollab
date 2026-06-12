from rest_framework import viewsets, permissions
from .models import Notification
from .serializers import NotificationSerializer
from apps.users.permissions import IsAdminUser

class NotificationViewSet(viewsets.ModelViewSet):
    queryset = Notification.objects.filter(is_published=True)
    serializer_class = NotificationSerializer
    permission_classes = [permissions.IsAuthenticated]

    def get_queryset(self):
        qs = super().get_queryset()
        user = self.request.user
        if user.role == 'admin':
            return Notification.objects.all()  # 管理员可看所有
        # 过滤目标角色
        role = user.role
        # 简单的包含匹配
        qs = qs.filter(models.Q(target_roles__isnull=True) | models.Q(target_roles__contains=role) | models.Q(target_roles__exact=''))
        return qs

    def perform_create(self, serializer):
        if self.request.user.role != 'admin':
            self.permission_denied(self.request)
        serializer.save(publisher=self.request.user)

    def perform_update(self, serializer):
        if self.request.user.role != 'admin':
            self.permission_denied(self.request)
        serializer.save()

    def perform_destroy(self, instance):
        if self.request.user.role != 'admin':
            self.permission_denied(self.request)
        instance.delete()