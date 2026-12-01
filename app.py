import os
import sqlite3
import random
import string
from datetime import datetime, date
from functools import wraps
from flask import Flask, render_template, request, jsonify, session, redirect, url_for
from werkzeug.security import generate_password_hash, check_password_hash

app = Flask(__name__)
app.secret_key = 'q_earning_super_secret_key_2026'
DB_NAME = 'q_earning.db'

def get_db():
    conn = sqlite3.connect(DB_NAME)
    conn.row_factory = sqlite3.Row
    return conn

def generate_ref_code():
    return 'QE' + ''.join(random.choices(string.ascii_uppercase + string.digits, k=6))

def init_db():
    conn = get_db()
    c = conn.cursor()
    
    # Users Table (with Anti-Fake device_fingerprint & IP tracking)
    c.execute('''CREATE TABLE IF NOT EXISTS users (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        name TEXT NOT NULL,
        email TEXT UNIQUE NOT NULL,
        password TEXT NOT NULL,
        balance REAL DEFAULT 0.0,
        total_earned REAL DEFAULT 0.0,
        total_withdrawn REAL DEFAULT 0.0,
        referral_code TEXT UNIQUE NOT NULL,
        referred_by TEXT,
        device_fingerprint TEXT NOT NULL,
        ip_address TEXT,
        is_banned INTEGER DEFAULT 0,
        is_flagged INTEGER DEFAULT 0,
        role TEXT DEFAULT 'user',
        last_checkin TEXT,
        checkin_streak INTEGER DEFAULT 0,
        created_at TEXT DEFAULT CURRENT_TIMESTAMP
    )''')

    # Tasks Table
    c.execute('''CREATE TABLE IF NOT EXISTS tasks (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        title TEXT NOT NULL,
        category TEXT NOT NULL,
        reward REAL NOT NULL,
        duration INTEGER DEFAULT 10,
        url TEXT NOT NULL,
        description TEXT,
        status TEXT DEFAULT 'active'
    )''')

    # Completed Tasks Log
    c.execute('''CREATE TABLE IF NOT EXISTS user_tasks (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        user_id INTEGER NOT NULL,
        task_id INTEGER NOT NULL,
        completed_at TEXT DEFAULT CURRENT_TIMESTAMP
    )''')

    # Withdrawals Table
    c.execute('''CREATE TABLE IF NOT EXISTS withdrawals (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        user_id INTEGER NOT NULL,
        method TEXT NOT NULL,
        account_number TEXT NOT NULL,
        amount REAL NOT NULL,
        status TEXT DEFAULT 'pending',
        created_at TEXT DEFAULT CURRENT_TIMESTAMP
    )''')

    # Notices Table
    c.execute('''CREATE TABLE IF NOT EXISTS notices (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        title TEXT NOT NULL,
        message TEXT NOT NULL,
        created_at TEXT DEFAULT CURRENT_TIMESTAMP
    )''')

    # Support Tickets Table
    c.execute('''CREATE TABLE IF NOT EXISTS support_tickets (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        user_id INTEGER NOT NULL,
        subject TEXT NOT NULL,
        message TEXT NOT NULL,
        reply TEXT,
        status TEXT DEFAULT 'open',
        created_at TEXT DEFAULT CURRENT_TIMESTAMP
    )''')

    # Seed Default Admin & Demo User if empty
    c.execute("SELECT COUNT(*) FROM users")
    if c.fetchone()[0] == 0:
        admin_pw = generate_password_hash('admin123')
        user_pw = generate_password_hash('user123')
        c.execute('''INSERT INTO users (name, email, password, balance, total_earned, referral_code, device_fingerprint, role)
                     VALUES (?, ?, ?, ?, ?, ?, ?, ?)''',
                  ('Super Admin', 'admin@qearning.com', admin_pw, 5000.0, 5000.0, 'QEADMIN1', 'ADMIN_DEVICE_01', 'admin'))
        c.execute('''INSERT INTO users (name, email, password, balance, total_earned, referral_code, device_fingerprint, role)
                     VALUES (?, ?, ?, ?, ?, ?, ?, ?)''',
                  ('Tanvir Ahmed', 'user@qearning.com', user_pw, 125.50, 325.50, 'QETANVIR', 'USER_DEVICE_01', 'user'))

    # Seed Default Tasks
    c.execute("SELECT COUNT(*) FROM tasks")
    if c.fetchone()[0] == 0:
        sample_tasks = [
            ('বিজ্ঞাপন লিংক ভিজিট করুন (১৫ সেকেন্ড)', 'link', 5.00, 15, 'https://example.com', 'লিংকে ক্লিক করে ১৫ সেকেন্ড অপেক্ষা করুন।'),
            ('ইউটিউব টেক রিভিউ ভিডিও দেখুন', 'video', 12.00, 20, 'https://youtube.com', 'সম্পূর্ণ ভিডিওটি দেখে রিওয়ার্ড সংগ্রহ করুন।'),
            ('Q-Wallet অ্যান্ড্রয়েড অ্যাপ ইনস্টল', 'app', 35.00, 10, 'https://play.google.com', 'অ্যাপটি ইনস্টল করে ওপেন করুন।'),
            ('দৈনিক ক্রেতা জরিপ (Survey)', 'survey', 25.00, 15, 'https://example.com/survey', '৫টি সহজ প্রশ্নের উত্তর দিন।'),
            ('অফিসিয়াল ফেসবুক পেজ ফলো করুন', 'social', 8.00, 10, 'https://facebook.com', 'পেজটি লাইক এবং ফলো করুন।')
        ]
        c.executemany('INSERT INTO tasks (title, category, reward, duration, url, description) VALUES (?, ?, ?, ?, ?, ?)', sample_tasks)

    # Seed Default Notice
    c.execute("SELECT COUNT(*) FROM notices")
    if c.fetchone()[0] == 0:
        c.execute("INSERT INTO notices (title, message) VALUES (?, ?)",
                  ('Q_earning প্ল্যাটফর্মে স্বাগতম!', 'প্রতিদিন ডেইলি চেক-ইন করুন এবং ৩ লেভেল পর্যন্ত রেফারেল কমিশন (১০%, ৫%, ২%) উপভোগ করুন। ফেক অ্যাকাউন্ট খুললে আইডি স্থায়ীভাবে ব্যান করা হবে।'))

    conn.commit()
    conn.close()

