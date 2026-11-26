-- ============================================================
-- Distributed Job Scheduler - Database Schema
-- Run: mysql -u root -p < schema.sql
-- ============================================================

CREATE DATABASE IF NOT EXISTS job_scheduler CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;
USE job_scheduler;

-- ---- Users ----
CREATE TABLE IF NOT EXISTS users (
    id           INT AUTO_INCREMENT PRIMARY KEY,
    username     VARCHAR(80)  UNIQUE NOT NULL,
    password_hash VARCHAR(255) NOT NULL,
    role         ENUM('user','admin') DEFAULT 'user',
    created_at   TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- ---- Workers ----
CREATE TABLE IF NOT EXISTS workers (
    id             INT AUTO_INCREMENT PRIMARY KEY,
    name           VARCHAR(100) UNIQUE NOT NULL,
    host           VARCHAR(255) NOT NULL,
    capacity       INT     DEFAULT 2,
    status         ENUM('online','offline') DEFAULT 'offline',
    active_jobs    INT     DEFAULT 0,
    cpu_usage      FLOAT   DEFAULT 0.0,
    ram_usage      FLOAT   DEFAULT 0.0,
    last_heartbeat TIMESTAMP NULL,
    registered_at  TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- ---- Jobs ----
CREATE TABLE IF NOT EXISTS jobs (
    id                 INT AUTO_INCREMENT PRIMARY KEY,
    name               VARCHAR(200) NOT NULL,
    description        TEXT,
    task_type          ENUM('data_processing','batch_calculation','file_analysis','custom_command') NOT NULL,
    payload            TEXT,
    priority           ENUM('High','Medium','Low') DEFAULT 'Medium',
    status             ENUM('Pending','Running','Completed','Failed') DEFAULT 'Pending',
    max_retries        INT DEFAULT 0,
    retry_count        INT DEFAULT 0,
    submitted_by       INT NOT NULL,
    assigned_worker_id INT NULL,
    output_log         TEXT,
    created_at         TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    started_at         TIMESTAMP NULL,
    completed_at       TIMESTAMP NULL,
    FOREIGN KEY (submitted_by)       REFERENCES users(id)   ON DELETE CASCADE,
    FOREIGN KEY (assigned_worker_id) REFERENCES workers(id) ON DELETE SET NULL
);

-- ---- Notifications ----
CREATE TABLE IF NOT EXISTS notifications (
    id         INT AUTO_INCREMENT PRIMARY KEY,
    user_id    INT NOT NULL,
    message    VARCHAR(500) NOT NULL,
    is_read    BOOLEAN DEFAULT FALSE,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE
);

-- ---- Settings ----
CREATE TABLE IF NOT EXISTS settings (
    id         INT AUTO_INCREMENT PRIMARY KEY,
    key_name   VARCHAR(100) UNIQUE NOT NULL,
    value      VARCHAR(255) NOT NULL,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP
);

-- ---- Default settings ----
INSERT IGNORE INTO settings (key_name, value)
VALUES ('scheduling_policy', 'priority_least_loaded');

-- ---- Seed accounts (passwords set by app.py seed_users() at startup) ----
-- admin / admin123
-- testuser / user123
-- Placeholder rows so FK constraints work; app.py will upsert correct hashes.
INSERT IGNORE INTO users (username, password_hash, role)
VALUES
  ('admin',    'placeholder', 'admin'),
  ('testuser', 'placeholder', 'user');
