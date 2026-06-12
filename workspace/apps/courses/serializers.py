from rest_framework import serializers
from .models import Semester, Course, TeachingAssignment

class SemesterSerializer(serializers.ModelSerializer):
    class Meta:
        model = Semester
        fields = '__all__'

class CourseSerializer(serializers.ModelSerializer):
    class Meta:
        model = Course
        fields = '__all__'

class TeachingAssignmentSerializer(serializers.ModelSerializer):
    teacher_name = serializers.ReadOnlyField(source='teacher.username')
    course_name = serializers.ReadOnlyField(source='course.name')
    class_name = serializers.ReadOnlyField(source='class_group.name')

    class Meta:
        model = TeachingAssignment
        fields = '__all__'