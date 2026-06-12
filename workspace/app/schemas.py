```python
import datetime
from typing import Optional, List
from pydantic import BaseModel, EmailStr, Field, validator

from app.models import (
    UserRole, StudentStatus, EnrollmentStatus, GradeStatus, ApprovalStatus
)


# ---------- User / Auth ----------
class UserCreate(BaseModel):
    username: str = Field(..., min_length=3, max_length=50)
    email: EmailStr
    password: str = Field(..., min_length=6)
    role: UserRole


class UserOut(BaseModel):
    id: int
    username: str
    email: str
    role: UserRole
    is_active: bool
    created_at: datetime.datetime

    class Config:
        orm_mode = True


class Token(BaseModel):
    access_token: str
    token_type: str = "bearer"


class LoginRequest(BaseModel):
    username: str
    password: str


class PasswordResetRequest(BaseModel):
    email: EmailStr


# ---------- Department / Major / Class ----------
class DepartmentCreate(BaseModel):
    name: str = Field(..., max_length=100)
    code: str = Field(..., max_length=20)


class DepartmentOut(DepartmentCreate):
    id: int

    class Config:
        orm_mode = True


class MajorCreate(BaseModel):
    name: str = Field(..., max_length=100)
    code: str = Field(..., max_length=20)
    department_id: int


class MajorOut(MajorCreate):
    id: int

    class Config:
        orm_mode = True


class ClassCreate(BaseModel):
    name: str = Field(..., max_length=100)
    grade_year: int = Field(..., ge=2000, le=2100)
    major_id: int
    counselor_id: Optional[int] = None


class ClassOut(ClassCreate):
    id: int

    class Config:
        orm_mode = True


# ---------- Student ----------
class StudentCreate(BaseModel):
    user_id: int
    student_id: str = Field(..., max_length=30)
    fullname: str = Field(..., max_length=100)
    gender: Optional[str] = None
    birth_date: Optional[datetime.date] = None
    id_card: Optional[str] = None
    class_id: int
    phone: Optional[str] = None
    email: Optional[EmailStr] = None
    enrollment_year: int


class StudentUpdate(BaseModel):
    fullname: Optional[str] = None
    gender: Optional[str] = None
    birth_date: Optional[datetime.date] = None
    id_card: Optional[str] = None
    class_id: Optional[int] = None
    phone: Optional[str] = None
    email: Optional[EmailStr] = None
    status: Optional[StudentStatus] = None


class StudentOut(BaseModel):
    id: int
    user_id: int
    student_id: str
    fullname: str
    gender: Optional[str]
    birth_date: Optional[datetime.date]
    id_card: Optional[str]
    class_id: int
    phone: Optional[str]
    email: Optional[str]
    status: StudentStatus
    enrollment_year: int

    class Config:
        orm_mode = True


# ---------- Course ----------
class CourseCreate(BaseModel):
    code: str = Field(..., max_length=20)
    name: str = Field(..., max_length=100)
    credits: float = Field(..., gt=0)
    hours: int = Field(..., gt=0)
    category: str = "必修"
    teacher_id: Optional[int] = None
    semester: str = Field(..., max_length=20)
    max_capacity: int = Field(60, ge=1)
    day_of_week: Optional[int] = Field(None, ge=1, le=7)
    start_time: Optional[str] = None
    end_time: Optional[str] = None
    location: Optional[str] = None
    prerequisite: Optional[str] = None


class CourseOut(CourseCreate):
    id: int

    class Config:
        orm_mode = True


# ---------- Enrollment ----------
class EnrollmentOut(BaseModel):
    id: int
    student_id: int
    course_id: int
    status: EnrollmentStatus
    enrolled_at: datetime.datetime

    class Config:
        orm_mode = True


# ---------- Grade ----------
class GradeInput(BaseModel):
    student_id: int
    score: Optional[float] = None
    grade_letter: Optional[str] = None


class GradeOut(BaseModel):
    id: int
    student_id: int
    course_id: int
    score: Optional[float]
    grade_letter: Optional[str]
    status: GradeStatus
    submitted_at: Optional[datetime.datetime]

    class Config:
        orm_mode = True


# ---------- Student Status Change ----------
class StatusChangeRequest(BaseModel):
    student_id: int
    to_status: StudentStatus
    reason: Optional[str] = None


class StatusChangeOut(BaseModel):
    id: int
    student_id: int
    from_status: StudentStatus
    to_status: StudentStatus
    reason: Optional[str]
    approval_status: ApprovalStatus
    approved_by: Optional[int]
    created_at: datetime.datetime

    class Config:
        orm_mode = True


# ---------- Statistics ----------
class StatCount(BaseModel):
    label: str
    value: int
```