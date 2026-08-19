from typing import List

from fastapi import FastAPI, Depends, HTTPException
from pydantic import BaseModel, ConfigDict, Field

from sqlalchemy import (
    create_engine,
    Column,
    Integer,
    String,
    ForeignKey
)

from sqlalchemy.orm import (
    declarative_base,
    sessionmaker,
    relationship,
    Session
)



DATABASE_URL = "sqlite:///./classroom.db"

engine = create_engine(
    DATABASE_URL,
    connect_args={"check_same_thread": False}
)

SessionLocal = sessionmaker(
    autocommit=False,
    autoflush=False,
    bind=engine
)

Base = declarative_base()



class Classroom(Base):
    __tablename__ = "classrooms"

    id = Column(
        Integer,
        primary_key=True,
        index=True
    )

    class_name = Column(
        String(100),
        nullable=False
    )

    status = Column(
        String(20),
        nullable=False
    )

    capacity = Column(
        Integer,
        nullable=False
    )

    students = relationship(
        "Student",
        back_populates="classroom"
    )


class Student(Base):
    __tablename__ = "students"

    id = Column(
        Integer,
        primary_key=True,
        index=True
    )

    student_code = Column(
        String(20),
        nullable=False
    )

    full_name = Column(
        String(100),
        nullable=False
    )

    classroom_id = Column(
        Integer,
        ForeignKey("classrooms.id"),
        nullable=False
    )

    classroom = relationship(
        "Classroom",
        back_populates="students"
    )


Base.metadata.create_all(bind=engine)

class ClassroomCreate(BaseModel):
    class_name: str
    status: str
    capacity: int


class StudentCreate(BaseModel):
    student_code: str
    full_name: str
    classroom_id: int


class TransferClassRequest(BaseModel):
    new_classroom_id: int


class StudentResponse(BaseModel):
    id: int
    student_code: str
    full_name: str
    classroom_id: int

    model_config = ConfigDict(
        from_attributes=True
    )


class ClassroomDetailResponse(BaseModel):
    id: int
    class_name: str
    status: str
    capacity: int

    students: List[StudentResponse] = Field(
        default_factory=list
    )

    model_config = ConfigDict(
        from_attributes=True
    )

app = FastAPI(
    title="Classroom Student API",
    description="API quản lý lớp học và sinh viên",
    version="1.0.0"
)


def get_db():
    db = SessionLocal()

    try:
        yield db
    finally:
        db.close()


@app.post(
    "/classrooms",
    status_code=201
)
def create_classroom(
    data: ClassroomCreate,
    db: Session = Depends(get_db)
):

    # Kiểm tra capacity
    if data.capacity <= 0:
        raise HTTPException(
            status_code=400,
            detail="Sức chứa lớp học phải lớn hơn 0"
        )

    # Kiểm tra status
    if data.status not in ["OPEN", "CLOSED"]:
        raise HTTPException(
            status_code=400,
            detail="Trạng thái lớp học không hợp lệ"
        )

    classroom = Classroom(
        class_name=data.class_name,
        status=data.status,
        capacity=data.capacity
    )

    db.add(classroom)
    db.commit()
    db.refresh(classroom)

    return classroom



@app.get("/classrooms")
def get_classrooms(
    db: Session = Depends(get_db)
):

    classrooms = (
        db.query(Classroom)
        .order_by(Classroom.id)
        .all()
    )

    return classrooms


@app.post(
    "/students",
    response_model=StudentResponse,
    status_code=201
)
def create_student(
    data: StudentCreate,
    db: Session = Depends(get_db)
):

    classroom = (
        db.query(Classroom)
        .filter(
            Classroom.id == data.classroom_id
        )
        .first()
    )


    if classroom is None:
        raise HTTPException(
            status_code=404,
            detail="Lớp học không tồn tại"
        )

    if classroom.status != "OPEN":
        raise HTTPException(
            status_code=400,
            detail="Lớp học đã đóng"
        )


    current_count = (
        db.query(Student)
        .filter(
            Student.classroom_id == data.classroom_id
        )
        .count()
    )


    if current_count >= classroom.capacity:
        raise HTTPException(
            status_code=400,
            detail="Lớp học đã đủ sinh viên"
        )


    student = Student(
        student_code=data.student_code,
        full_name=data.full_name,
        classroom_id=data.classroom_id
    )

    db.add(student)
    db.commit()
    db.refresh(student)

    return student



@app.get(
    "/students",
    response_model=List[StudentResponse]
)
def get_students(
    db: Session = Depends(get_db)
):

    students = (
        db.query(Student)
        .order_by(Student.id)
        .all()
    )

    return students



@app.get(
    "/students/{student_id}",
    response_model=StudentResponse
)
def get_student(
    student_id: int,
    db: Session = Depends(get_db)
):

    student = (
        db.query(Student)
        .filter(
            Student.id == student_id
        )
        .first()
    )

    if student is None:
        raise HTTPException(
            status_code=404,
            detail="Sinh viên không tồn tại"
        )

    return student


@app.get(
    "/classrooms/{classroom_id}",
    response_model=ClassroomDetailResponse
)
def get_classroom_detail(
    classroom_id: int,
    db: Session = Depends(get_db)
):

    classroom = (
        db.query(Classroom)
        .filter(
            Classroom.id == classroom_id
        )
        .first()
    )

    if classroom is None:
        raise HTTPException(
            status_code=404,
            detail="Lớp học không tồn tại"
        )


    students = (
        db.query(Student)
        .filter(
            Student.classroom_id == classroom_id
        )
        .order_by(Student.id)
        .all()
    )


    return {
        "id": classroom.id,
        "class_name": classroom.class_name,
        "status": classroom.status,
        "capacity": classroom.capacity,
        "students": students
    }

@app.put(
    "/students/{student_id}/transfer",
    response_model=StudentResponse
)
def transfer_student(
    student_id: int,
    data: TransferClassRequest,
    db: Session = Depends(get_db)
):
    student = (
        db.query(Student)
        .filter(
            Student.id == student_id
        )
        .first()
    )

    if student is None:
        raise HTTPException(
            status_code=404,
            detail="Sinh viên không tồn tại"
        )


    target_classroom = (
        db.query(Classroom)
        .filter(
            Classroom.id == data.new_classroom_id
        )
        .first()
    )


    if target_classroom is None:
        raise HTTPException(
            status_code=404,
            detail="Lớp học đích không tồn tại"
        )


    if target_classroom.status == "CLOSED":
        raise HTTPException(
            status_code=400,
            detail="Lớp học đích đã đóng"
        )

    current_count = (
        db.query(Student)
        .filter(
            Student.classroom_id == data.new_classroom_id
        )
        .count()
    )


    if current_count >= target_classroom.capacity:
        raise HTTPException(
            status_code=400,
            detail="Lớp học đích đã đủ sinh viên"
        )
    student.classroom_id = data.new_classroom_id

    db.commit()

    db.refresh(student)

    return student

@app.delete(
    "/students/{student_id}"
)
def delete_student(
    student_id: int,
    db: Session = Depends(get_db)
):

    student = (
        db.query(Student)
        .filter(
            Student.id == student_id
        )
        .first()
    )

    if student is None:
        raise HTTPException(
            status_code=404,
            detail="Sinh viên không tồn tại"
        )

    db.delete(student)
    db.commit()

    return {
        "message": "Xóa sinh viên thành công"
    }