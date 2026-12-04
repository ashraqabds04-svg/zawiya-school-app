from fastapi import FastAPI, Request, Form, Depends, HTTPException
from fastapi.responses import HTMLResponse, RedirectResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from starlette.middleware.sessions import SessionMiddleware
from itsdangerous import URLSafeSerializer
import sqlite3, hashlib, secrets
from pathlib import Path

BASE=Path(__file__).resolve().parent
DB=BASE/'data'/'school.db'
app=FastAPI(title='Zawiya School Communication System')

# SECURITY FIX: Made the secret key permanent so you don't get logged out when saving
app.add_middleware(SessionMiddleware, secret_key="zawiya_school_permanent_secret_key_2024", same_site='lax', https_only=True)
app.mount('/static', StaticFiles(directory=BASE/'static'), name='static')

def conn():
    c=sqlite3.connect(DB); c.row_factory=sqlite3.Row; return c

def pw_hash(p): return hashlib.sha256(p.encode()).hexdigest()

def init_db():
    DB.parent.mkdir(exist_ok=True)
    c=conn()
    c.executescript('''
    CREATE TABLE IF NOT EXISTS users(id INTEGER PRIMARY KEY, username TEXT UNIQUE, password TEXT, role TEXT, full_name TEXT);
    CREATE TABLE IF NOT EXISTS students(id INTEGER PRIMARY KEY, name TEXT, grade TEXT, parent_id INTEGER, teacher_id INTEGER, fee_balance REAL DEFAULT 0);
    CREATE TABLE IF NOT EXISTS attendance(id INTEGER PRIMARY KEY, student_id INTEGER, date TEXT, status TEXT, comment TEXT);
    CREATE TABLE IF NOT EXISTS homework(id INTEGER PRIMARY KEY, teacher_id INTEGER, grade TEXT, subject TEXT, title TEXT, due_date TEXT, details TEXT);
    CREATE TABLE IF NOT EXISTS messages(id INTEGER PRIMARY KEY, sender_id INTEGER, recipient_id INTEGER, subject TEXT, body TEXT, created_at TEXT DEFAULT CURRENT_TIMESTAMP, read INTEGER DEFAULT 0);
    CREATE TABLE IF NOT EXISTS announcements(id INTEGER PRIMARY KEY, author_id INTEGER, audience TEXT, priority TEXT, title TEXT, body TEXT, created_at TEXT DEFAULT CURRENT_TIMESTAMP);
    CREATE TABLE IF NOT EXISTS fees(id INTEGER PRIMARY KEY, student_id INTEGER, period TEXT, amount REAL, status TEXT);
    ''')
    users=[
      ('admin','admin123','admin','School Administrator'),
      ('teacher1','teacher123','teacher','Abebe H. (KG Teacher)'),
      ('parent1','parent123','parent','Ahmed Ali (Parent)')]
    for u in users:
      c.execute('INSERT OR IGNORE INTO users(username,password,role,full_name) VALUES(?,?,?,?)',(u[0],pw_hash(u[1]),u[2],u[3]))
    parent=c.execute("SELECT id FROM users WHERE username='parent1'").fetchone()['id']
    teacher=c.execute("SELECT id FROM users WHERE username='teacher1'").fetchone()['id']
    c.execute("INSERT OR IGNORE INTO students(id,name,grade,parent_id,teacher_id,fee_balance) VALUES(1,'Sara Ahmed','KG',?,?,0)",(parent,teacher))
    for d,s,co in [('2026-08-01','Present',''),('2026-08-02','Present',''),('2026-08-03','Leave','Approved')]:
      c.execute('INSERT OR IGNORE INTO attendance(student_id,date,status,comment) VALUES(1,?,?,?)',(d,s,co))
    c.execute("INSERT OR IGNORE INTO homework(id,teacher_id,grade,subject,title,due_date,details) VALUES(1,?,'KG','Mathematics','Counting practice','2026-08-05','Complete workbook exercise.')",(teacher,))
    c.execute("INSERT OR IGNORE INTO homework(id,teacher_id,grade,subject,title,due_date,details) VALUES(2,?,'KG','English','Reading exercise','2026-08-06','Read the assigned passage.')",(teacher,))
    c.execute("INSERT OR IGNORE INTO announcements(id,author_id,audience,priority,title,body) VALUES(1,?,'All Parents','Normal','Parent–Teacher Meeting','Meeting information will be shared by the school administration.')",(c.execute("SELECT id FROM users WHERE username='admin'").fetchone()['id'],))
    c.commit(); c.close()
