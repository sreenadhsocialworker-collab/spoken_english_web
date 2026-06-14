from datetime import date

from flask import (
    Blueprint,
    abort,
    flash,
    redirect,
    render_template,
    request,
    send_from_directory,
    url_for,
)
from flask_login import current_user, login_required

from app import db
from app.models import Attendance, ClassMaterial, ClassRoom, Enrollment, User
from app.utils import (
    allowed_file,
    attendance_csv,
    delete_material_file,
    delete_teacher_account,
    parse_date,
    query_attendance,
    save_upload,
    upload_folder,
)

bp = Blueprint("manager", __name__, url_prefix="/manager")


@bp.before_request
@login_required
def require_manager():
    if not current_user.is_manager:
        abort(403)


@bp.route("/")
def dashboard():
    today = date.today()
    return render_template(
        "manager/dashboard.html",
        teacher_count=User.query.filter_by(role="teacher").count(),
        student_count=User.query.filter_by(role="student").count(),
        class_count=ClassRoom.query.count(),
        present_today=Attendance.query.filter_by(
            attendance_date=today, status="present"
        ).count(),
        classes=ClassRoom.query.order_by(ClassRoom.name).limit(5).all(),
        today=today,
    )


@bp.route("/teachers")
def teachers():
    return render_template(
        "manager/teachers.html",
        teachers=User.query.filter_by(role="teacher").order_by(User.name).all(),
    )


@bp.route("/teachers/add", methods=["GET", "POST"])
def add_teacher():
    if request.method == "POST":
        email = request.form.get("email", "").strip().lower()
        if User.query.filter_by(email=email).first():
            flash("Email already exists.", "danger")
        else:
            t = User(
                name=request.form.get("name", "").strip(),
                email=email,
                phone=request.form.get("phone", "").strip(),
                role="teacher",
            )
            t.set_password(request.form.get("password") or "teacher123")
            db.session.add(t)
            db.session.commit()
            flash("Teacher added.", "success")
            return redirect(url_for("manager.teachers"))
    return render_template("manager/teacher_form.html")


@bp.route("/teachers/<int:teacher_id>/delete", methods=["POST"])
def delete_teacher(teacher_id):
    reassign_id = request.form.get("reassign_teacher_id", type=int)
    ok, msg = delete_teacher_account(teacher_id, reassign_teacher_id=reassign_id)
    flash(msg, "success" if ok else "danger")
    return redirect(url_for("manager.teachers"))


@bp.route("/classes")
def classes():
    return render_template(
        "manager/classes.html",
        classes=ClassRoom.query.order_by(ClassRoom.name).all(),
        teachers=User.query.filter_by(role="teacher").order_by(User.name).all(),
    )


@bp.route("/classes/add", methods=["POST"])
def add_class():
    name = request.form.get("name", "").strip()
    teacher_id = request.form.get("teacher_id", type=int)
    if not name or not teacher_id:
        flash("Class name and teacher are required.", "danger")
    else:
        db.session.add(
            ClassRoom(
                name=name,
                schedule=request.form.get("schedule", "").strip(),
                description=request.form.get("description", "").strip(),
                teacher_id=teacher_id,
            )
        )
        db.session.commit()
        flash("Class created.", "success")
    return redirect(url_for("manager.classes"))


