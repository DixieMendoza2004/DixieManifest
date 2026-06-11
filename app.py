import sqlite3
import secrets
import hashlib
from functools import wraps
from flask import Flask, render_template, request, redirect, url_for, flash, abort
from flask_login import LoginManager, UserMixin, login_user, login_required, logout_user, current_user
from werkzeug.security import generate_password_hash, check_password_hash

app = Flask(__name__)
app.secret_key = "Dixie-kyutieEe-hEhE$-Any@-kyutiE-pud-bleh"

# ── Auto-sync Excel config ────────────────────────────────────────────────────
import os, threading, time

EXCEL_FILENAME = "inventory_master.xlsx"   # drop your Excel file here with this name
EXCEL_PATH     = os.path.join(os.path.dirname(os.path.abspath(__file__)), EXCEL_FILENAME)
_last_mtime    = None   # tracks last modified time

def _do_sync_excel():
    """Read Excel and upsert items into DB. Called automatically when file changes."""
    if not os.path.exists(EXCEL_PATH):
        return 0, 0
    with open(EXCEL_PATH, "rb") as f:
        items = parse_excel_file(f.read())
    if not items:
        return 0, 0
    conn = get_db()
    c = conn.cursor()
    added = updated = 0
    for item in items:
        c.execute("SELECT id FROM items WHERE LOWER(name)=LOWER(?)", (item["name"],))
        existing = c.fetchone()
        if existing:
            c.execute("UPDATE items SET quantity=?, threshold=?, unit=? WHERE id=?",
                      (item["quantity"], item["threshold"], item.get("unit",""), existing["id"]))
            updated += 1
        else:
            c.execute("INSERT INTO items (name, quantity, threshold, unit) VALUES (?,?,?,?)",
                      (item["name"], item["quantity"], item["threshold"], item.get("unit","")))
            added += 1
    c.execute("INSERT INTO audit (user, action, timestamp) VALUES (?,?,datetime('now'))",
              ("auto-sync", f"Excel auto-sync: {added} added, {updated} updated"))
    conn.commit()
    conn.close()
    return added, updated

def _watch_excel():
    """Background thread: checks every 10 seconds if the Excel file changed."""
    global _last_mtime
    while True:
        try:
            if os.path.exists(EXCEL_PATH):
                mtime = os.path.getmtime(EXCEL_PATH)
                if _last_mtime is None:
                    _last_mtime = mtime   # first run — record but don't sync yet
                elif mtime != _last_mtime:
                    _last_mtime = mtime
                    added, updated = _do_sync_excel()
                    print(f"[auto-sync] Excel changed → {added} added, {updated} updated")
        except Exception as e:
            print(f"[auto-sync] Error: {e}")
        time.sleep(10)

# Start background watcher (only once, not in Flask reloader child)
if not app.debug or os.environ.get("WERKZEUG_RUN_MAIN") == "true":
    _watcher = threading.Thread(target=_watch_excel, daemon=True)
    _watcher.start()
    print(f"[auto-sync] Watching: {EXCEL_PATH}")

login_manager = LoginManager()

@app.route("/test_post", methods=["GET","POST"])
def test_post():
    return f"METHOD={request.method} OK", 200

login_manager.init_app(app)
login_manager.login_view = "login"
login_manager.login_message = "Please log in to access this page."
login_manager.login_message_category = "warning"

# --- User Model ---
class User(UserMixin):
    def __init__(self, id, username, role, full_name=None, email=None, avatar_color=None, avatar_pic=None):
        self.id = id
        self.username = username
        self.role = role
        self.full_name = full_name or ""
        self.email = email or ""
        self.avatar_color = avatar_color or "#c0161c"
        self.avatar_pic = avatar_pic  # bytes or None

@login_manager.user_loader
def load_user(user_id):
    conn = get_db()
    c = conn.cursor()
    try:
        c.execute("SELECT id, username, role, full_name, email, avatar_color, avatar_pic FROM users WHERE id=?", (user_id,))
        row = c.fetchone()
        conn.close()
        if not row:
            return None
        return User(row["id"], row["username"], row["role"],
                    row["full_name"], row["email"], row["avatar_color"], row["avatar_pic"])
    except Exception:
        conn.close()
        init_db()
        conn = get_db()
        c = conn.cursor()
        c.execute("SELECT id, username, role, full_name, email, avatar_color, avatar_pic FROM users WHERE id=?", (user_id,))
        row = c.fetchone()
        conn.close()
        if not row:
            return None
        return User(row["id"], row["username"], row["role"],
                    row["full_name"], row["email"], row["avatar_color"], row["avatar_pic"])

def get_db():
    conn = sqlite3.connect("inventory.db")
    conn.row_factory = sqlite3.Row
    return conn

def manager_required(f):
    @wraps(f)
    def decorated(*args, **kwargs):
        if not current_user.is_authenticated or current_user.role != "manager":
            abort(403)
        return f(*args, **kwargs)
    return decorated

# --- Routes ---
@app.route("/")
@login_required
def dashboard():
    conn = get_db()
    c = conn.cursor()
    c.execute("SELECT * FROM items ORDER BY LOWER(name)")
    items = c.fetchall()
    c.execute("""SELECT id, item, quantity, status, requester,
                 COALESCE(notes, '') as notes
                 FROM requests WHERE status='Pending' ORDER BY id DESC""")
    requests_pending = c.fetchall()
    conn.close()
    low_stock_count = 0
    for item in items:
        threshold = item["threshold"] if item["threshold"] else 5
        if item["quantity"] <= threshold:
            low_stock_count += 1
    return render_template("dashboard.html",
                           items=items,
                           requests=requests_pending,
                           low_stock_count=low_stock_count)

