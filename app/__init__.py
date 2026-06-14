import os

from flask import Flask
from flask_login import LoginManager
from flask_sqlalchemy import SQLAlchemy
from sqlalchemy.exc import IntegrityError

from config import Config

db = SQLAlchemy()
login_manager = LoginManager()
login_manager.login_view = "auth.login"
login_manager.login_message_category = "warning"


def create_app():
    app = Flask(__name__)
    app.config.from_object(Config)

    db.init_app(app)
    login_manager.init_app(app)

    from app.models import User
    from app.routes import auth, main, manager, student, teacher

    @login_manager.user_loader
    def load_user(user_id):
        return db.session.get(User, int(user_id))

    app.register_blueprint(auth.bp)
    app.register_blueprint(main.bp)
    app.register_blueprint(teacher.bp)
    app.register_blueprint(student.bp)
    app.register_blueprint(manager.bp)

    with app.app_context():
        db.create_all()
        # Avoid double-seed when Flask debug reloader starts parent + child process
        if os.environ.get("WERKZEUG_RUN_MAIN") == "true" or not app.debug:
            _seed_demo_data()

    return app


def _seed_demo_data():
    from werkzeug.security import generate_password_hash

    from app.models import Attendance, ClassRoom, Enrollment, User

    if not User.query.filter_by(email="manager@school.com").first():
        db.session.add(
            User(
                name="Admin Manager",
                email="manager@school.com",
                phone="9000000000",
                role="manager",
                password_hash=generate_password_hash("manager123"),
            )
        )
        try:
            db.session.commit()
        except IntegrityError:
            db.session.rollback()

    if User.query.filter_by(email="teacher@school.com").first():
        return

    teacher = User(
        name="Demo Teacher",
        email="teacher@school.com",
        phone="9876543210",
        role="teacher",
        password_hash=generate_password_hash("teacher123"),
    )
    student1 = User(
        name="Ravi Kumar",
        email="ravi@student.com",
        phone="9123456780",
        role="student",
        parent_name="Mr. Kumar",
        parent_phone="9123456781",
        address="Chennai",
        password_hash=generate_password_hash("student123"),
    )
    student2 = User(
        name="Priya Sharma",
        email="priya@student.com",
        phone="9123456790",
        role="student",
        parent_name="Mrs. Sharma",
        parent_phone="9123456791",
        address="Bangalore",
        password_hash=generate_password_hash("student123"),
    )
    db.session.add_all([teacher, student1, student2])
    db.session.flush()

    batch = ClassRoom(
        name="Spoken English – Morning",
        schedule="Mon–Fri, 9:00 AM",
        description="Beginner spoken English batch",
        teacher_id=teacher.id,
    )
    db.session.add(batch)
    db.session.flush()

    db.session.add_all(
        [
            Enrollment(student_id=student1.id, class_id=batch.id),
            Enrollment(student_id=student2.id, class_id=batch.id),
        ]
    )
    db.session.commit()
