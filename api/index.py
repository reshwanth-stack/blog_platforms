from app import app
import os

# Ensure WSGI app is available for Vercel
# Also handle any cases where Vercel forwards to /api/index
@app.route("/api/index")
@app.route("/api/index.py")
def api_index_fallback():
    return app.view_functions["index"]()
