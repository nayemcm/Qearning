let allTasks = [];
let activeTaskId = null;
let countdownInterval = null;

// Generate Device Fingerprint for Anti-Fake Multi-Account Prevention
function getDeviceFingerprint() {
    let fp = localStorage.getItem('qe_device_fp');
    if (!fp) {
        const raw = navigator.userAgent + screen.width + 'x' + screen.height + Intl.DateTimeFormat().resolvedOptions().timeZone;
        let hash = 0;
        for (let i = 0; i < raw.length; i++) {
            hash = ((hash << 5) - hash) + raw.charCodeAt(i);
            hash |= 0;
        }
        fp = 'DEV-' + Math.abs(hash) + '-' + Math.floor(1000 + Math.random() * 9000);
        localStorage.setItem('qe_device_fp', fp);
    }
    return fp;
}

function showToast(msg) {
    const t = document.getElementById('toast');
    t.textContent = msg;
    t.classList.remove('hidden');
    setTimeout(() => t.classList.add('hidden'), 3500);
}

function switchAuthTab(tab) {
    document.querySelectorAll('.auth-tab').forEach(b => b.classList.remove('active'));
    event.target.classList.add('active');
    document.getElementById('loginForm').classList.add('hidden');
    document.getElementById('registerForm').classList.add('hidden');
    document.getElementById('resetForm').classList.add('hidden');
    document.getElementById(tab + 'Form').classList.remove('hidden');
}

async function handleRegister(e) {
    e.preventDefault();
    const res = await fetch('/api/auth/register', {
        method: 'POST',
        headers: {'Content-Type': 'application/json'},
        body: JSON.stringify({
            name: document.getElementById('regName').value,
            email: document.getElementById('regEmail').value,
            password: document.getElementById('regPassword').value,
            referred_by: document.getElementById('regRef').value,
            fingerprint: getDeviceFingerprint()
        })
    });
    const data = await res.json();
    if (res.ok) {
        showToast(data.message);
        document.querySelectorAll('.auth-tab')[0].click();
    } else {
        showToast(data.error);
    }
}

async function handleLogin(e) {
    e.preventDefault();
    const email = document.getElementById('loginEmail').value;
    const password = document.getElementById('loginPassword').value;
    await loginRequest(email, password);
}

async function demoLogin(email, password) {
    await loginRequest(email, password);
}

async function loginRequest(email, password) {
    const res = await fetch('/api/auth/login', {
        method: 'POST',
        headers: {'Content-Type': 'application/json'},
        body: JSON.stringify({ email, password })
    });
    const data = await res.json();
    if (res.ok) {
        showToast(data.message);
        document.getElementById('authSection').classList.add('hidden');
        if (data.role === 'admin') {
            document.getElementById('adminApp').classList.remove('hidden');
            loadAdminData();
        } else {
            document.getElementById('userApp').classList.remove('hidden');
            loadUserData();
        }
    } else {
        showToast(data.error);
    }
}

async function handleReset(e) {
    e.preventDefault();
    const res = await fetch('/api/auth/reset-password', {
        method: 'POST',
        headers: {'Content-Type': 'application/json'},
        body: JSON.stringify({
            email: document.getElementById('resetEmail').value,
            new_password: document.getElementById('resetNewPass').value
        })
    });
    const data = await res.json();
    showToast(data.message || data.error);
    if (res.ok) document.querySelectorAll('.auth-tab')[0].click();
}

async function handleLogout() {
    await fetch('/api/auth/logout', { method: 'POST' });
    location.reload();
}

// ================= USER FUNCTIONS =================
function showUserTab(tabId, el) {
    document.querySelectorAll('.user-tab').forEach(t => t.classList.add('hidden'));
    document.getElementById(tabId).classList.remove('hidden');
    document.querySelectorAll('#userApp .nav-item').forEach(n => n.classList.remove('active'));
    el.classList.add('active');
}