# Auth Decorators
def login_required(f):
    @wraps(f)
    def decorated(*args, **kwargs):
        if 'user_id' not in session:
            return jsonify({'error': 'অনুগ্রহ করে প্রথমে লগইন করুন'}), 401
        return f(*args, **kwargs)
    return decorated

def admin_required(f):
    @wraps(f)
    def decorated(*args, **kwargs):
        if 'user_id' not in session or session.get('role') != 'admin':
            return jsonify({'error': 'অ্যাডমিন অ্যাক্সেস প্রয়োজন'}), 403
        return f(*args, **kwargs)
    return decorated

# Routes
@app.route('/')
def index():
    return render_template('index.html')

@app.route('/api/auth/register', methods=['POST'])
def register():
    data = request.json
    name = data.get('name', '').strip()
    email = data.get('email', '').strip().lower()
    password = data.get('password', '')
    ref_by = data.get('referred_by', '').strip().upper()
    fingerprint = data.get('fingerprint', '').strip()
    ip_addr = request.remote_addr

    if not name or not email or not password or not fingerprint:
        return jsonify({'error': 'সবগুলো ঘর সঠিকভাবে পূরণ করুন।'}), 400

    conn = get_db()
    c = conn.cursor()

    # Anti-Fake / Multi-Account Detection (Check Device Fingerprint & IP)
    c.execute("SELECT id, email FROM users WHERE device_fingerprint = ?", (fingerprint,))
    existing_device = c.fetchone()
    if existing_device:
        conn.close()
        return jsonify({'error': 'সতর্কতা: এই ডিভাইস থেকে ইতিমধ্যে একটি অ্যাকাউন্ট খোলা হয়েছে! মাল্টি-অ্যাকাউন্ট অনুমোদিত নয়।'}), 403

    c.execute("SELECT id FROM users WHERE email = ?", (email,))
    if c.fetchone():
        conn.close()
        return jsonify({'error': 'এই ইমেইল দিয়ে ইতিমধ্যে অ্যাকাউন্ট রয়েছে।'}), 400

    # Validate referral code if provided
    valid_ref = None
    if ref_by:
        c.execute("SELECT referral_code FROM users WHERE referral_code = ?", (ref_by,))
        if c.fetchone():
            valid_ref = ref_by

    hashed_pw = generate_password_hash(password)
    new_ref_code = generate_ref_code()

    c.execute('''INSERT INTO users (name, email, password, balance, total_earned, referral_code, referred_by, device_fingerprint, ip_address)
                 VALUES (?, ?, ?, 10.0, 10.0, ?, ?, ?, ?)''',
              (name, email, hashed_pw, new_ref_code, valid_ref, fingerprint, ip_addr))
    conn.commit()
    conn.close()
    return jsonify({'message': 'সাইন আপ সফল হয়েছে! সাইন আপ বোনাস ৳১০.০০ যুক্ত হয়েছে। এখন লগইন করুন।'})