@app.route("/login", methods=["GET", "POST"])
def login():
    if current_user.is_authenticated:
        return redirect(url_for("dashboard"))
    if request.method == "POST":
        username = request.form["username"].strip()
        password = request.form["password"]
        conn = get_db()
        c = conn.cursor()
        c.execute("SELECT id, username, role, password, full_name, email, avatar_color, avatar_pic FROM users WHERE username=?", (username,))
        row = c.fetchone()
        conn.close()
        if row and check_password_hash(row["password"], password):
            login_user(User(row["id"], row["username"], row["role"],
                            row["full_name"], row["email"], row["avatar_color"], row["avatar_pic"]))
            flash(f"Welcome back, {row['username']}!", "success")
            return redirect(url_for("dashboard"))
        flash("Invalid username or password.", "danger")
    return render_template("login.html")

@app.route("/signup", methods=["GET", "POST"])
def signup():
    if current_user.is_authenticated:
        return redirect(url_for("dashboard"))
    if request.method == "POST":
        username = request.form["username"].strip()
        password = request.form["password"]
        role = request.form["role"]
        full_name = request.form.get("full_name", "").strip()
        email = request.form.get("email", "").strip()
        if role not in ("user", "manager"):
            flash("Invalid role.", "danger")
            return redirect(url_for("signup"))
        if role == "manager":
            manager_code = request.form.get("manager_code", "").strip()
            if manager_code != "NF@ ADMIN 2026":
                flash("Invalid manager verification code.", "danger")
                return redirect(url_for("signup"))
        if len(password) < 6:
            flash("Password must be at least 6 characters.", "danger")
            return redirect(url_for("signup"))
        conn = get_db()
        c = conn.cursor()
        c.execute("SELECT id FROM users WHERE username=?", (username,))
        if c.fetchone():
            conn.close()
            flash("Username already taken.", "danger")
            return redirect(url_for("signup"))
        if email:
            c.execute("SELECT id FROM users WHERE email=?", (email,))
            if c.fetchone():
                conn.close()
                flash("Email already in use.", "danger")
                return redirect(url_for("signup"))
        c.execute("INSERT INTO users (username, password, role, full_name, email) VALUES (?, ?, ?, ?, ?)",
                  (username, generate_password_hash(password), role, full_name, email))
        conn.commit()
        conn.close()
        flash("Account created! Please log in.", "success")
        return redirect(url_for("login"))
    return render_template("signup.html")

@app.route("/logout")
@login_required
def logout():
    logout_user()
    flash("You have been logged out.", "info")
    return redirect(url_for("login"))

# --- Profile ---
@app.route("/profile")
@login_required
def profile():
    return render_template("profile.html")

@app.route("/profile/update", methods=["POST"])
@login_required
def profile_update():
    from werkzeug.utils import secure_filename
    full_name = request.form.get("full_name", "").strip()
    email = request.form.get("email", "").strip()
    avatar_color = request.form.get("avatar_color", "#c0161c").strip()
    avatar_data = None
    upload = request.files.get("avatar_upload")
    if upload and upload.filename:
        data = upload.read(2 * 1024 * 1024 + 1)
        if len(data) > 2 * 1024 * 1024:
            flash("Image too large (max 2MB).", "danger")
            return redirect(url_for("profile"))
        avatar_data = data

    conn = get_db()
    c = conn.cursor()
    if email:
        c.execute("SELECT id FROM users WHERE email=? AND id!=?", (email, current_user.id))
        if c.fetchone():
            conn.close()
            flash("That email is already used by another account.", "danger")
            return redirect(url_for("profile"))
    if avatar_data:
        c.execute("UPDATE users SET full_name=?, email=?, avatar_color=?, avatar_pic=? WHERE id=?",
                  (full_name, email, avatar_color, avatar_data, current_user.id))
    else:
        c.execute("UPDATE users SET full_name=?, email=?, avatar_color=? WHERE id=?",
                  (full_name, email, avatar_color, current_user.id))
    conn.commit()
    conn.close()
    flash("Profile updated!", "success")
    return redirect(url_for("profile"))

@app.route("/profile/avatar/<int:user_id>")
@login_required
def profile_avatar(user_id):
    from flask import Response
    conn = get_db()
    c = conn.cursor()
    c.execute("SELECT avatar_pic FROM users WHERE id=?", (user_id,))
    row = c.fetchone()
    conn.close()
    if row and row["avatar_pic"]:
        return Response(row["avatar_pic"], mimetype="image/jpeg")
    return "", 404

@app.route("/profile/remove_avatar")
@login_required
def remove_avatar():
    conn = get_db()
    c = conn.cursor()
    c.execute("UPDATE users SET avatar_pic=NULL WHERE id=?", (current_user.id,))
    conn.commit()
    conn.close()
    flash("Profile picture removed.", "info")
    return redirect(url_for("profile"))

