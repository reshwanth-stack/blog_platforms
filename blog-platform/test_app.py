import unittest
import os
import sys

# Ensure blog-platform directory is in sys.path
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from app import app, get_db, init_db

class BlogPlatformTestCase(unittest.TestCase):
    def setUp(self):
        app.config["TESTING"] = True
        app.config["SECRET_KEY"] = "test-secret"
        self.client = app.test_client()

        with app.app_context():
            # Clean recreate database for testing
            db = get_db()
            db.execute("DROP TABLE IF EXISTS comments")
            db.execute("DROP TABLE IF EXISTS posts")
            db.execute("DROP TABLE IF EXISTS users")
            db.commit()
            init_db(seed=False)

    def register(self, username, email, password, confirm_password):
        # First retrieve CSRF token by accessing registration page
        res = self.client.get("/register")
        csrf_token = self.extract_csrf(res.data.decode("utf-8"))
        return self.client.post("/register", data={
            "csrf_token": csrf_token,
            "username": username,
            "email": email,
            "password": password,
            "confirm_password": confirm_password
        }, follow_redirects=True)

    def login(self, email, password):
        res = self.client.get("/login")
        csrf_token = self.extract_csrf(res.data.decode("utf-8"))
        return self.client.post("/login", data={
            "csrf_token": csrf_token,
            "email": email,
            "password": password
        }, follow_redirects=True)

    def logout(self):
        res = self.client.get("/")
        csrf_token = self.extract_csrf(res.data.decode("utf-8"))
        return self.client.post("/logout", data={"csrf_token": csrf_token}, follow_redirects=True)

    def extract_csrf(self, html):
        import re
        match = re.search(r'name="csrf_token"\s+value="([^"]+)"', html)
        return match.group(1) if match else ""

    def test_auth_flow(self):
        # 1. Register user
        res = self.register("bob", "bob@example.com", "password123", "password123")
        self.assertEqual(res.status_code, 200)
        self.assertIn("Registration successful", res.data.decode("utf-8"))

        # 2. Login user
        res = self.login("bob@example.com", "password123")
        self.assertEqual(res.status_code, 200)
        self.assertIn("Welcome, bob", res.data.decode("utf-8"))

        # 3. Logout user
        res = self.logout()
        self.assertEqual(res.status_code, 200)
        self.assertIn("You have been logged out", res.data.decode("utf-8"))

    def test_post_and_comment_crud(self):
        # Register and login
        self.register("carol", "carol@example.com", "password123", "password123")
        self.login("carol@example.com", "password123")

        # Create post
        res = self.client.get("/posts/new")
        csrf = self.extract_csrf(res.data.decode("utf-8"))
        res = self.client.post("/posts/new", data={
            "csrf_token": csrf,
            "title": "Carol's First Story",
            "content": "This is a full-length post written by Carol."
        }, follow_redirects=True)
        self.assertEqual(res.status_code, 200)
        self.assertIn("Carol&#39;s First Story", res.data.decode("utf-8"))
        self.assertIn("Post created successfully", res.data.decode("utf-8"))

        # Add comment
        csrf = self.extract_csrf(res.data.decode("utf-8"))
        res = self.client.post("/posts/1/comments", data={
            "csrf_token": csrf,
            "content": "A thoughtful feedback comment."
        }, follow_redirects=True)
        self.assertEqual(res.status_code, 200)
        self.assertIn("A thoughtful feedback comment.", res.data.decode("utf-8"))

        # Edit post
        res = self.client.get("/posts/1/edit")
        csrf = self.extract_csrf(res.data.decode("utf-8"))
        res = self.client.post("/posts/1/edit", data={
            "csrf_token": csrf,
            "title": "Carol's Updated Story",
            "content": "Updated content goes here."
        }, follow_redirects=True)
        self.assertEqual(res.status_code, 200)
        self.assertIn("Carol&#39;s Updated Story", res.data.decode("utf-8"))

        # Delete post
        res = self.client.get("/dashboard")
        csrf = self.extract_csrf(res.data.decode("utf-8"))
        res = self.client.post("/posts/1/delete", data={"csrf_token": csrf}, follow_redirects=True)
        self.assertEqual(res.status_code, 200)
        self.assertIn("Post deleted successfully", res.data.decode("utf-8"))

    def test_api_endpoints(self):
        # Register user for API testing
        self.register("apitester", "api@example.com", "password123", "password123")

        # GET /api/posts
        res = self.client.get("/api/posts")
        self.assertEqual(res.status_code, 200)

        # POST /api/posts with Basic Auth
        import base64
        auth_header = {"Authorization": "Basic " + base64.b64encode(b"apitester:password123").decode("utf-8")}

        res = self.client.post("/api/posts", json={
            "title": "API Created Post",
            "content": "Content created via JSON API."
        }, headers=auth_header)
        self.assertEqual(res.status_code, 201)
        post_id = res.get_json()["id"]

        # GET /api/posts/<id>
        res = self.client.get(f"/api/posts/{post_id}")
        self.assertEqual(res.status_code, 200)
        self.assertEqual(res.get_json()["title"], "API Created Post")

        # POST /api/posts/<id>/comments
        res = self.client.post(f"/api/posts/{post_id}/comments", json={
            "content": "Comment via API"
        }, headers=auth_header)
        self.assertEqual(res.status_code, 201)

        # GET /api/posts/<id>/comments
        res = self.client.get(f"/api/posts/{post_id}/comments")
        self.assertEqual(res.status_code, 200)
        self.assertEqual(len(res.get_json()), 1)

        # PUT /api/posts/<id>
        res = self.client.put(f"/api/posts/{post_id}", json={
            "title": "Updated API Title",
            "content": "Updated content"
        }, headers=auth_header)
        self.assertEqual(res.status_code, 200)

        # DELETE /api/posts/<id>
        res = self.client.delete(f"/api/posts/{post_id}", headers=auth_header)
        self.assertEqual(res.status_code, 200)

if __name__ == "__main__":
    unittest.main()