@app.route('/api/auth/login', methods=['POST'])
def login():
    data = request.json
    email = data.get('email', '').strip().lower()
    password = data.get('password', '')

    conn = get_db()
    c = conn.cursor()
    c.execute("SELECT * FROM users WHERE email = ?", (email,))
    user = c.fetchone()
    conn.close()

    if not user or not check_password_hash(user['password'], password):
        return jsonify({'error': 'ভুল ইমেইল অথবা পাসওয়ার্ড!'}), 401

    if user['is_banned'] == 1:
        return jsonify({'error': 'নিয়ম ভঙ্গ বা মাল্টি-অ্যাকাউন্টের কারণে আপনার অ্যাকাউন্টটি ব্যান করা হয়েছে।'}), 403

    session['user_id'] = user['id']
    session['role'] = user['role']
    return jsonify({'message': 'লগইন সফল হয়েছে!', 'role': user['role']})

@app.route('/api/auth/reset-password', methods=['POST'])
def reset_password():
    data = request.json
    email = data.get('email', '').strip().lower()
    new_password = data.get('new_password', '')

    if len(new_password) < 6:
        return jsonify({'error': 'নতুন পাসওয়ার্ড কমপক্ষে ৬ অক্ষরের হতে হবে।'}), 400

    conn = get_db()
    c = conn.cursor()
    c.execute("SELECT id FROM users WHERE email = ?", (email,))
    user = c.fetchone()
    if not user:
        conn.close()
        return jsonify({'error': 'এই ইমেইলে কোনো অ্যাকাউন্ট পাওয়া যায়নি।'}), 404

    hashed_pw = generate_password_hash(new_password)
    c.execute("UPDATE users SET password = ? WHERE email = ?", (hashed_pw, email))
    conn.commit()
    conn.close()
    return jsonify({'message': 'পাসওয়ার্ড সফলভাবে রিসেট হয়েছে! নতুন পাসওয়ার্ড দিয়ে লগইন করুন।'})

@app.route('/api/auth/logout', methods=['POST'])
def logout():
    session.clear()
    return jsonify({'message': 'লগআউট সম্পন্ন হয়েছে।'})

@app.route('/api/user/dashboard', methods=['GET'])
@login_required
def user_dashboard():
    uid = session['user_id']
    conn = get_db()
    c = conn.cursor()

    c.execute("SELECT * FROM users WHERE id = ?", (uid,))
    user = dict(c.fetchone())
    user.pop('password', None)

    if user['is_banned'] == 1:
        session.clear()
        return jsonify({'error': 'অ্যাকাউন্ট ব্যান করা হয়েছে'}), 403

    # Active tasks & whether completed today
    today_str = date.today().isoformat()
    c.execute("SELECT * FROM tasks WHERE status = 'active'")
    tasks = []
    for row in c.fetchall():
        t = dict(row)
        c.execute("SELECT id FROM user_tasks WHERE user_id = ? AND task_id = ? AND date(completed_at) = ?", (uid, t['id'], today_str))
        t['completed_today'] = bool(c.fetchone())
        tasks.append(t)

    # Multi-level Referrals (Level 1, 2, 3)
    c.execute("SELECT name, email, created_at FROM users WHERE referred_by = ?", (user['referral_code'],))
    level1 = [dict(r) for r in c.fetchall()]
    
    level2_count = 0
    level3_count = 0
    c.execute("SELECT referral_code FROM users WHERE referred_by = ?", (user['referral_code'],))
    for l1 in c.fetchall():
        c.execute("SELECT referral_code FROM users WHERE referred_by = ?", (l1['referral_code'],))
        l2_rows = c.fetchall()
        level2_count += len(l2_rows)
        for l2 in l2_rows:
            c.execute("SELECT COUNT(*) FROM users WHERE referred_by = ?", (l2['referral_code'],))
            level3_count += c.fetchone()[0]

    # Withdrawals
    c.execute("SELECT * FROM withdrawals WHERE user_id = ? ORDER BY id DESC", (uid,))
    withdrawals = [dict(w) for w in c.fetchall()]

    # Notices
    c.execute("SELECT * FROM notices ORDER BY id DESC")
    notices = [dict(n) for n in c.fetchall()]

    # Support Tickets
    c.execute("SELECT * FROM support_tickets WHERE user_id = ? ORDER BY id DESC", (uid,))
    tickets = [dict(tk) for tk in c.fetchall()]

    conn.close()
    return jsonify({
        'user': user,
        'tasks': tasks,
        'referrals': {
            'level1': level1,
            'level1_count': len(level1),
            'level2_count': level2_count,
            'level3_count': level3_count
        },
        'withdrawals': withdrawals,
        'notices': notices,
        'tickets': tickets,
        'checked_in_today': (user['last_checkin'] == today_str)
    })

