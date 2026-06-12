from rest_framework import serializers
from .models import Department, Major, Class, Student
from apps.users.serializers import UserSerializer
from apps.users.models import User

class DepartmentSerializer(serializers.ModelSerializer):
    class Meta:
        model = Department
        fields = '__all__'

class MajorSerializer(serializers.ModelSerializer):
    department_name = serializers.ReadOnlyField(source='department.name')

    class Meta:
        model = Major
        fields = '__all__'

class ClassSerializer(serializers.ModelSerializer):
    major_name = serializers.ReadOnlyField(source='major.name')
    head_teacher_name = serializers.ReadOnlyField(source='head_teacher.username')

    class Meta:
        model = Class
        fields = '__all__'

class StudentSerializer(serializers.ModelSerializer):
    user_detail = UserSerializer(source='user', read_only=True)
    class_name = serializers.ReadOnlyField(source='class_group.name')

    class Meta:
        model = Student
        fields = '__all__'
        read_only_fields = ('student_id', 'created_at', 'updated_at')

    def validate_id_card(self, value):
        # 简单长度校验，实际可添加校验算法
        if value and len(value) not in [15, 18]:
            raise serializers.ValidationError("身份证号应为15或18位")
        return value

class StudentImportSerializer(serializers.Serializer):
    """批量导入用，接收文件"""
    file = serializers.FileField()