```python
from typing import List, Optional
from sqlalchemy.orm import Session, joinedload
from sqlalchemy import func, and_

from app import models, schemas
from app.auth import get_password_hash


# ---------- User ----------
def create_user(db: Session, user_in: schemas.UserCreate) -> models.User:
    hashed = get_password_hash(user_in.password)
    db_user = models.User(
        username=user_in.username,
        email=user_in.email,
        hashed_password=hashed,
        role=user_in.role,
    )
    db.add(db_user)
    db.commit()
    db.refresh(db_user)
    return db_user


def get_user_by_username(db: Session, username: str) -> Optional[models.User]:
    return db.query(models.User).filter(models.User.username == username).first()


def get_user_by_email(db: Session, email: str) -> Optional[models.User]:
    return db.query(models.User).filter(models.User.email == email).first()


# ---------- Department / Major / Class ----------
def create_department(db: Session, dept_in: schemas.DepartmentCreate) -> models.Department:
    dept = models.Department(**dept_in.dict())
    db.add(dept)
    db.commit()
    db.refresh(dept)
    return dept


def get_department(db: Session, dept_id: int) -> Optional[models.Department]:
    return db.query(models.Department).filter(models.Department.id == dept_id).first()


def delete_department(db: Session, dept_id: int) -> bool:
    dept = get_department(db, dept_id)
    if not dept:
        return False
    # 检查是否有关联专业
    if dept.majors:
        raise ValueError("该学院下还有专业，无法删除")
    db.delete(dept)
    db.commit()
    return True


def create_major(db: Session, major_in: schemas.MajorCreate) -> models.Major:
    major = models.Major(**major_in.dict())
    db.add(major)
    db.commit()
    db.refresh(major)
    return major


def get_major(db: Session, major_id: int) -> Optional[models.Major]:
    return db.query(models.Major).filter(models.Major.id == major_id).first()


def delete_major(db: Session, major_id: int) -> bool:
    major = get_major(db, major_id)
    if not major:
        return False
    if major.classes:
        raise ValueError("该专业下还有班级，无法删除")
    db.delete(major)
    db.commit()
    return True


def create_class(db: Session, class_in: schemas.ClassCreate) -> models.Class:
    cls = models.Class(**class_in.dict())
    db.add(cls)
    db.commit()
    db.refresh(cls)
    return cls


def get_class(db: Session, class_id: int) -> Optional[models.Class]:
    return db.query(models.Class).filter(models.Class.id == class_id).first()


# ---------- Student ----------
def create_student(db: Session, student_in: schemas.StudentCreate) -> models.Student:
    student = models.Student(**student_in.dict())
    db.add(student)
    db.commit()
    db.refresh(student)
    return student


def update_student(db: Session, student_id: int, student_in: schemas.StudentUpdate) -> Optional[models.Student]:
    student = db.query(models.Student).filter(models.Student.id == student_id).first()
    if not student:
        return None
    update_data = student_in.dict(exclude_unset=True)
    for key, value in update_data.items():
        setattr(student, key, value)
    db.commit()
    db.refresh(student)
    return student


def soft_delete_student(db: Session, student_id: int) -> bool:
    student = db.query(models.Student).filter(models.Student.id == student_id).first()
    if not student:
        return False
    student.status = models.StudentStatus.DROPOUT  # 逻辑删除
    db.commit()
    return True


def get_students(
    db: Session,
    skip: int = 0,
    limit: int = 100,
    student_id: Optional[str] = None,
    fullname: Optional[str] = None,
    class_id: Optional[int] = None,
) -> List[models.Student]:
    query = db.query(models.Student)
    if student_id:
        query = query.filter(models.Student.student_id.like(f"%{student_id}%"))
    if fullname:
        query = query.filter(models.Student.fullname.like(f"%{fullname}%"))
    if class_id:
        query = query.filter(models.Student.class_id == class_id)
    return query.offset(skip).limit(limit).all()


# ---------- Course ----------
def create_course(db: Session, course_in: schemas.CourseCreate) -> models.Course:
    course = models.Course(**course_in.dict())
    db.add(course)
    db.commit()
    db.refresh(course)
    return course


def get_course(db: Session, course_id: int) -> Optional[models.Course]:
    return db.query(models.Course).filter(models.Course.id == course_id).first()


# ---------- Enrollment ----------
def enroll_student(db: Session, student_id: int, course_id: int) -> models.Enrollment:
    # 检查容量
    course = get_course(db, course_id)
    if not course:
        raise ValueError("课程不存在")
    enrolled_count = (
        db.query(models.Enrollment)
        .filter(models.Enrollment.course_id == course_id, models.Enrollment.status == models.EnrollmentStatus.ENROLLED)
        .count()
    )
    if enrolled_count >= course.max_capacity:
        raise ValueError("课程容量已满")

    # 检查时间冲突
    if course.day_of_week and course.start_time and course.end_time:
        conflicts = (
            db.query(models.Enrollment)
            .join(models.Course)
            .filter(
                models.Enrollment.student_id == student_id,
                models.Enrollment.status == models.EnrollmentStatus.ENROLLED,
                models.Course.day_of_week == course.day_of_week,
                models.Course.start_time < course.end_time,
                models.Course.end_time > course.start_time,
            )
            .count()
        )
        if conflicts > 0:
            raise ValueError("与已选课程时间冲突")

    enrollment = models.Enrollment(student_id=student_id, course_id=course_id)
    db.add(enrollment)
    db.commit()
    db.refresh(enrollment)
    return enrollment


def drop_course(db: Session, student_id: int, course_id: int) -> bool:
    enrollment = (
        db.query(models.Enrollment)
        .filter(
            models.Enrollment.student_id == student_id,
            models.Enrollment.course_id == course_id,
            models.Enrollment.status == models.EnrollmentStatus.ENROLLED,
        )
        .first()
    )
    if not enrollment:
        return False
    enrollment.status = models.EnrollmentStatus.DROPPED
    db.commit()
    return True


# ---------- Grade ----------
def upsert_grade(db: Session, course_id: int, student_id: int, score: Optional[float], grade_letter: Optional[str]) -> models.Grade:
    grade = (
        db.query(models.Grade)
        .filter(models.Grade.course_id == course_id, models.Grade.student_id == student_id)
        .first()
    )
    if not grade:
        grade = models.Grade(
            student_id=student_id,
            course_id=course_id,
            score=score,
            grade_letter=grade_letter,
            status=models.GradeStatus.DRAFT,
        )
        db.add(grade)
    else:
        if grade.status == models.GradeStatus.SUBMITTED:
            raise ValueError("成绩已提交，无法修改")
        grade.score = score
        grade.grade_letter = grade_letter
    db.commit()
    db.refresh(grade)
    return grade


def submit_grades(db: Session, course_id: int, teacher_id: int) -> List[models.Grade]:
    """将指定课程所有草稿成绩标记为已提交"""
    grades = (
        db.query(models.Grade)
        .filter(models.Grade.course_id == course_id, models.Grade.status == models.GradeStatus.DRAFT)
        .all()
    )
    if not grades:
        raise ValueError("没有可提交的成绩")
    for grade in grades:
        grade.status = models.GradeStatus.SUBMITTED
        grade.locked_by = teacher_id
    db.commit()
    return grades


# ---------- Student Status Change ----------
def apply_status_change(db: Session, request: schemas.StatusChangeRequest) -> models.StudentStatusChange:
    student = db.query(models.Student).filter(models.Student.id == request.student_id).first()
    if not student:
        raise ValueError("学生不存在")
    change = models.StudentStatusChange(
        student_id=request.student_id,
        from_status=student.status,
        to_status=request.to_status,
        reason=request.reason,
    )
    db.add(change)
    db.commit()
    db.refresh(change)
    return change


def approve_status_change(db: Session, change_id: int, approver_id: int, approved: bool, reject_reason: Optional[str] = None) -> models.StudentStatusChange:
    change = db.query(models.StudentStatusChange).filter(models.StudentStatusChange.id == change_id).first()
    if not change:
        raise ValueError("异动记录不存在")
    if change.approval_status != models.ApprovalStatus.PENDING:
        raise ValueError("该申请已经处理")
    if approved:
        change.approval_status = models.ApprovalStatus.APPROVED
        change.approved_by = approver_id
        # 更新学生状态
        student = db.query(models.Student).filter(models.Student.id == change.student_id).first()
        if student:
            student.status = change.to_status
    else:
        change.approval_status = models.ApprovalStatus.REJECTED
        change.reason = (change.reason or "") + f" [驳回原因: {reject_reason or '未提供'}]"
    db.commit()
    db.refresh(change)
    return change


# ---------- Statistics ----------
def count_students_by_gender(db: Session) -> List[schemas.StatCount]:
    results = db.query(models.Student.gender, func.count(models.Student.id)).group_by(models.Student.gender).all()
    return [schemas.StatCount(label=row[0] or "未知", value=row[1]) for row in results]


def count_status_changes(db: Session, status: Optional[str] = None) -> List[schemas.StatCount]:
    query = db.query(
        models.StudentStatusChange.to_status,
        func.count(models.StudentStatusChange.id)
    )
    if status:
        query = query.filter(models.StudentStatusChange.approval_status == status)
    query = query.group_by(models.StudentStatusChange.to_status)
    results = query.all()
    return [schemas.StatCount(label=row[0], value=row[1]) for row in results]
```