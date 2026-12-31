/* ============================================================
   Distributed Job Scheduler — Frontend JS
   ============================================================ */

const API = {
  async req(method, url, body) {
    const opts = { method, headers: { 'Content-Type': 'application/json' }, credentials: 'same-origin' };
    if (body !== undefined) opts.body = JSON.stringify(body);
    const r = await fetch(url, opts);
    const data = await r.json().catch(() => ({}));
    if (!r.ok) throw new Error(data.error || `HTTP ${r.status}`);
    return data;
  },
  get:    url       => API.req('GET',    url),
  post:   (url, b)  => API.req('POST',   url, b),
  delete: url       => API.req('DELETE', url),
};

const fmt = dt => dt ? new Date(dt).toLocaleString() : '—';

const statusBadge = s =>
  `<span class="status-badge status-${s}">${s}</span>`;

const priorityBadge = p =>
  `<span class="priority-${p}">${p}</span>`;

function showAlert(id, msg, type = 'error') {
  const el = document.getElementById(id);
  if (!el) return;
  el.innerHTML = `<div class="alert alert--${type}">${msg}</div>`;
  setTimeout(() => { el.innerHTML = ''; }, 4000);
}

function debounce(fn, ms) {
  let t;
  return (...a) => { clearTimeout(t); t = setTimeout(() => fn(...a), ms); };
}

/* ============================================================
   LOGIN PAGE
   ============================================================ */
(function initLogin() {
  const loginForm = document.getElementById('loginForm');
  if (!loginForm) return;

  const regForm  = document.getElementById('registerForm');
  const tabLogin = document.getElementById('tabLogin');
  const tabReg   = document.getElementById('tabRegister');

  tabLogin.addEventListener('click', () => {
    tabLogin.classList.add('active'); tabReg.classList.remove('active');
    loginForm.style.display = 'block'; regForm.style.display = 'none';
  });
  tabReg.addEventListener('click', () => {
    tabReg.classList.add('active'); tabLogin.classList.remove('active');
    regForm.style.display = 'block'; loginForm.style.display = 'none';
  });

  loginForm.addEventListener('submit', async e => {
    e.preventDefault();
    const btn = loginForm.querySelector('button[type=submit]');
    btn.disabled = true;
    try {
      const d = await API.post('/api/auth/login', {
        username: document.getElementById('loginUser').value,
        password: document.getElementById('loginPass').value,
      });
      window.location.href = d.role === 'admin' ? '/admin' : '/dashboard';
    } catch (err) {
      showAlert('loginAlert', err.message);
      btn.disabled = false;
    }
  });

  regForm.addEventListener('submit', async e => {
    e.preventDefault();
    const btn = regForm.querySelector('button[type=submit]');
    btn.disabled = true;
    try {
      const username = document.getElementById('regUser').value.trim();
      await API.post('/api/auth/register', {
        username: username,
        password: document.getElementById('regPass').value,
      });
      // Clear the registration form and switch to the login tab
      document.getElementById('regUser').value = '';
      document.getElementById('regPass').value = '';
      tabLogin.click();
      // Show the success notice on the login pane (visible after the switch)
      showAlert('loginAlert', `Registration successful — account "${username}" created. Please log in.`, 'success');
      document.getElementById('loginUser').value = username;
      document.getElementById('loginPass').focus();
    } catch (err) {
      showAlert('regAlert', err.message);
    } finally {
      btn.disabled = false;
    }
  });
})();

/* ============================================================
   DASHBOARD PAGE
   ============================================================ */