init_db()

STYLE='''<style>body{font-family:Arial;margin:0;background:#f5f7fa;color:#1f2937}.bar{background:#1F4E78;color:white;padding:16px}.wrap{max-width:1050px;margin:auto;padding:18px}.grid{display:grid;grid-template-columns:repeat(3,1fr);gap:12px}.card{background:white;border:1px solid #dbe2ea;border-radius:10px;padding:15px;margin-bottom:14px}.big{font-size:28px;font-weight:bold;color:#1F4E78}table{width:100%;border-collapse:collapse}th,td{padding:9px;border-bottom:1px solid #ddd;text-align:left}th{background:#eef5fa}input,select,textarea{width:100%;padding:9px;border:1px solid #ccd5df;border-radius:7px;box-sizing:border-box;margin:4px 0 10px}button,.btn{background:#1F4E78;color:white;border:0;border-radius:7px;padding:9px 14px;text-decoration:none;cursor:pointer}.muted{color:#6b7280}.notice{padding:12px;background:#eef5fa;border-left:4px solid #1F4E78;border-radius:7px}.nav{display:flex;gap:10px;flex-wrap:wrap;margin-top:8px}.nav a{color:white;text-decoration:none}.logout{float:right}.row{display:flex;gap:12px}.row>*{flex:1}@media(max-width:800px){.grid{grid-template-columns:1fr}.row{display:block}}</style>'''

def page(title, body, user=None):
    nav=''
    if user:
        nav = '<a href="/">Dashboard</a>'
        if user['role'] == 'teacher':
            nav += ' | <a href="/teacher/students">My Students</a> | <a href="/attendance">Attendance</a> | <a href="/homework">Homework</a> | <a href="/message">Messages</a>'
        elif user['role'] == 'parent':
            nav += ' | <a href="/child">My Child</a> | <a href="/messages">Messages</a>'
        else:
            nav += ' | <a href="/admin/announcements">Announcements</a> | <a href="/admin/users">Users</a>'
        
        nav += ' | <a href="/logout" class="logout">Logout</a>'

    return HTMLResponse(f'<!doctype html><html><head><meta name="viewport" content="width=device-width,initial-scale=1"><title>{title}</title>{STYLE}</head><body><div class="bar"><b>ZAWIYA SCHOOL</b><div class="nav">{nav}</div></div><div class="wrap">{body}</div></body></html>')

def current(req):
    uid=req.session.get('uid')
    if not uid: return None
    c=conn(); u=c.execute('SELECT * FROM users WHERE id=?',(uid,)).fetchone(); c.close(); return u

def require(req, role=None):
    u=current(req)
    if not u: raise HTTPException(303, headers={'Location':'/login'})
    if role and u['role']!=role: raise HTTPException(403,'Not authorized')
    return u

@app.get('/login', response_class=HTMLResponse)
def login():
    return page('Login','''
    <div class="card" style="max-width: 500px; margin: 40px auto;">
        <h2>School Communication Login</h2>
        <p class="muted">Prototype accounts are included for testing.</p>
        <form method="post">
            <label>Username</label><input name="username" required>
            <label>Password</label><input name="password" type="password" required>
            <button style="width: 100%; margin-top: 10px;">Login</button>
        </form>
        <p style="text-align: center; margin-top: 15px;">
            Don't have an account? <a href="/register" style="color: #2563eb; font-weight: bold;">Register here</a>
        </p>
        <p style="text-align: center; font-size: 12px; margin-top: 20px;" class="muted"><b>Demo:</b> parent1 / parent123 · teacher1 / teacher123 · admin / admin123</p>
    </div>
    ''')
@app.post('/login')
def do_login(request:Request, username:str=Form(...), password:str=Form(...)):
    c=conn(); u=c.execute('SELECT * FROM users WHERE username=? AND password=?',(username,pw_hash(password))).fetchone(); c.close()
    if not u: return page('Login','<div class="notice">Invalid username or password.</div><p><a href="/login">Try again</a></p>')
    request.session['uid']=u['id']; return RedirectResponse('/',status_code=303)

@app.get('/logout')
def logout(request:Request): request.session.clear(); return RedirectResponse('/login',303)

