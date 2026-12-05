"""HTTP server for the Campus Task Tracker classroom prototype."""

import hashlib
import hmac
import json
import os
import secrets
import sqlite3
import time
from contextlib import closing
from datetime import date
from http import cookies
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlsplit

ROOT = Path(__file__).resolve().parents[1]
DATABASE = Path(os.environ.get("TRACKER_DB", ROOT / "tracker.sqlite3"))
SESSION_SECONDS = 8 * 60 * 60
STATUSES = ("Belum mulai", "Dikerjakan", "Selesai")
STATIC_FILES = {
    "/": ("index.html", "text/html; charset=utf-8"),
    "/app.js": ("app.js", "text/javascript; charset=utf-8"),
    "/styles.css": ("styles.css", "text/css; charset=utf-8"),
}


def connect():
    db = sqlite3.connect(DATABASE)
    db.row_factory = sqlite3.Row
    db.execute("PRAGMA foreign_keys = ON")
    return db


def initialize():
    with closing(connect()) as db, db:
        db.executescript("""
            CREATE TABLE IF NOT EXISTS users (
                id INTEGER PRIMARY KEY, name TEXT NOT NULL, email TEXT UNIQUE NOT NULL,
                salt TEXT NOT NULL, password_hash TEXT NOT NULL
            );
            CREATE TABLE IF NOT EXISTS sessions (
                token_hash TEXT PRIMARY KEY, user_id INTEGER NOT NULL REFERENCES users(id),
                expires INTEGER NOT NULL
            );
            CREATE TABLE IF NOT EXISTS tasks (
                id INTEGER PRIMARY KEY, user_id INTEGER NOT NULL REFERENCES users(id),
                title TEXT NOT NULL, course TEXT NOT NULL, due_date TEXT NOT NULL,
                status TEXT NOT NULL
            );
        """)


def password_hash(password, salt):
    return hashlib.pbkdf2_hmac("sha256", password.encode(), bytes.fromhex(salt), 600_000).hex()


def token_hash(token):
    return hashlib.sha256(token.encode()).hexdigest()