(function initDashboard() {
  if (!document.getElementById('statTotal')) return;

  let notifOpen = false;

  async function loadStats() {
    const d = await API.get('/api/stats');
    document.getElementById('statTotal').textContent     = d.total;
    document.getElementById('statPending').textContent   = d.pending;
    document.getElementById('statRunning').textContent   = d.running;
    document.getElementById('statCompleted').textContent = d.completed;
    document.getElementById('statFailed').textContent    = d.failed;
  }

  async function loadWorkers() {
    const d = await API.get('/api/workers');
    const grid = document.getElementById('workerGrid');
    const online = d.workers.filter(w => w.status === 'online');
    if (!online.length) {
      grid.innerHTML = '<p style="color:var(--text-muted);font-size:.85rem">No online workers. Start worker.py to see nodes here.</p>';
      return;
    }
    grid.innerHTML = online.map(w => {
      const cpu = Math.min(w.cpu_usage, 100).toFixed(0);
      const ram = Math.min(w.ram_usage, 100).toFixed(0);
      return `
        <div class="worker-card">
          <div class="worker-card__head">
            <span class="worker-card__name">${w.name}</span>
            <span class="badge ${w.status === 'online' ? 'badge--online' : 'badge--offline'}">
              <span class="badge-dot"></span>${w.status}
            </span>
          </div>
          <div class="worker-card__meta">
            <span>Host: ${w.host}</span>
            <span>Jobs: ${w.active_jobs} / ${w.capacity}</span>
          </div>
          <div class="progress-row">
            <div class="progress-row__label"><span>CPU</span><span>${cpu}%</span></div>
            <div class="progress-track"><div class="progress-fill progress-fill--cpu" style="width:${cpu}%"></div></div>
          </div>
          <div class="progress-row">
            <div class="progress-row__label"><span>RAM</span><span>${ram}%</span></div>
            <div class="progress-track"><div class="progress-fill progress-fill--ram" style="width:${ram}%"></div></div>
          </div>
          <div class="t-small" style="margin-top:8px">Last seen: ${fmt(w.last_heartbeat)}</div>
        </div>`;
    }).join('');
  }

  async function loadRecentJobs() {
    const d = await API.get('/api/jobs');
    const tbody = document.getElementById('recentJobsBody');
    if (!tbody) return;
    const jobs = d.jobs.slice(0, 10);
    if (!jobs.length) {
      tbody.innerHTML = '<tr><td colspan="8" style="text-align:center;color:var(--text-muted);padding:2rem">No jobs yet.</td></tr>';
      return;
    }
    tbody.innerHTML = jobs.map(j => `
      <tr>
        <td>#${j.id}</td>
        <td>${j.name}</td>
        <td>${j.task_type}</td>
        <td>${priorityBadge(j.priority)}</td>
        <td>${statusBadge(j.status)}</td>
        <td>${j.worker_name || '—'}</td>
        <td>${fmt(j.created_at)}</td>
        <td><button class="btn btn--secondary btn--sm" onclick="openJobModal(${j.id})">View</button></td>
      </tr>`).join('');
  }

  async function loadJobs() {
    const search = (document.getElementById('jobSearch') || {}).value || '';
    const status = (document.getElementById('jobStatusFilter') || {}).value || '';
    let url = '/api/jobs?';
    if (search) url += `search=${encodeURIComponent(search)}&`;
    if (status) url += `status=${encodeURIComponent(status)}`;
    const d = await API.get(url);
    renderJobsTable(d.jobs);
  }

  function renderJobsTable(jobs) {
    const tbody = document.getElementById('jobsTableBody');
    if (!tbody) return;
    if (!jobs.length) {
      tbody.innerHTML = '<tr><td colspan="8" style="text-align:center;color:var(--text-muted);padding:2rem">No jobs found.</td></tr>';
      return;
    }
    tbody.innerHTML = jobs.map(j => `
      <tr>
        <td>#${j.id}</td>
        <td>${j.name}</td>
        <td>${j.task_type}</td>
        <td>${priorityBadge(j.priority)}</td>
        <td>${statusBadge(j.status)}</td>
        <td>${j.worker_name || '—'}</td>
        <td>${fmt(j.created_at)}</td>
        <td>
          <button class="btn btn--secondary btn--sm" onclick="openJobModal(${j.id})">View</button>
          ${['Pending','Running'].includes(j.status)
            ? `<button class="btn btn--danger btn--sm" onclick="cancelJob(${j.id})">Cancel</button>`
            : ''}
        </td>
      </tr>`).join('');
  }

  window.openJobModal = async id => {
    const { job: j } = await API.get(`/api/jobs/${id}`);
    document.getElementById('modalJobTitle').textContent = `Job #${j.id}: ${j.name}`;
    document.getElementById('modalJobBody').innerHTML = `
      <div class="detail-row"><span class="detail-row__label">Status</span>${statusBadge(j.status)}</div>
      <div class="detail-row"><span class="detail-row__label">Priority</span>${priorityBadge(j.priority)}</div>
      <div class="detail-row"><span class="detail-row__label">Task type</span><span>${j.task_type}</span></div>
      <div class="detail-row"><span class="detail-row__label">Worker</span><span>${j.worker_name || '—'}</span></div>
      <div class="detail-row"><span class="detail-row__label">Submitted</span><span>${fmt(j.created_at)}</span></div>
      <div class="detail-row"><span class="detail-row__label">Completed</span><span>${fmt(j.completed_at)}</span></div>
      <div class="detail-row"><span class="detail-row__label">Retries</span><span>${j.retry_count}/${j.max_retries}</span></div>
      <div class="detail-row" style="margin-bottom:16px"><span class="detail-row__label">Owner</span><span>${j.owner}</span></div>
      ${j.description ? `<div class="form-group"><label class="form-label">Description</label><p style="font-size:14px">${j.description}</p></div>` : ''}
      ${j.payload ? `<div class="form-group"><label class="form-label">Payload</label><div class="log-output" style="color:#93c5fd">${j.payload}</div></div>` : ''}
      <div class="form-group"><label class="form-label">Output log</label>
        <div class="log-output">${j.output_log || '(no output yet)'}</div>
      </div>`;
    document.getElementById('jobModal').classList.add('open');
  };

  window.cancelJob = async id => {
    if (!confirm('Cancel this job?')) return;
    try { await API.post(`/api/jobs/${id}/cancel`, {}); loadJobs(); loadRecentJobs(); }
    catch (err) { showAlert('jobFormAlert', err.message); }
  };

  document.getElementById('closeJobModal')?.addEventListener('click', () =>
    document.getElementById('jobModal').classList.remove('open'));

  document.getElementById('jobModal')?.addEventListener('click', e => {
    if (e.target === document.getElementById('jobModal'))
      document.getElementById('jobModal').classList.remove('open');
  });

  document.getElementById('submitJobForm')?.addEventListener('submit', async e => {
    e.preventDefault();
    const btn = e.target.querySelector('button[type=submit]');
    btn.disabled = true;
    try {
      await API.post('/api/jobs', {
        name:        document.getElementById('jobName').value,
        description: document.getElementById('jobDesc').value,
        task_type:   document.getElementById('jobType').value,
        payload:     document.getElementById('jobPayload').value,
        priority:    document.getElementById('jobPriority').value,
        max_retries: document.getElementById('jobRetries').value,
      });
      showAlert('jobFormAlert', 'Job submitted successfully!', 'success');
      e.target.reset();
      loadJobs(); loadStats();
    } catch (err) {
      showAlert('jobFormAlert', err.message);
    } finally {
      btn.disabled = false;
    }
  });

  document.getElementById('jobSearch')?.addEventListener('input', debounce(loadJobs, 400));
  document.getElementById('jobStatusFilter')?.addEventListener('change', loadJobs);

  // Notifications
  async function loadNotifications() {
    const d = await API.get('/api/notifications');
    const badge = document.getElementById('notifBadge');
    if (badge) { badge.textContent = d.unread; badge.classList.toggle('show', d.unread > 0); }
    const list = document.getElementById('notifList');
    if (list) {
      list.innerHTML = d.notifications.length
        ? d.notifications.map(n => `
            <div class="notif-item ${n.is_read ? '' : 'unread'}">
              ${n.message}
              <div class="notif-time">${fmt(n.created_at)}</div>
            </div>`).join('')
        : '<div class="notif-item" style="color:var(--text-muted)">No notifications.</div>';
    }
  }

  document.getElementById('notifBtn')?.addEventListener('click', async () => {
    notifOpen = !notifOpen;
    document.getElementById('notifDropdown').classList.toggle('open', notifOpen);
    if (notifOpen) { await API.post('/api/notifications/read', {}); loadNotifications(); }
  });

  document.addEventListener('click', e => {
    if (!e.target.closest('.notif-wrap')) {
      notifOpen = false;
      document.getElementById('notifDropdown')?.classList.remove('open');
    }
  });

  document.getElementById('logoutBtn')?.addEventListener('click', async () => {
    await API.post('/api/auth/logout', {});
    window.location.href = '/login';
  });

  function refresh() { loadStats(); loadWorkers(); loadRecentJobs(); loadJobs(); loadNotifications(); }
  refresh();
  setInterval(refresh, 5000);
})();

