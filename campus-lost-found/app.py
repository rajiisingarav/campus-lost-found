import os, secrets, sqlite3, uuid
from datetime import date
from functools import wraps
from flask import Flask, abort, flash, g, redirect, render_template, request, session, url_for
from werkzeug.security import check_password_hash, generate_password_hash

BASE = os.path.dirname(os.path.abspath(__file__))
CATEGORIES = ["Electronics", "ID & Cards", "Books", "Keys", "Bags", "Clothing", "Other"]
app = Flask(__name__)
app.config.update(SECRET_KEY=os.environ.get("SECRET_KEY") or secrets.token_hex(32),
                  DATABASE=os.path.join(BASE, "lostfound.db"),
                  UPLOAD_FOLDER=os.path.join(BASE, "static", "uploads"),
                  MAX_CONTENT_LENGTH=4 * 1024 * 1024, SESSION_COOKIE_SAMESITE="Lax")

def db():
    if "db" not in g:
        g.db = sqlite3.connect(app.config["DATABASE"])
        g.db.row_factory = sqlite3.Row
        g.db.execute("PRAGMA foreign_keys = ON")
    return g.db

@app.teardown_appcontext
def close_db(_):
    if "db" in g:
        g.pop("db").close()

def query(sql, args=()):
    return db().execute(sql, args).fetchall()

def one(sql, args=()):
    return db().execute(sql, args).fetchone()

def run(sql, args=()):
    cur = db().execute(sql, args)
    db().commit()
    return cur.lastrowid

def init_db():
    """Create tables and add sample data on first run."""
    with app.app_context():
        with open(os.path.join(BASE, "schema.sql")) as f:
            db().executescript(f.read())
        if one("SELECT 1 FROM users"):
            return
        for name, email, pw, admin in [("Admin", "admin@campus.edu", "Admin@123", 1),
                                       ("Asha Kumar", "asha@campus.edu", "Student@123", 0),
                                       ("Ravi Das", "ravi@campus.edu", "Student@123", 0)]:
            run("INSERT INTO users(name,email,password,is_admin) VALUES(?,?,?,?)",
                (name, email, generate_password_hash(pw), admin))
        with open(os.path.join(BASE, "sample_data.sql")) as f:
            db().executescript(f.read())

@app.before_request
def load_user_and_check_csrf():
    g.user = one("SELECT * FROM users WHERE id=?", (session.get("uid"),))
    if request.method == "POST":
        token = session.get("csrf")
        if not token or request.form.get("csrf") != token:
            abort(400, "Your form expired. Go back, refresh and try again.")

@app.context_processor
def helpers():
    if "csrf" not in session:
        session["csrf"] = secrets.token_hex(16)
    return dict(csrf=session["csrf"], categories=CATEGORIES, today=date.today().isoformat())

def login_required(view):
    @wraps(view)
    def wrapped(*a, **kw):
        if not g.user:
            flash("Please log in first.")
            return redirect(url_for("login"))
        return view(*a, **kw)
    return wrapped

def admin_required(view):
    @wraps(view)
    @login_required
    def wrapped(*a, **kw):
        if not g.user["is_admin"]:
            abort(403)
        return view(*a, **kw)
    return wrapped

def save_image(file):
    if not file or not file.filename:
        return None
    head = file.stream.read(12)
    file.stream.seek(0)
    if head.startswith(b"\x89PNG\r\n\x1a\n"): ext = "png"
    elif head.startswith(b"\xff\xd8\xff"): ext = "jpg"
    elif head[:6] in (b"GIF87a", b"GIF89a"): ext = "gif"
    elif head[:4] == b"RIFF" and head[8:] == b"WEBP": ext = "webp"
    else:
        raise ValueError("Upload a PNG, JPG, GIF or WEBP image.")
    name = f"{uuid.uuid4().hex}.{ext}"
    file.save(os.path.join(app.config["UPLOAD_FOLDER"], name))
    return name

@app.route("/")
def index():
    stats = one("SELECT COALESCE(SUM(kind='lost' AND status='open'),0) lost,"
                "COALESCE(SUM(kind='found' AND status='open'),0) found,"
                "COALESCE(SUM(status='returned'),0) returned FROM items")
    return render_template("index.html", stats=stats,
                           items=query("SELECT * FROM items WHERE status='open' ORDER BY id DESC LIMIT 6"))

@app.route("/register", methods=["GET", "POST"])
def register():
    if request.method == "POST":
        name, email = request.form.get("name", "").strip(), request.form.get("email", "").strip().lower()
        pw = request.form.get("password", "")
        if not name or "@" not in email or len(pw) < 8:
            flash("Enter your name, a valid email and a password of 8+ characters.")
        elif one("SELECT 1 FROM users WHERE email=?", (email,)):
            flash("That email is already registered.")
        else:
            run("INSERT INTO users(name,email,password) VALUES(?,?,?)", (name, email, generate_password_hash(pw)))
            flash("Account created. Log in to continue.")
            return redirect(url_for("login"))
    return render_template("auth.html", register=True)

@app.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        user = one("SELECT * FROM users WHERE email=?", (request.form.get("email", "").strip().lower(),))
        if user and check_password_hash(user["password"], request.form.get("password", "")):
            session.clear()
            session["uid"] = user["id"]
            flash(f"Welcome, {user['name']}.")
            return redirect(url_for("admin" if user["is_admin"] else "index"))
        flash("Wrong email or password.")
    return render_template("auth.html", register=False)

