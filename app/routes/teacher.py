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
    parse_date,
    query_attendance,
    save_upload,
    upload_folder,
)

bp = Blueprint("teacher", __name__, url_prefix="/teacher")


def teacher_required():
    if not current_user.is_authenticated or not current_user.is_teacher:
        abort(403)


def _student_in_my_classes(student_id):
    return (
        Enrollment.query.join(ClassRoom)
        .filter(
            Enrollment.student_id == student_id,
            ClassRoom.teacher_id == current_user.id,
        )
        .first()
        is not None
    )


def _my_class(class_id):
    return ClassRoom.query.filter_by(id=class_id, teacher_id=current_user.id).first_or_404()


@bp.before_request
@login_required
def require_teacher():
    teacher_required()


@bp.route("/")
def dashboard():
    classes = ClassRoom.query.filter_by(teacher_id=current_user.id).all()
    student_count = (
        Enrollment.query.join(ClassRoom)
        .filter(ClassRoom.teacher_id == current_user.id)
        .count()
    )
    today = date.today()
    present_today = (
        Attendance.query.join(ClassRoom)
        .filter(
            ClassRoom.teacher_id == current_user.id,
            Attendance.attendance_date == today,
            Attendance.status == "present",
        )
        .count()
    )
    return render_template(
        "teacher/dashboard.html",
        classes=classes,
        student_count=student_count,
        present_today=present_today,
        today=today,
    )


@bp.route("/students")
def students():
    enrollments = (
        Enrollment.query.join(ClassRoom)
        .join(User, Enrollment.student_id == User.id)
        .filter(ClassRoom.teacher_id == current_user.id)
        .order_by(User.name)
        .all()
    )
    seen = set()
    students_list = []
    for en in enrollments:
        if en.student_id not in seen:
            seen.add(en.student_id)
            students_list.append(en.student)
    return render_template("teacher/students.html", students=students_list)


@bp.route("/students/add", methods=["GET", "POST"])
def add_student():
    classes = ClassRoom.query.filter_by(teacher_id=current_user.id).all()
    if not classes:
        flash("Create a class first before adding students.", "warning")
        return redirect(url_for("teacher.classes"))

    if request.method == "POST":
        email = request.form.get("email", "").strip().lower()
        if User.query.filter_by(email=email).first():
            flash("A user with this email already exists.", "danger")
            return render_template("teacher/student_form.html", classes=classes)

        student = User(
            name=request.form.get("name", "").strip(),
            email=email,
            phone=request.form.get("phone", "").strip(),
            parent_name=request.form.get("parent_name", "").strip(),
            parent_phone=request.form.get("parent_phone", "").strip(),
            address=request.form.get("address", "").strip(),
            role="student",
        )
        student.set_password(request.form.get("password") or "student123")
        db.session.add(student)
        db.session.flush()

        class_id = int(request.form.get("class_id"))
        class_room = ClassRoom.query.filter_by(id=class_id, teacher_id=current_user.id).first_or_404()
        db.session.add(Enrollment(student_id=student.id, class_id=class_room.id))
        db.session.commit()
        flash("Student added successfully.", "success")
        return redirect(url_for("teacher.students"))

    return render_template("teacher/student_form.html", classes=classes)


@bp.route("/students/<int:student_id>")
def student_detail(student_id):
    student = User.query.filter_by(id=student_id, role="student").first_or_404()
    enrollments = (
        Enrollment.query.join(ClassRoom)
        .filter(
            Enrollment.student_id == student.id,
            ClassRoom.teacher_id == current_user.id,
        )
        .all()
    )
    if not enrollments:
        abort(404)

    records = (
        Attendance.query.filter_by(student_id=student.id)
        .order_by(Attendance.attendance_date.desc())
        .limit(30)
        .all()
    )
    return render_template(
        "teacher/student_detail.html",
        student=student,
        enrollments=enrollments,
        records=records,
    )


@bp.route("/students/<int:student_id>/delete", methods=["POST"])
def delete_student(student_id):
    student = User.query.filter_by(id=student_id, role="student").first_or_404()
    if not _student_in_my_classes(student_id):
        abort(404)

    name = student.name
    Attendance.query.filter_by(student_id=student.id).delete()
    Enrollment.query.filter_by(student_id=student.id).delete()
    db.session.delete(student)
    db.session.commit()
    flash(f"Student {name} has been deleted.", "success")
    return redirect(url_for("teacher.students"))


@bp.route("/teachers")
def teachers():
    teachers_list = User.query.filter_by(role="teacher").order_by(User.name).all()
    return render_template("teacher/teachers.html", teachers=teachers_list)


@bp.route("/teachers/add", methods=["GET", "POST"])
def add_teacher():
    if request.method == "POST":
        email = request.form.get("email", "").strip().lower()
        if User.query.filter_by(email=email).first():
            flash("A user with this email already exists.", "danger")
            return render_template("teacher/teacher_form.html")

        teacher = User(
            name=request.form.get("name", "").strip(),
            email=email,
            phone=request.form.get("phone", "").strip(),
            role="teacher",
        )
        teacher.set_password(request.form.get("password") or "teacher123")
        db.session.add(teacher)
        db.session.commit()
        flash("Teacher added successfully.", "success")
        return redirect(url_for("teacher.teachers"))

    return render_template("teacher/teacher_form.html")


@bp.route("/classes", methods=["GET", "POST"])
def classes():
    if request.method == "POST":
        name = request.form.get("name", "").strip()
        if not name:
            flash("Class name is required.", "danger")
        else:
            class_room = ClassRoom(
                name=name,
                schedule=request.form.get("schedule", "").strip(),
                description=request.form.get("description", "").strip(),
                teacher_id=current_user.id,
            )
            db.session.add(class_room)
            db.session.commit()
            flash("Class created.", "success")
        return redirect(url_for("teacher.classes"))

    classes_list = ClassRoom.query.filter_by(teacher_id=current_user.id).all()
    return render_template("teacher/classes.html", classes=classes_list)


