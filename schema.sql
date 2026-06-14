-- Run once in MySQL before starting the app (tables are also created by Flask-SQLAlchemy)
CREATE DATABASE IF NOT EXISTS spoken_english_attendance
  CHARACTER SET utf8mb4
  COLLATE utf8mb4_unicode_ci;

USE spoken_english_attendance;
