from flask import Blueprint, abort, render_template, send_from_directory
from flask_login import current_user, login_required

from app.models import Attendance, ClassMaterial, Enrollment
from app.utils import upload_folder

bp = Blueprint("student", __name__, url_prefix="/student")


@bp.before_request
@login_required
def require_student():
    if not current_user.is_student:
        abort(403)


@bp.route("/")
def dashboard():
    enrollments = Enrollment.query.filter_by(student_id=current_user.id).all()
    records = (
        Attendance.query.filter_by(student_id=current_user.id)
        .order_by(Attendance.attendance_date.desc())
        .limit(20)
        .all()
    )
    present = sum(1 for r in records if r.status == "present")
    absent = sum(1 for r in records if r.status == "absent")
    late = sum(1 for r in records if r.status == "late")
    return render_template(
        "student/dashboard.html",
        enrollments=enrollments,
        records=records,
        present=present,
        absent=absent,
        late=late,
    )


@bp.route("/profile")
def profile():
    return render_template("student/profile.html", student=current_user)


@bp.route("/attendance")
def view_attendance():
    records = (
        Attendance.query.filter_by(student_id=current_user.id)
        .order_by(Attendance.attendance_date.desc())
        .all()
    )
    return render_template("student/view_attendance.html", records=records)


@bp.route("/materials")
def materials():
    class_ids = [e.class_id for e in Enrollment.query.filter_by(student_id=current_user.id).all()]
    items = (
        ClassMaterial.query.filter(ClassMaterial.class_id.in_(class_ids))
        .order_by(ClassMaterial.created_at.desc())
        .all()
        if class_ids
        else []
    )
    return render_template("student/materials.html", materials=items)


@bp.route("/materials/<int:material_id>/download")
def download_material(material_id):
    m = ClassMaterial.query.get_or_404(material_id)
    enrolled = Enrollment.query.filter_by(
        student_id=current_user.id, class_id=m.class_id
    ).first()
    if not enrolled:
        abort(403)
    return send_from_directory(
        upload_folder(),
        m.stored_filename,
        as_attachment=True,
        download_name=m.original_filename,
    )
