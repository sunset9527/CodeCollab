from rest_framework import serializers
from .models import Grade
from apps.courses.models import TeachingAssignment
from apps.students.models import Student

class GradeSerializer(serializers.ModelSerializer):
    student_name = serializers.ReadOnlyField(source='student.name')
    course_name = serializers.ReadOnlyField(source='assignment.course.name')
    teacher_name = serializers.ReadOnlyField(source='assignment.teacher.username')

    class Meta:
        model = Grade
        fields = '__all__'
        read_only_fields = ('submitted_by', 'submitted_at', 'status')

    def validate(self, attrs):
        # 校验分数范围
        if attrs.get('score_type') == 'numeric':
            score = attrs.get('score')
            if score is not None and (score < 0 or score > 100):
                raise serializers.ValidationError('百分制分数应在0-100之间')
        # 校验学生是否在该教学任务班级中
        assignment = attrs.get('assignment')
        student = attrs.get('student')
        if assignment and student:
            if student.class_group_id != assignment.class_group_id:
                raise serializers.ValidationError('学生不属于该教学任务班级')
        return attrs

class GradeSubmitSerializer(serializers.Serializer):
    """批量提交成绩"""
    grade_ids = serializers.ListField(child=serializers.IntegerField())