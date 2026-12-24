"""Local demo backend with the same interface as YclasClient.

Used automatically when YCLAS_BASE_URL / YCLAS_API_KEY are not configured,
so the website can be explored before connecting a real YClas marketplace.
"""
import hashlib
import json
import os
import re
import shutil
import threading
import time
import uuid

import config

SAMPLE_DIR = os.path.join(config.BASE_DIR, "sample_plans")


def sample_pdf_name(title):
    return re.sub(r"[^a-z0-9]+", "-", title.lower()).strip("-") + ".pdf"


def _hash_password(password, salt):
    return hashlib.sha256((salt + ":" + password).encode("utf-8")).hexdigest()


SAMPLE_LESSONS = [
    {
        "id": "1001",
        "title": "Fractions in the Kitchen: Recipe Scaling",
        "description": (
            "Students scale a class recipe up and down to serve different group sizes, "
            "using equivalent fractions and mixed numbers. Includes a hands-on measuring "
            "station, partner problems, and an exit ticket.\n\n"
            "Objectives: find equivalent fractions; add and multiply fractions by whole numbers; "
            "explain units in a real-world context."
        ),
        "grade": "5",
        "subject": "Mathematics",
        "topic": "Fractions & Ratios",
        "crossCurriculum": ["STEM / STEAM", "Health & Wellness", "Financial Literacy"],
        "fileUrl": "",
        "duration": "60 minutes",
        "author": "Ms. Rivera",
        "ownerId": "1",
        "created": "2026-11-18",
        "url": "",
        "image": "",
    },
    {
        "id": "1002",
        "title": "Photosynthesis & the Carbon Cycle",
        "description": (
            "A lab-based inquiry where students observe leaf disks floating as oxygen is "
            "produced, then connect the reaction to the global carbon cycle. Students write "
            "a short evidence-based explanation using data from the experiment."
        ),
        "grade": "7",
        "subject": "Science",
        "topic": "Ecosystems & Energy",
        "crossCurriculum": ["STEM / STEAM", "Environmental Education", "Literacy Across Curriculum"],
        "fileUrl": "",
        "duration": "90 minutes",
        "author": "Mr. Chen",
        "ownerId": "2",
        "created": "2026-11-22",
        "url": "",
        "image": "",
    },
    {
        "id": "1003",
        "title": "Perspective Poems: Writing Through Someone Else's Eyes",
        "description": (
            "Students read two poems written from historical perspectives, identify sensory "
            "details and voice, then draft their own poem from the point of view of a person "
            "in a selected era. Peer revision checklist included."
        ),
        "grade": "8",
        "subject": "English Language Arts",
        "topic": "Poetry & Voice",
        "crossCurriculum": ["History & Culture", "Art Integration", "Literacy Across Curriculum"],
        "fileUrl": "",
        "duration": "75 minutes",
        "author": "Ms. Rivera",
        "ownerId": "1",
        "created": "2026-12-02",
        "url": "",
        "image": "",
    },
    {
        "id": "1004",
        "title": "Mapping Local History with Coordinates",
        "description": (
            "Learners plot historic landmarks of their town on a coordinate grid, calculate "
            "distances, and research one site's story. Culminates in a small group map exhibit."
        ),
        "grade": "6",
        "subject": "Social Studies",
        "topic": "Local History & Geography",
        "crossCurriculum": ["Math Integration", "History & Culture", "Technology Integration"],
        "fileUrl": "",
        "duration": "2 class periods",
        "author": "Mr. Chen",
        "ownerId": "2",
        "created": "2026-12-08",
        "url": "",
        "image": "",
    },
    {
        "id": "1005",
        "title": "Weather Data & Bar Graphs",
        "description": (
            "Students collect a week of daily temperatures, build bar graphs and line plots, "
            "and compare their data with a nearby city. Includes printable graph templates "
            "and discussion prompts about climate patterns."
        ),
        "grade": "3",
        "subject": "Mathematics",
        "topic": "Data & Graphing",
        "crossCurriculum": ["STEM / STEAM", "Environmental Education"],
        "fileUrl": "",
        "duration": "45 minutes",
        "author": "Ms. Patel",
        "ownerId": "3",
        "created": "2026-12-12",
        "url": "",
        "image": "",
    },
    {
        "id": "1006",
        "title": "Design a Sustainable Classroom Garden",
        "description": (
            "Teams design a small garden bed within a budget, choosing plants suited to the "
            "local climate, calculating area and cost, and presenting a scaled drawing. "
            "Connects life science with measurement and civic responsibility."
        ),
        "grade": "5",
        "subject": "Science",
        "topic": "Plants & Sustainability",
        "crossCurriculum": ["STEM / STEAM", "Environmental Education", "Financial Literacy", "Art Integration"],
        "fileUrl": "",
        "duration": "3 class periods",
        "author": "Ms. Patel",
        "ownerId": "3",
        "created": "2026-12-19",
        "url": "",
        "image": "",
    },
]