@app.post("/logout")
def logout():
    session.clear()
    flash("You are logged out.")
    return redirect(url_for("index"))

@app.route("/report/<any(lost, found):kind>", methods=["GET", "POST"])
@login_required
def report(kind):
    if request.method == "POST":
        f = {k: request.form.get(k, "").strip() for k in
             ("title", "category", "location", "event_date", "description", "contact")}
        try:
            if not all(f.values()) or f["category"] not in CATEGORIES:
                raise ValueError("Fill in every field.")
            if date.fromisoformat(f["event_date"]) > date.today():
                raise ValueError("The date cannot be in the future.")
            image = save_image(request.files.get("image"))
        except ValueError as e:
            flash(str(e))
        else:
            item_id = run("INSERT INTO items(user_id,kind,title,category,location,event_date,description,contact,image)"
                          " VALUES(?,?,?,?,?,?,?,?,?)", (g.user["id"], kind, *f.values(), image))
            flash("Report published.")
            return redirect(url_for("item", item_id=item_id))
    return render_template("report.html", kind=kind)

@app.route("/items")
def items():
    sql, args = "SELECT * FROM items WHERE 1=1", []
    q = request.args.get("q", "").strip()
    if q:
        sql += " AND (title LIKE ? OR description LIKE ? OR location LIKE ?)"
        args += [f"%{q}%"] * 3
    for key in ("kind", "category", "status"):
        if request.args.get(key):
            sql += f" AND {key}=?"
            args.append(request.args[key])
    return render_template("items.html", items=query(sql + " ORDER BY event_date DESC, id DESC", args))

def get_item(item_id):
    return one("SELECT items.*, users.name reporter FROM items JOIN users ON users.id=user_id WHERE items.id=?",
               (item_id,)) or abort(404)

@app.route("/item/<int:item_id>")
def item(item_id):
    row = get_item(item_id)
    claim = g.user and one("SELECT * FROM claims WHERE item_id=? AND user_id=?", (item_id, g.user["id"]))
    show = g.user and (g.user["is_admin"] or g.user["id"] == row["user_id"] or row["kind"] == "lost"
                       or (claim and claim["status"] == "approved"))
    return render_template("item.html", item=row, claim=claim, show_contact=show)

@app.post("/item/<int:item_id>/claim")
@login_required
def claim(item_id):
    row, msg = get_item(item_id), request.form.get("message", "").strip()
    if row["kind"] != "found" or row["status"] != "open" or row["user_id"] == g.user["id"]:
        flash("You cannot claim this item.")
    elif len(msg) < 10:
        flash("Describe your proof of ownership (10+ characters).")
    else:
        try:
            run("INSERT INTO claims(item_id,user_id,message) VALUES(?,?,?)", (item_id, g.user["id"], msg))
            flash("Claim sent. An admin will review it.")
        except sqlite3.IntegrityError:
            flash("You already claimed this item.")
    return redirect(url_for("item", item_id=item_id))

CLAIMS = ("SELECT claims.*, items.title, users.name, users.email FROM claims "
          "JOIN items ON items.id=item_id JOIN users ON users.id=claims.user_id")

@app.route("/my")
@login_required
def my():
    return render_template("my.html", items=query("SELECT * FROM items WHERE user_id=? ORDER BY id DESC", (g.user["id"],)),
                           claims=query(CLAIMS + " WHERE claims.user_id=? ORDER BY claims.id DESC", (g.user["id"],)))

@app.route("/admin")
@admin_required
def admin():
    return render_template("admin.html", claims=query(CLAIMS + " ORDER BY claims.status!='pending', claims.id DESC"),
                           items=query("SELECT * FROM items ORDER BY id DESC"),
                           users=query("SELECT * FROM users ORDER BY id"))

@app.post("/admin/claim/<int:claim_id>/<any(approved, rejected):decision>")
@admin_required
def decide(claim_id, decision):
    row = one("SELECT * FROM claims WHERE id=? AND status='pending'", (claim_id,)) or abort(404)
    run("UPDATE claims SET status=? WHERE id=?", (decision, claim_id))
    if decision == "approved":
        run("UPDATE items SET status='returned' WHERE id=?", (row["item_id"],))
        run("UPDATE claims SET status='rejected' WHERE item_id=? AND status='pending'", (row["item_id"],))
    flash(f"Claim {decision}.")
    return redirect(url_for("admin"))

@app.post("/item/<int:item_id>/<any(returned, delete):action>")
@login_required
def manage(item_id, action):
    row = get_item(item_id)
    if not g.user["is_admin"] and (g.user["id"] != row["user_id"] or action == "delete"):
        abort(403)
    if action == "delete":
        run("DELETE FROM items WHERE id=?", (item_id,))
        if row["image"]:
            path = os.path.join(app.config["UPLOAD_FOLDER"], row["image"])
            if os.path.exists(path):
                os.remove(path)
        flash("Item deleted.")
        return redirect(url_for("admin"))
    run("UPDATE items SET status='returned' WHERE id=?", (item_id,))
    run("UPDATE claims SET status='rejected' WHERE item_id=? AND status='pending'", (item_id,))
    flash("Marked as returned.")
    return redirect(url_for("item", item_id=item_id))

@app.errorhandler(413)
def too_big(_):
    return "Image is larger than 4 MB. Go back and choose a smaller one.", 413

init_db()

if __name__ == "__main__":
    app.run(debug=os.environ.get("FLASK_DEBUG") == "1")