async function loadUserData() {
    const res = await fetch('/api/user/dashboard');
    if (!res.ok) return;
    const data = await res.json();
    const u = data.user;

    document.getElementById('uWelcome').textContent = `স্বাগতম, ${u.name}!`;
    document.getElementById('uEmailDisplay').textContent = u.email;
    document.getElementById('uBalance').textContent = `৳${u.balance.toFixed(2)}`;
    document.getElementById('uEarned').textContent = `৳${u.total_earned.toFixed(2)}`;
    document.getElementById('uWithdrawn').textContent = `৳${u.total_withdrawn.toFixed(2)}`;
    document.getElementById('uStreak').textContent = `${u.checkin_streak} দিন`;

    // Checkin button state
    const cBtn = document.getElementById('checkinBtn');
    if (data.checked_in_today) {
        cBtn.textContent = '✅ আজকের বোনাস নেওয়া হয়েছে';
        cBtn.disabled = true;
        cBtn.style.opacity = '0.6';
    }

    // Profile
    document.getElementById('profName').value = u.name;
    document.getElementById('profEmail').value = u.email;
    document.getElementById('profDevice').value = u.device_fingerprint;

    // Referrals
    document.getElementById('uRefCode').value = u.referral_code;
    document.getElementById('refL1').textContent = data.referrals.level1_count;
    document.getElementById('refL2').textContent = data.referrals.level2_count;
    document.getElementById('refL3').textContent = data.referrals.level3_count;

    // Tasks
    allTasks = data.tasks;
    renderTasks(allTasks);

    // Withdrawals
    const wdBody = document.getElementById('uWithdrawTable');
    wdBody.innerHTML = data.withdrawals.map(w => `
        <tr>
            <td>${w.created_at.split(' ')[0]}</td>
            <td>${w.method}</td>
            <td>${w.account_number}</td>
            <td>৳${w.amount.toFixed(2)}</td>
            <td><span class="badge ${w.status === 'approved' ? 'badge-success' : w.status === 'rejected' ? 'badge-danger' : 'badge-warning'}">${w.status}</span></td>
        </tr>
    `).join('') || '<tr><td colspan="5">কোনো উইথড্র হিস্ট্রি নেই</td></tr>';

    // Notices
    const nHtml = data.notices.map(n => `
        <div style="padding:12px; border-left:3px solid var(--primary); background:#f8fafc; margin-bottom:10px; border-radius:6px;">
            <strong>${n.title}</strong>
            <p style="font-size:14px; color:var(--muted); margin-top:4px;">${n.message}</p>
        </div>
    `).join('');
    document.getElementById('uNoticeList').innerHTML = nHtml;
    document.getElementById('dashLatestNotice').innerHTML = nHtml;

    // Tickets
    document.getElementById('uTicketList').innerHTML = data.tickets.map(t => `
        <div style="border:1px solid var(--border); padding:12px; border-radius:8px; margin-bottom:10px;">
            <strong>${t.subject}</strong> <span class="badge">${t.status}</span>
            <p style="font-size:14px; margin:6px 0;">${t.message}</p>
            ${t.reply ? `<div style="background:#ecfdf5; padding:8px; border-radius:6px; font-size:13px;"><strong>অ্যাডমিন উত্তর:</strong> ${t.reply}</div>` : ''}
        </div>
    `).join('');
}

function renderTasks(tasks) {
    const list = document.getElementById('taskList');
    list.innerHTML = tasks.map(t => `
        <div class="task-item">
            <div>
                <span class="badge">${t.category.toUpperCase()}</span>
                <h4 style="margin: 8px 0 4px;">${t.title}</h4>
                <p style="font-size:13px; color:var(--muted);">${t.description || ''}</p>
            </div>
            <div style="margin-top:14px; display:flex; justify-content:space-between; align-items:center;">
                <strong style="color:var(--secondary); font-size:17px;">+৳${t.reward.toFixed(2)}</strong>
                ${t.completed_today 
                    ? '<button class="btn btn-sm" disabled style="background:#e2e8f0;">সম্পন্ন হয়েছে</button>'
                    : `<button class="btn btn-primary btn-sm" onclick="startTask(${t.id}, '${t.title}', ${t.duration}, '${t.url}')">কাজ শুরু করুন (${t.duration}s)</button>`
                }
            </div>
        </div>
    `).join('');
}

function filterTasks(cat) {
    if (cat === 'all') renderTasks(allTasks);
    else renderTasks(allTasks.filter(t => t.category === cat));
}

function startTask(id, title, duration, url) {
    activeTaskId = id;
    window.open(url, '_blank');
    document.getElementById('taskModal').classList.remove('hidden');
    document.getElementById('modalTaskTitle').textContent = title;
    document.getElementById('claimTaskBtn').classList.add('hidden');
    
    let timeLeft = duration;
    document.getElementById('modalTimer').textContent = timeLeft + 's';
    
    clearInterval(countdownInterval);
    countdownInterval = setInterval(() => {
        timeLeft--;
        document.getElementById('modalTimer').textContent = timeLeft + 's';
        if (timeLeft <= 0) {
            clearInterval(countdownInterval);
            document.getElementById('modalTimer').textContent = 'সম্পন্ন!';
            document.getElementById('claimTaskBtn').classList.remove('hidden');
        }
    }, 1000);
}