@app.get('/',response_class=HTMLResponse)
def dashboard(request:Request):
    u=require(request); c=conn()
    
    if u['role']=='parent':
        # Fetch ALL children for this parent
        children = c.execute('SELECT * FROM students WHERE parent_id=?',(u['id'],)).fetchall()
        
        msg=c.execute('SELECT COUNT(*) n FROM messages WHERE recipient_id=? AND read=0',(u['id'],)).fetchone()['n']
        recent=c.execute('SELECT * FROM announcements ORDER BY id DESC LIMIT 3').fetchall()
        
        if not children:
            body = '<h2>Parent Dashboard</h2><div class="notice">No students are linked to your account yet. Please contact the school admin.</div>'
        else:
            # Build a card for each child
            children_html = ''
            for st in children:
                at=c.execute("SELECT COUNT(*) n FROM attendance WHERE student_id=? AND status='Present'",(st['id'],)).fetchone()['n']
                
                # Fetch homework for this specific child's grade
                homeworks=c.execute('SELECT * FROM homework WHERE grade=? ORDER BY due_date ASC', (st['grade'],)).fetchall()
                hw_html = ''.join(f'<div class="card" style="border-left: 4px solid #1F4E78; margin-bottom:10px;"><b>{h["subject"]}: {h["title"]}</b><br><span class="muted">Due: {h["due_date"]}</span><p>{h["details"]}</p></div>' for h in homeworks)
                if not homeworks:
                    hw_html = '<div class="notice">No homework assigned yet.</div>'

                children_html += f'''
                <div class="card" style="margin-bottom: 30px;">
                    <h3 style="color:#1F4E78; font-size: 24px;">{st["name"]} ({st["grade"]})</h3>
                    <div class="grid" style="margin-bottom: 15px;">
                        <div class="card" style="background:#f9f9f9;"><h4>Attendance</h4><div class="big">{at}</div><span class="muted">Present records</span></div>
                        <div class="card" style="background:#f9f9f9;"><h4>Fee Balance</h4><div class="big">ETB {st["fee_balance"]:,.2f}</div></div>
                        <div class="card" style="background:#f9f9f9;"><h4>Unread Messages</h4><div class="big">{msg}</div></div>
                    </div>
                    <h4>Recent Homework</h4>
                    {hw_html}
                </div>
                '''

            body = f'''
            <h2>Parent Dashboard</h2>
            <div class="notice"><b>{u["full_name"]}</b></div>
            {children_html}
            <div class="card"><h3>Announcements</h3>{''.join(f'<p><b>{a["title"]}</b> — {a["body"]}</p>' for a in recent)}</div>
            '''
    
    elif u['role']=='teacher':
        n=c.execute('SELECT COUNT(*) n FROM students WHERE teacher_id=?',(u['id'],)).fetchone()['n']
        m=c.execute('SELECT COUNT(*) n FROM messages WHERE recipient_id=? AND read=0',(u['id'],)).fetchone()['n']
        h=c.execute('SELECT COUNT(*) n FROM homework WHERE teacher_id=?',(u['id'],)).fetchone()['n']
        body=f'<h2>Teacher Dashboard</h2><div class="grid"><div class="card"><h3>My Students</h3><div class="big">{n}</div></div><div class="card"><h3>Homework</h3><div class="big">{h}</div></div><div class="card"><h3>Unread Messages</h3><div class="big">{m}</div></div></div><div class="card"><h3>Actions</h3><a class="btn" href="/teacher/students">View My Students</a> <a class="btn" href="/attendance">Record Attendance</a> <a class="btn" href="/homework">Create Homework</a> <a class="btn" href="/message">Message Parent</a></div>'
    
    else:
        s=c.execute('SELECT COUNT(*) n FROM students').fetchone()['n']
        p=c.execute("SELECT COUNT(*) n FROM users WHERE role='parent'").fetchone()['n']
        t=c.execute("SELECT COUNT(*) n FROM users WHERE role='teacher'").fetchone()['n']
        body=f'<h2>Admin Dashboard</h2><div class="grid"><div class="card"><h3>Students</h3><div class="big">{s}</div></div><div class="card"><h3>Teachers</h3><div class="big">{t}</div></div><div class="card"><h3>Parents</h3><div class="big">{p}</div></div></div><div class="card"><h3>Management</h3><a class="btn" href="/admin/announcements">Publish Announcement</a> <a class="btn" href="/admin/users">Manage Users</a> <a class="btn" href="/admin/fees">Manage Fees</a></div>'
    
    c.close(); return page('Dashboard',body,u)

