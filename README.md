# Blog Platform

A full-featured Flask blog application with user authentication, post creation, editing, deletion, search, comments, and REST APIs.

## Features
- **User Authentication**: Secure user registration, login, and session-based authentication using hashed passwords (Werkzeug).
- **Blog Posts**: Create, view, edit, and delete blog posts with timestamps.
- **Search**: Search posts by title or body content.
- **Comments**: Reader comments under each post, with moderation/deletion permissions.
- **REST API**:
  - `GET /api/posts` - List all posts in JSON format.
  - `GET /api/posts/<id>` - Retrieve post details along with comments.
- **Responsive UI**: Clean UI with custom styling, navigation, flash notifications, and error pages.

## Getting Started

### 1. Run the Application
You can start the application directly using Python or the provided batch script:

```bash
cd blog-platform
python app.py
```
Or double-click `run.bat` in Windows Explorer.

The web app will run locally at:
**[http://127.0.0.1:5000](http://127.0.0.1:5000)**

### 2. Dependencies
- Python 3.10+
- Flask >= 3.1
- Flask-SQLAlchemy >= 3.1
