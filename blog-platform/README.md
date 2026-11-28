# InkSpace Blog Platform with Comments

A full-stack, responsive Blog Platform built with Python Flask and SQLite.

🌐 **Live Website**: [https://blog-platforms-three.vercel.app](https://blog-platforms-three.vercel.app)

---

## Features

- **Authentication & Security**:
  - Secure registration (validates unique username & email, minimum 8-character password, password confirmation).
  - Session-based user authentication with Werkzeug password hashing.
  - Custom `login_required` decorator for protected routes.
  - CSRF protection on forms and parameterized SQL queries to prevent SQL injection.
- **Blog Posts (Full CRUD)**:
  - Create, view, edit, and delete blog posts.
  - Authorship permission checks (only the post author can edit or delete, returns 403 otherwise).
  - Delete action requires confirmation prompt.
- **Comments System**:
  - Logged-in users can leave comments on any story with a live character counter (1000 char limit).
  - Moderation rules: Both the comment author and the post author have permission to delete comments.
- **UI & UX**:
  - Responsive, clean, card-based interface styled with pure CSS (`static/css/style.css`).
  - Mobile hamburger navigation menu toggle (`static/js/script.js`).
  - Auto-dismissing flash notifications with manual close option.
  - Author dashboard featuring post management and total comment stats.
  - Search filtering by title and content with pagination.
  - Custom branded error pages for 403, 404, and 500 errors.
- **REST API (JSON)**:
  - Full suite of JSON endpoints supporting Session and HTTP Basic Authentication.

---

## Project Structure

```
blog-platform/
├── app.py                      # Application factory, DB utilities, routes & API
├── requirements.txt            # Pinned dependencies (Flask, Werkzeug)
├── database.db                 # SQLite database (auto-created & seeded on first run)
├── test_app.py                 # Automated unit tests
├── templates/
│   ├── base.html               # Base layout with navbar, alerts, footer
│   ├── index.html              # Post list with search & pagination
│   ├── login.html              # User login form
│   ├── register.html           # User registration with password confirmation
│   ├── dashboard.html          # Author dashboard & stats
│   ├── post.html               # Story reading & comment section
│   ├── create_post.html        # Story creation form
│   ├── edit_post.html          # Story edit form
│   └── error.html              # Custom 403, 404, 500 error display
└── static/
    ├── css/style.css           # Responsive mobile-first styles
    └── js/script.js            # Mobile menu, delete confirmation, flash auto-dismiss
```

---

## Routes & Endpoints

### HTML Web Routes
| Method | Route | Description | Auth Required |
|---|---|---|---|
| `GET` | `/` | Home page listing stories (search & pagination) | No |
| `GET`, `POST` | `/register` | User account registration | No |
| `GET`, `POST` | `/login` | User login | No |
| `POST` | `/logout` | User logout | Yes |
| `GET` | `/dashboard` | Author personal post dashboard & stats | Yes |
| `GET`, `POST` | `/posts/new` | Create a new post | Yes |
| `GET` | `/posts/<id>` | View full post and comments | No |
| `GET`, `POST` | `/posts/<id>/edit` | Edit a post (Author only) | Yes |
| `POST` | `/posts/<id>/delete` | Delete a post (Author only) | Yes |
| `POST` | `/posts/<id>/comments` | Add a comment to a post | Yes |
| `POST` | `/comments/<id>/delete`| Delete a comment (Author or Post Owner) | Yes |

### REST API Endpoints (JSON)
| Method | Endpoint | Description | Auth Required |
|---|---|---|---|
| `GET` | `/api/posts` | List all blog posts with comment counts | No |
| `GET` | `/api/posts/<id>` | Retrieve post details and all comments | No |
| `POST` | `/api/posts` | Create a post (`{"title": "...", "content": "..."}`) | Yes |
| `PUT` | `/api/posts/<id>` | Update a post (Author only) | Yes |
| `DELETE` | `/api/posts/<id>` | Delete a post (Author only) | Yes |
| `GET` | `/api/posts/<id>/comments` | List all comments on a post | No |
| `POST` | `/api/posts/<id>/comments` | Add a comment (`{"content": "..."}`) | Yes |

---

## Setup & Running Locally

1. **Install Dependencies**:
   ```bash
   pip install -r blog-platform/requirements.txt
   ```

2. **Start the Application**:
   ```bash
   cd blog-platform
   python app.py
   ```
   Or double-click `run.bat` on Windows.

3. **Open in Browser**:
   Open **[http://127.0.0.1:5000](http://127.0.0.1:5000)**.
   Default seeded demo account:
   - **Username**: `alice`
   - **Password**: `password123`

4. **Run Unit Tests**:
   ```bash
   python -m unittest blog-platform/test_app.py
   ```