@app.route("/profile/change_username", methods=["POST"])
@login_required
def change_username():
    new_username = request.form.get("new_username", "").strip()
    password = request.form.get("password", "")
    if not new_username or len(new_username) < 3:
        flash("Username must be at least 3 characters.", "danger")
        return redirect(url_for("profile"))
    conn = get_db()
    c = conn.cursor()
    c.execute("SELECT password FROM users WHERE id=?", (current_user.id,))
    row = c.fetchone()
    if not check_password_hash(row["password"], password):
        conn.close()
        flash("Incorrect password.", "danger")
        return redirect(url_for("profile"))
    c.execute("SELECT id FROM users WHERE username=? AND id!=?", (new_username, current_user.id))
    if c.fetchone():
        conn.close()
        flash("Username already taken.", "danger")
        return redirect(url_for("profile"))
    c.execute("UPDATE users SET username=? WHERE id=?", (new_username, current_user.id))
    # Update requester name in requests
    c.execute("UPDATE requests SET requester=? WHERE requester=?", (new_username, current_user.username))
    conn.commit()
    conn.close()
    flash("Username changed! Please log in again.", "success")
    logout_user()
    return redirect(url_for("login"))

@app.route("/profile/change_password", methods=["POST"])
@login_required
def change_password():
    current_pw = request.form.get("current_password", "")
    new_pw = request.form.get("new_password", "")
    confirm_pw = request.form.get("confirm_password", "")
    if len(new_pw) < 6:
        flash("New password must be at least 6 characters.", "danger")
        return redirect(url_for("profile"))
    if new_pw != confirm_pw:
        flash("New passwords do not match.", "danger")
        return redirect(url_for("profile"))
    conn = get_db()
    c = conn.cursor()
    c.execute("SELECT password FROM users WHERE id=?", (current_user.id,))
    row = c.fetchone()
    if not check_password_hash(row["password"], current_pw):
        conn.close()
        flash("Current password is incorrect.", "danger")
        return redirect(url_for("profile"))
    c.execute("UPDATE users SET password=? WHERE id=?", (generate_password_hash(new_pw), current_user.id))
    conn.commit()
    conn.close()
    flash("Password changed successfully!", "success")
    return redirect(url_for("profile"))

# --- Forgot Password (token-based, no email server needed) ---
@app.route("/forgot_password", methods=["GET", "POST"])
def forgot_password():
    if current_user.is_authenticated:
        return redirect(url_for("dashboard"))
    if request.method == "POST":
        identifier = request.form.get("identifier", "").strip()
        conn = get_db()
        c = conn.cursor()
        # Find by username or email
        c.execute("SELECT id, username, email FROM users WHERE username=? OR email=?", (identifier, identifier))
        row = c.fetchone()
        if not row:
            conn.close()
            flash("No account found with that username or email.", "danger")
            return redirect(url_for("forgot_password"))
        if not row["email"]:
            conn.close()
            flash("This account has no email set. Please contact your manager to reset your password.", "warning")
            return redirect(url_for("forgot_password"))
        # Generate token
        token = secrets.token_urlsafe(32)
        token_hash = hashlib.sha256(token.encode()).hexdigest()
        c.execute("UPDATE users SET reset_token=?, reset_token_used=0 WHERE id=?", (token_hash, row["id"]))
        conn.commit()
        conn.close()
        # In a real app you'd email this. We show the link directly (dev mode).
        reset_url = url_for("reset_password", token=token, _external=True)
        flash(f"Password reset link generated. In production this would be emailed to {row['email']}.", "info")
        return render_template("forgot_password.html", reset_url=reset_url, show_link=True)
    return render_template("forgot_password.html", show_link=False)

@app.route("/reset_password/<token>", methods=["GET", "POST"])
def reset_password(token):
    if current_user.is_authenticated:
        return redirect(url_for("dashboard"))
    token_hash = hashlib.sha256(token.encode()).hexdigest()
    conn = get_db()
    c = conn.cursor()
    c.execute("SELECT id, username, reset_token_used FROM users WHERE reset_token=?", (token_hash,))
    row = c.fetchone()
    if not row or row["reset_token_used"]:
        conn.close()
        flash("This reset link is invalid or has already been used.", "danger")
        return redirect(url_for("login"))
    if request.method == "POST":
        new_pw = request.form.get("new_password", "")
        confirm_pw = request.form.get("confirm_password", "")
        if len(new_pw) < 6:
            conn.close()
            flash("Password must be at least 6 characters.", "danger")
            return render_template("reset_password.html", token=token, username=row["username"])
        if new_pw != confirm_pw:
            conn.close()
            flash("Passwords do not match.", "danger")
            return render_template("reset_password.html", token=token, username=row["username"])
        c.execute("UPDATE users SET password=?, reset_token=NULL, reset_token_used=1 WHERE id=?",
                  (generate_password_hash(new_pw), row["id"]))
        conn.commit()
        conn.close()
        flash("Password reset! You can now log in.", "success")
        return redirect(url_for("login"))
    conn.close()
    return render_template("reset_password.html", token=token, username=row["username"])

# --- Manager: reset any user's password ---
@app.route("/admin/reset_user_password/<int:user_id>", methods=["POST"])
@login_required
@manager_required
def manager_reset_password(user_id):
    new_pw = secrets.token_urlsafe(10)
    conn = get_db()
    c = conn.cursor()
    c.execute("SELECT username FROM users WHERE id=?", (user_id,))
    row = c.fetchone()
    if not row:
        conn.close()
        flash("User not found.", "danger")
        return redirect(url_for("admin"))
    c.execute("UPDATE users SET password=?, reset_token=NULL, reset_token_used=1 WHERE id=?",
              (generate_password_hash(new_pw), user_id))
    c.execute("INSERT INTO audit (user, action, timestamp) VALUES (?, ?, datetime('now'))",
              (current_user.username, f"Reset password for '{row['username']}'"))
    conn.commit()
    conn.close()
    flash(f"Password for '{row['username']}' reset to: {new_pw}  — share this with them.", "info")
    return redirect(url_for("admin"))