@app.get('/child',response_class=HTMLResponse)
def child(request:Request):
    u=require(request,'parent'); c=conn(); st=c.execute('SELECT * FROM students WHERE parent_id=?',(u['id'],)).fetchone(); rows=c.execute('SELECT * FROM attendance WHERE student_id=? ORDER BY date DESC',(st['id'],)).fetchall(); c.close()
    body=f'<h2>{st["name"]} — {st["grade"]}</h2><div class="card"><h3>Attendance</h3><table><tr><th>Date</th><th>Status</th><th>Comment</th></tr>' + ''.join(f'<tr><td>{r["date"]}</td><td>{r["status"]}</td><td>{r["comment"]}</td></tr>' for r in rows) + '</table></div><div class="card"><b>Fee Balance:</b> ETB {st["fee_balance"]:,.2f}</div>'
    return page('My Child',body,u)

@app.get('/messages',response_class=HTMLResponse)
def messages(request:Request):
    u=require(request,'parent'); c=conn(); rows=c.execute('SELECT m.*,u.full_name sender FROM messages m JOIN users u ON u.id=m.sender_id WHERE recipient_id=? ORDER BY m.id DESC',(u['id'],)).fetchall(); c.execute('UPDATE messages SET read=1 WHERE recipient_id=?',(u['id'],)); c.commit(); c.close()
    body='<h2>Messages</h2><div class="list">' + ''.join(f'<div class="card"><b>{r["subject"]}</b><div class="muted">From {r["sender"]} • {r["created_at"]}</div><p>{r["body"]}</p></div>' for r in rows) or '<div class="notice">No messages yet.</div>' + '</div>'
    return page('Messages',body,u)

@app.get('/attendance',response_class=HTMLResponse)
def attendance(request:Request):
    u=require(request,'teacher'); c=conn()
    
    # Get the teacher's students
    st=c.execute('SELECT * FROM students WHERE teacher_id=?',(u['id'],)).fetchall()
    # Get recent attendance records for the teacher's students
    recent_att = c.execute('''
        SELECT a.*, s.name as student_name 
        FROM attendance a 
        JOIN students s ON a.student_id = s.id 
        WHERE s.teacher_id = ? 
        ORDER BY a.date DESC LIMIT 10
    ''', (u['id'],)).fetchall()
    c.close()
    
    opts=''.join(f'<option value="{s["id"]}">{s["name"]} ({s["grade"]})</option>' for s in st)
    
    # Build the recent attendance table
    att_rows = ''.join(f'''
        <tr>
            <td>{r["date"]}</td>
            <td>{r["student_name"]}</td>
            <td><b>{r["status"]}</b></td>
            <td>{r["comment"]}</td>
        </tr>
    ''' for r in recent_att)
    
    if not recent_att:
        att_rows = '<tr><td colspan="4" class="muted">No attendance recorded yet.</td></tr>'

    body=f'''
    <h2>Record Attendance</h2>
    <div class="card">
        <form method="post">
            <div class="row">
                <div>
                    <label>Student</label>
                    <select name="student_id">{opts}</select>
                </div>
                <div>
                    <label>Date</label>
                    <input type="date" name="date" required id="dateInput">
                </div>
            </div>
            <div class="row">
                <div>
                    <label>Status</label>
                    <select name="status">
                        <option>Present</option>
                        <option>Absent</option>
                        <option>Leave</option>
                    </select>
                </div>
                <div>
                    <label>Comment (Optional)</label>
                    <input name="comment" placeholder="e.g. Sick, family emergency">
                </div>
            </div>
            <button>Save Attendance</button>
        </form>
    </div>

    <div class="card">
        <h3>Recent Attendance Records</h3>
        <table>
            <tr><th>Date</th><th>Student</th><th>Status</th><th>Comment</th></tr>
            {att_rows}
        </table>
    </div>

    <script>
        // Auto-fill today's date
        document.getElementById("dateInput").valueAsDate = new Date();
    </script>
    '''
    return page('Attendance',body,u)

@app.post('/attendance')
def save_attendance(request:Request, student_id:int=Form(...), date:str=Form(...), status:str=Form(...), comment:str=Form('')):
    u=require(request,'teacher'); c=conn()
    # Security check: Make sure the student belongs to this teacher
    owned=c.execute('SELECT 1 FROM students WHERE id=? AND teacher_id=?',(student_id,u['id'])).fetchone()
    if not owned: 
        c.close()
        raise HTTPException(403,'Not authorized')
        
    c.execute('INSERT INTO attendance(student_id,date,status,comment) VALUES(?,?,?,?)',(student_id,date,status,comment))
    c.commit(); c.close() 
    return RedirectResponse('/attendance',303)
