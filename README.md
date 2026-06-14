# Spoken English – Attendance Web App

Flask + MySQL web app for **teachers** and **students**: manage classes, student details, and daily attendance.

## Features

- **Teachers:** dashboard, create classes, add students with contact/parent details, mark daily attendance (present / late / absent), view student history
- **Students:** view profile, enrolled classes, and attendance summary

## Requirements

- Python 3.10+
- MySQL 8+ (or MariaDB)

## Setup

### 1. Create MySQL database

```sql
CREATE DATABASE spoken_english_attendance CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;
```

Or run `schema.sql` in MySQL Workbench / CLI.

### 2. Configure environment

Copy `.env.example` to `.env` and set your MySQL credentials:

```
FLASK_SECRET_KEY=your-random-secret
MYSQL_USER=root
MYSQL_PASSWORD=your_password
MYSQL_HOST=127.0.0.1
MYSQL_PORT=3306
MYSQL_DATABASE=spoken_english_attendance
```

### 3. Install and run

```bash
python -m venv venv
venv\Scripts\activate
pip install -r requirements.txt
python run.py
```

Open http://127.0.0.1:5000

## Demo accounts

| Role    | Email              | Password    |
|---------|--------------------|-------------|
| Teacher | teacher@school.com | teacher123  |
| Student | ravi@student.com   | student123  |

Demo data is created automatically on first run.

## Project structure

```
app/
  models.py          # User, ClassRoom, Enrollment, Attendance
  routes/            # auth, teacher, student
  templates/         # Jinja2 HTML
  static/css/
config.py            # MySQL connection via SQLAlchemy
run.py               # Entry point
```
