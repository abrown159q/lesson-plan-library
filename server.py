"""Tiny zero-dependency web server for the Lesson Plan Library.

Serves the static front end and proxies lesson-plan operations to YClas
(or to a local demo store when YClas credentials are not configured).

Run:  python server.py
"""
import email.parser
import email.policy
import http.cookies
import json
import mimetypes
import os
import re
import secrets
import traceback
import uuid
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, unquote, urlparse

import config
from yclas_client import YclasError, get_backend

BACKEND = get_backend()
SESSIONS = {}
COOKIE_NAME = "lesson_session"


class ApiError(Exception):
    def __init__(self, status, message):
        super().__init__(message)
        self.status = status
        self.message = message


def parse_multipart(body, content_type):
    header = ("Content-Type: " + content_type + "\r\nMIME-Version: 1.0\r\n\r\n").encode("utf-8")
    msg = email.parser.BytesParser(policy=email.policy.default).parsebytes(header + body)
    fields = {}
    files = {}
    for part in msg.iter_parts():
        name = part.get_param("name", header="content-disposition")
        if not name:
            continue
        filename = part.get_filename()
        payload = part.get_payload(decode=True) or b""
        if filename:
            files[name] = {
                "filename": filename,
                "content": payload,
                "contentType": part.get_content_type(),
            }
        else:
            fields.setdefault(name, []).append(payload.decode("utf-8", errors="replace"))
    return fields, files


def save_upload(upload, base_url):
    filename = os.path.basename(upload["filename"]).replace("\\", "/").split("/")[-1]
    stem, ext = os.path.splitext(filename)
    ext = ext.lower()
    if ext not in config.ALLOWED_EXTENSIONS:
        raise ApiError(400, "Unsupported file type. Allowed: " + ", ".join(sorted(config.ALLOWED_EXTENSIONS)))
    if len(upload["content"]) > config.MAX_UPLOAD_BYTES:
        raise ApiError(400, "File is too large (max 15 MB).")
    safe_stem = re.sub(r"[^A-Za-z0-9._-]+", "-", stem).strip("-.")[:80] or "lesson-plan"
    stored_name = "%d_%s_%s" % (int(uuid.uuid4().hex[:8], 16), secrets.token_hex(3), safe_stem + ext)
    os.makedirs(config.UPLOAD_DIR, exist_ok=True)
    with open(os.path.join(config.UPLOAD_DIR, stored_name), "wb") as f:
        f.write(upload["content"])
    return base_url.rstrip("/") + "/uploads/" + stored_name