@app.route("/admin/delete_user/<int:user_id>", methods=["POST"])
@login_required
@manager_required
def delete_user(user_id):
    if user_id == current_user.id:
        flash("You cannot delete your own account.", "danger")
        return redirect(url_for("admin"))
    conn = get_db()
    c = conn.cursor()
    c.execute("SELECT username FROM users WHERE id=?", (user_id,))
    row = c.fetchone()
    if not row:
        conn.close()
        flash("User not found.", "danger")
        return redirect(url_for("admin"))
    c.execute("DELETE FROM users WHERE id=?", (user_id,))
    c.execute("INSERT INTO audit (user, action, timestamp) VALUES (?, ?, datetime('now'))",
              (current_user.username, f"Deleted user '{row['username']}'"))
    conn.commit()
    conn.close()
    flash(f"User '{row['username']}' has been deleted.", "success")
    return redirect(url_for("admin"))

# --- Inventory requests ---
@app.route("/request_item", methods=["POST"])
@login_required
def request_item():
    if current_user.role == "manager":
        flash("Managers do not submit requests.", "warning")
        return redirect(url_for("dashboard"))

    items_req = request.form.getlist("item[]")
    qtys = request.form.getlist("quantity[]")
    notes_list = request.form.getlist("notes[]")

    if not items_req:
        flash("No items submitted.", "danger")
        return redirect(url_for("dashboard"))

    conn = get_db()
    c = conn.cursor()
    submitted = 0
    for i, item in enumerate(items_req):
        item = item.strip()
        if not item:
            continue
        try:
            qty = int(qtys[i]) if i < len(qtys) else 1
            if qty <= 0:
                qty = 1
        except (ValueError, IndexError):
            qty = 1
        notes = notes_list[i].strip() if i < len(notes_list) else ""
        c.execute("INSERT INTO requests (item, quantity, status, requester, notes) VALUES (?, ?, 'Pending', ?, ?)",
                  (item, qty, current_user.username, notes))
        submitted += 1

    conn.commit()
    conn.close()
    if submitted:
        flash(f"{submitted} request{'s' if submitted > 1 else ''} submitted!", "success")
    else:
        flash("No valid items to submit.", "warning")
    return redirect(url_for("dashboard"))

@app.route("/edit_request/<int:req_id>", methods=["POST"])
@login_required
def edit_request(req_id):
    if current_user.role == "manager":
        flash("Managers do not submit requests.", "warning")
        return redirect(url_for("dashboard"))
    conn = get_db()
    c = conn.cursor()
    c.execute("SELECT item, quantity, status, requester FROM requests WHERE id=?", (req_id,))
    row = c.fetchone()
    if not row or row["requester"] != current_user.username:
        conn.close()
        flash("Request not found or not yours.", "danger")
        return redirect(url_for("dashboard"))
    if row["status"] != "Pending":
        conn.close()
        flash("Only pending requests can be edited.", "warning")
        return redirect(url_for("dashboard"))
    new_item = request.form["item"].strip()
    try:
        new_qty = int(request.form["quantity"])
        if new_qty <= 0:
            raise ValueError
    except ValueError:
        conn.close()
        flash("Invalid quantity.", "danger")
        return redirect(url_for("dashboard"))
    if not new_item:
        conn.close()
        flash("Item name cannot be empty.", "danger")
        return redirect(url_for("dashboard"))
    c.execute("UPDATE requests SET item=?, quantity=? WHERE id=?", (new_item, new_qty, req_id))
    conn.commit()
    conn.close()
    flash(f"Request updated to {new_qty}x {new_item}.", "success")
    return redirect(url_for("dashboard"))

@app.route("/cancel_request/<int:req_id>", methods=["POST"])
@login_required
def cancel_request(req_id):
    if current_user.role == "manager":
        flash("Managers do not submit requests.", "warning")
        return redirect(url_for("dashboard"))
    conn = get_db()
    c = conn.cursor()
    c.execute("SELECT status, requester FROM requests WHERE id=?", (req_id,))
    row = c.fetchone()
    if not row or row["requester"] != current_user.username:
        conn.close()
        flash("Request not found or not yours.", "danger")
        return redirect(url_for("dashboard"))
    if row["status"] != "Pending":
        conn.close()
        flash("Only pending requests can be cancelled.", "warning")
        return redirect(url_for("dashboard"))
    c.execute("DELETE FROM requests WHERE id=?", (req_id,))
    conn.commit()
    conn.close()
    flash("Request cancelled.", "info")
    return redirect(url_for("dashboard"))

@app.route("/my_activity")
@login_required
def my_activity():
    if current_user.role == "manager":
        return redirect(url_for("dashboard"))
    conn = get_db()
    c = conn.cursor()
    c.execute("""SELECT id, item, quantity, status, requester,
                 COALESCE(notes, '') as notes
                 FROM requests WHERE requester=? ORDER BY id DESC""", (current_user.username,))
    my_requests = c.fetchall()
    conn.close()
    return render_template("my_activity.html", my_requests=my_requests)

