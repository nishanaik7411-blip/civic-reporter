import os, secrets, sqlite3, uuid
from flask import Flask, abort, flash, redirect, render_template, request, session, url_for

app = Flask(__name__)
app.secret_key = os.environ.get("SECRET_KEY") or secrets.token_hex(16)
app.config["MAX_CONTENT_LENGTH"] = 5 * 1024 * 1024  # 5 MB photo limit
ADMIN_PASSWORD = os.environ.get("ADMIN_PASSWORD", "admin123")  # change this
BASE = os.path.dirname(os.path.abspath(__file__))
DB = os.path.join(BASE, "issues.db")
UPLOADS = os.path.join(BASE, "static", "uploads")
CATEGORIES = ["Pothole", "Garbage", "Streetlight", "Water", "Other"]
STATUSES = ["Pending", "In progress", "Resolved"]

def query(sql, args=()):
    con = sqlite3.connect(DB)
    con.row_factory = sqlite3.Row
    with con:
        rows = con.execute(sql, args).fetchall()
    con.close()
    return rows

query("""CREATE TABLE IF NOT EXISTS issues(
    id INTEGER PRIMARY KEY, title TEXT, category TEXT, location TEXT,
    description TEXT, photo TEXT, status TEXT DEFAULT 'Pending',
    created TEXT DEFAULT CURRENT_DATE)""")
os.makedirs(UPLOADS, exist_ok=True)

@app.before_request
def csrf_check():
    session.setdefault("token", secrets.token_hex(16))
    if request.method == "POST" and request.form.get("token") != session["token"]:
        abort(400)

@app.route("/")
def index():
    status = request.args.get("status", "")
    if status in STATUSES:
        issues = query("SELECT * FROM issues WHERE status=? ORDER BY id DESC", (status,))
    else:
        issues = query("SELECT * FROM issues ORDER BY id DESC")
    return render_template("index.html", issues=issues, statuses=STATUSES, current=status)

@app.route("/report", methods=["GET", "POST"])
def report():
    if request.method == "POST":
        f = request.form
        title, location = f.get("title", "").strip(), f.get("location", "").strip()
        photo, name = request.files.get("photo"), None
        ext = os.path.splitext(photo.filename)[1].lower() if photo and photo.filename else ""
        if not title or not location or f.get("category") not in CATEGORIES:
            flash("Fill in the title, category and location.")
        elif ext and ext not in (".jpg", ".jpeg", ".png"):
            flash("Photo must be a JPG or PNG file.")
        else:
            if ext:
                name = uuid.uuid4().hex + ext
                photo.save(os.path.join(UPLOADS, name))
            query("INSERT INTO issues(title,category,location,description,photo) VALUES(?,?,?,?,?)",
                  (title, f["category"], location, f.get("description", "").strip(), name))
            flash("Issue reported.")
            return redirect(url_for("index"))
    return render_template("report.html", categories=CATEGORIES)

@app.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        if request.form.get("password") == ADMIN_PASSWORD:
            session["admin"] = True
            return redirect(url_for("index"))
        flash("Wrong password.")
    return render_template("login.html")

@app.post("/status/<int:issue_id>")
def set_status(issue_id):
    if not session.get("admin"):
        abort(403)
    if request.form.get("status") in STATUSES:
        query("UPDATE issues SET status=? WHERE id=?", (request.form["status"], issue_id))
    return redirect(url_for("index"))

if __name__ == "__main__":
    app.run(debug=True)
