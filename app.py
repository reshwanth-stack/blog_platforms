import os
import sqlite3
import tempfile
import secrets
from datetime import datetime
from functools import wraps
from flask import (
    Flask,
    render_template,
    request,
    redirect,
    url_for,
    session,
    flash,
    jsonify,
    abort,
    send_from_directory,
    g
)
from werkzeug.security import generate_password_hash, check_password_hash

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
STATIC_DIR = os.path.join(BASE_DIR, "static")
TEMPLATES_DIR = os.path.join(BASE_DIR, "templates")

app = Flask(__name__, static_folder=STATIC_DIR, template_folder=TEMPLATES_DIR)
app.config["SECRET_KEY"] = os.environ.get("SECRET_KEY", "change-this-development-secret-key-123456")

# Explicit static fallback for serverless environments
@app.route("/static/<path:filename>")
def serve_static(filename):
    return send_from_directory(STATIC_DIR, filename)

# Database path determination
# If running in serverless (e.g. Vercel), use tempfile; otherwise local database.db
if os.environ.get("VERCEL"):
    DATABASE = os.path.join(tempfile.gettempdir(), "database.db")
else:
    DATABASE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "database.db")


def get_db():
    """Opens a new database connection if there is none yet for the current application context."""
    if "db" not in g:
        g.db = sqlite3.connect(DATABASE)
        g.db.row_factory = sqlite3.Row
        # Enable foreign key constraint support in SQLite
        g.db.execute("PRAGMA foreign_keys = ON")
    return g.db


@app.teardown_appcontext
def close_db(exception=None):
    """Closes the database at the end of the request."""
    db = g.pop("db", None)
    if db is not None:
        db.close()


def init_db(seed=True):
    """Creates the tables and seeds initial data if database is empty."""
    db = get_db()
    db.executescript("""
        CREATE TABLE IF NOT EXISTS users (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            username TEXT UNIQUE NOT NULL,
            email TEXT UNIQUE NOT NULL,
            password_hash TEXT NOT NULL,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        );

        CREATE TABLE IF NOT EXISTS posts (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            title TEXT NOT NULL,
            content TEXT NOT NULL,
            author_id INTEGER NOT NULL,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (author_id) REFERENCES users(id) ON DELETE CASCADE
        );

        CREATE TABLE IF NOT EXISTS comments (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            post_id INTEGER NOT NULL,
            user_id INTEGER NOT NULL,
            content TEXT NOT NULL,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (post_id) REFERENCES posts(id) ON DELETE CASCADE,
            FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE
        );
    """)
    db.commit()

    if seed:
        cursor = db.execute("SELECT COUNT(*) as count FROM users")
        if cursor.fetchone()["count"] == 0:
            demo_pw = generate_password_hash("password123")
            db.execute(
                "INSERT INTO users (username, email, password_hash) VALUES (?, ?, ?)",
                ("alice", "alice@example.com", demo_pw)
            )
            alice_id = db.execute("SELECT last_insert_rowid()").fetchone()[0]

            db.execute(
                "INSERT INTO posts (title, content, author_id) VALUES (?, ?, ?)",
                ("Welcome to InkSpace!", "This is the very first story on InkSpace. Feel free to explore, comment, or write your own post.", alice_id)
            )
            post1_id = db.execute("SELECT last_insert_rowid()").fetchone()[0]

            db.execute(
                "INSERT INTO posts (title, content, author_id) VALUES (?, ?, ?)",
                ("Building with Python and Flask", "Flask gives you the freedom to build robust, modular web applications quickly and cleanly.", alice_id)
            )

            db.execute(
                "INSERT INTO comments (post_id, user_id, content) VALUES (?, ?, ?)",
                (post1_id, alice_id, "Welcome everyone! Excited to read your thoughts.")
            )
            db.commit()