async function claimTaskReward() {
    document.getElementById('taskModal').classList.add('hidden');
    const res = await fetch('/api/user/complete-task', {
        method: 'POST',
        headers: {'Content-Type': 'application/json'},
        body: JSON.stringify({ task_id: activeTaskId })
    });
    const data = await res.json();
    showToast(data.message || data.error);
    loadUserData();
}

async function claimDailyCheckin() {
    const res = await fetch('/api/user/checkin', { method: 'POST' });
    const data = await res.json();
    showToast(data.message || data.error);
    loadUserData();
}

function copyRefCode() {
    const el = document.getElementById('uRefCode');
    el.select();
    navigator.clipboard.writeText(el.value);
    showToast('রেফারেল কোড কপি হয়েছে!');
}

async function handleWithdraw(e) {
    e.preventDefault();
    const res = await fetch('/api/user/withdraw', {
        method: 'POST',
        headers: {'Content-Type': 'application/json'},
        body: JSON.stringify({
            method: document.getElementById('wdMethod').value,
            account_number: document.getElementById('wdAccount').value,
            amount: document.getElementById('wdAmount').value
        })
    });
    const data = await res.json();
    showToast(data.message || data.error);
    if (res.ok) {
        e.target.reset();
        loadUserData();
    }
}

async function handleSupport(e) {
    e.preventDefault();
    const res = await fetch('/api/user/support', {
        method: 'POST',
        headers: {'Content-Type': 'application/json'},
        body: JSON.stringify({
            subject: document.getElementById('supSubject').value,
            message: document.getElementById('supMessage').value
        })
    });
    const data = await res.json();
    showToast(data.message || data.error);
    if (res.ok) {
        e.target.reset();
        loadUserData();
    }
}

async function handleProfileUpdate(e) {
    e.preventDefault();
    const res = await fetch('/api/user/profile', {
        method: 'POST',
        headers: {'Content-Type': 'application/json'},
        body: JSON.stringify({ name: document.getElementById('profName').value })
    });
    const data = await res.json();
    showToast(data.message || data.error);
    loadUserData();
}

// ================= ADMIN FUNCTIONS =================
function showAdminTab(tabId, el) {
    document.querySelectorAll('.admin-tab').forEach(t => t.classList.add('hidden'));
    document.getElementById(tabId).classList.remove('hidden');
    document.querySelectorAll('#adminApp .nav-item').forEach(n => n.classList.remove('active'));
    el.classList.add('active');
}

