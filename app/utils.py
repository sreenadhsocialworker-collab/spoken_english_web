import csv
import io
import uuid
from datetime import date
from pathlib import Path

from flask import Response, current_app
from werkzeug.utils import secure_filename

from app import db
from app.models import Attendance, ClassMaterial, ClassRoom, Enrollment, User

ALLOWED_EXTENSIONS = {"pdf", "doc", "docx", "ppt", "pptx", "xls", "xlsx", "txt", "png", "jpg", "jpeg", "zip"}


def allowed_file(filename):
    return "." in filename and filename.rsplit(".", 1)[1].lower() in ALLOWED_EXTENSIONS


def upload_folder():
    folder = Path(current_app.config["UPLOAD_FOLDER"])
    folder.mkdir(parents=True, exist_ok=True)
    return folder


def save_upload(file_storage):
    original = secure_filename(file_storage.filename or "file")
    ext = original.rsplit(".", 1)[-1].lower() if "." in original else "bin"
    stored = f"{uuid.uuid4().hex}.{ext}"
    path = upload_folder() / stored
    file_storage.save(path)
    return original, stored


def delete_material_file(material):
    path = upload_folder() / material.stored_filename
    if path.exists():
        path.unlink()


def query_attendance(class_id=None, teacher_id=None, student_id=None, from_date=None, to_date=None):
    q = Attendance.query.join(ClassRoom).join(User, Attendance.student_id == User.id)
    if class_id:
        q = q.filter(Attendance.class_id == class_id)
    if teacher_id:
        q = q.filter(ClassRoom.teacher_id == teacher_id)
    if student_id:
        q = q.filter(Attendance.student_id == student_id)
    if from_date:
        q = q.filter(Attendance.attendance_date >= from_date)
    if to_date:
        q = q.filter(Attendance.attendance_date <= to_date)
    return q.order_by(Attendance.attendance_date.desc(), User.name).all()


def attendance_csv(records):
    output = io.StringIO()
    writer = csv.writer(output)
    writer.writerow(["Date", "Class", "Student", "Email", "Status", "Notes", "Marked by"])
    for r in records:
        writer.writerow(
            [
                r.attendance_date.isoformat(),
                r.class_room.name,
                r.student.name,
                r.student.email,
                r.status,
                r.notes or "",
                r.marked_by.name if r.marked_by else "",
            ]
        )
    return Response(
        output.getvalue(),
        mimetype="text/csv",
        headers={"Content-Disposition": "attachment; filename=attendance.csv"},
    )


def parse_date(value, default=None):
    if not value:
        return default
    try:
        return date.fromisoformat(value)
    except ValueError:
        return default


def delete_teacher_account(teacher_id, reassign_teacher_id=None):
    teacher = User.query.filter_by(id=teacher_id, role="teacher").first()
    if not teacher:
        return False, "Teacher not found."

    classes = ClassRoom.query.filter_by(teacher_id=teacher.id).all()
    if classes and not reassign_teacher_id:
        return False, "This teacher has classes. Reassign them to another teacher first."

    if reassign_teacher_id:
        other = User.query.filter_by(id=reassign_teacher_id, role="teacher").first()
        if not other or other.id == teacher.id:
            return False, "Invalid teacher for reassignment."
        for c in classes:
            c.teacher_id = other.id

    ClassMaterial.query.filter_by(uploaded_by_id=teacher.id).update(
        {"uploaded_by_id": reassign_teacher_id}, synchronize_session=False
    )
    db.session.delete(teacher)
    db.session.commit()
    return True, "Teacher deleted."
