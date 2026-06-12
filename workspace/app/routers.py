```python
from typing import List, Optional
from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session

from app import crud, schemas, models
from app.auth import (
    get_current_user,
    require_role,
    get_admin_user,
    get_teacher_user,
    get_student_user,
)
from app.database import get_db

router = APIRouter()


# ---------- Auth ----------
auth_router = APIRouter(tags=["认证"])


@auth_router.post("/login", response_model=schemas.Token)
def login(request: schemas.LoginRequest, db: Session = Depends(get_db)):
    user = crud.authenticate_user(db, request.username, request.password)
    if not user:
        raise HTTPException(status_code=401, detail="用户名或密码错误")
    token = crud.create_access_token(data={"sub": user.username, "role": user.role.value})
    return {"access_token": token, "token_type": "bearer"}


@auth_router.post("/register", response_model=schemas.UserOut)
def register(
    user_in: schemas.UserCreate,
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_admin_user),
):
    # 检查重名
    if crud.get_user_by_username(db, user_in.username):
        raise HTTPException(status_code=400, detail="用户名已存在")
    if crud.get_user_by_email(db, user_in.email):
        raise HTTPException(status_code=400, detail="邮箱已注册")
    user = crud.create_user(db, user_in)
    return user


@auth_router.get("/me", response_model=schemas.UserOut)
def read_current_user(current_user: models.User = Depends(get_current_user)):
    return current_user


# ---------- Department ----------
dept_router = APIRouter(prefix="/departments", tags=["学院"])


@dept_router.post("/", response_model=schemas.DepartmentOut)
def create_department(
    dept_in: schemas.DepartmentCreate,
    db: Session = Depends(get_db),
    _: models.User = Depends(get_admin_user),
):
    return crud.create_department(db, dept_in)


@dept_router.delete("/{dept_id}", status_code=204)
def delete_department(
    dept_id: int,
    db: Session = Depends(get_db),
    _: models.User = Depends(get_admin_user),
):
    try:
        crud.delete_department(db, dept_id)
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    return


# ---------- Major ----------
major_router = APIRouter(prefix="/majors", tags=["专业"])


@major_router.post("/", response_model=schemas.MajorOut)
def create_major(
    major_in: schemas.MajorCreate,
    db: Session = Depends(get_db),
    _: models.User = Depends(get_admin_user),
):
    return crud.create_major(db, major_in)


@major_router.delete("/{major_id}", status_code=204)
def delete_major(
    major_id: int,
    db: Session = Depends(get_db),
    _: models.User = Depends(get_admin_user),
):
    try:
        crud.delete_major(db, major_id)
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    return


# ---------- Class ----------
class_router = APIRouter(prefix="/classes", tags=["班级"])


@class_router.post("/", response_model=schemas.ClassOut)
def create_class(
    class_in: schemas.ClassCreate,
    db: Session = Depends(get_db),
    _: models.User = Depends(get_admin_user),
):
    return crud.create_class(db, class_in)


# ---------- Student ----------
student_router = APIRouter(prefix="/students", tags=["学生"])


@student_router.post("/", response_model=schemas.StudentOut)
def create_student(
    student_in: schemas.StudentCreate,
    db: Session = Depends(get_db),
    _: models.User = Depends(require_role(models.UserRole.ADMIN, models.UserRole.TEACHER)),
):
    # 简单校验学号唯一性
    existing = db.query(models.Student).filter(models.Student.student_id == student_in.student_id).first()
    if existing:
        raise HTTPException(status_code=400, detail="学号已存在")
    return crud.create_student(db, student_in)


@student_router.get("/", response_model=List[schemas.StudentOut])
def list_students(
    skip: int = 0,
    limit: int = 100,
    student_id: Optional[str] = None,
    fullname: Optional[str] = None,
    class_id: Optional[int] = None,
    db: Session = Depends(get_db),
    _: models.User = Depends(require_role(models.UserRole.ADMIN, models.UserRole.TEACHER)),
):
    return crud.get_students(db, skip=skip, limit=limit, student_id=student_id, fullname=fullname, class_id=class_id)


@student_router.put("/{student_id}", response_model=schemas.StudentOut)
def update_student(
    student_id: int,
    student_in: schemas.StudentUpdate,
    db: Session = Depends(get_db),
    _: models.User = Depends(require_role(models.UserRole.ADMIN, models.UserRole.TEACHER)),
):
    updated = crud.update_student(db, student_id, student_in)
    if not updated:
        raise HTTPException(status_code=404, detail="学生不存在")
    return updated


@student_router.delete("/{student_id}", status_code=204)
def soft_delete_student(
    student_id: int,
    db: Session = Depends(get_db),
    _: models.User = Depends(get_admin_user),
):
    success = crud.soft_delete_student(db, student_id)
    if not success:
        raise HTTPException(status_code=404, detail="学生不存在")
    return


# ---------- Course ----------
course_router = APIRouter(prefix="/courses", tags=["课程"])


@course_router.post("/", response_model=schemas.CourseOut)
def create_course(
    course_in: schemas.CourseCreate,
    db: Session = Depends(get_db),
    _: models.User = Depends(get_admin_user),
):
    return crud.create_course(db, course_in)


@course_router.get("/", response_model=List[schemas.CourseOut])
def list_courses(
    semester: Optional[str] = None,
    db: Session = Depends(get_db),
    _: models.User = Depends(get_current_user),
):
    query = db.query(models.Course)
    if semester:
        query = query.filter(models.Course.semester == semester)
    return query.all()


# ---------- Enrollment ----------
enroll_router = APIRouter(prefix="/enrollments", tags=["选课"])


@enroll_router.post("/{course_id}", response_model=schemas.EnrollmentOut)
def enroll(
    course_id: int,
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_student_user),
):
    # 确保学生 profile 存在
    student = db.query(models.Student).filter(models.Student.user_id == current_user.id).first()
    if not student:
        raise HTTPException(status_code=400, detail="未找到关联的学生档案")
    try:
        enrollment = crud.enroll_student(db, student.id, course_id)
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    return enrollment


@enroll_router.delete("/{course_id}", status_code=204)
def drop(
    course_id: int,
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_student_user),
):
    student = db.query(models.Student).filter(models.Student.user_id == current_user.id).first()
    if not student:
        raise HTTPException(status_code=400, detail="未找到关联的学生档案")
    success = crud.drop_course(db, student.id, course_id)
    if not success:
        raise HTTPException(status_code=404, detail="未找到有效的选课记录")
    return


# ---------- Grade ----------
grade_router = APIRouter(prefix="/grades", tags=["成绩"])


@grade_router.put("/{course_id}/students/{student_id}", response_model=schemas.GradeOut)
def upsert_grade(
    course_id: int,
    student_id: int,
    grade_in: schemas.GradeInput,
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_teacher_user),
):
    # 简单验证教师是否教授该课程
    course = crud.get_course(db, course_id)
    if not course:
        raise HTTPException(status_code=404, detail="课程不存在")
    # 实际需检查教师关联，此处简化：仅管理员和任课教师可操作
    if current_user.role == models.UserRole.TEACHER:
        teacher = db.query(models.TeacherProfile).filter(models.TeacherProfile.user_id == current_user.id).first()
        if not teacher or course.teacher_id != teacher.id:
            raise HTTPException(status_code=403, detail="无权操作该课程成绩")
    try:
        grade = crud.upsert_grade(db, course_id, student_id, grade_in.score, grade_in.grade_letter)
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    return grade


@grade_router.post("/{course_id}/submit", response_model=List[schemas.GradeOut])
def submit_grades(
    course_id: int,
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_teacher_user),
):
    try:
        grades = crud.submit_grades(db, course_id, current_user.id)
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    return grades


@grade_router.get("/my-grades", response_model=List[schemas.GradeOut])
def get_my_grades(
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_student_user),
):
    student = db.query(models.Student).filter(models.Student.user_id == current_user.id).first()
    if not student:
        raise HTTPException(status_code=400, detail="未找到关联的学生档案")
    grades = db.query(models.Grade).filter(models.Grade.student_id == student.id).all()
    return grades


# ---------- Status Change ----------
status_router = APIRouter(prefix="/status-changes", tags=["学籍异动"])


@status_router.post("/", response_model=schemas.StatusChangeOut)
def request_status_change(
    change_in: schemas.StatusChangeRequest,
    db: Session = Depends(get_db),
    _: models.User = Depends(require_role(models.UserRole.ADMIN, models.UserRole.TEACHER)),
):
    try:
        change = crud.apply_status_change(db, change_in)
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    return change


@status_router.put("/{change_id}/approve", response_model=schemas.StatusChangeOut)
def approve_status_change(
    change_id: int,
    approved: bool = Query(..., description="是否批准"),
    reject_reason: Optional[str] = None,
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_admin_user),
):
    try:
        change = crud.approve_status_change(db, change_id, current_user.id, approved, reject_reason)
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    return change


# ---------- Statistics ----------
stat_router = APIRouter(prefix="/statistics", tags=["统计"])


@stat_router.get("/gender", response_model=List[schemas.StatCount])
def gender_stat(db: Session = Depends(get_db), _: models.User = Depends(get_current_user)):
    return crud.count_students_by_gender(db)


@stat_router.get("/status-changes", response_model=List[schemas.StatCount])
def status_change_stat(
    status_filter: Optional[str] = Query(None, alias="status"),
    db: Session = Depends(get_db),
    _: models.User = Depends(get_current_user),
):
    return crud.count_status_changes(db, status_filter)


# 组装路由到主router
router.include_router(auth_router, prefix="/auth")
router.include_router(dept_router)
router.include_router(major_router)
router.include_router(class_router)
router.include_router(student_router)
router.include_router(course_router)
router.include_router(enroll_router)
router.include_router(grade_router)
router.include_router(status_router)
router.include_router(stat_router)
```