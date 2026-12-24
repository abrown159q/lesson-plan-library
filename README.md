# Lesson Library — a YClas-powered lesson plan sharing site

A small, zero-dependency website where teachers upload lesson plans and tag them by
**grade**, **subject**, **topic**, and **cross-curriculum connection**. [YClas](https://yclas.com)
is used as the backend: every lesson plan is a YClas listing (`ad`), and the tags are
YClas custom fields (`cf_*`).

It runs out of the box in **demo mode** (a local JSON store) so you can try the UI
immediately, then switches to YClas as soon as you add credentials.

## Quick start

Requires Python 3.8+ (standard library only — no `pip install` needed).

```bash
python server.py
```

Open <http://localhost:8000>.

In demo mode you can sign in with `rivera@example.com` / `password123`, or create a
new account. Six sample lesson plans are included, each with a downloadable PDF
handout in `sample_plans/` (copied into `uploads/` on startup) so you can test the
**Open / Download** button right away. Regenerate them with
`python generate_sample_pdfs.py`.

## Connect YClas

### 1. Set up the category and custom fields in YClas

In your YClas admin panel:

1. Go to **Listings › Categories** and create a category called **Lesson Plans**
   (or note the ID of an existing category and set `YCLAS_CATEGORY_ID`).
2. Go to **Listings › Custom Fields** and create these fields (assign them to the
   *Lesson Plans* category):

| Name | Type | Values / notes |
| --- | --- | --- |
| `grade` | Select | `K, 1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12, All Grades` |
| `subject` | Select | `Mathematics, English Language Arts, Science, Social Studies, Art, Music, Physical Education, World Languages, Technology / Computer Science, Health, Special Education` |
| `topic` | Short text | Free text, e.g. `Fractions & Ratios` |
| `cross_curriculum` | Checkbox group | `STEM / STEAM, Literacy Across Curriculum, History & Culture, Art Integration, Technology Integration, Environmental Education, Financial Literacy, Civics & Community, Math Integration, Music Integration, Health & Wellness` |
| `lesson_file` | URL | Link to the uploaded plan file |
| `duration` | Short text | Optional, e.g. `60 minutes` |

Tick **Searchable** on `grade`, `subject`, `topic`, and `cross_curriculum` so YClas
search filters work too. Custom fields must be created in the admin panel — the YClas
REST API can read them but not create them.

### 2. Add an API key

- **Recommended (Marketplace plan):** **Add-ons › Automation › API keys** → create a
  scoped key with `listings:read`, `listings:write`, `users:read`, `users:write`.
  Scoped keys start with `yck_` and are sent as `Authorization: Bearer …`.
- **Any plan:** **Settings › General › Advanced › API key** (the site key), sent as
  the `apikey` header.

Keep the key server-side only. It belongs in `.env`, never in browser JavaScript.

### 3. Configure and restart

Copy `.env.example` to `.env`:

```ini
YCLAS_BASE_URL=https://your-yclas-site.com
YCLAS_API_KEY=your_key_here
# YCLAS_CATEGORY_ID=12
# APP_BASE_URL=https://lessonplans.yourschool.edu
```

Then run `python server.py` again. The demo banner disappears and data is read from /
written to your YClas marketplace.

## How uploads work

YClas listing APIs accept images, not arbitrary document attachments. This website
therefore saves an uploaded file (PDF, Word, PowerPoint, text, image — up to 15 MB)
to `uploads/` on this server and stores its link in `cf_lesson_file` on the YClas
listing. Teachers can also paste a **Google Drive / Dropbox URL** into the "Or link
to a shared document" field, which uses YClas's `lesson_file` URL field without
hosting the file here.

> If you connect a real YClas site, make sure this server's `APP_BASE_URL` is publicly
> reachable so visitors to YClas can open files stored in `uploads/`. For fully
> YClas-hosted attachments, use a `File (Dropbox)` or `File (Google Drive)` custom
> field instead and share links through that field.

## API mapping

| Website action | YClas endpoint |
| --- | --- |
| Browse & filter plans | `GET /api/v1/listings?q=&cf_grade=&cf_subject=&cf_topic=&id_category=` |
| View one plan | `GET /api/v1/listings/{id}` |
| Sign in / register | `GET /api/v1/auth/login` / `POST /api/v1/auth` |
| Upload a plan | `POST /api/v1/ads` (`title`, `description`, `id_category`, `cf_*`) |
| My plans / delete | `GET /api/v1/ads`, `DELETE /api/v1/ads/{id}` |
| Saved plans | `GET /api/v1/favorites`, `POST|DELETE /api/v1/favorites/{id}` |
| Tag options | `GET /api/v1/customfields`, `GET /api/v1/categories` |

The YClas `user_token` is kept in an HttpOnly session cookie on this server; it is
never exposed to browser JavaScript. YClas moderation, spam checks, and paid-category
rules apply as normal — the upload response `message` / `checkout_url` is surfaced to
the teacher.

## Files

- `server.py` — HTTP server, session handling, file uploads, API routes
- `yclas_client.py` — YClas REST API client and listing/tag normalization
- `store.py` — local demo backend (same interface as `YclasClient`)
- `config.py`, `.env.example` — configuration
- `public/index.html`, `public/styles.css`, `public/app.js` — front end
- `generate_sample_pdfs.py`, `sample_plans/*.pdf` — PDF handouts for the demo lessons
- `data/demo_db.json`, `uploads/` — demo database and served files (created/updated at runtime)