@app.get('/homework',response_class=HTMLResponse)
def homework(request:Request):
    u=require(request,'teacher'); c=conn(); rows=c.execute('SELECT * FROM homework WHERE teacher_id=? ORDER BY id DESC',(u['id'],)).fetchall(); c.close()
    body='''<h2>Homework</h2><div class="card"><form method="post"><div class="row"><div><label>Grade</label><input name="grade" value="KG" required></div><div><label>Subject</label><input name="subject" required></div></div><label>Title</label><input name="title" required><div class="row"><div><label>Due Date</label><input type="date" name="due_date" required></div><div><label>Details</label><input name="details"></div></div><button>Publish Homework</button></form></div><div class="card"><table><tr><th>Subject</th><th>Title</th><th>Due</th></tr>''' + ''.join(f'<tr><td>{r["subject"]}</td><td>{r["title"]}</td><td>{r["due_date"]}</td></tr>' for r in rows) + '</table></div>'
    return page('Homework',body,u)

@app.post('/homework')
def save_homework(request:Request, grade:str=Form(...), subject:str=Form(...), title:str=Form(...), due_date:str=Form(...), details:str=Form('')):
    u=require(request,'teacher'); c=conn(); c.execute('INSERT INTO homework(teacher_id,grade,subject,title,due_date,details) VALUES(?,?,?,?,?,?)',(u['id'],grade,subject,title,due_date,details)); c.commit(); c.close(); return RedirectResponse('/homework',303)

@app.get('/messages',response_class=HTMLResponse)
def messages(request:Request):
    u=require(request,'parent'); c=conn()
    
    # 1. Fetch messages for the parent
    rows=c.execute('SELECT m.*,u.full_name sender FROM messages m JOIN users u ON u.id=m.sender_id WHERE recipient_id=? ORDER BY m.id DESC',(u['id'],)).fetchall()
    
    # 2. Mark them as read
    c.execute('UPDATE messages SET read=1 WHERE recipient_id=?',(u['id'],))
    c.commit()
    c.close()
    
    # 3. Build the HTML with a reply form for each message
    msg_html = ''
    for r in rows:
        msg_html += f'''
        <div class="card" style="margin-bottom: 20px;">
            <b style="font-size: 18px;">{r["subject"]}</b>
            <div class="muted">From {r["sender"]} • {r["created_at"]}</div>
            <p style="background: #f9f9f9; padding: 10px; border-radius: 5px;">{r["body"]}</p>
            
            <form method="post" action="/messages/reply" style="margin-top: 15px; border-top: 1px solid #ddd; padding-top: 15px;">
                <input type="hidden" name="recipient_id" value="{r["sender_id"]}">
                <input type="hidden" name="subject" value="Re: {r["subject"]}">
                <label>Reply:</label>
                <textarea name="body" rows="2" required placeholder="Type your reply here..."></textarea>
                <button>Send Reply</button>
            </form>
        </div>
        '''
        
    if not rows:
        msg_html = '<div class="notice">No messages yet.</div>'

    body = f'<h2>Messages</h2><div class="list">{msg_html}</div>'
    return page('Messages',body,u)
@app.post('/messages/reply')
def reply_message(request:Request, recipient_id:int=Form(...), subject:str=Form(...), body:str=Form(...)):
    u=require(request,'parent')
    c=conn()
    # Insert the message where the parent is the SENDER and the teacher is the RECIPIENT
    c.execute('INSERT INTO messages(sender_id,recipient_id,subject,body) VALUES(?,?,?,?)',(u['id'],recipient_id,subject,body))
    c.commit()
    c.close()
    return RedirectResponse('/messages',status_code=303)

@app.post('/message')
def send_message(request:Request, recipient_id:int=Form(...), subject:str=Form(...), body:str=Form(...)):
    u=require(request,'teacher'); c=conn(); c.execute('INSERT INTO messages(sender_id,recipient_id,subject,body) VALUES(?,?,?,?)',(u['id'],recipient_id,subject,body)); c.commit(); c.close(); return RedirectResponse('/',status_code=303)

@app.get('/admin/announcements',response_class=HTMLResponse)
def admin_ann(request:Request):
    u=require(request,'admin'); c=conn(); rows=c.execute('SELECT * FROM announcements ORDER BY id DESC').fetchall(); c.close()
    body='''<h2>Announcements</h2><div class="card"><form method="post"><div class="row"><div><label>Audience</label><select name="audience"><option>All Parents</option><option>Teachers</option><option>KG Parents</option></select></div><div><label>Priority</label><select name="priority"><option>Normal</option><option>Important</option><option>Urgent</option></select></div></div><label>Title</label><input name="title" required><label>Message</label><textarea name="body" rows="4" required></textarea><button>Publish</button></form></div><div class="card">''' + ''.join(f'<p><b>{r["title"]}</b> <span class="muted">[{r["audience"]}]</span><br>{r["body"]}</p>' for r in rows) + '</div>'
    return page('Announcements',body,u)