# Auto-initialize tables before each request
@app.before_request
def ensure_db():
    if not getattr(app, "_db_initialized", False):
        try:
            init_db(seed=True)
            app._db_initialized = True
        except Exception as e:
            app.logger.error(f"Error during init_db: {e}")


# Generate CSRF token for forms
def generate_csrf_token():
    if "_csrf_token" not in session:
        session["_csrf_token"] = secrets.token_hex(16)
    return session["_csrf_token"]


app.jinja_env.globals["csrf_token"] = generate_csrf_token


@app.before_request
def verify_csrf():
    if request.method == "POST":
        # Exempt json API endpoints
        if request.path.startswith("/api/"):
            return
        token = session.get("_csrf_token", None)
        submitted_token = request.form.get("csrf_token")
        if not token or token != submitted_token:
            abort(403)


def login_required(view):
    @wraps(view)
    def wrapped(*args, **kwargs):
        if "user_id" not in session:
            flash("Please log in to continue.", "warning")
            return redirect(url_for("login"))
        return view(*args, **kwargs)
    return wrapped


def current_user():
    user_id = session.get("user_id")
    if not user_id:
        return None
    db = get_db()
    return db.execute("SELECT id, username, email, created_at FROM users WHERE id = ?", (user_id,)).fetchone()


@app.context_processor
def inject_user():
    return {"current_user": current_user()}


# ==========================================
# HTML ROUTES
# ==========================================