class Handler(BaseHTTPRequestHandler):
    def do_GET(self):
        path = urlsplit(self.path).path
        if path in STATIC_FILES:
            filename, content_type = STATIC_FILES[path]
            self.send_body(200, (ROOT / "frontend" / filename).read_bytes(), content_type)
            return
        if path == "/api/health":
            self.send_json(200, {"status": "ok"})
            return
        with closing(connect()) as db:
            user = self.current_user(db)
            if path in ("/api/me", "/api/tasks") and user is None:
                self.send_json(401, {"error": "Silakan masuk terlebih dahulu."})
            elif path == "/api/me":
                self.send_json(200, dict(user))
            elif path == "/api/tasks":
                tasks = db.execute(
                    "SELECT id, title, course, due_date, status FROM tasks "
                    "WHERE user_id = ? ORDER BY due_date, id", (user["id"],)
                )
                self.send_json(200, [dict(task) for task in tasks])
            else:
                self.send_json(404, {"error": "Halaman tidak ditemukan."})

    def do_POST(self):
        self.mutate()

    def do_PATCH(self):
        self.mutate()

    def mutate(self):
        if self.headers.get_content_type() != "application/json":
            self.send_json(415, {"error": "Gunakan application/json."})
            return
        try:
            size = int(self.headers.get("Content-Length", "0"))
            if not 0 < size <= 8192:
                raise ValueError()
            data = json.loads(self.rfile.read(size))
            if not isinstance(data, dict):
                raise ValueError()
        except (ValueError, UnicodeError):
            self.send_json(400, {"error": "Isi permintaan tidak valid."})
            return

        path = urlsplit(self.path).path
        with closing(connect()) as db, db:
            if self.command == "POST" and path == "/api/register":
                self.register(db, data)
            elif self.command == "POST" and path == "/api/login":
                self.login(db, data)
            elif self.command == "POST" and path == "/api/logout":
                db.execute("DELETE FROM sessions WHERE token_hash = ?", (self.session_hash(),))
                db.commit()
                self.send_json(200, {"ok": True}, self.cookie("", 0))
            elif self.command == "POST" and path == "/api/tasks":
                user = self.current_user(db)
                if user is None:
                    self.send_json(401, {"error": "Silakan masuk terlebih dahulu."})
                else:
                    self.add_task(db, user["id"], data)
            elif self.command == "PATCH" and path.startswith("/api/tasks/"):
                user = self.current_user(db)
                if user is None:
                    self.send_json(401, {"error": "Silakan masuk terlebih dahulu."})
                else:
                    self.update_status(db, user["id"], path.rsplit("/", 1)[1], data)
            else:
                self.send_json(404, {"error": "Endpoint tidak ditemukan."})

    def register(self, db, data):
        name = self.field(data, "name")
        email = self.field(data, "email").lower()
        password = self.field(data, "password", strip=False)
        if not 1 <= len(name) <= 80 or not 3 <= len(email) <= 254 or email.count("@") != 1:
            self.send_json(400, {"error": "Periksa kembali nama dan email."})
            return
        if any(not part or any(c.isspace() for c in part) for part in email.split("@")):
            self.send_json(400, {"error": "Masukkan alamat email yang valid."})
            return
        if not 8 <= len(password) <= 128:
            self.send_json(400, {"error": "Kata sandi harus 8–128 karakter."})
            return
        salt = secrets.token_hex(16)
        try:
            db.execute(
                "INSERT INTO users(name, email, salt, password_hash) VALUES (?, ?, ?, ?)",
                (name, email, salt, password_hash(password, salt))
            )
            db.commit()
        except sqlite3.IntegrityError:
            self.send_json(409, {"error": "Email sudah terdaftar."})
            return
        self.send_json(201, {"ok": True})

    def login(self, db, data):
        email = self.field(data, "email").lower()
        password = self.field(data, "password", strip=False)
        user = db.execute("SELECT * FROM users WHERE email = ?", (email,)).fetchone()
        salt = user["salt"] if user else "00" * 16
        expected = user["password_hash"] if user else "0" * 64
        if not 8 <= len(password) <= 128 or not hmac.compare_digest(password_hash(password, salt), expected):
            self.send_json(401, {"error": "Email atau kata sandi salah."})
            return
        token = secrets.token_urlsafe(32)
        now = int(time.time())
        db.execute("DELETE FROM sessions WHERE expires <= ? OR token_hash = ?", (now, self.session_hash()))
        db.execute(
            "INSERT INTO sessions(token_hash, user_id, expires) VALUES (?, ?, ?)",
            (token_hash(token), user["id"], now + SESSION_SECONDS)
        )
        db.commit()
        self.send_json(200, {"name": user["name"]}, self.cookie(token, SESSION_SECONDS))

    def add_task(self, db, user_id, data):
        title = self.field(data, "title")
        course = self.field(data, "course")
        due_date = self.field(data, "due_date")
        try:
            if date.fromisoformat(due_date).isoformat() != due_date:
                raise ValueError()
        except ValueError:
            self.send_json(400, {"error": "Tanggal tenggat tidak valid."})
            return
        if not 1 <= len(title) <= 120 or not 1 <= len(course) <= 80:
            self.send_json(400, {"error": "Periksa panjang judul dan mata kuliah."})
            return
        result = db.execute(
            "INSERT INTO tasks(user_id, title, course, due_date, status) VALUES (?, ?, ?, ?, ?)",
            (user_id, title, course, due_date, STATUSES[0])
        )
        db.commit()
        self.send_json(201, {"id": result.lastrowid})

    def update_status(self, db, user_id, task_id, data):
        status = self.field(data, "status")
        if status not in STATUSES or not task_id.isascii() or not task_id.isdecimal() or len(task_id) > 18:
            self.send_json(400, {"error": "ID atau status tugas tidak valid."})
            return
        result = db.execute(
            "UPDATE tasks SET status = ? WHERE id = ? AND user_id = ?",
            (status, int(task_id), user_id)
        )
        db.commit()
        if result.rowcount:
            self.send_json(200, {"ok": True})
        else:
            self.send_json(404, {"error": "Tugas tidak ditemukan."})

    @staticmethod
    def field(data, name, strip=True):
        value = data.get(name)
        if not isinstance(value, str):
            return ""
        return value.strip() if strip else value

    def session_hash(self):
        jar = cookies.SimpleCookie()
        try:
            jar.load(self.headers.get("Cookie", ""))
        except cookies.CookieError:
            return ""
        cookie = jar.get("tracker_session")
        return token_hash(cookie.value) if cookie else ""

    def current_user(self, db):
        return db.execute(
            "SELECT users.id, users.name FROM users JOIN sessions ON sessions.user_id = users.id "
            "WHERE sessions.token_hash = ? AND expires > ?",
            (self.session_hash(), int(time.time()))
        ).fetchone()

    @staticmethod
    def cookie(token, seconds):
        return f"tracker_session={token}; Path=/; Max-Age={seconds}; HttpOnly; SameSite=Lax"

    def send_json(self, status, payload, cookie=None):
        self.send_body(status, json.dumps(payload, ensure_ascii=False).encode(), "application/json", cookie)

    def send_body(self, status, body, content_type, cookie=None):
        self.send_response(status)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        if cookie is not None:
            self.send_header("Set-Cookie", cookie)
        self.end_headers()
        self.wfile.write(body)


if __name__ == "__main__":
    initialize()
    host = os.environ.get("TRACKER_HOST", "127.0.0.1")
    port = int(os.environ.get("TRACKER_PORT", "8000"))
    with ThreadingHTTPServer((host, port), Handler) as server:
        print(f"Campus Task Tracker berjalan di http://{host}:{port}", flush=True)
        server.serve_forever()