@app.post('/admin/announcements')
def save_ann(request:Request,audience:str=Form(...),priority:str=Form(...),title:str=Form(...),body:str=Form(...)):
    u=require(request,'admin'); c=conn(); c.execute('INSERT INTO announcements(author_id,audience,priority,title,body) VALUES(?,?,?,?,?)',(u['id'],audience,priority,title,body)); c.commit(); c.close(); return RedirectResponse('/admin/announcements',status_code=303)

# ==========================================
# ADMIN USER CREATION
# ==========================================

# ==========================================
# ADMIN USER CREATION & DELETION
# ==========================================

@app.get('/admin/users',response_class=HTMLResponse)
def users(request:Request):
    u=require(request,'admin'); c=conn(); cur=c.cursor()
    cur.execute('SELECT id,username,role,full_name FROM users ORDER BY role,full_name')
    rows = cur.fetchall()
    c.close()
    
    form_html = '''
    <div class="card">
        <h3>Add New User</h3>
        <form method="post" action="/admin/users">
            <div class="row">
                <div><label>Full Name</label><input name="full_name" required></div>
                <div><label>Username</label><input name="username" required></div>
            </div>
            <div class="row">
                <div><label>Password</label><input name="password" type="password" required></div>
                <div><label>Role</label>
                    <select name="role">
                        <option value="parent">Parent</option>
                        <option value="teacher">Teacher</option>
                        <option value="admin">Admin</option>
                    </select>
                </div>
            </div>
            <button>Create User</button>
        </form>
    </div>
    '''
    
    # Build the table rows with the Delete button
    table_rows = ''.join(f'''
        <tr>
            <td>{r[3]}</td>
            <td>{r[1]}</td>
            <td>{r[2]}</td>
            <td>
                <form method="post" action="/admin/users/delete/{r[0]}" style="display:inline;" onsubmit="return confirm('Are you sure you want to delete this user?');">
                    <button style="background: #ef4444; padding: 5px 10px; font-size: 12px; color: white; border: none; border-radius: 5px; cursor: pointer;">Delete</button>
                </form>
            </td>
        </tr>
    ''' for r in rows)

    body = f'<h2>Users</h2>' + form_html + f'<div class="card"><table><tr><th>Name</th><th>Username</th><th>Role</th><th>Action</th></tr>{table_rows}</table></div><div class="notice">Production deployment should replace demo passwords.</div>'
    
    return page('Users', body, u)

@app.post('/admin/users')
def create_user(request:Request, full_name:str=Form(...), username:str=Form(...), password:str=Form(...), role:str=Form(...)):
    u = require(request, 'admin') 
    c = conn()
    cur = c.cursor()
    try:
        cur.execute('INSERT INTO users(username, password, role, full_name) VALUES(%s,%s,%s,%s)', 
                  (username, pw_hash(password), role, full_name))
        c.commit()
    except Exception as e:
        c.close()
        return page('Error', f'<div class="notice">Error: {e}</div><p><a href="/admin/users">Go back</a></p>', u)
    
    c.close()
    return RedirectResponse('/admin/users', status_code=303)

@app.post('/admin/users/delete/{user_id}')
def delete_user(request: Request, user_id: int):
    u = require(request, 'admin')
    
    # Prevent the Admin from deleting themselves!
    if u['id'] == user_id:
        return page('Error', '<div class="notice" style="background:#fee2e2; color:#991b1b;">You cannot delete your own account!</div><p><a href="/admin/users">Go back</a></p>', u)
        
    c = conn()
    cur = c.cursor()
    cur.execute('DELETE FROM users WHERE id=%s', (user_id,))
    c.commit()
    cur.close()
    c.close()
    return RedirectResponse('/admin/users', status_code=303)
    
    form_html = '''
    <div class="card">
        <h3>Add New User</h3>
        <form method="post" action="/admin/users">
            <div class="row">
                <div><label>Full Name</label><input name="full_name" required></div>
                <div><label>Username</label><input name="username" required></div>
            </div>
            <div class="row">
                <div><label>Password</label><input name="password" type="password" required></div>
                <div><label>Role</label>
                    <select name="role">
                        <option value="parent">Parent</option>
                        <option value="teacher">Teacher</option>
                        <option value="admin">Admin</option>
                    </select>
                </div>
            </div>
            <button>Create User</button>
        </form>
    </div>
    '''
    
    body = '<h2>Users</h2>' + form_html + '<div class="card"><table><tr><th>Name</th><th>Username</th><th>Role</th></tr>' + ''.join(f'<tr><td>{r["full_name"]}</td><td>{r["username"]}</td><td>{r["role"]}</td></tr>' for r in rows) + '</table></div><div class="notice">Production deployment should replace demo passwords, use secure secrets, HTTPS, database backups, and proper password hashing.</div>'
    
    return page('Users', body, u)

