from datetime import date, datetime

from flask_login import UserMixin
from werkzeug.security import check_password_hash, generate_password_hash

from app import db


class User(UserMixin, db.Model):
    __tablename__ = "users"

    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(120), nullable=False)
    email = db.Column(db.String(120), unique=True, nullable=False, index=True)
    phone = db.Column(db.String(20))
    role = db.Column(db.String(20), nullable=False)  # manager | teacher | student
    password_hash = db.Column(db.String(255), nullable=False)
    parent_name = db.Column(db.String(120))
    parent_phone = db.Column(db.String(20))
    address = db.Column(db.Text)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

    classes_taught = db.relationship("ClassRoom", back_populates="teacher")
    enrollments = db.relationship("Enrollment", back_populates="student")
    attendance_records = db.relationship(
        "Attendance",
        back_populates="student",
        foreign_keys="Attendance.student_id",
    )

    def set_password(self, password):
        self.password_hash = generate_password_hash(password)

    def check_password(self, password):
        return check_password_hash(self.password_hash, password)

    @property
    def is_manager(self):
        return self.role == "manager"

    @property
    def is_teacher(self):
        return self.role == "teacher"

    @property
    def is_student(self):
        return self.role == "student"


class ClassRoom(db.Model):
    __tablename__ = "classes"

    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(120), nullable=False)
    schedule = db.Column(db.String(120))
    description = db.Column(db.Text)
    teacher_id = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=False)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

    teacher = db.relationship("User", back_populates="classes_taught")
    enrollments = db.relationship("Enrollment", back_populates="class_room", cascade="all, delete-orphan")
    attendance_records = db.relationship("Attendance", back_populates="class_room")
    materials = db.relationship("ClassMaterial", back_populates="class_room", cascade="all, delete-orphan")


class ClassMaterial(db.Model):
    __tablename__ = "class_materials"

    id = db.Column(db.Integer, primary_key=True)
    class_id = db.Column(db.Integer, db.ForeignKey("classes.id"), nullable=False)
    title = db.Column(db.String(200), nullable=False)
    original_filename = db.Column(db.String(255), nullable=False)
    stored_filename = db.Column(db.String(255), nullable=False)
    uploaded_by_id = db.Column(db.Integer, db.ForeignKey("users.id"))
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

    class_room = db.relationship("ClassRoom", back_populates="materials")
    uploaded_by = db.relationship("User", foreign_keys=[uploaded_by_id])


class Enrollment(db.Model):
    __tablename__ = "enrollments"

    id = db.Column(db.Integer, primary_key=True)
    student_id = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=False)
    class_id = db.Column(db.Integer, db.ForeignKey("classes.id"), nullable=False)
    enrolled_at = db.Column(db.DateTime, default=datetime.utcnow)

    student = db.relationship("User", back_populates="enrollments")
    class_room = db.relationship("ClassRoom", back_populates="enrollments")

    __table_args__ = (db.UniqueConstraint("student_id", "class_id", name="uq_student_class"),)


class Attendance(db.Model):
    __tablename__ = "attendance"

    id = db.Column(db.Integer, primary_key=True)
    student_id = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=False)
    class_id = db.Column(db.Integer, db.ForeignKey("classes.id"), nullable=False)
    attendance_date = db.Column(db.Date, nullable=False, default=date.today)
    status = db.Column(db.String(20), nullable=False)  # present | absent | late
    notes = db.Column(db.String(255))
    marked_by_id = db.Column(db.Integer, db.ForeignKey("users.id"))
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

    student = db.relationship("User", back_populates="attendance_records", foreign_keys=[student_id])
    class_room = db.relationship("ClassRoom", back_populates="attendance_records")
    marked_by = db.relationship("User", foreign_keys=[marked_by_id])

    __table_args__ = (
        db.UniqueConstraint("student_id", "class_id", "attendance_date", name="uq_attendance_day"),
    )