/* ============================================================
   ADMIN PAGE  — functions exposed globally for inline onclick
   ============================================================ */
(function initAdmin() {
  if (!document.getElementById('aStatTotal')) return;

  // Expose loaders globally so switchTab() in admin.html can call them
  window.loadAdminWorkers = async function() {
    const d = await API.get('/api/workers');
    const tbody = document.getElementById('adminWorkersBody');
    if (!tbody) return;
    tbody.innerHTML = d.workers.map(w => `
      <tr>
        <td>${w.id}</td>
        <td>${w.name}</td>
        <td>${w.host}</td>
        <td>${w.capacity}</td>
        <td>${w.active_jobs}</td>
        <td>${w.status === 'online'
          ? '<span class="badge badge--online"><span class="badge-dot"></span>online</span>'
          : '<span class="badge badge--offline"><span class="badge-dot"></span>offline</span>'}</td>
        <td>${w.cpu_usage.toFixed(1)}% / ${w.ram_usage.toFixed(1)}%</td>
        <td>${fmt(w.last_heartbeat)}</td>
        <td><button class="btn btn--danger btn--sm" onclick="deleteWorker(${w.id})">Remove</button></td>
      </tr>`).join('')
      || '<tr><td colspan="9" style="text-align:center;color:var(--text-muted);padding:1.5rem">No workers registered.</td></tr>';
  };

  window.deleteWorker = async id => {
    if (!confirm('Remove this worker?')) return;
    await API.delete(`/api/workers/${id}`);
    loadAdminWorkers();
  };

  window.loadAdminUsers = async function() {
    const d = await API.get('/api/users');
    document.getElementById('adminUsersBody').innerHTML = d.users.map(u => `
      <tr>
        <td>${u.id}</td>
        <td>${u.username}</td>
        <td><span class="badge ${u.role === 'admin' ? 'badge--running' : 'badge--done'}">${u.role}</span></td>
        <td>${fmt(u.created_at)}</td>
        <td><button class="btn btn--danger btn--sm" onclick="deleteUser(${u.id})">Delete</button></td>
      </tr>`).join('');
  };

  window.deleteUser = async id => {
    if (!confirm('Delete this user?')) return;
    try { await API.delete(`/api/users/${id}`); loadAdminUsers(); }
    catch (err) { showAlert('settingsAlert', err.message); }
  };

  window.loadAdminJobs = async function() {
    const search = document.getElementById('adminJobSearch')?.value || '';
    const status = document.getElementById('adminJobFilter')?.value || '';
    let url = '/api/jobs?';
    if (search) url += `search=${encodeURIComponent(search)}&`;
    if (status) url += `status=${encodeURIComponent(status)}`;
    const d = await API.get(url);
    document.getElementById('adminJobsBody').innerHTML = d.jobs.map(j => `
      <tr>
        <td>#${j.id}</td>
        <td>${j.name}</td>
        <td>${j.owner}</td>
        <td>${priorityBadge(j.priority)}</td>
        <td>${statusBadge(j.status)}</td>
        <td>${j.worker_name || '—'}</td>
        <td>${fmt(j.created_at)}</td>
        <td>
          <button class="btn btn--secondary btn--sm" onclick="openAdminJobModal(${j.id})">View</button>
          <button class="btn btn--danger btn--sm" onclick="adminDeleteJob(${j.id})">Delete</button>
        </td>
      </tr>`).join('')
      || '<tr><td colspan="8" style="text-align:center;color:var(--text-muted);padding:1.5rem">No jobs.</td></tr>';
  };

  window.openAdminJobModal = async id => {
    const { job: j } = await API.get(`/api/jobs/${id}`);
    document.getElementById('adminModalTitle').textContent = `Job #${j.id}: ${j.name}`;
    document.getElementById('adminModalBody').innerHTML = `
      <div class="detail-row"><span class="detail-row__label">Status</span>${statusBadge(j.status)}</div>
      <div class="detail-row"><span class="detail-row__label">Priority</span>${priorityBadge(j.priority)}</div>
      <div class="detail-row"><span class="detail-row__label">Task type</span><span>${j.task_type}</span></div>
      <div class="detail-row"><span class="detail-row__label">Worker</span><span>${j.worker_name || '—'}</span></div>
      <div class="detail-row"><span class="detail-row__label">Owner</span><span>${j.owner}</span></div>
      <div class="detail-row"><span class="detail-row__label">Retries</span><span>${j.retry_count}/${j.max_retries}</span></div>
      <div class="detail-row"><span class="detail-row__label">Created</span><span>${fmt(j.created_at)}</span></div>
      <div class="detail-row" style="margin-bottom:16px"><span class="detail-row__label">Completed</span><span>${fmt(j.completed_at)}</span></div>
      ${j.payload ? `<div class="form-group"><label class="form-label">Payload</label><div class="log-output" style="color:#93c5fd">${j.payload}</div></div>` : ''}
      <div class="form-group"><label class="form-label">Output log</label>
        <div class="log-output">${j.output_log || '(no output yet)'}</div>
      </div>`;
    document.getElementById('adminJobModal').classList.add('open');
  };

  window.adminDeleteJob = async id => {
    if (!confirm('Delete this job permanently?')) return;
    await API.delete(`/api/jobs/${id}`);
    loadAdminJobs();
  };

  document.getElementById('closeAdminModal')?.addEventListener('click', () =>
    document.getElementById('adminJobModal').classList.remove('open'));

  document.getElementById('adminJobModal')?.addEventListener('click', e => {
    if (e.target === document.getElementById('adminJobModal'))
      document.getElementById('adminJobModal').classList.remove('open');
  });

  document.getElementById('adminJobSearch')?.addEventListener('input', debounce(loadAdminJobs, 400));
  document.getElementById('adminJobFilter')?.addEventListener('change', loadAdminJobs);

  window.loadSettings = async function() {
    const d = await API.get('/api/settings');
    const sel = document.getElementById('policySelect');
    if (sel) sel.value = d.settings.scheduling_policy || 'priority_least_loaded';
  };

  document.getElementById('settingsForm')?.addEventListener('submit', async e => {
    e.preventDefault();
    await API.post('/api/settings', { scheduling_policy: document.getElementById('policySelect').value });
    showAlert('settingsAlert', 'Settings saved!', 'success');
  });

  async function loadAdminStats() {
    const d = await API.get('/api/stats');
    document.getElementById('aStatTotal').textContent     = d.total;
    document.getElementById('aStatPending').textContent   = d.pending;
    document.getElementById('aStatRunning').textContent   = d.running;
    document.getElementById('aStatCompleted').textContent = d.completed;
    document.getElementById('aStatFailed').textContent    = d.failed;
  }

  async function loadAdminWorkerCards() {
    const d = await API.get('/api/workers');
    const grid = document.getElementById('workerGrid');
    if (!grid) return;
    const online = d.workers.filter(w => w.status === 'online');
    if (!online.length) {
      grid.innerHTML = '<p style="color:var(--text-muted);font-size:.85rem">No online workers.</p>';
      return;
    }
    grid.innerHTML = online.map(w => {
      const cpu = Math.min(w.cpu_usage, 100).toFixed(0);
      const ram = Math.min(w.ram_usage, 100).toFixed(0);
      return `
        <div class="worker-card">
          <div class="worker-card__head">
            <span class="worker-card__name">${w.name}</span>
            <span class="badge ${w.status === 'online' ? 'badge--online' : 'badge--offline'}">
              <span class="badge-dot"></span>${w.status}
            </span>
          </div>
          <div class="worker-card__meta">
            <span>Host: ${w.host}</span>
            <span>Jobs: ${w.active_jobs} / ${w.capacity}</span>
          </div>
          <div class="progress-row">
            <div class="progress-row__label"><span>CPU</span><span>${cpu}%</span></div>
            <div class="progress-track"><div class="progress-fill progress-fill--cpu" style="width:${cpu}%"></div></div>
          </div>
          <div class="progress-row">
            <div class="progress-row__label"><span>RAM</span><span>${ram}%</span></div>
            <div class="progress-track"><div class="progress-fill progress-fill--ram" style="width:${ram}%"></div></div>
          </div>
          <div class="t-small" style="margin-top:8px">Last seen: ${fmt(w.last_heartbeat)}</div>
        </div>`;
    }).join('');
  }

  document.getElementById('adminLogoutBtn')?.addEventListener('click', async () => {
    await API.post('/api/auth/logout', {});
    window.location.href = '/login';
  });

  function refresh() { loadAdminStats(); loadAdminWorkerCards(); }
  refresh();
  setInterval(refresh, 5000);
})();