@app.route('/api/user/profile', methods=['POST'])
@login_required
def update_profile():
    uid = session['user_id']
    data = request.json
    name = data.get('name', '').strip()
    if not name:
        return jsonify({'error': 'নাম খালি রাখা যাবে না'}), 400
    conn = get_db()
    conn.execute("UPDATE users SET name = ? WHERE id = ?", (name, uid))
    conn.commit()
    conn.close()
    return jsonify({'message': 'প্রোফাইল আপডেট হয়েছে!'})

@app.route('/api/user/checkin', methods=['POST'])
@login_required
def daily_checkin():
    uid = session['user_id']
    today_str = date.today().isoformat()
    conn = get_db()
    c = conn.cursor()
    c.execute("SELECT last_checkin, checkin_streak FROM users WHERE id = ?", (uid,))
    user = c.fetchone()

    if user['last_checkin'] == today_str:
        conn.close()
        return jsonify({'error': 'আজকের ডেইলি বোনাস ইতিমধ্যে সংগ্রহ করেছেন!'}), 400

    new_streak = (user['checkin_streak'] % 7) + 1
    bonus = round(5.0 + (new_streak * 1.5), 2)

    c.execute('''UPDATE users SET balance = balance + ?, total_earned = total_earned + ?,
                 last_checkin = ?, checkin_streak = ? WHERE id = ?''',
              (bonus, bonus, today_str, new_streak, uid))
    conn.commit()
    conn.close()
    return jsonify({'message': f'অভিনন্দন! দিন {new_streak} এর ডেইলি চেক-ইন বোনাস ৳{bonus} যুক্ত হয়েছে।'})

@app.route('/api/user/complete-task', methods=['POST'])
@login_required
def complete_task():
    uid = session['user_id']
    task_id = request.json.get('task_id')
    today_str = date.today().isoformat()

    conn = get_db()
    c = conn.cursor()
    c.execute("SELECT * FROM tasks WHERE id = ? AND status = 'active'", (task_id,))
    task = c.fetchone()
    if not task:
        conn.close()
        return jsonify({'error': 'টাস্কটি পাওয়া যায়নি'}), 404

    c.execute("SELECT id FROM user_tasks WHERE user_id = ? AND task_id = ? AND date(completed_at) = ?", (uid, task_id, today_str))
    if c.fetchone():
        conn.close()
        return jsonify({'error': 'আপনি আজ এই টাস্কটি সম্পন্ন করেছেন!'}), 400

    reward = task['reward']
    c.execute("UPDATE users SET balance = balance + ?, total_earned = total_earned + ? WHERE id = ?", (reward, reward, uid))
    c.execute("INSERT INTO user_tasks (user_id, task_id) VALUES (?, ?)", (uid, task_id))

    # 3-Level Referral Commission (Level 1: 10%, Level 2: 5%, Level 3: 2%)
    c.execute("SELECT referred_by FROM users WHERE id = ?", (uid,))
    curr_ref = c.fetchone()['referred_by']
    rates = [0.10, 0.05, 0.02]

    for rate in rates:
        if not curr_ref:
            break
        c.execute("SELECT id, referred_by FROM users WHERE referral_code = ? AND is_banned = 0", (curr_ref,))
        ref_user = c.fetchone()
        if ref_user:
            comm = round(reward * rate, 2)
            c.execute("UPDATE users SET balance = balance + ?, total_earned = total_earned + ? WHERE id = ?",
                      (comm, comm, ref_user['id']))
            curr_ref = ref_user['referred_by']
        else:
            break

    conn.commit()
    conn.close()
    return jsonify({'message': f'টাস্ক সম্পন্ন! ৳{reward} আপনার ব্যালেন্সে যোগ হয়েছে।'})