@bp.route("/classes/<int:class_id>/assign", methods=["GET", "POST"])
def assign_class(class_id):
    class_room = _my_class(class_id)
    students = User.query.filter_by(role="student").order_by(User.name).all()
    enrolled_ids = {e.student_id for e in class_room.enrollments}
    available_students = [s for s in students if s.id not in enrolled_ids]

    if request.method == "POST":
        sid = request.form.get("student_id", type=int)
        action = request.form.get("action")
        if action == "enroll":
            if not available_students:
                flash("No students available. Add a student first.", "warning")
            elif not sid:
                flash("Please select a student.", "warning")
            elif sid in enrolled_ids:
                flash("Student is already in this class.", "warning")
            else:
                db.session.add(Enrollment(student_id=sid, class_id=class_room.id))
                db.session.commit()
                flash("Student assigned to class.", "success")
        elif action == "unenroll" and sid:
            Enrollment.query.filter_by(student_id=sid, class_id=class_room.id).delete()
            db.session.commit()
            flash("Student removed from class.", "success")
        return redirect(url_for("teacher.assign_class", class_id=class_id))

    return render_template(
        "teacher/assign_class.html",
        class_room=class_room,
        available_students=available_students,
        enrollments=class_room.enrollments,
    )


@bp.route("/attendance")
def attendance_hub():
    classes = ClassRoom.query.filter_by(teacher_id=current_user.id).all()
    return render_template("teacher/attendance_hub.html", classes=classes)


@bp.route("/attendance/view")
def view_attendance():
    class_id = request.args.get("class_id", type=int)
    from_date = parse_date(request.args.get("from"))
    to_date = parse_date(request.args.get("to"))
    records = query_attendance(
        class_id=class_id,
        teacher_id=current_user.id,
        from_date=from_date,
        to_date=to_date,
    )
    return render_template(
        "teacher/view_attendance.html",
        records=records,
        classes=ClassRoom.query.filter_by(teacher_id=current_user.id).all(),
        class_id=class_id,
        from_date=request.args.get("from", ""),
        to_date=request.args.get("to", ""),
    )


@bp.route("/attendance/download")
def download_attendance():
    class_id = request.args.get("class_id", type=int)
    from_date = parse_date(request.args.get("from"))
    to_date = parse_date(request.args.get("to"))
    records = query_attendance(
        class_id=class_id,
        teacher_id=current_user.id,
        from_date=from_date,
        to_date=to_date,
    )
    return attendance_csv(records)


@bp.route("/attendance/<int:class_id>", methods=["GET", "POST"])
def mark_attendance(class_id):
    class_room = _my_class(class_id)
    attendance_date = request.args.get("date") or request.form.get("date") or date.today().isoformat()
    try:
        selected_date = date.fromisoformat(attendance_date)
    except ValueError:
        selected_date = date.today()
        attendance_date = selected_date.isoformat()

    enrollments = Enrollment.query.filter_by(class_id=class_room.id).all()

    if request.method == "POST":
        for en in enrollments:
            status = request.form.get(f"status_{en.student_id}", "absent")
            notes = request.form.get(f"notes_{en.student_id}", "").strip()
            record = Attendance.query.filter_by(
                student_id=en.student_id,
                class_id=class_room.id,
                attendance_date=selected_date,
            ).first()
            if record:
                record.status = status
                record.notes = notes
                record.marked_by_id = current_user.id
            else:
                db.session.add(
                    Attendance(
                        student_id=en.student_id,
                        class_id=class_room.id,
                        attendance_date=selected_date,
                        status=status,
                        notes=notes,
                        marked_by_id=current_user.id,
                    )
                )
        db.session.commit()
        flash("Attendance saved.", "success")
        return redirect(url_for("teacher.mark_attendance", class_id=class_id, date=attendance_date))

    existing = {
        (a.student_id, a.attendance_date): a
        for a in Attendance.query.filter_by(
            class_id=class_room.id, attendance_date=selected_date
        ).all()
    }

    return render_template(
        "teacher/attendance.html",
        class_room=class_room,
        enrollments=enrollments,
        selected_date=selected_date,
        attendance_date=attendance_date,
        existing=existing,
    )


@bp.route("/classes/<int:class_id>/work", methods=["GET", "POST"])
@bp.route("/classes/<int:class_id>/materials", methods=["GET", "POST"])
def class_materials(class_id):
    class_room = _my_class(class_id)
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
        return redirect(url_for("teacher.class_materials", class_id=class_id))

    return render_template(
        "teacher/materials.html",
        class_room=class_room,
        materials=ClassMaterial.query.filter_by(class_id=class_id)
        .order_by(ClassMaterial.created_at.desc())
        .all(),
    )


@bp.route("/materials/<int:material_id>/download")
def download_material(material_id):
    m = ClassMaterial.query.get_or_404(material_id)
    if m.class_room.teacher_id != current_user.id:
        abort(403)
    return send_from_directory(
        upload_folder(),
        m.stored_filename,
        as_attachment=True,
        download_name=m.original_filename,
    )


@bp.route("/materials/<int:material_id>/delete", methods=["POST"])
def delete_material(material_id):
    m = ClassMaterial.query.get_or_404(material_id)
    if m.class_room.teacher_id != current_user.id:
        abort(403)
    class_id = m.class_id
    delete_material_file(m)
    db.session.delete(m)
    db.session.commit()
    flash("Material deleted.", "success")
    return redirect(url_for("teacher.class_materials", class_id=class_id))