@app.post('/admin/users')
def create_user(request:Request, full_name:str=Form(...), username:str=Form(...), password:str=Form(...), role:str=Form(...)):
    u = require(request, 'admin') 
    c = conn()
    try:
        c.execute('INSERT INTO users(username, password, role, full_name) VALUES(?,?,?,?)', 
                  (username, pw_hash(password), role, full_name))
        c.commit()
    except sqlite3.IntegrityError:
        c.close()
        return page('Error', '<div class="notice">Error: Username already exists!</div><p><a href="/admin/users">Go back</a></p>', u)
    
    c.close()
    return RedirectResponse('/admin/users', status_code=303)

# ==========================================
# TEACHER STUDENT LIST & ADD STUDENT
# ==========================================

@app.get('/teacher/students', response_class=HTMLResponse)
def teacher_students(request: Request):
    u = require(request, 'teacher')
    c = conn()
    
    # Get the current students
    students = c.execute('SELECT * FROM students WHERE teacher_id=?', (u['id'],)).fetchall()
    
    # Get a list of all parents so the teacher can assign a student to them
    parents = c.execute("SELECT id, full_name FROM users WHERE role='parent'").fetchall()
    c.close()

    # Build the students table
    table_rows = ''.join(f'''
        <tr>
            <td>{s["name"]}</td>
            <td>{s["grade"]}</td>
            <td>ETB {s["fee_balance"]:,.2f}</td>
        </tr>
    ''' for s in students)
    if not students:
        table_rows = '<tr><td colspan="3" class="muted">No students assigned to you yet.</td></tr>'

    # Build the dropdown menu for parents
    parent_options = ''.join(f'<option value="{p["id"]}">{p["full_name"]}</option>' for p in parents)
    if not parents:
        parent_options = '<option value="">No parents registered yet</option>'

    # Build the page
    body = f'''
    <h2>My Students</h2>
    
    <div class="card">
        <h3>Add New Student</h3>
        <form method="post" action="/teacher/students">
            <div class="row">
                <div><label>Student Name</label><input name="name" required></div>
                <div><label>Grade</label><input name="grade" value="KG" required></div>
            </div>
            <label>Assign to Parent</label>
            <select name="parent_id" required>
                {parent_options}
            </select>
            <button>Add Student</button>
        </form>
    </div>

    <div class="card">
        <table>
            <tr>
                <th>Student Name</th>
                <th>Grade</th>
                <th>Fee Balance</th>
            </tr>
            {table_rows}
        </table>
    </div>
    '''
    return page('My Students', body, u)

@app.post('/teacher/students')
def add_student(request: Request, name: str = Form(...), grade: str = Form(...), parent_id: int = Form(...)):
    u = require(request, 'teacher')
    c = conn()
    # Insert the new student and link them to the teacher and the parent
    c.execute('INSERT INTO students(name, grade, parent_id, teacher_id, fee_balance) VALUES(?,?,?,?,0)', 
              (name, grade, parent_id, u['id']))
    c.commit()
    c.close()
    return RedirectResponse('/teacher/students', status_code=303)
@app.get('/inbox', response_class=HTMLResponse)
def inbox(request: Request):
    u = require(request, 'teacher')
    c = conn()
    # Fetch messages where the teacher is the recipient
    rows = c.execute('SELECT m.*, u.full_name sender FROM messages m JOIN users u ON u.id=m.sender_id WHERE recipient_id=? ORDER BY m.id DESC', (u['id'],)).fetchall()
    c.execute('UPDATE messages SET read=1 WHERE recipient_id=?', (u['id'],))
    c.commit(); c.close()
    
    msg_html = ''.join(f'''
        <div class="card" style="margin-bottom: 15px;">
            <b>{r["subject"]}</b>
            <div class="muted">From {r["sender"]} • {r["created_at"]}</div>
            <p>{r["body"]}</p>
        </div>
    ''' for r in rows)
    
    if not rows:
        msg_html = '<div class="notice">Your inbox is empty.</div>'

    body = f'<h2>My Inbox</h2>{msg_html}'
    return page('Inbox', body, u)

