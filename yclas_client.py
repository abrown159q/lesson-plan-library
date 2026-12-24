"""YClas REST API client for the Lesson Plan Library.

Each lesson plan is stored as a YClas listing (ad) with these custom fields:
    cf_grade, cf_subject, cf_topic, cf_cross_curriculum, cf_lesson_file, cf_duration
"""
import json
import urllib.error
import urllib.parse
import urllib.request

import config


class YclasError(Exception):
    def __init__(self, status, message):
        super().__init__(message)
        self.status = status
        self.message = message


class YclasClient:
    def __init__(self, base_url, api_key, category_id=None):
        self.base_url = base_url.rstrip("/")
        self.api_key = api_key
        self.category_id = category_id
        self._filter_options = None

    # ------------------------------------------------------------------ HTTP

    def _request(self, method, path, params=None, body=None, user_token=None):
        params = dict(params or {})
        if user_token:
            params["user_token"] = user_token
        url = self.base_url + "/api/v1/" + path.lstrip("/")
        if params:
            url += "?" + urllib.parse.urlencode(params)

        # Some YClas sites sit behind Cloudflare bot checks that reject the
        # default "Python-urllib/..." user agent with Error 1010.
        headers = {
            "Accept": "application/json",
            "User-Agent": (
                "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
                "(KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36"
            ),
        }
        if self.api_key.startswith("yck_"):
            headers["Authorization"] = "Bearer " + self.api_key
        else:
            headers["apikey"] = self.api_key

        data = None
        if body is not None:
            data = json.dumps(body).encode("utf-8")
            headers["Content-Type"] = "application/json"

        req = urllib.request.Request(url, data=data, headers=headers, method=method)
        try:
            with urllib.request.urlopen(req, timeout=20) as resp:
                raw = resp.read().decode("utf-8", errors="replace")
                return json.loads(raw) if raw.strip() else {}
        except urllib.error.HTTPError as exc:
            raw = exc.read().decode("utf-8", errors="replace")
            message = raw
            try:
                parsed = json.loads(raw)
                message = parsed.get("error") or parsed.get("message") or raw
            except ValueError:
                pass
            if exc.code == 404 and "No records found" in str(message):
                return []
            raise YclasError(exc.code, str(message)) from exc
        except urllib.error.URLError as exc:
            raise YclasError(502, "Could not reach YClas: %s" % exc.reason) from exc

    # -------------------------------------------------------------- Metadata

    def resolve_category_id(self):
        if self.category_id:
            return self.category_id
        categories = self._request("GET", "categories")
        if isinstance(categories, dict):
            categories = categories.get("categories", [])
        for cat in categories or []:
            name = str(cat.get("name", ""))
            if "lesson" in name.lower():
                self.category_id = str(cat.get("id_category"))
                return self.category_id
        if categories:
            self.category_id = str(categories[0].get("id_category"))
        return self.category_id

    def get_filter_options(self):
        """Read selectable tag values from YClas custom field definitions."""
        if self._filter_options is not None:
            return self._filter_options
        options = {
            "grades": list(config.DEFAULT_GRADES),
            "subjects": list(config.DEFAULT_SUBJECTS),
            "crossCurriculum": list(config.DEFAULT_CROSS_CURRICULUM),
            "topics": [],
            "configured": False,
        }
        try:
            fields = self._request("GET", "customfields")
            if isinstance(fields, dict):
                fields = fields.get("fields") or fields.get("customfields") or []
            by_name = {}
            for field in fields or []:
                name = str(field.get("name", "")).lower()
                by_name[name] = field
                for key in ("values", "options", "config.values"):
                    vals = field.get(key)
                    if isinstance(vals, str):
                        vals = [v.strip() for v in vals.split(",") if v.strip()]
                    if isinstance(vals, list) and vals:
                        cleaned = []
                        for v in vals:
                            if isinstance(v, dict):
                                v = v.get("value") or v.get("label") or v.get("name")
                            if v is not None and str(v).strip():
                                cleaned.append(str(v).strip())
                        if cleaned:
                            if "grade" in name:
                                options["grades"] = cleaned
                            elif "subject" in name:
                                options["subjects"] = cleaned
                            elif "cross" in name:
                                options["crossCurriculum"] = cleaned
                            elif "topic" in name:
                                options["topics"] = cleaned
                        break
            options["configured"] = all(
                k in by_name for k in ("grade", "subject", "topic", "cross_curriculum")
            )
            warnings = []
            category_id = self.resolve_category_id()
            for name in ("grade", "subject", "topic", "cross_curriculum", "lesson_file", "duration"):
                field = by_name.get(name)
                if not field:
                    warnings.append("Missing YClas custom field: " + name)
                    continue
                cats = field.get("categories")
                if category_id and cats and str(category_id) not in [str(c) for c in cats]:
                    warnings.append(
                        "Custom field '%s' is not assigned to the Lesson Plans category (%s)." % (name, category_id)
                    )
            options["warnings"] = warnings
        except YclasError:
            pass  # Keep defaults if custom fields cannot be read.
        self._filter_options = options
        return options

    # --------------------------------------------------------------- Listings

    @staticmethod
    def _customfield_map(item):
        values = {}
        raw = item.get("customfields")
        if isinstance(raw, dict):
            for k, v in raw.items():
                values[str(k)] = v.get("value") if isinstance(v, dict) else v
        elif isinstance(raw, list):
            for entry in raw:
                if not isinstance(entry, dict):
                    continue
                key = entry.get("name") or entry.get("cf_name") or entry.get("key")
                val = entry.get("value")
                if key:
                    values[str(key)] = val
        for k, v in item.items():
            if k.startswith("cf_"):
                values.setdefault(k[3:], v)
        return values

    @classmethod
    def normalize(cls, item):
        cf = cls._customfield_map(item)
        cross = cf.get("cross_curriculum") or cf.get("crosscurriculum") or ""
        if isinstance(cross, str):
            cross_list = [c.strip() for c in cross.split(",") if c.strip()]
        elif isinstance(cross, list):
            cross_list = [str(c).strip() for c in cross if str(c).strip()]
        else:
            cross_list = []

        user = item.get("user") or {}
        author = user.get("name") if isinstance(user, dict) else str(user or "")
        return {
            "id": str(item.get("id_ad") or item.get("id") or ""),
            "title": item.get("title") or "",
            "description": item.get("description") or "",
            "grade": str(cf.get("grade") or ""),
            "subject": str(cf.get("subject") or ""),
            "topic": str(cf.get("topic") or ""),
            "crossCurriculum": cross_list,
            "fileUrl": str(cf.get("lesson_file") or cf.get("file_url") or ""),
            "duration": str(cf.get("duration") or ""),
            "author": author,
            "ownerId": str(item.get("id_user") or (user.get("id_user") if isinstance(user, dict) else "") or ""),
            "created": str(item.get("published") or item.get("created") or ""),
            "url": item.get("url") or "",
            "image": item.get("thumb") or "",
        }

    def list_lessons(self, q="", grade="", subject="", topic="", cross="", page=1, page_size=24):
        params = {
            "sort": "-published",
            "page": page,
            "items_per_page": page_size,
        }
        category_id = self.resolve_category_id()
        if category_id:
            params["id_category"] = category_id
        if q:
            params["q"] = q
        if grade:
            params["cf_grade"] = grade
        if subject:
            params["cf_subject"] = subject
        if topic:
            params["cf_topic"] = topic

        raw = self._request("GET", "listings", params=params)
        if isinstance(raw, dict):
            raw = raw.get("listings") or raw.get("ads") or []
        items = [self.normalize(i) for i in (raw or [])]
        # Checkbox-group custom fields don't support "contains" filters in all
        # YClas versions, so apply the cross-curriculum filter locally too.
        if cross:
            items = [i for i in items if cross in i["crossCurriculum"]]
        return items

    def get_lesson(self, lesson_id):
        raw = self._request("GET", "listings/" + urllib.parse.quote(str(lesson_id)))
        return self.normalize(raw)

    def get_my_lessons(self, user_token):
        raw = self._request("GET", "ads", params={"items_per_page": 100}, user_token=user_token)
        if isinstance(raw, dict):
            raw = raw.get("ads") or raw.get("listings") or []
        return [self.normalize(i) for i in (raw or [])]

    def create_lesson(self, user_token, lesson):
        category_id = self.resolve_category_id()
        if not category_id:
            raise YclasError(400, "Create a 'Lesson Plans' category in YClas first.")
        body = {
            "title": lesson["title"],
            "description": lesson["description"],
            "id_category": category_id,
            "price": 0,
            "cf_grade": lesson.get("grade", ""),
            "cf_subject": lesson.get("subject", ""),
            "cf_topic": lesson.get("topic", ""),
            "cf_cross_curriculum": ", ".join(lesson.get("crossCurriculum", [])),
            "cf_lesson_file": lesson.get("fileUrl", ""),
            "cf_duration": lesson.get("duration", ""),
        }
        result = self._request("POST", "ads", body=body, user_token=user_token)
        ad = result.get("ad") if isinstance(result, dict) else None
        return {
            "lesson": self.normalize(ad) if ad else None,
            "message": (result.get("message") if isinstance(result, dict) else "") or "Lesson plan submitted.",
            "checkoutUrl": (result.get("checkout_url") if isinstance(result, dict) else "") or "",
        }

    def delete_lesson(self, user_token, lesson_id):
        return self._request("DELETE", "ads/" + urllib.parse.quote(str(lesson_id)), user_token=user_token)

    # ------------------------------------------------------------------ Auth

    def login(self, email, password):
        # POST keeps the password out of the URL (recent YClas versions require it).
        result = self._request("POST", "auth/login", body={"email": email, "password": password})
        user = result.get("user", result) if isinstance(result, dict) else {}
        return self._public_user(user), user.get("user_token")

    def register(self, name, email, password):
        result = self._request("POST", "auth", body={
            "name": name, "email": email, "password": password,
        })
        user = result.get("user", result) if isinstance(result, dict) else {}
        return self._public_user(user), user.get("user_token")

    @staticmethod
    def _public_user(user):
        return {
            "id": str(user.get("id_user") or user.get("id") or ""),
            "name": user.get("name") or "",
            "email": user.get("email") or "",
        }

    # ------------------------------------------------------------- Favorites

    def get_favorites(self, user_token):
        raw = self._request("GET", "favorites", user_token=user_token)
        if isinstance(raw, dict):
            raw = raw.get("favorites") or []
        return [str(i.get("id_ad") or i.get("id")) for i in (raw or [])]

    def add_favorite(self, user_token, lesson_id):
        self._request("POST", "favorites/" + urllib.parse.quote(str(lesson_id)), user_token=user_token)
        return True

    def remove_favorite(self, user_token, lesson_id):
        self._request("DELETE", "favorites/" + urllib.parse.quote(str(lesson_id)), user_token=user_token)
        return True


def get_backend():
    if config.DEMO_MODE:
        from store import DemoStore
        return DemoStore()
    return YclasClient(config.YCLAS_BASE_URL, config.YCLAS_API_KEY, config.YCLAS_CATEGORY_ID)