async function loadAdminData() {
    const res = await fetch('/api/admin/overview');
    if (!res.ok) return;
    const data = await res.json();

    document.getElementById('aTotalUsers').textContent = data.stats.total_users;
    document.getElementById('aTotalBal').textContent = `৳${data.stats.total_user_balance.toFixed(2)}`;
    document.getElementById('aPendingWd').textContent = data.stats.pending_withdrawals;
    document.getElementById('aTotalPaid').textContent = `৳${data.stats.total_paid.toFixed(2)}`;

    // Tasks
    document.getElementById('aTaskTable').innerHTML = data.tasks.map(t => `
        <tr>
            <td>${t.title}</td>
            <td>${t.category}</td>
            <td>৳${t.reward}</td>
            <td>${t.duration}s</td>
            <td><button class="btn btn-danger btn-sm" onclick="adminDeleteTask(${t.id})">ডিলিট</button></td>
        </tr>
    `).join('');

    // Users
    document.getElementById('aUserTable').innerHTML = data.users.map(u => `
        <tr>
            <td><strong>${u.name}</strong><br><small>${u.email}</small></td>
            <td>৳${u.balance.toFixed(2)}</td>
            <td><small>FP: ${u.device_fingerprint}<br>IP: ${u.ip_address || 'N/A'}</small></td>
            <td>
                ${u.is_banned ? '<span class="badge badge-danger">ব্যানড</span>' : '<span class="badge badge-success">সক্রিয়</span>'}
                ${u.suspicious ? '<span class="badge badge-warning">ডুপ্লিকেট IP</span>' : ''}
            </td>
            <td>
                ${u.role !== 'admin' ? `
                    <button class="btn btn-sm ${u.is_banned ? 'btn-success' : 'btn-danger'}" onclick="adminToggleBan(${u.id})">
                        ${u.is_banned ? 'আনব্যান' : 'ব্যান করুন'}
                    </button>
                    <button class="btn btn-sm btn-primary" onclick="adminAddBonus(${u.id})">+৳১০ বোনাস</button>
                ` : '<span class="badge">অ্যাডমিন</span>'}
            </td>
        </tr>
    `).join('');

    // Withdrawals
    document.getElementById('aWithdrawTable').innerHTML = data.withdrawals.map(w => `
        <tr>
            <td>${w.user_name}<br><small>${w.user_email}</small></td>
            <td>${w.method} - <strong>${w.account_number}</strong></td>
            <td>৳${w.amount.toFixed(2)}</td>
            <td><span class="badge ${w.status === 'approved' ? 'badge-success' : w.status === 'rejected' ? 'badge-danger' : 'badge-warning'}">${w.status}</span></td>
            <td>
                ${w.status === 'pending' ? `
                    <button class="btn btn-success btn-sm" onclick="adminWdAction(${w.id}, 'approved')">অ্যাপ্রুভ</button>
                    <button class="btn btn-danger btn-sm" onclick="adminWdAction(${w.id}, 'rejected')">রিজেক্ট</button>
                ` : '-'}
            </td>
        </tr>
    `).join('');

    // Tickets
    document.getElementById('aTicketList').innerHTML = data.tickets.map(t => `
        <div style="border:1px solid var(--border); padding:14px; border-radius:8px; margin-bottom:12px;">
            <strong>${t.subject}</strong> - <small>${t.user_name} (${t.user_email})</small>
            <p style="margin:6px 0;">${t.message}</p>
            ${t.reply 
                ? `<div style="color:var(--secondary); font-size:14px;">উত্তর দেওয়া হয়েছে: ${t.reply}</div>`
                : `<div style="display:flex; gap:8px; margin-top:8px;">
                     <input type="text" id="rep-${t.id}" class="form-control" placeholder="উত্তর লিখুন...">
                     <button class="btn btn-primary btn-sm" onclick="adminReplyTicket(${t.id})">পাঠান</button>
                   </div>`
            }
        </div>
    `).join('') || '<p>কোনো সাপোর্ট টিকেট নেই।</p>';
}

async function adminCreateTask(e) {
    e.preventDefault();
    const res = await fetch('/api/admin/tasks', {
        method: 'POST',
        headers: {'Content-Type': 'application/json'},
        body: JSON.stringify({
            title: document.getElementById('tTitle').value,
            category: document.getElementById('tCat').value,
            reward: document.getElementById('tReward').value,
            duration: document.getElementById('tDuration').value,
            url: document.getElementById('tUrl').value
        })
    });
    const data = await res.json();
    showToast(data.message);
    e.target.reset();
    loadAdminData();
}

async function adminDeleteTask(id) {
    const res = await fetch(`/api/admin/tasks/${id}`, { method: 'DELETE' });
    const data = await res.json();
    showToast(data.message);
    loadAdminData();
}

async function adminToggleBan(userId) {
    const res = await fetch('/api/admin/users/toggle-ban', {
        method: 'POST',
        headers: {'Content-Type': 'application/json'},
        body: JSON.stringify({ user_id: userId })
    });
    const data = await res.json();
    showToast(data.message);
    loadAdminData();
}

async function adminAddBonus(userId) {
    const res = await fetch('/api/admin/users/adjust-balance', {
        method: 'POST',
        headers: {'Content-Type': 'application/json'},
        body: JSON.stringify({ user_id: userId, amount: 10 })
    });
    const data = await res.json();
    showToast(data.message);
    loadAdminData();
}

async function adminWdAction(id, action) {
    const res = await fetch('/api/admin/withdrawals/action', {
        method: 'POST',
        headers: {'Content-Type': 'application/json'},
        body: JSON.stringify({ withdraw_id: id, action })
    });
    const data = await res.json();
    showToast(data.message);
    loadAdminData();
}

async function adminPostNotice(e) {
    e.preventDefault();
    const res = await fetch('/api/admin/notices', {
        method: 'POST',
        headers: {'Content-Type': 'application/json'},
        body: JSON.stringify({
            title: document.getElementById('nTitle').value,
            message: document.getElementById('nMessage').value
        })
    });
    const data = await res.json();
    showToast(data.message);
    e.target.reset();
}

async function adminReplyTicket(ticketId) {
    const reply = document.getElementById(`rep-${ticketId}`).value;
    if (!reply) return;
    const res = await fetch('/api/admin/tickets/reply', {
        method: 'POST',
        headers: {'Content-Type': 'application/json'},
        body: JSON.stringify({ ticket_id: ticketId, reply })
    });
    const data = await res.json();
    showToast(data.message);
    loadAdminData();
}