# ... [Your existing code for teacher_students] ...

    return page('My Students', body, u)

# ==========================================
# ADMIN FEES MANAGEMENT  <-- PASTE IT HERE AT THE BOTTOM
# ==========================================

@app.get('/admin/fees', response_class=HTMLResponse)
def admin_fees(request: Request):
    u = require(request, 'admin')
    c = conn()
    
    # Get all students to populate the dropdown
    students = c.execute('SELECT * FROM students ORDER BY name').fetchall()
    c.close()
    
    # Build the dropdown options
    student_options = ''.join(f'<option value="{s["id"]}">{s["name"]} (Current Balance: ETB {s["fee_balance"]:,.2f})</option>' for s in students)
    
    body = f'''
    <h2>Manage Student Fees</h2>
    <div class="card">
        <h3>Charge a Fee</h3>
        <form method="post" action="/admin/fees">
            <label>Select Student</label>
            <select name="student_id" required>
                {student_options}
            </select>
            <label>Amount (ETB)</label>
            <input type="number" step="0.01" name="amount" required placeholder="e.g. 500.00">
            <label>Description / Period</label>
            <input name="period" required placeholder="e.g. Term 1 Tuition">
            <button>Add Fee to Balance</button>
        </form>
        
    </div>
    '''
    return page('Manage Fees', body, u)

@app.post('/admin/fees')
def save_fee(request: Request, student_id: int = Form(...), amount: float = Form(...), period: str = Form(...)):
    u = require(request, 'admin')
    c = conn()
    
    # 1. Add the fee to the fees table (for history)
    c.execute('INSERT INTO fees(student_id, period, amount, status) VALUES(?,?,?,?)', (student_id, period, amount, 'Unpaid'))
    
    # 2. Update the student's total fee balance
    c.execute('UPDATE students SET fee_balance = fee_balance + ? WHERE id = ?', (amount, student_id))
    
    c.commit()
    c.close()
    
    return RedirectResponse('/admin/fees', status_code=303)
# ==========================================
# PARENT SIGN-UP / REGISTRATION
# ==========================================

@app.get('/register', response_class=HTMLResponse)
def register_page(request: Request):
    # If they are already logged in, send them to the dashboard
    if current(request): 
        return RedirectResponse('/', status_code=303)
        
    return page('Register', '''
    <div class="card" style="max-width: 500px; margin: 40px auto;">
        <h2>Create a Parent Account</h2>
        <p class="muted">Register to view your child's grades, attendance, and messages.</p>
        <form method="post" action="/register">
            <label>Full Name</label>
            <input name="full_name" required placeholder="e.g. Ahmed Ali">
            
            <label>Username</label>
            <input name="username" required placeholder="Choose a username">
            
            <label>Password</label>
            <input name="password" type="password" required placeholder="Create a password">
            
            <button style="width: 100%; margin-top: 10px;">Sign Up</button>
        </form>
        <p style="text-align: center; margin-top: 15px;">
            Already have an account? <a href="/login" style="color: #2563eb;">Login here</a>
        </p>
    </div>
    ''')

@app.post('/register')
def register_user(request: Request, full_name: str = Form(...), username: str = Form(...), password: str = Form(...)):
    c = conn()
    try:
        # Insert the new parent into the database
        c.execute('INSERT INTO users(username, password, role, full_name) VALUES(?,?,?,?)', 
                  (username, pw_hash(password), 'parent', full_name))
        c.commit()
        
        # Fetch the new user to log them in automatically
        u = c.execute('SELECT * FROM users WHERE username=?', (username,)).fetchone()
        c.close()
        
        # Log them in
        request.session['uid'] = u['id']
        return RedirectResponse('/', status_code=303)
        
    except sqlite3.IntegrityError:
        c.close()
        return page('Error', '''
        <div class="card" style="max-width: 500px; margin: 40px auto; text-align: center;">
            <div class="notice" style="background: #fee2e2; border-left-color: #ef4444; color: #991b1b;">
                <b>Error:</b> That username is already taken. Please try another one.
            </div>
            <a href="/register" class="btn">Try Again</a>
        </div>
        ''')