@app.route('/api/user/withdraw', methods=['POST'])
@login_required
def request_withdraw():
    uid = session['user_id']
    data = request.json
    method = data.get('method')
    account = data.get('account_number', '').strip()
    try:
        amount = float(data.get('amount', 0))
    except ValueError:
        amount = 0

    if amount < 50:
        return jsonify({'error': 'সর্বনিম্ন উইথড্র পরিমাণ ৳৫০.০০'}), 400
    if not account:
        return jsonify({'error': 'অ্যাকাউন্ট নম্বর দিন'}), 400

    conn = get_db()
    c = conn.cursor()
    c.execute("SELECT balance FROM users WHERE id = ?", (uid,))
    user = c.fetchone()

    if user['balance'] < amount:
        conn.close()
        return jsonify({'error': 'আপনার অ্যাকাউন্টে পর্যাপ্ত ব্যালেন্স নেই!'}), 400

    c.execute("UPDATE users SET balance = balance - ? WHERE id = ?", (amount, uid))
    c.execute("INSERT INTO withdrawals (user_id, method, account_number, amount) VALUES (?, ?, ?, ?)",
              (uid, method, account, amount))
    conn.commit()
    conn.close()
    return jsonify({'message': 'উইথড্র রিকোয়েস্ট সফলভাবে পাঠানো হয়েছে!'})

@app.route('/api/user/support', methods=['POST'])
@login_required
def create_ticket():
    uid = session['user_id']
    data = request.json
    subject = data.get('subject', '').strip()
    message = data.get('message', '').strip()
    if not subject or not message:
        return jsonify({'error': 'বিষয় এবং বিস্তারিত লিখুন'}), 400

    conn = get_db()
    conn.execute("INSERT INTO support_tickets (user_id, subject, message) VALUES (?, ?, ?)", (uid, subject, message))
    conn.commit()
    conn.close()
    return jsonify({'message': 'আপনার সাপোর্ট মেসেজ পাঠানো হয়েছে!'})

# ================= ADMIN APIs =================
@app.route('/api/admin/overview', methods=['GET'])
@admin_required
def admin_overview():
    conn = get_db()
    c = conn.cursor()

    c.execute("SELECT COUNT(*) FROM users WHERE role = 'user'")
    total_users = c.fetchone()[0]

    c.execute("SELECT COALESCE(SUM(balance), 0) FROM users WHERE role = 'user'")
    total_user_balance = round(c.fetchone()[0], 2)

    c.execute("SELECT COALESCE(SUM(amount), 0) FROM withdrawals WHERE status = 'approved'")
    total_paid = round(c.fetchone()[0], 2)

    c.execute("SELECT COUNT(*) FROM withdrawals WHERE status = 'pending'")
    pending_withdrawals = c.fetchone()[0]

    c.execute("SELECT id, name, email, balance, total_earned, referral_code, device_fingerprint, ip_address, is_banned, role FROM users ORDER BY id DESC")
    users = [dict(u) for u in c.fetchall()]

    # Detect suspicious duplicate IPs
    ip_counts = {}
    for u in users:
        ip = u['ip_address'] or 'unknown'
        ip_counts[ip] = ip_counts.get(ip, 0) + 1
    for u in users:
        ip = u['ip_address'] or 'unknown'
        u['suspicious'] = (ip != 'unknown' and ip_counts[ip] > 1)

    c.execute("SELECT * FROM tasks ORDER BY id DESC")
    tasks = [dict(t) for t in c.fetchall()]

    c.execute('''SELECT w.*, u.name as user_name, u.email as user_email 
                 FROM withdrawals w JOIN users u ON w.user_id = u.id ORDER BY w.id DESC''')
    withdrawals = [dict(w) for w in c.fetchall()]

    c.execute("SELECT * FROM notices ORDER BY id DESC")
    notices = [dict(n) for n in c.fetchall()]

    c.execute('''SELECT t.*, u.name as user_name, u.email as user_email 
                 FROM support_tickets t JOIN users u ON t.user_id = u.id ORDER BY t.id DESC''')
    tickets = [dict(tk) for tk in c.fetchall()]

    conn.close()
    return jsonify({
        'stats': {
            'total_users': total_users,
            'total_user_balance': total_user_balance,
            'total_paid': total_paid,
            'pending_withdrawals': pending_withdrawals
        },
        'users': users,
        'tasks': tasks,
        'withdrawals': withdrawals,
        'notices': notices,
        'tickets': tickets
    })

