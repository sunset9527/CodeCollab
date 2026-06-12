from rest_framework import serializers
from .models import Notification

class NotificationSerializer(serializers.ModelSerializer):
    publisher_name = serializers.ReadOnlyField(source='publisher.username')

    class Meta:
        model = Notification
        fields = '__all__'