@app.route("/approve/<int:req_id>")
@login_required
@manager_required
def approve_request(req_id):
    conn = get_db()
    c = conn.cursor()
    c.execute("SELECT item, quantity, status, requester FROM requests WHERE id=?", (req_id,))
    row = c.fetchone()
    if not row or row["status"] != "Pending":
        conn.close()
        flash("Request not found or already processed.", "warning")
        return redirect(url_for("dashboard"))

    item, qty, requester = row["item"], row["quantity"], row["requester"]

    c.execute("SELECT id, name, quantity FROM items WHERE LOWER(name)=LOWER(?)", (item,))
    stock = c.fetchone()
    if not stock:
        conn.close()
        flash(f"Cannot approve: '{item}' is not in inventory. Add it via Admin Panel first.", "danger")
        return redirect(url_for("dashboard"))
    if stock["quantity"] == 0:
        conn.close()
        flash(f"Cannot approve: '{stock['name']}' is out of stock.", "danger")
        return redirect(url_for("dashboard"))

    available = stock["quantity"]
    canonical_name = stock["name"]

    if available >= qty:
        c.execute("UPDATE items SET quantity = quantity - ? WHERE id=?", (qty, stock["id"]))
        c.execute("UPDATE requests SET status='Approved', item=? WHERE id=?", (canonical_name, req_id))
        c.execute("INSERT INTO audit (user, action, timestamp) VALUES (?, ?, datetime('now'))",
                  (current_user.username, f"Approved {qty}x {canonical_name} for {requester}"))
        conn.commit()
        conn.close()
        flash(f"Approved {qty}x {canonical_name} for {requester}.", "success")
    else:
        remainder = qty - available
        c.execute("UPDATE items SET quantity = 0 WHERE id=?", (stock["id"],))
        c.execute("UPDATE requests SET status='Approved', quantity=?, item=? WHERE id=?",
                  (available, canonical_name, req_id))
        c.execute("INSERT INTO requests (item, quantity, status, requester) VALUES (?, ?, 'Pending', ?)",
                  (canonical_name, remainder, requester))
        c.execute("INSERT INTO audit (user, action, timestamp) VALUES (?, ?, datetime('now'))",
                  (current_user.username,
                   f"Partially approved {available}x {canonical_name} for {requester} ({remainder} remaining pending)"))
        conn.commit()
        conn.close()
        flash(f"Partially approved {available}x {canonical_name} for {requester}. "
              f"{remainder} unit(s) remain as a new pending request.", "warning")
    return redirect(url_for("dashboard"))

@app.route("/deny/<int:req_id>")
@login_required
@manager_required
def deny_request(req_id):
    conn = get_db()
    c = conn.cursor()
    c.execute("SELECT item, quantity, status, requester FROM requests WHERE id=?", (req_id,))
    row = c.fetchone()
    if not row or row["status"] != "Pending":
        conn.close()
        flash("Request not found or already processed.", "warning")
        return redirect(url_for("dashboard"))
    requester = row["requester"]
    c.execute("UPDATE requests SET status='Denied' WHERE id=?", (req_id,))
    c.execute("INSERT INTO audit (user, action, timestamp) VALUES (?, ?, datetime('now'))",
              (current_user.username, f"Denied request for {row['quantity']}x {row['item']} from {requester}"))
    conn.commit()
    conn.close()
    flash(f"Request denied for {requester}.", "warning")
    return redirect(url_for("dashboard"))

@app.route("/admin", methods=["GET"])
@login_required
@manager_required
def admin():
    conn = get_db()
    c = conn.cursor()
    c.execute("SELECT * FROM items ORDER BY LOWER(name)")
    items = c.fetchall()
    c.execute("SELECT * FROM users ORDER BY username")
    users = c.fetchall()
    conn.close()
    return render_template("admin.html", items=items, users=users)

@app.route("/admin/add_item", methods=["POST"])
@login_required
@manager_required
def add_item():
    name = request.form["name"].strip()
    try:
        qty = int(request.form["quantity"])
        if qty < 0:
            raise ValueError
    except ValueError:
        flash("Invalid quantity.", "danger")
        return redirect(url_for("admin"))
    raw_threshold = request.form.get("threshold", "").strip()
    threshold = int(raw_threshold) if raw_threshold.isdigit() else None
    conn = get_db()
    c = conn.cursor()
    c.execute("SELECT id FROM items WHERE name=?", (name,))
    if c.fetchone():
        conn.close()
        flash(f"Item '{name}' already exists.", "warning")
        return redirect(url_for("admin"))
    c.execute("INSERT INTO items (name, quantity, threshold) VALUES (?, ?, ?)", (name, qty, threshold))
    c.execute("INSERT INTO audit (user, action, timestamp) VALUES (?, ?, datetime('now'))",
              (current_user.username, f"Added item '{name}' qty={qty} threshold={threshold}"))
    conn.commit()
    conn.close()
    flash(f"Item '{name}' added!", "success")
    return redirect(url_for("admin"))

