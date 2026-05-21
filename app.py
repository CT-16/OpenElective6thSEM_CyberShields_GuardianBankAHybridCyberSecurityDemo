from flask import Flask, render_template, request, redirect, url_for, session, g, flash, make_response
from flask_limiter import Limiter
from flask_limiter.util import get_remote_address
import sqlite3
import secrets
import html

app = Flask(__name__)
app.config.update(SESSION_COOKIE_HTTPONLY=False)  # Allows JavaScript to read cookie (for XSS)
app.secret_key = secrets.token_hex(16)
app.jinja_env.autoescape = False

# Global security toggle
secure_mode = False

limiter = Limiter(get_remote_address, app=app, default_limits=["200 per day", "50 per hour"])

DATABASE = 'bank.db'

def get_db():
    db = getattr(g, '_database', None)
    if db is None:
        db = g._database = sqlite3.connect(DATABASE)
        db.row_factory = sqlite3.Row
    return db

@app.teardown_appcontext
def close_connection(exception):
    db = getattr(g, '_database', None)
    if db is not None:
        db.close()

def generate_csrf_token():
    if '_csrf_token' not in session:
        session['_csrf_token'] = secrets.token_hex(16)
    return session['_csrf_token']

app.jinja_env.globals['csrf_token'] = generate_csrf_token

@app.route('/')
def index():
    return render_template('index.html', secure_mode=secure_mode)

@app.route('/home')
def home():
    return render_template('home.html', secure_mode=secure_mode)

@app.route('/toggle')
def toggle():
    global secure_mode
    secure_mode = not secure_mode
    status = "Secure Mode ON" if secure_mode else "Vulnerable Mode OFF"
    return render_template('toggle_popup.html', status=status, secure_mode=secure_mode)

@app.route('/register', methods=['GET', 'POST'])
def register():
    if request.method == 'POST':
        username = request.form['username']
        password = request.form['password']
        name = request.form['name']
        branch = request.form['branch']
        account_holder = request.form['account_holder']
        location = request.form['location']
        ifsc = request.form['ifsc']
        
        db = get_db()
        try:
            db.execute('''INSERT INTO users 
                         (username, password, name, branch, account_holder, location, ifsc) 
                         VALUES (?, ?, ?, ?, ?, ?, ?)''', 
                      (username, password, name, branch, account_holder, location, ifsc))
            db.commit()
            flash("✅ Account created successfully! Please login.", "success")
            return redirect(url_for('login'))
        except sqlite3.IntegrityError:
            flash("❌ Username already exists", "danger")
            
    return render_template('register.html', secure_mode=secure_mode)

@app.route('/login', methods=['GET', 'POST'])
def login():
    if request.method == 'POST':
        username = request.form['username']
        password = request.form['password']
        db = get_db()
        
        if secure_mode:
            # SECURE: Prepared statement prevents SQLi
            user = db.execute("SELECT * FROM users WHERE username = ? AND password = ?", 
                             (username, password)).fetchone()
        else:
            # VULNERABLE: Direct string formatting allows SQLi
            query = f"SELECT * FROM users WHERE username = '{username}' AND password = '{password}'"
            user = db.execute(query).fetchone()
            
        if user:
            session['user_id'] = user['id']
            session['username'] = user['username']
            return redirect(url_for('dashboard'))
        else:
            flash("❌ Invalid credentials", "danger")
            
    return render_template('login.html', secure_mode=secure_mode)

@app.route('/dashboard')
def dashboard():
    if 'user_id' not in session:
        return redirect(url_for('login'))
    db = get_db()
    user = db.execute("SELECT * FROM users WHERE id = ?", (session['user_id'],)).fetchone()
    return render_template('dashboard.html', user=user, secure_mode=secure_mode)

# ✅ ONLY THIS ROUTE UPDATED (edit_mode added)
@app.route('/profile', methods=['GET', 'POST'])
def profile():
    if 'user_id' not in session:
        return redirect(url_for('login'))

    db = get_db()

    # Edit mode only in vulnerable mode
    edit_mode = False
    if not secure_mode and request.args.get('edit') == 'true':
        edit_mode = True

    if request.method == 'POST':
        name = request.form['name']
        branch = request.form['branch']
        account_holder = request.form['account_holder']
        location = request.form['location']
        ifsc = request.form['ifsc']

        if secure_mode:
            name = html.escape(name)

        db.execute('''UPDATE users SET name=?, branch=?, account_holder=?, location=?, ifsc=? 
                     WHERE id=?''',
                   (name, branch, account_holder, location, ifsc, session['user_id']))
        db.commit()
        flash("✅ Profile updated", "success")
        return redirect(url_for('dashboard'))

    user = db.execute("SELECT * FROM users WHERE id = ?", (session['user_id'],)).fetchone()

    return render_template('profile.html', user=user, secure_mode=secure_mode, edit_mode=edit_mode)

@app.route('/transfer', methods=['GET', 'POST'])
def transfer():
    if 'user_id' not in session:
        return redirect(url_for('login'))
    db = get_db()
    user = db.execute("SELECT * FROM users WHERE id = ?", (session['user_id'],)).fetchone()
    
    if request.method == 'POST':
        # CSRF Protection check
        if secure_mode:
            token = request.form.get('_csrf_token')
            if not token or token != session.get('_csrf_token'):
                return "❌ CSRF Attack Blocked!", 403
                
        to_username = request.form['to']
        amount = float(request.form['amount'])
        
        if user['balance'] >= amount:
            db.execute("UPDATE users SET balance = balance - ? WHERE id=?", (amount, session['user_id']))
            db.execute("UPDATE users SET balance = balance + ? WHERE username=?", (amount, to_username))
            db.execute("INSERT INTO transactions (from_user, to_user, amount) VALUES (?, ?, ?)",
                       (user['username'], to_username, amount))
            db.commit()
            flash(f"✅ Transfer of ${amount} to {to_username} successful!", "success")
            if not secure_mode:
                flash("⚠️ This transfer was made WITHOUT CSRF protection!", "danger")
        else:
            flash("❌ Insufficient balance. Transaction cancelled.", "danger")
            
        return redirect(url_for('dashboard'))
    return render_template('transfer.html', user=user, secure_mode=secure_mode)

@app.route('/logout')
def logout():
    session.clear()
    flash("You have been logged out", "info")
    return redirect(url_for('index'))

@app.route('/admin_users')
def admin_users():
    if secure_mode:
        flash("Secure mode ON – SQL injection blocked", "info")
        return "Secure mode is ON. SQL injection prevented. Turn off secure mode to see this page."
    db = get_db()
    users = db.execute("SELECT * FROM users").fetchall()
    flash("🔴 SQL injection successful! All user data exposed.", "danger")
    return render_template('admin_users.html', users=users, secure_mode=secure_mode)

if __name__ == '__main__':
    app.run(debug=True, port=5000)