# =============================================================
# Distributed Job Scheduler — Flask Application
# Author : Shaikh Adnan Iqbal
# GitHub : https://github.com/Adnan4334
# License: MIT — Copyright (c) 2024 Shaikh Adnan Iqbal
# =============================================================
import os
import logging
from functools import wraps
from flask import Flask, request, jsonify, session, render_template, redirect, url_for
from werkzeug.security import generate_password_hash, check_password_hash
from db import query
from scheduler import Scheduler
from config import Config

WORKER_TOKEN = os.environ.get('WORKER_TOKEN', 'worker-secret-token')

logging.basicConfig(level=logging.INFO, format='%(asctime)s %(levelname)s %(message)s')
app = Flask(__name__)
app.secret_key = Config.SECRET_KEY

_scheduler = Scheduler()

# ------------------------------------------------------------------ #
#  Auth helpers                                                        #
# ------------------------------------------------------------------ #
def login_required(f):
    @wraps(f)
    def decorated(*args, **kwargs):
        if 'user_id' not in session:
            if request.is_json:
                return jsonify(error='Unauthorized'), 401
            return redirect(url_for('login_page'))
        return f(*args, **kwargs)
    return decorated

def admin_required(f):
    @wraps(f)
    def decorated(*args, **kwargs):
        if session.get('role') != 'admin':
            return jsonify(error='Forbidden'), 403
        return f(*args, **kwargs)
    return decorated

def worker_auth(f):
    @wraps(f)
    def decorated(*args, **kwargs):
        if request.headers.get('X-Worker-Token') != WORKER_TOKEN:
            return jsonify(error='Unauthorized'), 401
        return f(*args, **kwargs)
    return decorated

# ------------------------------------------------------------------ #
#  Page routes                                                         #
# ------------------------------------------------------------------ #
@app.route('/')
def index():
    return redirect(url_for('login_page'))

@app.route('/login')
def login_page():
    if 'user_id' in session:
        return redirect(url_for('dashboard_page'))
    return render_template('login.html')

@app.route('/dashboard')
@login_required
def dashboard_page():
    return render_template('dashboard.html', username=session['username'], role=session['role'])

@app.route('/admin')
@login_required
@admin_required
def admin_page():
    return render_template('admin.html', username=session['username'])

# ------------------------------------------------------------------ #
#  Auth API                                                            #
# ------------------------------------------------------------------ #
@app.route('/api/auth/register', methods=['POST'])
def register():
    data = request.json
    username = (data.get('username') or '').strip()
    password = (data.get('password') or '').strip()
    if not username or not password:
        return jsonify(error='Username and password required'), 400
    if query("SELECT id FROM users WHERE username=%s", (username,), fetch='one'):
        return jsonify(error='Username already taken'), 409
    query("INSERT INTO users (username, password_hash, role) VALUES (%s,%s,'user')",
          (username, generate_password_hash(password)), commit=True)
    return jsonify(message='Registered successfully'), 201

@app.route('/api/auth/login', methods=['POST'])
def login():
    data = request.json
    user = query("SELECT * FROM users WHERE username=%s", (data.get('username'),), fetch='one')
    if not user or not check_password_hash(user['password_hash'], data.get('password', '')):
        return jsonify(error='Invalid credentials'), 401
    session.update(user_id=user['id'], username=user['username'], role=user['role'])
    return jsonify(role=user['role'], username=user['username'])

@app.route('/api/auth/logout', methods=['POST'])
def logout():
    session.clear()
    return jsonify(message='Logged out')

@app.route('/api/auth/me')
@login_required
def me():
    return jsonify(user_id=session['user_id'], username=session['username'], role=session['role'])

# ------------------------------------------------------------------ #
#  Jobs API                                                            #
# ------------------------------------------------------------------ #
@app.route('/api/jobs', methods=['POST'])
@login_required
def submit_job():
    d = request.json
    if not all(d.get(k) for k in ['name', 'task_type', 'priority']):
        return jsonify(error='name, task_type, priority are required'), 400
    job_id = query(
        "INSERT INTO jobs (name, description, task_type, payload, priority, max_retries, submitted_by) VALUES (%s,%s,%s,%s,%s,%s,%s)",
        (d['name'], d.get('description', ''), d['task_type'],
         d.get('payload', ''), d['priority'], int(d.get('max_retries', 0)),
         session['user_id']),
        commit=True
    )
    return jsonify(job_id=job_id, message='Job submitted'), 201

@app.route('/api/jobs', methods=['GET'])
@login_required
def list_jobs():
    status_filter = request.args.get('status')
    search = request.args.get('search', '')
    base = "SELECT j.*, u.username as owner, w.name as worker_name FROM jobs j JOIN users u ON j.submitted_by=u.id LEFT JOIN workers w ON j.assigned_worker_id=w.id"
    conditions = [] if session['role'] == 'admin' else ["j.submitted_by=%s"]
    params = [] if session['role'] == 'admin' else [session['user_id']]
    if status_filter:
        conditions.append("j.status=%s"); params.append(status_filter)
    if search:
        conditions.append("(j.name LIKE %s OR j.description LIKE %s)")
        params += [f'%{search}%', f'%{search}%']
    sql = base + (' WHERE ' + ' AND '.join(conditions) if conditions else '') + ' ORDER BY j.created_at DESC'
    return jsonify(jobs=query(sql, params, fetch='all'))