@app.route("/admin/bulk_add_items", methods=["POST"])
@login_required
@manager_required
def bulk_add_items():
    raw = request.form.get("bulk_items", "")
    lines = [l.strip() for l in raw.splitlines() if l.strip()]
    if not lines:
        flash("Nothing to add.", "warning")
        return redirect(url_for("admin"))

    conn = get_db()
    c = conn.cursor()
    added, skipped = 0, 0
    for line in lines:
        # Support "Name qty" or "Name, qty"
        parts = line.replace(",", " ").split()
        name = parts[0].strip()
        # Allow multi-word names: everything except last token if last token is a number
        try:
            qty = int(parts[-1])
            if len(parts) > 1:
                name = " ".join(parts[:-1]).strip()
        except (ValueError, IndexError):
            qty = 0

        if not name:
            continue
        c.execute("SELECT id FROM items WHERE LOWER(name)=LOWER(?)", (name,))
        if c.fetchone():
            skipped += 1
            continue
        c.execute("INSERT INTO items (name, quantity, threshold) VALUES (?, ?, NULL)", (name, qty))
        added += 1

    if added:
        c.execute("INSERT INTO audit (user, action, timestamp) VALUES (?, ?, datetime('now'))",
                  (current_user.username, f"Bulk added {added} item(s)"))
    conn.commit()
    conn.close()

    msg = f"{added} item{'s' if added != 1 else ''} added"
    if skipped:
        msg += f", {skipped} skipped (already exist)"
    flash(msg + ".", "success" if added else "warning")
    return redirect(url_for("admin"))

@app.route("/admin/update_item/<int:item_id>", methods=["POST"])
@login_required
@manager_required
def update_item(item_id):
    try:
        qty = int(request.form["quantity"])
        if qty < 0:
            raise ValueError
    except ValueError:
        flash("Invalid quantity.", "danger")
        return redirect(url_for("admin"))
    raw_threshold = request.form.get("threshold", "").strip()
    threshold = int(raw_threshold) if raw_threshold.isdigit() else None
    conn = get_db()
    c = conn.cursor()
    c.execute("SELECT name FROM items WHERE id=?", (item_id,))
    row = c.fetchone()
    if not row:
        conn.close()
        flash("Item not found.", "danger")
        return redirect(url_for("admin"))
    c.execute("UPDATE items SET quantity=?, threshold=? WHERE id=?", (qty, threshold, item_id))
    c.execute("INSERT INTO audit (user, action, timestamp) VALUES (?, ?, datetime('now'))",
              (current_user.username, f"Updated '{row['name']}' qty={qty} threshold={threshold}"))
    conn.commit()
    conn.close()
    flash("Item updated!", "info")
    return redirect(url_for("admin"))

@app.route("/admin/delete_item/<int:item_id>", methods=["POST"])
@login_required
@manager_required
def delete_item(item_id):
    conn = get_db()
    c = conn.cursor()
    c.execute("SELECT name FROM items WHERE id=?", (item_id,))
    row = c.fetchone()
    if not row:
        conn.close()
        flash("Item not found.", "danger")
        return redirect(url_for("admin"))
    c.execute("DELETE FROM items WHERE id=?", (item_id,))
    c.execute("INSERT INTO audit (user, action, timestamp) VALUES (?, ?, datetime('now'))",
              (current_user.username, f"Deleted item '{row['name']}'"))
    conn.commit()
    conn.close()
    flash(f"Item '{row['name']}' deleted.", "info")
    return redirect(url_for("admin"))

@app.route("/iar")
@login_required
@manager_required
def iar_page():
    conn = get_db()
    c = conn.cursor()
    c.execute("SELECT name, quantity, threshold, unit FROM items ORDER BY LOWER(name)")
    all_items = c.fetchall()
    conn.close()
    return render_template("iar.html", all_items=all_items)


@app.route("/iar/generate", methods=["POST"])
@login_required
@manager_required
def iar_generate():
    from generate_iar import build_iar_pdf
    from flask import Response
    from io import BytesIO

    item_names = request.form.getlist("item_name[]")
    item_units = request.form.getlist("item_unit[]")
    item_qtys  = request.form.getlist("item_qty[]")
    items = [
        {"name": n.strip().upper(), "unit": u.strip(), "quantity": q.strip()}
        for n, u, q in zip(item_names, item_units, item_qtys)
        if n.strip()
    ]

    from datetime import datetime

    def fmt_mdY(raw):
        """YYYY-MM-DD → 06/10/2026"""
        try: return datetime.strptime(raw, "%Y-%m-%d").strftime("%m/%d/%Y")
        except: return raw

    def fmt_monthY(raw):
        """YYYY-MM-DD → June 10, 2026"""
        try: return datetime.strptime(raw, "%Y-%m-%d").strftime("%B %d, %Y")
        except: return raw

    iar_no = request.form.get("iar_no", "").strip()

    pdf_bytes = build_iar_pdf({
        "supplier":        request.form.get("supplier",        "").strip().upper(),
        "iar_no":          iar_no,
        "iar_date":        fmt_mdY(request.form.get("iar_date",     "").strip()),
        "po_no":           request.form.get("po_no",           "").strip(),
        "po_date":         fmt_monthY(request.form.get("po_date",   "").strip()),
        "invoice_no":      request.form.get("invoice_no",      "").strip(),
        "invoice_date":    fmt_mdY(request.form.get("invoice_date", "").strip()),
        "req_office":      request.form.get("req_office",      "").strip(),
        "resp_code":       request.form.get("resp_code",       "").strip(),
        "description":     request.form.get("description",     "").strip(),
        "ref_note":        request.form.get("ref_note",        "").strip(),
        "date_inspected":  request.form.get("date_inspected",  "").strip(),
        "date_received":   request.form.get("date_received",   "").strip(),
        "acceptance_type": request.form.get("acceptance_type", "complete"),
        "partial_qty":     request.form.get("partial_qty",     "").strip(),
        "inspector_name":  request.form.get("inspector_name",  "MELODY S. CAMELLO").strip(),
        "inspector_title": request.form.get("inspector_title", "Accounts Analyst/Property Inspector").strip(),
        "custodian_name":  request.form.get("custodian_name",  "KIM LESLEY A. PRESTIN").strip(),
        "custodian_title": request.form.get("custodian_title", "Supply Officer II/Property Custodian").strip(),
        "items": items,
    })

    safe_no = iar_no.replace("/", "-").replace(" ", "_") if iar_no else "generated"
    filename = f"IAR_{safe_no}.pdf"
    return Response(pdf_bytes, mimetype="application/pdf",
                    headers={"Content-Disposition": f"attachment; filename={filename}"})