class Handler(BaseHTTPRequestHandler):
    server_version = "LessonLibrary/1.0"

    # -------------------------------------------------------------- Helpers

    def _send(self, status, body, content_type="application/json; charset=utf-8", extra_headers=None):
        if isinstance(body, (dict, list)):
            body = json.dumps(body, ensure_ascii=False).encode("utf-8")
        elif isinstance(body, str):
            body = body.encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("X-Content-Type-Options", "nosniff")
        for k, v in (extra_headers or {}).items():
            self.send_header(k, v)
        self.end_headers()
        if self.command != "HEAD":
            self.wfile.write(body)

    def _json(self, status, data, extra_headers=None):
        self._send(status, data, extra_headers=extra_headers)

    def _error(self, status, message):
        self._json(status, {"error": str(message)})

    def _read_body(self):
        length = int(self.headers.get("Content-Length") or 0)
        return self.rfile.read(length) if length > 0 else b""

    def _read_json(self):
        raw = self._read_body()
        if not raw:
            return {}
        try:
            data = json.loads(raw.decode("utf-8"))
            return data if isinstance(data, dict) else {}
        except ValueError as exc:
            raise ApiError(400, "Invalid JSON body") from exc

    def _base_url(self):
        if config.APP_BASE_URL:
            return config.APP_BASE_URL
        proto = self.headers.get("X-Forwarded-Proto", "http").split(",")[0].strip()
        host = self.headers.get("X-Forwarded-Host", "").split(",")[0].strip()
        host = host or self.headers.get("Host", "localhost:%d" % config.PORT)
        return "%s://%s" % (proto, host)

    def _session(self):
        cookie = http.cookies.SimpleCookie()
        try:
            cookie.load(self.headers.get("Cookie", ""))
        except http.cookies.CookieError:
            return None, None
        morsel = cookie.get(COOKIE_NAME)
        if not morsel:
            return None, None
        sid = morsel.value
        return sid, SESSIONS.get(sid)

    def _require_session(self):
        _, session = self._session()
        if not session:
            raise ApiError(401, "Please sign in first.")
        return session

    def _set_session(self, user, token):
        sid = secrets.token_urlsafe(32)
        SESSIONS[sid] = {"user": user, "token": token}
        secure = "; Secure" if self._base_url().startswith("https://") else ""
        return "%s=%s; Path=/; HttpOnly; SameSite=Lax%s" % (COOKIE_NAME, sid, secure)

    def _clear_session(self):
        sid, _ = self._session()
        if sid:
            SESSIONS.pop(sid, None)
        return "%s=; Path=/; HttpOnly; SameSite=Lax; Max-Age=0" % COOKIE_NAME

    def _static(self, rel_path, allowed_dir):
        target = os.path.abspath(os.path.join(allowed_dir, rel_path))
        root = os.path.abspath(allowed_dir)
        if not target.startswith(root + os.sep):
            raise ApiError(404, "Not found")
        if not os.path.isfile(target):
            raise ApiError(404, "Not found")
        ctype = mimetypes.guess_type(target)[0] or "application/octet-stream"
        with open(target, "rb") as f:
            self._send(200, f.read(), content_type=ctype)

    # --------------------------------------------------------------- Routing

    def do_GET(self):
        self._route("GET")

    def do_POST(self):
        self._route("POST")

    def do_PUT(self):
        self._route("PUT")

    def do_DELETE(self):
        self._route("DELETE")

    def do_HEAD(self):
        self._route("GET")

    def _route(self, method):
        parsed = urlparse(self.path)
        path = unquote(parsed.path)
        query = {k: v[0] for k, v in parse_qs(parsed.query).items()}
        try:
            if path.startswith("/uploads/"):
                return self._static(path[len("/uploads/"):], config.UPLOAD_DIR)
            if path == "/" or path == "/index.html":
                return self._static("index.html", config.PUBLIC_DIR)
            if path == "/styles.css" or path == "/app.js":
                return self._static(path[1:], config.PUBLIC_DIR)

            if path == "/health" and method == "GET":
                return self._json(200, {"ok": True, "mode": "demo" if config.DEMO_MODE else "yclas"})

            if path == "/api/config" and method == "GET":
                return self._json(200, {
                    "mode": "yclas" if not config.DEMO_MODE else "demo",
                    "filters": BACKEND.get_filter_options(),
                    "demoCredentials": {"email": "rivera@example.com", "password": "password123"}
                    if config.DEMO_MODE else None,
                })

            if path == "/api/me" and method == "GET":
                _, session = self._session()
                return self._json(200, {"user": session["user"] if session else None})

            if path == "/api/auth/login" and method in ("POST", "GET"):
                data = self._read_json() if method == "POST" else query
                user, token = BACKEND.login(data.get("email", ""), data.get("password", ""))
                return self._json(200, {"user": user}, {"Set-Cookie": self._set_session(user, token)})

            if path == "/api/auth/register" and method == "POST":
                data = self._read_json()
                user, token = BACKEND.register(
                    data.get("name", ""), data.get("email", ""), data.get("password", "")
                )
                return self._json(201, {"user": user}, {"Set-Cookie": self._set_session(user, token)})

            if path == "/api/auth/logout" and method == "POST":
                return self._json(200, {"ok": True}, {"Set-Cookie": self._clear_session()})

            if path == "/api/listings" and method == "GET":
                items = BACKEND.list_lessons(
                    q=query.get("q", ""),
                    grade=query.get("grade", ""),
                    subject=query.get("subject", ""),
                    topic=query.get("topic", ""),
                    cross=query.get("cross", ""),
                    page=int(query.get("page") or 1),
                )
                return self._json(200, {"items": items, "total": len(items)})

            if path == "/api/listings" and method == "POST":
                return self._create_listing()

            if path == "/api/my-listings" and method == "GET":
                session = self._require_session()
                items = BACKEND.get_my_lessons(session["token"])
                return self._json(200, {"items": items})

            if path.startswith("/api/listings/"):
                lesson_id = path[len("/api/listings/"):]
                if method == "GET":
                    item = BACKEND.get_lesson(lesson_id)
                    if not item:
                        raise ApiError(404, "Lesson plan not found")
                    return self._json(200, {"item": item})
                if method == "DELETE":
                    session = self._require_session()
                    BACKEND.delete_lesson(session["token"], lesson_id)
                    return self._json(200, {"ok": True})

            if path == "/api/favorites" and method == "GET":
                session = self._require_session()
                ids = BACKEND.get_favorites(session["token"])
                return self._json(200, {"ids": ids})

            if path.startswith("/api/favorites/"):
                lesson_id = path[len("/api/favorites/"):]
                session = self._require_session()
                if method == "POST":
                    BACKEND.add_favorite(session["token"], lesson_id)
                    return self._json(200, {"ok": True})
                if method == "DELETE":
                    BACKEND.remove_favorite(session["token"], lesson_id)
                    return self._json(200, {"ok": True})

            raise ApiError(404, "Not found")
        except ApiError as exc:
            self._error(exc.status, exc.message)
        except YclasError as exc:
            self._error(exc.status if 400 <= exc.status < 600 else 502, exc.message)
        except ValueError as exc:
            self._error(400, str(exc))
        except Exception:
            traceback.print_exc()
            self._error(500, "Something went wrong on the server.")

    def _create_listing(self):
        session = self._require_session()
        ctype = self.headers.get("Content-Type", "")
        if "multipart/form-data" in ctype:
            fields, files = parse_multipart(self._read_body(), ctype)
            get = lambda k: (fields.get(k) or [""])[0].strip()
            cross_raw = fields.get("crossCurriculum") or []
            cross = [c.strip() for s in cross_raw for c in s.split(",") if c.strip()]
            upload = files.get("file")
        else:
            data = self._read_json()
            get = lambda k: str(data.get(k) or "").strip()
            cross = data.get("crossCurriculum") or []
            if isinstance(cross, str):
                cross = [c.strip() for c in cross.split(",") if c.strip()]
            upload = None

        lesson = {
            "title": get("title"),
            "description": get("description"),
            "grade": get("grade"),
            "subject": get("subject"),
            "topic": get("topic"),
            "crossCurriculum": cross,
            "duration": get("duration"),
            "fileUrl": get("fileUrl"),
        }
        if len(lesson["title"]) < 3 or len(lesson["title"]) > 145:
            raise ApiError(400, "Title must be between 3 and 145 characters.")
        if not lesson["description"] and not upload and not lesson["fileUrl"]:
            raise ApiError(400, "Add a lesson description or attach a lesson file.")
        if not lesson["grade"] or not lesson["subject"] or not lesson["topic"]:
            raise ApiError(400, "Grade, subject and topic are required.")

        if upload and upload["content"]:
            lesson["fileUrl"] = save_upload(upload, self._base_url())
        elif lesson["fileUrl"]:
            if not re.match(r"^https?://", lesson["fileUrl"], re.IGNORECASE):
                raise ApiError(400, "File URL must start with http:// or https://")

        result = BACKEND.create_lesson(session["token"], lesson)
        self._json(201, result)


def main():
    os.makedirs(config.UPLOAD_DIR, exist_ok=True)
    server = ThreadingHTTPServer(("0.0.0.0", config.PORT), Handler)
    mode = "DEMO MODE (no YClas credentials)" if config.DEMO_MODE else "YClas: " + config.YCLAS_BASE_URL
    print("Lesson Plan Library running at http://localhost:%d" % config.PORT)
    print("Backend: " + mode)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nStopped.")
    finally:
        server.server_close()


if __name__ == "__main__":
    main()
