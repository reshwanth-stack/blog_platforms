import os
from datetime import datetime
from functools import wraps

from flask import Flask, render_template, request, redirect, url_for, session, flash, jsonify, abort
from flask_sqlalchemy import SQLAlchemy
from werkzeug.security import generate_password_hash, check_password_hash

import tempfile

app = Flask(__name__)
app.config["SECRET_KEY"] = os.environ.get("SECRET_KEY", "change-this-development-secret")

# In serverless environments (like Vercel AWS Lambda), the filesystem is read-only except tempdir
if os.environ.get("VERCEL"):
    db_path = os.path.join(tempfile.gettempdir(), "blog.db").replace("\\", "/")
    default_db_uri = f"sqlite:///{db_path}"
else:
    default_db_uri = "sqlite:///blog.db"

app.config["SQLALCHEMY_DATABASE_URI"] = os.environ.get("DATABASE_URL", default_db_uri).replace("postgres://", "postgresql://")
app.config["SQLALCHEMY_TRACK_MODIFICATIONS"] = False

db = SQLAlchemy(app)


class User(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    username = db.Column(db.String(80), unique=True, nullable=False)
    email = db.Column(db.String(120), unique=True, nullable=False)
    password_hash = db.Column(db.String(255), nullable=False)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    posts = db.relationship("Post", backref="author", lazy=True, cascade="all, delete-orphan")
    comments = db.relationship("Comment", backref="commenter", lazy=True, cascade="all, delete-orphan")


class Post(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    title = db.Column(db.String(180), nullable=False)
    content = db.Column(db.Text, nullable=False)
    created_at = db.Column(db.DateTime, default=datetime.utcnow, nullable=False)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    user_id = db.Column(db.Integer, db.ForeignKey("user.id"), nullable=False)
    comments = db.relationship("Comment", backref="post", lazy=True, cascade="all, delete-orphan")


class Comment(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    content = db.Column(db.Text, nullable=False)
    created_at = db.Column(db.DateTime, default=datetime.utcnow, nullable=False)
    user_id = db.Column(db.Integer, db.ForeignKey("user.id"), nullable=False)
    post_id = db.Column(db.Integer, db.ForeignKey("post.id"), nullable=False)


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
    return db.session.get(User, user_id) if user_id else None


@app.context_processor
def inject_user():
    return {"current_user": current_user()}


@app.route("/")
def index():
    search = request.args.get("q", "").strip()
    query = Post.query
    if search:
        query = query.filter(db.or_(Post.title.ilike(f"%{search}%"), Post.content.ilike(f"%{search}%")))
    posts = query.order_by(Post.created_at.desc()).all()
    return render_template("index.html", posts=posts, search=search)


@app.route("/register", methods=["GET", "POST"])
def register():
    if request.method == "POST":
        username = request.form.get("username", "").strip()
        email = request.form.get("email", "").strip().lower()
        password = request.form.get("password", "")
        if not username or not email or len(password) < 8:
            flash("Enter a username, valid email, and password with at least 8 characters.", "danger")
            return render_template("register.html")
        if User.query.filter(db.or_(User.username == username, User.email == email)).first():
            flash("That username or email is already registered.", "danger")
            return render_template("register.html")
        user = User(username=username, email=email, password_hash=generate_password_hash(password))
        db.session.add(user)
        db.session.commit()
        flash("Account created. You can now log in.", "success")
        return redirect(url_for("login"))
    return render_template("register.html")


@app.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        email = request.form.get("email", "").strip().lower()
        password = request.form.get("password", "")
        user = User.query.filter_by(email=email).first()
        if user and check_password_hash(user.password_hash, password):
            session.clear()
            session["user_id"] = user.id
            flash(f"Welcome back, {user.username}!", "success")
            return redirect(url_for("dashboard"))
        flash("Incorrect email or password.", "danger")
    return render_template("login.html")


@app.route("/logout", methods=["POST"])
@login_required
def logout():
    session.clear()
    flash("You have logged out.", "success")
    return redirect(url_for("index"))


@app.route("/dashboard")
@login_required
def dashboard():
    posts = Post.query.filter_by(user_id=session["user_id"]).order_by(Post.created_at.desc()).all()
    return render_template("dashboard.html", posts=posts)


@app.route("/posts/new", methods=["GET", "POST"])
@login_required
def create_post():
    if request.method == "POST":
        title = request.form.get("title", "").strip()
        content = request.form.get("content", "").strip()
        if not title or not content:
            flash("Title and content are required.", "danger")
        else:
            post = Post(title=title, content=content, user_id=session["user_id"])
            db.session.add(post)
            db.session.commit()
            flash("Your post has been published.", "success")
            return redirect(url_for("post_detail", post_id=post.id))
    return render_template("create_post.html")


@app.route("/posts/<int:post_id>")
def post_detail(post_id):
    post = db.get_or_404(Post, post_id)
    comments = Comment.query.filter_by(post_id=post.id).order_by(Comment.created_at.asc()).all()
    return render_template("post.html", post=post, comments=comments)


@app.route("/posts/<int:post_id>/edit", methods=["GET", "POST"])
@login_required
def edit_post(post_id):
    post = db.get_or_404(Post, post_id)
    if post.user_id != session["user_id"]:
        abort(403)
    if request.method == "POST":
        title = request.form.get("title", "").strip()
        content = request.form.get("content", "").strip()
        if not title or not content:
            flash("Title and content are required.", "danger")
        else:
            post.title, post.content = title, content
            db.session.commit()
            flash("Post updated.", "success")
            return redirect(url_for("post_detail", post_id=post.id))
    return render_template("edit_post.html", post=post)


@app.route("/posts/<int:post_id>/delete", methods=["POST"])
@login_required
def delete_post(post_id):
    post = db.get_or_404(Post, post_id)
    if post.user_id != session["user_id"]:
        abort(403)
    db.session.delete(post)
    db.session.commit()
    flash("Post deleted.", "success")
    return redirect(url_for("dashboard"))


@app.route("/posts/<int:post_id>/comments", methods=["POST"])
@login_required
def add_comment(post_id):
    post = db.get_or_404(Post, post_id)
    content = request.form.get("content", "").strip()
    if not content:
        flash("Comment cannot be empty.", "danger")
    else:
        db.session.add(Comment(content=content, user_id=session["user_id"], post_id=post.id))
        db.session.commit()
        flash("Comment added.", "success")
    return redirect(url_for("post_detail", post_id=post.id))


@app.route("/comments/<int:comment_id>/delete", methods=["POST"])
@login_required
def delete_comment(comment_id):
    comment = db.get_or_404(Comment, comment_id)
    if comment.user_id != session["user_id"] and comment.post.user_id != session["user_id"]:
        abort(403)
    post_id = comment.post_id
    db.session.delete(comment)
    db.session.commit()
    flash("Comment deleted.", "success")
    return redirect(url_for("post_detail", post_id=post_id))


# REST API: JSON endpoints
@app.route("/api/posts", methods=["GET"])
def api_posts():
    posts = Post.query.order_by(Post.created_at.desc()).all()
    return jsonify([{
        "id": p.id, "title": p.title, "content": p.content,
        "author": p.author.username, "created_at": p.created_at.isoformat()
    } for p in posts])


@app.route("/api/posts/<int:post_id>", methods=["GET"])
def api_post_detail(post_id):
    p = db.get_or_404(Post, post_id)
    return jsonify({
        "id": p.id, "title": p.title, "content": p.content,
        "author": p.author.username, "created_at": p.created_at.isoformat(),
        "comments": [{
            "id": c.id, "content": c.content, "author": c.commenter.username,
            "created_at": c.created_at.isoformat()
        } for c in p.comments]
    })


@app.errorhandler(403)
def forbidden(_error):
    return render_template("error.html", code=403, message="You are not allowed to do that."), 403


@app.errorhandler(404)
def not_found(_error):
    return render_template("error.html", code=404, message="The page you requested was not found."), 404


@app.before_request
def init_db():
    if not getattr(app, "_db_initialized", False):
        try:
            db.create_all()
        except Exception as e:
            app.logger.error(f"Error initializing database: {e}")
        app._db_initialized = True


@app.errorhandler(500)
def server_error(e):
    return render_template("error.html", code=500, message=f"Internal Server Error: {str(e)}"), 500


try:
    with app.app_context():
        db.create_all()
        app._db_initialized = True
except Exception as e:
    app.logger.warning(f"Initial db.create_all() deferred: {e}")


if __name__ == "__main__":
    app.run(debug=True)
