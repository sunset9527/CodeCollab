```python
import enum
from sqlalchemy import (
    Column, Integer, String, Date, ForeignKey, Float, Enum, Text, Boolean, DateTime, CheckConstraint
)
from sqlalchemy.orm import relationship
from sqlalchemy.sql import func

from app.database import Base


class UserRole(str, enum.Enum):
    ADMIN = "admin"
    TEACHER = "teacher"
    STUDENT = "student"
    PARENT = "parent"  # 预留


class EnrollmentStatus(str, enum.Enum):
    ENROLLED = "enrolled"
    DROPPED = "dropped"
    COMPLETED = "completed"


class GradeStatus(str, enum.Enum):
    DRAFT = "draft"
    SUBMITTED = "submitted"
    LOCKED = "locked"


class StudentStatus(str, enum.Enum):
    ACTIVE = "active"
    SUSPENDED = "suspended"
    GRADUATED = "graduated"
    DROPOUT = "dropout"
    TRANSFERRED = "transferred"


class ApprovalStatus(str, enum.Enum):
    PENDING = "pending"
    APPROVED = "approved"
    REJECTED = "rejected"


class User(Base):
    __tablename__ = "users"

    id = Column(Integer, primary_key=True, index=True)
    username = Column(String(50), unique=True, nullable=False, index=True)
    email = Column(String(100), unique=True, nullable=False)
    hashed_password = Column(String(200), nullable=False)
    role = Column(Enum(UserRole), nullable=False)
    is_active = Column(Boolean, default=True)
    created_at = Column(DateTime(timezone=True), server_default=func.now())

    # 关联
    teacher_profile = relationship("TeacherProfile", back_populates="user", uselist=False)
    student_profile = relationship("Student", back_populates="user", uselist=False)


class Department(Base):
    __tablename__ = "departments"

    id = Column(Integer, primary_key=True, index=True)
    name = Column(String(100), unique=True, nullable=False)
    code = Column(String(20), unique=True, nullable=False)  # 学院代码

    majors = relationship("Major", back_populates="department", cascade="all, delete-orphan")


class Major(Base):
    __tablename__ = "majors"

    id = Column(Integer, primary_key=True, index=True)
    name = Column(String(100), nullable=False)
    code = Column(String(20), unique=True, nullable=False)
    department_id = Column(Integer, ForeignKey("departments.id"), nullable=False)

    department = relationship("Department", back_populates="majors")
    classes = relationship("Class", back_populates="major", cascade="all, delete-orphan")


class Class(Base):
    __tablename__ = "classes"

    id = Column(Integer, primary_key=True, index=True)
    name = Column(String(100), nullable=False)
    grade_year = Column(Integer, nullable=False)  # 入学年份，如2024
    major_id = Column(Integer, ForeignKey("majors.id"), nullable=False)
    counselor_id = Column(Integer, ForeignKey("users.id"), nullable=True)  # 辅导员

    major = relationship("Major", back_populates="classes")
    counselor = relationship("User")
    students = relationship("Student", back_populates="class_", cascade="all, delete-orphan")


class TeacherProfile(Base):
    """教师额外信息，扩展 User 表"""
    __tablename__ = "teacher_profiles"

    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id"), unique=True, nullable=False)
    fullname = Column(String(100), nullable=False)
    department_id = Column(Integer, ForeignKey("departments.id"), nullable=True)

    user = relationship("User", back_populates="teacher_profile")
    department = relationship("Department")
    courses = relationship("Course", back_populates="teacher", lazy="dynamic")


class Student(Base):
    __tablename__ = "students"

    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id"), unique=True, nullable=False)
    student_id = Column(String(30), unique=True, nullable=False, index=True)  # 学号
    fullname = Column(String(100), nullable=False)
    gender = Column(String(10), nullable=True)  # 男/女
    birth_date = Column(Date, nullable=True)
    id_card = Column(String(20), unique=True, nullable=True)
    class_id = Column(Integer, ForeignKey("classes.id"), nullable=False)
    phone = Column(String(20), nullable=True)
    email = Column(String(100), nullable=True)
    status = Column(Enum(StudentStatus), default=StudentStatus.ACTIVE)
    enrollment_year = Column(Integer, nullable=False)  # 入学年份

    user = relationship("User", back_populates="student_profile")
    class_ = relationship("Class", back_populates="students")
    enrollments = relationship("Enrollment", back_populates="student")
    grades = relationship("Grade", back_populates="student")


class Course(Base):
    __tablename__ = "courses"

    id = Column(Integer, primary_key=True, index=True)
    code = Column(String(20), unique=True, nullable=False)
    name = Column(String(100), nullable=False)
    credits = Column(Float, nullable=False)
    hours = Column(Integer, nullable=False)  # 总学时
    category = Column(String(20), nullable=False, default="必修")  # 必修/选修
    teacher_id = Column(Integer, ForeignKey("teacher_profiles.id"), nullable=True)
    semester = Column(String(20), nullable=False)  # 如 2024-秋季
    max_capacity = Column(Integer, nullable=False, default=60)
    day_of_week = Column(Integer, CheckConstraint("day_of_week BETWEEN 1 AND 7"), nullable=True)  # 1-7 周一到周日
    start_time = Column(String(10), nullable=True)  # HH:MM
    end_time = Column(String(10), nullable=True)
    location = Column(String(100), nullable=True)
    prerequisite = Column(String(200), nullable=True)  # 先修课程要求，可用逗号分隔的课程代码

    teacher = relationship("TeacherProfile", back_populates="courses")
    enrollments = relationship("Enrollment", back_populates="course")
    grades = relationship("Grade", back_populates="course")


class Enrollment(Base):
    """选课记录"""
    __tablename__ = "enrollments"

    id = Column(Integer, primary_key=True, index=True)
    student_id = Column(Integer, ForeignKey("students.id"), nullable=False)
    course_id = Column(Integer, ForeignKey("courses.id"), nullable=False)
    status = Column(Enum(EnrollmentStatus), default=EnrollmentStatus.ENROLLED)
    enrolled_at = Column(DateTime(timezone=True), server_default=func.now())

    student = relationship("Student", back_populates="enrollments")
    course = relationship("Course", back_populates="enrollments")

    __table_args__ = (
        # 一个学生不能重复选同一门课
        CheckConstraint("status != 'enrolled' OR student_id != student_id", name="unique_enrollment"),
    )


class Grade(Base):
    """成绩记录"""
    __tablename__ = "grades"

    id = Column(Integer, primary_key=True, index=True)
    student_id = Column(Integer, ForeignKey("students.id"), nullable=False)
    course_id = Column(Integer, ForeignKey("courses.id"), nullable=False)
    score = Column(Float, nullable=True)
    grade_letter = Column(String(5), nullable=True)  # A, B, C, D, F
    status = Column(Enum(GradeStatus), default=GradeStatus.DRAFT)
    submitted_at = Column(DateTime(timezone=True), nullable=True)
    locked_by = Column(Integer, ForeignKey("users.id"), nullable=True)  # 提交的教师

    student = relationship("Student", back_populates="grades")
    course = relationship("Course", back_populates="grades")


class StudentStatusChange(Base):
    """学籍异动记录"""
    __tablename__ = "student_status_changes"

    id = Column(Integer, primary_key=True, index=True)
    student_id = Column(Integer, ForeignKey("students.id"), nullable=False)
    from_status = Column(Enum(StudentStatus), nullable=False)
    to_status = Column(Enum(StudentStatus), nullable=False)
    reason = Column(Text, nullable=True)
    approval_status = Column(Enum(ApprovalStatus), default=ApprovalStatus.PENDING)
    approved_by = Column(Integer, ForeignKey("users.id"), nullable=True)
    created_at = Column(DateTime(timezone=True), server_default=func.now())

    student = relationship("Student")
    approver = relationship("User")
```