@app.route("/audit")
@login_required
@manager_required
def audit():
    conn = get_db()
    c = conn.cursor()
    c.execute("SELECT * FROM audit ORDER BY id DESC")
    logs = c.fetchall()
    conn.close()
    return render_template("audit.html", logs=logs)

@app.route("/audit/delete/<int:log_id>", methods=["POST"])
@login_required
@manager_required
def audit_delete(log_id):
    conn = get_db()
    c = conn.cursor()
    c.execute("DELETE FROM audit WHERE id=?", (log_id,))
    conn.commit()
    conn.close()
    flash("Log entry deleted.", "info")
    return redirect(url_for("audit"))

@app.route("/audit/clear_all", methods=["POST"])
@login_required
@manager_required
def audit_clear_all():
    conn = get_db()
    c = conn.cursor()
    c.execute("DELETE FROM audit")
    conn.commit()
    conn.close()
    flash("All audit logs cleared.", "warning")
    return redirect(url_for("audit"))

@app.errorhandler(403)
def forbidden(e):
    flash("Access denied. Managers only.", "danger")
    return redirect(url_for("dashboard"))

# --- Excel helpers ---
def parse_excel_file(file_bytes):
    """Read STOCK INVENTORY sheet: A=Unit, C=Name, D=Balance, H=Trigger (from row 5)."""
    import openpyxl, io

    wb = openpyxl.load_workbook(io.BytesIO(file_bytes), data_only=True)
    ws = None
    for sheet in wb.sheetnames:
        if "INVENTORY" in sheet.upper():
            ws = wb[sheet]
            break
    if ws is None:
        ws = wb.active

    items = []
    seen = set()
    for row in ws.iter_rows(min_row=5, values_only=True):
        row = row or ()
        unit = row[0] if len(row) > 0 else None
        name = row[2] if len(row) > 2 else None
        balance = row[3] if len(row) > 3 else None
        trigger = row[7] if len(row) > 7 else None

        if name is None:
            continue
        name = str(name).strip()
        if not name:
            continue

        name = name.upper()
        if name in seen:
            continue
        seen.add(name)

        try:
            qty = max(0, int(float(balance))) if balance is not None else 0
        except (ValueError, TypeError):
            qty = 0
        try:
            thr = int(float(trigger)) if trigger is not None else None
        except (ValueError, TypeError):
            thr = None

        unit_str = str(unit).strip() if unit is not None else ""
        items.append({"name": name, "quantity": qty, "threshold": thr, "unit": unit_str})
    return items

def mark_existing_items(items):
    conn = get_db()
    c = conn.cursor()
    c.execute("SELECT LOWER(name) as name FROM items")
    existing = {row["name"] for row in c.fetchall()}
    conn.close()
    for item in items:
        item["exists"] = item["name"].lower() in existing
    return items

# --- Initialize DB ---
def init_db():
    conn = sqlite3.connect("inventory.db")
    c = conn.cursor()
    c.execute("""CREATE TABLE IF NOT EXISTS users (
        id INTEGER PRIMARY KEY,
        username TEXT UNIQUE,
        password TEXT,
        role TEXT,
        full_name TEXT DEFAULT '',
        email TEXT DEFAULT '',
        avatar_color TEXT DEFAULT '#c0161c',
        avatar_pic BLOB,
        reset_token TEXT,
        reset_token_used INTEGER DEFAULT 0
    )""")
    # Migrate existing users table: add columns if missing
    for col, definition in [
        ("full_name",        "TEXT DEFAULT ''"),
        ("email",            "TEXT DEFAULT ''"),
        ("avatar_color",     "TEXT DEFAULT '#c0161c'"),
        ("avatar_pic",       "BLOB"),
        ("reset_token",      "TEXT"),
        ("reset_token_used", "INTEGER DEFAULT 0"),
    ]:
        try:
            c.execute(f"ALTER TABLE users ADD COLUMN {col} {definition}")
        except Exception:
            pass
    c.execute("""CREATE TABLE IF NOT EXISTS items (
        id INTEGER PRIMARY KEY,
        name TEXT UNIQUE,
        quantity INTEGER,
        threshold INTEGER
    )""")
    # Migrate existing items table
    for col, definition in [
        ("threshold", "INTEGER"),
        ("unit",        "TEXT DEFAULT ''"),
    ]:
        try:
            c.execute(f"ALTER TABLE items ADD COLUMN {col} {definition}")
        except Exception:
            pass
    c.execute("""CREATE TABLE IF NOT EXISTS requests (
        id INTEGER PRIMARY KEY,
        item TEXT,
        quantity INTEGER,
        status TEXT,
        requester TEXT DEFAULT 'unknown',
        notes TEXT DEFAULT ''
    )""")
    # Migrate existing requests table — add any missing columns
    for col, definition in [
        ("requester", "TEXT DEFAULT 'unknown'"),
        ("notes",     "TEXT DEFAULT ''"),
    ]:
        try:
            c.execute(f"ALTER TABLE requests ADD COLUMN {col} {definition}")
        except Exception:
            pass
    c.execute("""CREATE TABLE IF NOT EXISTS audit (
        id INTEGER PRIMARY KEY,
        user TEXT,
        action TEXT,
        timestamp TEXT
    )""")
    conn.commit()
    conn.close()