@app.route('/api/jobs/<int:job_id>', methods=['GET'])
@login_required
def get_job(job_id):
    job = query(
        "SELECT j.*, u.username as owner, w.name as worker_name FROM jobs j JOIN users u ON j.submitted_by=u.id LEFT JOIN workers w ON j.assigned_worker_id=w.id WHERE j.id=%s",
        (job_id,), fetch='one'
    )
    if not job:
        return jsonify(error='Not found'), 404
    if session['role'] != 'admin' and job['submitted_by'] != session['user_id']:
        return jsonify(error='Forbidden'), 403
    return jsonify(job=job)

@app.route('/api/jobs/<int:job_id>', methods=['DELETE'])
@login_required
@admin_required
def delete_job(job_id):
    query("DELETE FROM jobs WHERE id=%s", (job_id,), commit=True)
    return jsonify(message='Deleted')

@app.route('/api/jobs/<int:job_id>/cancel', methods=['POST'])
@login_required
def cancel_job(job_id):
    job = query("SELECT * FROM jobs WHERE id=%s", (job_id,), fetch='one')
    if not job:
        return jsonify(error='Not found'), 404
    if session['role'] != 'admin' and job['submitted_by'] != session['user_id']:
        return jsonify(error='Forbidden'), 403
    if job['status'] not in ('Pending', 'Running'):
        return jsonify(error='Cannot cancel a completed/failed job'), 400
    # Claim the job atomically so a worker cannot post a result in between.
    claimed = query(
        "UPDATE jobs SET status='Failed', output_log='Cancelled by user', completed_at=NOW() "
        "WHERE id=%s AND status IN ('Pending','Running')",
        (job_id,), fetch='rowcount', commit=True
    )
    if not claimed:
        return jsonify(error='Job already finished'), 409
    if job['assigned_worker_id']:
        query("UPDATE workers SET active_jobs=GREATEST(active_jobs-1,0) WHERE id=%s",
              (job['assigned_worker_id'],), commit=True)
    query("INSERT INTO notifications (user_id, message) VALUES (%s,%s)",
          (job['submitted_by'], f"Job '{job['name']}' cancelled."), commit=True)
    return jsonify(message='Cancelled')

# ------------------------------------------------------------------ #
#  Stats API                                                           #
# ------------------------------------------------------------------ #
@app.route('/api/stats')
@login_required
def stats():
    if session['role'] == 'admin':
        rows = query("SELECT status, COUNT(*) as cnt FROM jobs GROUP BY status", fetch='all')
    else:
        rows = query("SELECT status, COUNT(*) as cnt FROM jobs WHERE submitted_by=%s GROUP BY status",
                     (session['user_id'],), fetch='all')
    counts = {r['status']: r['cnt'] for r in rows}
    return jsonify(
        total=sum(counts.values()),
        pending=counts.get('Pending', 0),
        running=counts.get('Running', 0),
        completed=counts.get('Completed', 0),
        failed=counts.get('Failed', 0)
    )

# ------------------------------------------------------------------ #
#  Workers API                                                         #
# ------------------------------------------------------------------ #
@app.route('/api/workers', methods=['GET'])
@login_required
def list_workers():
    return jsonify(workers=query("SELECT * FROM workers ORDER BY name", fetch='all'))

@app.route('/api/workers/register', methods=['POST'])
@worker_auth
def register_worker():
    d = request.json
    existing = query("SELECT id FROM workers WHERE name=%s", (d['name'],), fetch='one')
    if existing:
        query("UPDATE workers SET host=%s, capacity=%s, status='online', active_jobs=0, last_heartbeat=NOW() WHERE name=%s",
              (d['host'], d.get('capacity', 2), d['name']), commit=True)
        wid = existing['id']
    else:
        wid = query("INSERT INTO workers (name, host, capacity, status, last_heartbeat) VALUES (%s,%s,%s,'online',NOW())",
                    (d['name'], d['host'], d.get('capacity', 2)), commit=True)
    return jsonify(worker_id=wid, message='Registered')

@app.route('/api/workers/heartbeat', methods=['POST'])
@worker_auth
def heartbeat():
    d = request.json
    query("UPDATE workers SET status='online', active_jobs=%s, cpu_usage=%s, ram_usage=%s, last_heartbeat=NOW() WHERE name=%s",
          (d.get('active_jobs', 0), d.get('cpu_usage', 0), d.get('ram_usage', 0), d['name']), commit=True)
    return jsonify(ok=True)