class DemoStore:
    def __init__(self):
        os.makedirs(config.DATA_DIR, exist_ok=True)
        self.path = os.path.join(config.DATA_DIR, "demo_db.json")
        self.lock = threading.Lock()
        if not os.path.exists(self.path):
            self._write({
                "users": [
                    {
                        "id": "1",
                        "name": "Ms. Rivera",
                        "email": "rivera@example.com",
                        "salt": "demo",
                        "password": _hash_password("password123", "demo"),
                    },
                    {
                        "id": "2",
                        "name": "Mr. Chen",
                        "email": "chen@example.com",
                        "salt": "demo",
                        "password": _hash_password("password123", "demo"),
                    },
                ],
                "lessons": SAMPLE_LESSONS,
                "favorites": {},
            })
        self._ensure_sample_pdfs()

    def _ensure_sample_pdfs(self):
        """Copy the bundled sample PDFs into uploads/ and attach them to sample lessons."""
        os.makedirs(config.UPLOAD_DIR, exist_ok=True)
        if not os.path.isdir(SAMPLE_DIR):
            return
        mapping = {}
        for sample in SAMPLE_LESSONS:
            name = sample_pdf_name(sample["title"])
            src = os.path.join(SAMPLE_DIR, name)
            if os.path.isfile(src):
                shutil.copyfile(src, os.path.join(config.UPLOAD_DIR, name))
                mapping[sample["id"]] = "/uploads/" + name

        db = self._read()
        changed = False
        for lesson in db["lessons"]:
            url = mapping.get(lesson.get("id"))
            if url and (not lesson.get("fileUrl") or lesson["fileUrl"].startswith("/uploads/")):
                if lesson.get("fileUrl") != url:
                    lesson["fileUrl"] = url
                    changed = True
        if changed:
            self._write(db)

    def _read(self):
        with self.lock:
            with open(self.path, "r", encoding="utf-8") as f:
                return json.load(f)

    def _write(self, db):
        with self.lock:
            tmp = self.path + ".tmp"
            with open(tmp, "w", encoding="utf-8") as f:
                json.dump(db, f, indent=2, ensure_ascii=False)
            os.replace(tmp, self.path)

    def resolve_category_id(self):
        return "lesson-plans"

    def get_filter_options(self):
        db = self._read()
        topics = sorted({l["topic"] for l in db["lessons"] if l.get("topic")})
        return {
            "grades": list(config.DEFAULT_GRADES),
            "subjects": list(config.DEFAULT_SUBJECTS),
            "crossCurriculum": list(config.DEFAULT_CROSS_CURRICULUM),
            "topics": topics,
            "configured": True,
            "warnings": [],
        }

    def list_lessons(self, q="", grade="", subject="", topic="", cross="", page=1, page_size=24):
        db = self._read()
        items = list(db["lessons"])
        q = (q or "").strip().lower()
        if q:
            items = [l for l in items if q in (l["title"] + " " + l["description"] + " " + l["topic"]).lower()]
        if grade:
            items = [l for l in items if l.get("grade") == grade]
        if subject:
            items = [l for l in items if l.get("subject") == subject]
        if topic:
            items = [l for l in items if topic.strip().lower() in (l.get("topic") or "").lower()]
        if cross:
            items = [l for l in items if cross in (l.get("crossCurriculum") or [])]
        items.sort(key=lambda l: l.get("created", ""), reverse=True)
        start = (max(1, int(page)) - 1) * page_size
        return items[start:start + page_size]

    def get_lesson(self, lesson_id):
        for l in self._read()["lessons"]:
            if l["id"] == str(lesson_id):
                return l
        return None

    def get_my_lessons(self, user_token):
        db = self._read()
        user = self._user_from_token(user_token, db)
        if not user:
            return []
        return [l for l in db["lessons"] if l.get("ownerId") == user["id"]]

    def create_lesson(self, user_token, lesson):
        db = self._read()
        user = self._user_from_token(user_token, db)
        if not user:
            raise ValueError("Not signed in")
        item = {
            "id": str(int(time.time() * 1000)) + uuid.uuid4().hex[:4],
            "title": lesson["title"],
            "description": lesson["description"],
            "grade": lesson.get("grade", ""),
            "subject": lesson.get("subject", ""),
            "topic": lesson.get("topic", ""),
            "crossCurriculum": lesson.get("crossCurriculum", []),
            "fileUrl": lesson.get("fileUrl", ""),
            "duration": lesson.get("duration", ""),
            "author": user["name"],
            "ownerId": user["id"],
            "created": time.strftime("%Y-%m-%d"),
            "url": "",
            "image": "",
        }
        db["lessons"].insert(0, item)
        self._write(db)
        return {"lesson": item, "message": "Lesson plan published.", "checkoutUrl": ""}

    def delete_lesson(self, user_token, lesson_id):
        db = self._read()
        user = self._user_from_token(user_token, db)
        if not user:
            raise ValueError("Not signed in")
        db["lessons"] = [
            l for l in db["lessons"]
            if not (l["id"] == str(lesson_id) and l.get("ownerId") == user["id"])
        ]
        self._write(db)
        return True

    def login(self, email, password):
        db = self._read()
        for user in db["users"]:
            if user["email"].lower() == (email or "").strip().lower():
                if user["password"] == _hash_password(password or "", user["salt"]):
                    return self._public_user(user), user["id"]
        raise ValueError("Wrong email or password")

    def register(self, name, email, password):
        db = self._read()
        email = (email or "").strip().lower()
        if not name or not email or not password:
            raise ValueError("Name, email and password are required")
        if any(u["email"].lower() == email for u in db["users"]):
            raise ValueError("An account with this email already exists")
        salt = uuid.uuid4().hex
        user = {
            "id": str(max([int(u["id"]) for u in db["users"]] + [0]) + 1),
            "name": name.strip(),
            "email": email,
            "salt": salt,
            "password": _hash_password(password, salt),
        }
        db["users"].append(user)
        self._write(db)
        return self._public_user(user), user["id"]

    @staticmethod
    def _public_user(user):
        return {"id": user["id"], "name": user["name"], "email": user["email"]}

    @staticmethod
    def _user_from_token(user_token, db):
        for user in db["users"]:
            if user["id"] == user_token:
                return user
        return None

    def get_favorites(self, user_token):
        return list(self._read()["favorites"].get(user_token, []))

    def add_favorite(self, user_token, lesson_id):
        db = self._read()
        favs = db["favorites"].setdefault(user_token, [])
        if lesson_id not in favs:
            favs.append(lesson_id)
        self._write(db)
        return True

    def remove_favorite(self, user_token, lesson_id):
        db = self._read()
        favs = db["favorites"].setdefault(user_token, [])
        db["favorites"][user_token] = [f for f in favs if f != lesson_id]
        self._write(db)
        return True