# ── Excel Sync ────────────────────────────────────────────────────────────────
@app.route("/admin/sync_now", methods=["POST"])
@login_required
@manager_required
def sync_now():
    """Manual trigger: sync from the Excel file already on disk."""
    if not os.path.exists(EXCEL_PATH):
        flash(f"Excel file not found. Place your Excel file named '{EXCEL_FILENAME}' in the same folder as app.py.", "danger")
        return redirect(url_for("admin"))
    try:
        added, updated = _do_sync_excel()
        flash(f"Synced from '{EXCEL_FILENAME}' — {added} added, {updated} updated.", "success")
    except Exception as e:
        flash(f"Sync failed: {e}", "danger")
    return redirect(url_for("admin"))

@app.route("/admin/sync_excel", methods=["GET","POST"])
@login_required
@manager_required
def sync_excel():
    print(f"DEBUG sync_excel called: method={request.method}, user={current_user.username if current_user.is_authenticated else 'anon'}, role={getattr(current_user,'role','none')}")
    if request.method == "GET":
        return redirect(url_for("admin"))
    f = request.files.get("excel_file")
    print(f"DEBUG file: {f}, filename: {f.filename if f else 'none'}")
    if not f or not f.filename.lower().endswith((".xlsx", ".xlsm")):
        flash("Please upload a valid .xlsx file.", "danger")
        return redirect(url_for("admin"))

    try:
        items = parse_excel_file(f.read())
    except Exception:
        flash("Could not read the Excel file. Make sure it is a valid .xlsx workbook.", "danger")
        return redirect(url_for("admin"))

    if not items:
        flash("No items found. Data should start at row 5 with names in column C.", "warning")
        return redirect(url_for("admin"))

    items = mark_existing_items(items)
    new_count = sum(1 for i in items if not i["exists"])
    flash(f"Found {len(items)} item(s) — {new_count} new, {len(items) - new_count} already in system. Review and import below.", "info")
    return render_template("import_excel.html", items=items)

@app.route("/admin/import_excel", methods=["GET","POST"])
@login_required
@manager_required
def import_excel():
    if request.method == "GET":
        return redirect(url_for("admin"))
    selected = request.form.getlist("selected_items")
    if not selected:
        flash("No items selected.", "warning")
        return redirect(url_for("admin"))

    conn = get_db()
    c = conn.cursor()
    added = updated = 0

    for raw in selected:
        parts = raw.split("|||")
        if len(parts) < 3:
            continue
        name = parts[0].strip().upper()
        if not name:
            continue
        try:
            qty = max(0, int(parts[1]))
        except (ValueError, TypeError):
            qty = 0
        try:
            thr = int(parts[2]) if parts[2] else None
        except (ValueError, TypeError):
            thr = None
        unit_str = parts[3].strip() if len(parts) > 3 else ""

        c.execute("SELECT id FROM items WHERE LOWER(name)=LOWER(?)", (name,))
        existing = c.fetchone()
        if existing:
            c.execute("UPDATE items SET quantity=?, threshold=?, unit=? WHERE id=?",
                      (qty, thr, unit_str, existing["id"]))
            updated += 1
        else:
            c.execute("INSERT INTO items (name, quantity, threshold, unit) VALUES (?, ?, ?, ?)",
                      (name, qty, thr, unit_str))
            added += 1

    c.execute("INSERT INTO audit (user, action, timestamp) VALUES (?, ?, datetime('now'))",
              (current_user.username, f"Excel import: {added} added, {updated} updated"))
    conn.commit()
    conn.close()
    flash(f"Import complete — {added} added, {updated} updated.", "success")
    return redirect(url_for("admin"))


# ── Rename Item ───────────────────────────────────────────────────────────────
@app.route("/admin/rename_item/<int:item_id>", methods=["POST"])
@login_required
@manager_required
def rename_item(item_id):
    new_name = request.form.get("name", "").strip().upper()
    if not new_name:
        flash("Name cannot be empty.", "danger")
        return redirect(url_for("admin"))
    conn = get_db()
    c = conn.cursor()
    c.execute("SELECT name FROM items WHERE id=?", (item_id,))
    row = c.fetchone()
    if not row:
        conn.close()
        flash("Item not found.", "danger")
        return redirect(url_for("admin"))
    c.execute("SELECT id FROM items WHERE LOWER(name)=LOWER(?) AND id!=?", (new_name, item_id))
    if c.fetchone():
        conn.close()
        flash(f"An item named '{new_name}' already exists.", "warning")
        return redirect(url_for("admin"))
    old_name = row["name"]
    c.execute("UPDATE items SET name=? WHERE id=?", (new_name, item_id))
    c.execute("INSERT INTO audit (user, action, timestamp) VALUES (?, ?, datetime('now'))",
              (current_user.username, f"Renamed '{old_name}' → '{new_name}'"))
    conn.commit()
    conn.close()
    flash(f"Renamed '{old_name}' to '{new_name}'.", "success")
    return redirect(url_for("admin"))

if __name__ == "__main__":
    init_db()
    app.run(debug=True)
else:
    # Also migrate when run via flask run or a WSGI server
    init_db()