@app.route('/api/workers/<int:worker_id>', methods=['DELETE'])
@login_required
@admin_required
def delete_worker(worker_id):
    query("DELETE FROM workers WHERE id=%s", (worker_id,), commit=True)
    return jsonify(message='Deleted')

@app.route('/api/workers/<string:worker_name>/jobs', methods=['GET'])
@worker_auth
def poll_jobs(worker_name):
    worker = query("SELECT * FROM workers WHERE name=%s", (worker_name,), fetch='one')
    if not worker:
        return jsonify(error='Unknown worker'), 404
    jobs = query("SELECT * FROM jobs WHERE assigned_worker_id=%s AND status='Running'",
                 (worker['id'],), fetch='all')
    return jsonify(jobs=jobs)

# ------------------------------------------------------------------ #
#  Job result submission (called by worker)                            #
# ------------------------------------------------------------------ #
@app.route('/api/jobs/<int:job_id>/result', methods=['POST'])
@worker_auth
def submit_result(job_id):
    d = request.json
    status, log_output = d.get('status'), d.get('output_log', '')
    # Only accept results while the job is still Running. If it was cancelled
    # or re-queued (orphaned), the stale result must be dropped.
    updated = query(
        "UPDATE jobs SET status=%s, output_log=%s, completed_at=NOW() WHERE id=%s AND status='Running'",
        (status, log_output, job_id), fetch='rowcount', commit=True
    )
    if not updated:
        return jsonify(ok=False, reason='Job no longer running (cancelled or re-queued)'), 409
    job = query("SELECT assigned_worker_id, submitted_by, name FROM jobs WHERE id=%s", (job_id,), fetch='one')
    if job:
        if job['assigned_worker_id']:
            query("UPDATE workers SET active_jobs=GREATEST(active_jobs-1,0) WHERE id=%s",
                  (job['assigned_worker_id'],), commit=True)
        query("INSERT INTO notifications (user_id, message) VALUES (%s,%s)",
              (job['submitted_by'], f"Job '{job['name']}' {status}."), commit=True)
    return jsonify(ok=True)

# ------------------------------------------------------------------ #
#  Notifications API                                                   #
# ------------------------------------------------------------------ #
@app.route('/api/notifications')
@login_required
def get_notifications():
    notes = query("SELECT * FROM notifications WHERE user_id=%s ORDER BY created_at DESC LIMIT 20",
                  (session['user_id'],), fetch='all')
    unread = query("SELECT COUNT(*) as cnt FROM notifications WHERE user_id=%s AND is_read=FALSE",
                   (session['user_id'],), fetch='one')
    return jsonify(notifications=notes, unread=unread['cnt'])

@app.route('/api/notifications/read', methods=['POST'])
@login_required
def mark_notifications_read():
    query("UPDATE notifications SET is_read=TRUE WHERE user_id=%s", (session['user_id'],), commit=True)
    return jsonify(ok=True)

# ------------------------------------------------------------------ #
#  Admin: Settings & Users                                             #
# ------------------------------------------------------------------ #
@app.route('/api/settings', methods=['GET'])
@login_required
@admin_required
def get_settings():
    rows = query("SELECT key_name, value FROM settings", fetch='all')
    return jsonify(settings={r['key_name']: r['value'] for r in rows})

@app.route('/api/settings', methods=['POST'])
@login_required
@admin_required
def update_settings():
    for k, v in request.json.items():
        query("UPDATE settings SET value=%s WHERE key_name=%s", (v, k), commit=True)
    return jsonify(ok=True)

@app.route('/api/users', methods=['GET'])
@login_required
@admin_required
def list_users():
    return jsonify(users=query("SELECT id, username, role, created_at FROM users ORDER BY id", fetch='all'))

@app.route('/api/users/<int:uid>', methods=['DELETE'])
@login_required
@admin_required
def delete_user(uid):
    if uid == session['user_id']:
        return jsonify(error='Cannot delete yourself'), 400
    query("DELETE FROM users WHERE id=%s", (uid,), commit=True)
    return jsonify(message='Deleted')

# ------------------------------------------------------------------ #
#  Startup                                                             #
# ------------------------------------------------------------------ #
def seed_users():
    for username, password, role in [('admin', 'admin123', 'admin'), ('testuser', 'user123', 'user')]:
        existing = query("SELECT id FROM users WHERE username=%s", (username,), fetch='one')
        if not existing:
            query("INSERT INTO users (username, password_hash, role) VALUES (%s,%s,%s)",
                  (username, generate_password_hash(password), role), commit=True)
        else:
            query("UPDATE users SET password_hash=%s, role=%s WHERE username=%s",
                  (generate_password_hash(password), role, username), commit=True)


with app.app_context():
    try:
        seed_users()
        _scheduler.start()
    except Exception as e:
        logging.warning(f"Startup init warning: {e}")


if __name__ == '__main__':
    app.run(host='0.0.0.0', port=5000, debug=False)