@app.route("/")
def index():
    db = get_db()
    search = request.args.get("q", "").strip()
    page = request.args.get("page", 1, type=int)
    per_page = 6
    offset = max(0, (page - 1) * per_page)

    base_query = """
        FROM posts p
        JOIN users u ON p.author_id = u.id
    """
    params = []
    if search:
        base_query += " WHERE p.title LIKE ? OR p.content LIKE ?"
        params.extend([f"%{search}%", f"%{search}%"])

    count_cursor = db.execute(f"SELECT COUNT(*) as total {base_query}", params)
    total_posts = count_cursor.fetchone()["total"]
    total_pages = max(1, (total_posts + per_page - 1) // per_page)

    query = f"""
        SELECT p.id, p.title, p.content, p.created_at, p.updated_at, p.author_id,
               u.username as author_username,
               (SELECT COUNT(*) FROM comments c WHERE c.post_id = p.id) as comment_count
        {base_query}
        ORDER BY p.created_at DESC
        LIMIT ? OFFSET ?
    """
    params.extend([per_page, offset])
    posts = db.execute(query, params).fetchall()

    return render_template(
        "index.html",
        posts=posts,
        search=search,
        page=page,
        total_pages=total_pages
    )


@app.route("/register", methods=["GET", "POST"])
def register():
    if request.method == "POST":
        username = request.form.get("username", "").strip()
        email = request.form.get("email", "").strip().lower()
        password = request.form.get("password", "")
        confirm_password = request.form.get("confirm_password", "")

        if not username or not email or not password:
            flash("All fields are required.", "danger")
            return render_template("register.html")
        if len(password) < 8:
            flash("Password must be at least 8 characters long.", "danger")
            return render_template("register.html")
        if password != confirm_password:
            flash("Passwords do not match.", "danger")
            return render_template("register.html")

        db = get_db()
        existing = db.execute("SELECT id FROM users WHERE username = ? OR email = ?", (username, email)).fetchone()
        if existing:
            flash("Username or email already exists. Please choose another.", "danger")
            return render_template("register.html")

        db.execute(
            "INSERT INTO users (username, email, password_hash) VALUES (?, ?, ?)",
            (username, email, generate_password_hash(password))
        )
        db.commit()
        flash("Registration successful! You can now log in.", "success")
        return redirect(url_for("login"))
    return render_template("register.html")


@app.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        email_or_user = request.form.get("email", "").strip().lower()
        password = request.form.get("password", "")
        db = get_db()
        user = db.execute("SELECT * FROM users WHERE email = ? OR username = ?", (email_or_user, email_or_user)).fetchone()
        if user and check_password_hash(user["password_hash"], password):
            session.clear()
            session["user_id"] = user["id"]
            flash(f"Welcome back, {user['username']}!", "success")
            return redirect(url_for("dashboard"))
        flash("Invalid email or password.", "danger")
    return render_template("login.html")


@app.route("/logout", methods=["POST"])
@login_required
def logout():
    session.clear()
    flash("You have been logged out.", "success")
    return redirect(url_for("index"))


@app.route("/dashboard")
@login_required
def dashboard():
    db = get_db()
    user_id = session["user_id"]
    posts = db.execute("""
        SELECT p.*, (SELECT COUNT(*) FROM comments c WHERE c.post_id = p.id) as comment_count
        FROM posts p
        WHERE p.author_id = ?
        ORDER BY p.created_at DESC
    """, (user_id,)).fetchall()
    return render_template("dashboard.html", posts=posts)


@app.route("/posts/new", methods=["GET", "POST"])
@login_required
def create_post():
    if request.method == "POST":
        title = request.form.get("title", "").strip()
        content = request.form.get("content", "").strip()
        if not title or not content:
            flash("Title and content are required.", "danger")
            return render_template("create_post.html")

        db = get_db()
        db.execute(
            "INSERT INTO posts (title, content, author_id) VALUES (?, ?, ?)",
            (title, content, session["user_id"])
        )
        db.commit()
        post_id = db.execute("SELECT last_insert_rowid()").fetchone()[0]
        flash("Post created successfully!", "success")
        return redirect(url_for("post_detail", post_id=post_id))
    return render_template("create_post.html")


@app.route("/posts/<int:post_id>")
def post_detail(post_id):
    db = get_db()
    post = db.execute("""
        SELECT p.*, u.username as author_username
        FROM posts p
        JOIN users u ON p.author_id = u.id
        WHERE p.id = ?
    """, (post_id,)).fetchone()
    if not post:
        abort(404)

    comments = db.execute("""
        SELECT c.*, u.username as commenter_username
        FROM comments c
        JOIN users u ON c.user_id = u.id
        WHERE c.post_id = ?
        ORDER BY c.created_at ASC
    """, (post_id,)).fetchall()

    return render_template("post.html", post=post, comments=comments)


@app.route("/posts/<int:post_id>/edit", methods=["GET", "POST"])
@login_required
def edit_post(post_id):
    db = get_db()
    post = db.execute("SELECT * FROM posts WHERE id = ?", (post_id,)).fetchone()
    if not post:
        abort(404)
    if post["author_id"] != session["user_id"]:
        abort(403)

    if request.method == "POST":
        title = request.form.get("title", "").strip()
        content = request.form.get("content", "").strip()
        if not title or not content:
            flash("Title and content are required.", "danger")
            return render_template("edit_post.html", post=post)

        db.execute(
            "UPDATE posts SET title = ?, content = ?, updated_at = CURRENT_TIMESTAMP WHERE id = ?",
            (title, content, post_id)
        )
        db.commit()
        flash("Post updated successfully!", "success")
        return redirect(url_for("post_detail", post_id=post_id))
    return render_template("edit_post.html", post=post)


@app.route("/posts/<int:post_id>/delete", methods=["POST"])
@login_required
def delete_post(post_id):
    db = get_db()
    post = db.execute("SELECT * FROM posts WHERE id = ?", (post_id,)).fetchone()
    if not post:
        abort(404)
    if post["author_id"] != session["user_id"]:
        abort(403)

    db.execute("DELETE FROM posts WHERE id = ?", (post_id,))
    db.commit()
    flash("Post deleted successfully.", "success")
    return redirect(url_for("dashboard"))


@app.route("/posts/<int:post_id>/comments", methods=["POST"])
@login_required
def add_comment(post_id):
    db = get_db()
    post = db.execute("SELECT id FROM posts WHERE id = ?", (post_id,)).fetchone()
    if not post:
        abort(404)

    content = request.form.get("content", "").strip()
    if not content:
        flash("Comment cannot be empty.", "danger")
    else:
        db.execute(
            "INSERT INTO comments (post_id, user_id, content) VALUES (?, ?, ?)",
            (post_id, session["user_id"], content)
        )
        db.commit()
        flash("Comment added!", "success")
    return redirect(url_for("post_detail", post_id=post_id))


@app.route("/comments/<int:comment_id>/delete", methods=["POST"])
@login_required
def delete_comment(comment_id):
    db = get_db()
    comment = db.execute("""
        SELECT c.*, p.author_id as post_author_id
        FROM comments c
        JOIN posts p ON c.post_id = p.id
        WHERE c.id = ?
    """, (comment_id,)).fetchone()

    if not comment:
        abort(404)

    user_id = session["user_id"]
    if comment["user_id"] != user_id and comment["post_author_id"] != user_id:
        abort(403)

    db.execute("DELETE FROM comments WHERE id = ?", (comment_id,))
    db.commit()
    flash("Comment deleted.", "success")
    return redirect(url_for("post_detail", post_id=comment["post_id"]))


# ==========================================
# REST API (JSON) ENDPOINTS
# ==========================================

def api_auth():
    """Helper to check API authentication via session or Basic Auth."""
    if "user_id" in session:
        return session["user_id"]
    if request.authorization:
        db = get_db()
        username = request.authorization.username
        password = request.authorization.password
        user = db.execute("SELECT * FROM users WHERE username = ? OR email = ?", (username, username)).fetchone()
        if user and check_password_hash(user["password_hash"], password):
            return user["id"]
    return None


@app.route("/api/posts", methods=["GET"])
def api_get_posts():
    db = get_db()
    posts = db.execute("""
        SELECT p.id, p.title, p.content, p.created_at, p.updated_at, p.author_id,
               u.username as author,
               (SELECT COUNT(*) FROM comments c WHERE c.post_id = p.id) as comment_count
        FROM posts p
        JOIN users u ON p.author_id = u.id
        ORDER BY p.created_at DESC
    """).fetchall()
    return jsonify([dict(p) for p in posts]), 200


@app.route("/api/posts/<int:post_id>", methods=["GET"])
def api_get_post(post_id):
    db = get_db()
    post = db.execute("""
        SELECT p.id, p.title, p.content, p.created_at, p.updated_at, p.author_id, u.username as author
        FROM posts p
        JOIN users u ON p.author_id = u.id
        WHERE p.id = ?
    """, (post_id,)).fetchone()
    if not post:
        return jsonify({"error": "Post not found"}), 404

    comments = db.execute("""
        SELECT c.id, c.content, c.created_at, c.user_id, u.username as author
        FROM comments c
        JOIN users u ON c.user_id = u.id
        WHERE c.post_id = ?
        ORDER BY c.created_at ASC
    """, (post_id,)).fetchall()

    post_dict = dict(post)
    post_dict["comments"] = [dict(c) for c in comments]
    return jsonify(post_dict), 200


@app.route("/api/posts", methods=["POST"])
def api_create_post():
    user_id = api_auth()
    if not user_id:
        return jsonify({"error": "Authentication required"}), 401

    data = request.get_json(silent=True) or request.form
    title = (data.get("title") or "").strip()
    content = (data.get("content") or "").strip()

    if not title or not content:
        return jsonify({"error": "Title and content are required"}), 400

    db = get_db()
    db.execute(
        "INSERT INTO posts (title, content, author_id) VALUES (?, ?, ?)",
        (title, content, user_id)
    )
    db.commit()
    post_id = db.execute("SELECT last_insert_rowid()").fetchone()[0]

    return jsonify({"message": "Post created", "id": post_id}), 201


@app.route("/api/posts/<int:post_id>", methods=["PUT"])
def api_update_post(post_id):
    user_id = api_auth()
    if not user_id:
        return jsonify({"error": "Authentication required"}), 401

    db = get_db()
    post = db.execute("SELECT * FROM posts WHERE id = ?", (post_id,)).fetchone()
    if not post:
        return jsonify({"error": "Post not found"}), 404
    if post["author_id"] != user_id:
        return jsonify({"error": "Forbidden: Not your post"}), 403

    data = request.get_json(silent=True) or request.form
    title = (data.get("title") or post["title"]).strip()
    content = (data.get("content") or post["content"]).strip()

    db.execute(
        "UPDATE posts SET title = ?, content = ?, updated_at = CURRENT_TIMESTAMP WHERE id = ?",
        (title, content, post_id)
    )
    db.commit()
    return jsonify({"message": "Post updated", "id": post_id}), 200


@app.route("/api/posts/<int:post_id>", methods=["DELETE"])
def api_delete_post(post_id):
    user_id = api_auth()
    if not user_id:
        return jsonify({"error": "Authentication required"}), 401

    db = get_db()
    post = db.execute("SELECT * FROM posts WHERE id = ?", (post_id,)).fetchone()
    if not post:
        return jsonify({"error": "Post not found"}), 404
    if post["author_id"] != user_id:
        return jsonify({"error": "Forbidden: Not your post"}), 403

    db.execute("DELETE FROM posts WHERE id = ?", (post_id,))
    db.commit()
    return jsonify({"message": "Post deleted"}), 200


@app.route("/api/posts/<int:post_id>/comments", methods=["GET"])
def api_get_comments(post_id):
    db = get_db()
    post = db.execute("SELECT id FROM posts WHERE id = ?", (post_id,)).fetchone()
    if not post:
        return jsonify({"error": "Post not found"}), 404

    comments = db.execute("""
        SELECT c.id, c.content, c.created_at, c.user_id, u.username as author
        FROM comments c
        JOIN users u ON c.user_id = u.id
        WHERE c.post_id = ?
        ORDER BY c.created_at ASC
    """, (post_id,)).fetchall()
    return jsonify([dict(c) for c in comments]), 200


@app.route("/api/posts/<int:post_id>/comments", methods=["POST"])
def api_add_comment(post_id):
    user_id = api_auth()
    if not user_id:
        return jsonify({"error": "Authentication required"}), 401

    db = get_db()
    post = db.execute("SELECT id FROM posts WHERE id = ?", (post_id,)).fetchone()
    if not post:
        return jsonify({"error": "Post not found"}), 404

    data = request.get_json(silent=True) or request.form
    content = (data.get("content") or "").strip()
    if not content:
        return jsonify({"error": "Comment content cannot be empty"}), 400

    db.execute(
        "INSERT INTO comments (post_id, user_id, content) VALUES (?, ?, ?)",
        (post_id, user_id, content)
    )
    db.commit()
    comment_id = db.execute("SELECT last_insert_rowid()").fetchone()[0]
    return jsonify({"message": "Comment added", "id": comment_id}), 201


# ==========================================
# ERROR HANDLERS
# ==========================================

@app.errorhandler(403)
def forbidden(e):
    if request.path.startswith("/api/"):
        return jsonify({"error": "Forbidden: Access denied"}), 403
    return render_template("error.html", code=403, message="Forbidden: You do not have permission to view or modify this resource."), 403


@app.errorhandler(404)
def not_found(e):
    if request.path.startswith("/api/"):
        return jsonify({"error": "Resource not found"}), 404
    return render_template("error.html", code=404, message="The page you requested was not found."), 404


@app.errorhandler(500)
def server_error(e):
    if request.path.startswith("/api/"):
        return jsonify({"error": "Internal Server Error"}), 500
    return render_template("error.html", code=500, message="An internal server error occurred."), 500


if __name__ == "__main__":
    app.run(debug=True)