@app.route('/api/admin/tasks', methods=['POST'])
@admin_required
def admin_add_task():
    data = request.json
    conn = get_db()
    conn.execute("INSERT INTO tasks (title, category, reward, duration, url, description) VALUES (?, ?, ?, ?, ?, ?)",
                 (data['title'], data['category'], float(data['reward']), int(data['duration']), data['url'], data.get('description', '')))
    conn.commit()
    conn.close()
    return jsonify({'message': 'নতুন টাস্ক যুক্ত হয়েছে!'})

@app.route('/api/admin/tasks/<int:task_id>', methods=['DELETE'])
@admin_required
def admin_delete_task(task_id):
    conn = get_db()
    conn.execute("DELETE FROM tasks WHERE id = ?", (task_id,))
    conn.commit()
    conn.close()
    return jsonify({'message': 'টাস্ক মুছে ফেলা হয়েছে।'})

@app.route('/api/admin/users/toggle-ban', methods=['POST'])
@admin_required
def admin_toggle_ban():
    uid = request.json.get('user_id')
    conn = get_db()
    c = conn.cursor()
    c.execute("SELECT is_banned FROM users WHERE id = ?", (uid,))
    u = c.fetchone()
    if u:
        new_status = 0 if u['is_banned'] == 1 else 1
        c.execute("UPDATE users SET is_banned = ? WHERE id = ?", (new_status, uid))
        conn.commit()
    conn.close()
    return jsonify({'message': 'ইউজারের স্ট্যাটাস পরিবর্তন করা হয়েছে।'})

@app.route('/api/admin/users/adjust-balance', methods=['POST'])
@admin_required
def admin_adjust_balance():
    uid = request.json.get('user_id')
    amount = float(request.json.get('amount', 0))
    conn = get_db()
    conn.execute("UPDATE users SET balance = balance + ? WHERE id = ?", (amount, uid))
    conn.commit()
    conn.close()
    return jsonify({'message': 'ইউজারের ব্যালেন্স আপডেট করা হয়েছে।'})

@app.route('/api/admin/withdrawals/action', methods=['POST'])
@admin_required
def admin_withdraw_action():
    wid = request.json.get('withdraw_id')
    action = request.json.get('action') # 'approved' or 'rejected'
    conn = get_db()
    c = conn.cursor()
    c.execute("SELECT * FROM withdrawals WHERE id = ?", (wid,))
    wd = c.fetchone()

    if wd and wd['status'] == 'pending':
        if action == 'approved':
            c.execute("UPDATE users SET total_withdrawn = total_withdrawn + ? WHERE id = ?", (wd['amount'], wd['user_id']))
        elif action == 'rejected':
            c.execute("UPDATE users SET balance = balance + ? WHERE id = ?", (wd['amount'], wd['user_id']))
        c.execute("UPDATE withdrawals SET status = ? WHERE id = ?", (action, wid))
        conn.commit()
    conn.close()
    return jsonify({'message': f'উইথড্র রিকোয়েস্ট {action} করা হয়েছে!'})

@app.route('/api/admin/notices', methods=['POST'])
@admin_required
def admin_add_notice():
    data = request.json
    conn = get_db()
    conn.execute("INSERT INTO notices (title, message) VALUES (?, ?)", (data['title'], data['message']))
    conn.commit()
    conn.close()
    return jsonify({'message': 'নতুন নোটিশ প্রকাশিত হয়েছে!'})

@app.route('/api/admin/tickets/reply', methods=['POST'])
@admin_required
def admin_reply_ticket():
    data = request.json
    conn = get_db()
    conn.execute("UPDATE support_tickets SET reply = ?, status = 'closed' WHERE id = ?", (data['reply'], data['ticket_id']))
    conn.commit()
    conn.close()
    return jsonify({'message': 'সাপোর্ট টিকেটের উত্তর পাঠানো হয়েছে!'})

if __name__ == '__main__':
    init_db()
    app.run(debug=True, host='0.0.0.0', port=5000)