@bp.route("/classes/<int:class_id>/assign", methods=["GET", "POST"])
def assign_class(class_id):
    class_room = ClassRoom.query.get_or_404(class_id)
    teachers = User.query.filter_by(role="teacher").order_by(User.name).all()
    students = User.query.filter_by(role="student").order_by(User.name).all()
    enrolled_ids = {e.student_id for e in class_room.enrollments}
    available_students = [s for s in students if s.id not in enrolled_ids]

    if request.method == "POST":
        action = request.form.get("action")
        if action == "teacher":
            tid = request.form.get("teacher_id", type=int)
            t = User.query.filter_by(id=tid, role="teacher").first()
            if t:
                class_room.teacher_id = t.id
                db.session.commit()
                flash("Teacher assigned to class.", "success")
            else:
                flash("Please select a valid teacher.", "danger")
        elif action == "enroll":
            sid = request.form.get("student_id", type=int)
            if not available_students:
                flash("No students available to enroll.", "warning")
            elif not sid:
                flash("Please select a student.", "warning")
            elif sid in enrolled_ids:
                flash("Student already in this class.", "warning")
            else:
                db.session.add(Enrollment(student_id=sid, class_id=class_room.id))
                db.session.commit()
                flash("Student enrolled.", "success")
        elif action == "unenroll":
            sid = request.form.get("student_id", type=int)
            Enrollment.query.filter_by(student_id=sid, class_id=class_room.id).delete()
            db.session.commit()
            flash("Student removed from class.", "success")
        return redirect(url_for("manager.assign_class", class_id=class_id))

    return render_template(
        "manager/assign_class.html",
        class_room=class_room,
        teachers=teachers,
        available_students=available_students,
        enrollments=class_room.enrollments,
    )


@bp.route("/classes/<int:class_id>/delete", methods=["POST"])
def delete_class(class_id):
    class_room = ClassRoom.query.get_or_404(class_id)
    for m in class_room.materials:
        delete_material_file(m)
    db.session.delete(class_room)
    db.session.commit()
    flash("Class deleted.", "success")
    return redirect(url_for("manager.classes"))


@bp.route("/attendance")
def view_attendance():
    class_id = request.args.get("class_id", type=int)
    from_date = parse_date(request.args.get("from"))
    to_date = parse_date(request.args.get("to"))
    records = query_attendance(class_id=class_id, from_date=from_date, to_date=to_date)
    return render_template(
        "manager/view_attendance.html",
        records=records,
        classes=ClassRoom.query.order_by(ClassRoom.name).all(),
        class_id=class_id,
        from_date=request.args.get("from", ""),
        to_date=request.args.get("to", ""),
    )


@bp.route("/attendance/download")
def download_attendance():
    class_id = request.args.get("class_id", type=int)
    from_date = parse_date(request.args.get("from"))
    to_date = parse_date(request.args.get("to"))
    records = query_attendance(class_id=class_id, from_date=from_date, to_date=to_date)
    return attendance_csv(records)


@bp.route("/classes/<int:class_id>/work", methods=["GET", "POST"])
@bp.route("/classes/<int:class_id>/materials", methods=["GET", "POST"])
def class_materials(class_id):
    class_room = ClassRoom.query.get_or_404(class_id)
    if request.method == "POST":
        title = request.form.get("title", "").strip()
        file = request.files.get("file")
        if not title or not file or not file.filename:
            flash("Title and file are required.", "danger")
        elif not allowed_file(file.filename):
            flash("File type not allowed.", "danger")
        else:
            original, stored = save_upload(file)
            db.session.add(
                ClassMaterial(
                    class_id=class_room.id,
                    title=title,
                    original_filename=original,
                    stored_filename=stored,
                    uploaded_by_id=current_user.id,
                )
            )
            db.session.commit()
            flash("Material uploaded.", "success")
        return redirect(url_for("manager.class_materials", class_id=class_id))

    return render_template(
        "manager/materials.html",
        class_room=class_room,
        materials=ClassMaterial.query.filter_by(class_id=class_id)
        .order_by(ClassMaterial.created_at.desc())
        .all(),
    )


@bp.route("/materials/<int:material_id>/download")
def download_material(material_id):
    m = ClassMaterial.query.get_or_404(material_id)
    return send_from_directory(
        upload_folder(),
        m.stored_filename,
        as_attachment=True,
        download_name=m.original_filename,
    )


@bp.route("/materials/<int:material_id>/delete", methods=["POST"])
def delete_material(material_id):
    m = ClassMaterial.query.get_or_404(material_id)
    class_id = m.class_id
    delete_material_file(m)
    db.session.delete(m)
    db.session.commit()
    flash("Material deleted.", "success")
    return redirect(url_for("manager.class_materials", class_id=class_id))


@bp.route("/students")
def students():
    return render_template(
        "manager/students.html",
        students=User.query.filter_by(role="student").order_by(User.name).all(),
    )
