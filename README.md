# ⚡ Distributed Job Scheduler

A full-stack distributed task execution platform built with **Flask**, **MySQL**, and vanilla **JavaScript**.  
Designed and developed by **Shaikh Adnan Iqbal**.

---

## 👨‍💻 Author

| Field | Details |
|-------|---------|
| **Name** | Shaikh Adnan Iqbal |
| **GitHub** | [@Adnan4334](https://github.com/Adnan4334) |
| **Project** | Distributed Job Scheduler |

---

## 📌 Overview

This project implements a distributed job scheduling system where:
- Users can submit jobs with different priorities and task types
- A background scheduler dispatches jobs to available worker nodes
- Worker nodes execute tasks concurrently and report results back
- Admins have full control over jobs, workers, users, and scheduling policy

---

## 🚀 Features

- 🔐 **Authentication** — Register, login, role-based access (user / admin)
- 📋 **Job Management** — Submit, view, filter, cancel, and retry jobs
- ⚙ **Worker Nodes** — Distributed workers with heartbeat monitoring (online/offline detection)
- 📊 **Real-time Dashboard** — Live stats and worker status (auto-refreshes every 5s)
- 🔔 **Notifications** — Get notified when your job completes or fails
- 🛠 **Admin Panel** — Manage all jobs, workers, users, and scheduling policy
- 🔄 **Scheduling Policies** — Priority + Least-Loaded or First-Come-First-Served (FCFS)
- 🔁 **Auto Retry** — Failed jobs automatically retry up to configured max retries

---

## 🖼️ Screenshots

### 🔐 Login Page
![Login Page](Screenshoots/Screenshot%202026-11-26%20111851.png)

### 📝 Register Page
![Register Page](Screenshoots/Screenshot%202026-11-26%20111921.png)

### 📊 Dashboard — Overview
![Dashboard Overview](Screenshoots/Screenshot%202026-11-26%20111936.png)

### ⚙ Dashboard — Worker Nodes
![Worker Nodes](Screenshoots/Screenshot%202026-11-26%20111945.png)

### ➕ Submit Job
![Submit Job](Screenshoots/Screenshot%202026-11-26%20111955.png)

### 📋 Job History
![Job History](Screenshoots/Screenshot%202026-11-26%20112025.png)

### 🔍 Job Detail Modal
![Job Detail](Screenshoots/Screenshot%202026-11-26%20112036.png)

### 🛠 Admin Panel — Overview
![Admin Overview](Screenshoots/Screenshot%202026-11-26%20112046.png)

### 👥 Admin Panel — Users & Workers
![Admin Users](Screenshoots/Screenshot%202026-11-26%20112057.png)

### ⚙ Admin Panel — Settings
![Admin Settings](Screenshoots/Screenshot%202026-11-26%20112109.png)

---

## 🗂️ Project Structure

```
distributed_job_scheduler/
├── app.py              # Flask app — all API routes & auth
├── scheduler.py        # Background scheduler — dispatch, retry, health check
├── worker.py           # Worker node — executes jobs, sends heartbeats
├── db.py               # MySQL connection pool & query helper
├── config.py           # Configuration (DB, timeouts, secrets)
├── schema.sql          # Database schema & seed data
├── requirements.txt    # Python dependencies
├── templates/
│   ├── login.html      # Login & register page
│   ├── dashboard.html  # User dashboard
│   └── admin.html      # Admin panel
├── static/
│   ├── css/style.css   # Styling
│   └── js/app.js       # Frontend JavaScript
└── Screenshoots/       # Project screenshots
```

---

## 🛠️ Tech Stack

| Layer | Technology |
|-------|-----------|
| Backend | Python, Flask |
| Database | MySQL |
| Frontend | HTML, CSS, Vanilla JavaScript |
| Auth | Werkzeug password hashing, Flask sessions |
| Workers | Python threading, psutil, requests |

---

## ⚙️ Task Types

| Type | Description |
|------|-------------|
| `batch_calculation` | Sieve of Eratosthenes + matrix determinant |
| `data_processing` | Simulated CSV/text batch processing |
| `file_analysis` | Word count and character frequency analysis |
| `custom_command` | URL health check or simulated failure for retry testing |

---

## 🔧 Setup & Installation

### 1. Clone the repository
```bash
git clone https://github.com/Adnan4334/distributed-job-scheduler.git
cd distributed-job-scheduler
```

### 2. Install dependencies
```bash
pip install -r requirements.txt
```

### 3. Setup MySQL database
```bash
mysql -u root -p < schema.sql
```

### 4. Configure environment (optional)
```bash
# Override defaults via environment variables
set DB_HOST=127.0.0.1
set DB_USER=scheduler
set DB_PASSWORD=scheduler123
set DB_NAME=job_scheduler
set SECRET_KEY=your-secret-key
set WORKER_TOKEN=your-worker-token
```

### 5. Start the Flask server
```bash
python app.py
```

### 6. Start one or more worker nodes
```bash
python worker.py --name Worker-1 --master http://127.0.0.1:5000 --capacity 2
python worker.py --name Worker-2 --master http://127.0.0.1:5000 --capacity 2
```

### 7. Open in browser
```
http://127.0.0.1:5000
```

---

## 🔑 Default Credentials

| Username | Password | Role |
|----------|----------|------|
| `admin` | `admin123` | Admin |
| `testuser` | `user123` | User |

---

## 📡 API Endpoints

| Method | Endpoint | Description |
|--------|----------|-------------|
| POST | `/api/auth/register` | Register new user |
| POST | `/api/auth/login` | Login |
| POST | `/api/auth/logout` | Logout |
| GET | `/api/jobs` | List jobs |
| POST | `/api/jobs` | Submit job |
| GET | `/api/jobs/<id>` | Get job details |
| POST | `/api/jobs/<id>/cancel` | Cancel job |
| DELETE | `/api/jobs/<id>` | Delete job (admin) |
| GET | `/api/workers` | List workers |
| POST | `/api/workers/register` | Register worker node |
| POST | `/api/workers/heartbeat` | Worker heartbeat |
| GET | `/api/stats` | Job statistics |
| GET | `/api/notifications` | Get notifications |

---

## ⚡ Scheduling Policies

- **Priority + Least-Loaded** *(default)* — High priority jobs run first, routed to the worker with the lowest active job count and CPU usage
- **FCFS** — Jobs dispatched strictly in submission order regardless of priority

---

*Built with ❤️ by Shaikh Adnan Iqbal*
