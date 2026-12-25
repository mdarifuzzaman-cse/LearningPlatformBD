# 🔍 Project Audit Report — LearningPlatformBD

**Audited:** October 2026 · Django 5.2.15 · Python (venv) · PostgreSQL
**Scope:** Full codebase — configuration, security, data model, views, forms, templates, admin, hygiene.

---

## 1. Executive Summary

| Category | Findings |
|---|---|
| 🔴 Critical | 5 |
| 🟠 High | 6 |
| 🟡 Medium | 7 |
| 🔵 Low / Hygiene | 8 |

**Overall verdict:** The project has a solid domain model (Course → Section → Lesson → Enrollment) and clean separation into two apps, but it is **not production-ready**. The most urgent issues are:

1. **Anyone can register as an ADMIN or TEACHER** (privilege escalation).
2. **Real secrets committed in plain text** (SECRET_KEY + live database password).
3. **Three core pages are broken** (500 errors) because the templates they render do not exist.
4. **Enrollment is a state-changing GET link** — CSRF-prone and triggerable by link prefetchers.

Django's built-in `manage.py check` and migration sync both pass, so the schema layer is healthy.

---

## 2. Project Overview

```
LearningPlatformBD/
├── learning_platform/       # project config (settings, urls)
├── accounts/                # CustomUser, auth, role dashboards
├── courses/                 # Course, Section, Lesson, Attachment, Enrollment, LessonProgress
├── templates/               # 18 templates, 5,678 lines
├── static/, media/          # 81 uploaded media files (~2.4 MB)
├── db.sqlite3               # ⚠ leftover 128 KB — DB config actually uses PostgreSQL
└── venv/                    # Pillow 12.3.0 installed but NOT in requirements.txt
```

**Rough line counts (excluding blank-line inflation):** views ≈ 1,712 · models ≈ 665 · forms ≈ 654 · admin ≈ 449 · templates 5,678.

**Role model:** `CustomUser(AbstractUser)` with `ADMIN / TEACHER / STUDENT`, `AUTH_USER_MODEL` correctly set. Dashboards are split per role. Lesson access control exists in `lesson_player` (preview/free vs paid enrollment).

---

## 3. 🔴 Critical Findings

### CR-1 — Privilege escalation: users choose their own role at registration
- `accounts/forms.py` → `CustomUserRegistrationForm.Meta.fields` includes **`"role"`**
- `templates/accounts/register.html` (line 320) renders `{{ form.role }}` — a live dropdown with *Admin / Teacher / Student*
- `accounts/views.py::register` saves the form directly.

**Impact:** Any visitor can self-register as **Admin** (sees the admin dashboard with full user/course statistics) or **Teacher** (uploads courses, media, can modify content). `limit_choices_to` in models offers no protection here.

**Fix:** Hard-code the role to `STUDENT` in the view (`user = form.save(commit=False); user.role = "STUDENT"`), remove `role` from the form/template. Handle Teacher accounts via admin approval or a separate, protected flow.

### CR-2 — Secrets committed in plain text (`settings.py`)
```python
SECRET_KEY = "<redacted-old-dev-secret>"
DATABASES = { "PASSWORD": "<redacted-old-db-password>" }
```
- SECRET_KEY is the root of session signing / CSRF tokens for the whole deployment.
- The DB password is a real-looking production credential, plus `USER: postgres` (superuser).

**Fix:** Read from environment variables (`os.environ`) or `.env` via `django-environ`. **Rotate both credentials now** — a leaked SECRET_KEY and DB password cannot be "un-leaked". Add `.env` to `.gitignore` once version control is set up (the project is currently **not a git repo**).

### CR-3 — Production settings are absent
- `DEBUG = True` hard-coded (debug pages leak source, stack traces, and settings on 500s).
- `ALLOWED_HOSTS = []`.
- No `SECURE_SSL_REDIRECT`, `SESSION_COOKIE_SECURE`, `CSRF_COOKIE_SECURE`, `SECURE_HSTS_SECONDS`, `X_FRAME_OPTIONS` tuning.
- Media/static served only when `DEBUG=True` (correct for dev, but no plan shown for prod).

**Fix:** Split into `settings/dev.py` and `settings/prod.py` (or `DJANGO_SETTINGS_MODULE` env), and apply the standard deployment checklist (`manage.py check --deploy`).

### CR-4 — Enrollment is a state-changing GET request
- `courses/views.py::enroll_course` has **no `request.method == "POST"` check**.
- `templates/courses/course_detail.html` (lines 279, 856) triggers it via plain `<a href="{% url 'courses:enroll_course' ... %}">`.

**Impact:** Email scanners, link previewers, or any external page (`<img src="/courses/x/enroll/">`) can silently enroll users — no CSRF protection applies to GET. Also breaks browser history semantics (enrolls on Back-button).

**Fix:** Wrap the enroll button in a `<form method="POST">{% csrf_token %}...` and require POST in the view.

### CR-5 — Three core routes are broken (TemplateDoesNotExist → 500)
Views reference templates that **do not exist** in `templates/courses/`:

| View | Renders | Template on disk |
|---|---|---|
| `teacher_course_list` | `courses/teacher_course_list.html` | ❌ missing |
| `search_courses` | `courses/search_results.html` | ❌ missing |
| `category_courses` | `courses/category_courses.html` | ❌ missing |

Meanwhile three **unused** templates sit orphaned: `accounts/dashboard.html`, `courses/course_create.html`, `courses/course_update.html` (views actually render `course_form.html`).

**Fix:** Create the three missing templates and delete/purpose the three orphaned ones.

---

## 4. 🟠 High Findings

### H-1 — Dead code inside `enroll_course` silently disables a stat
After the `return redirect(...)` at `courses/views.py:1081`, lines 1087–1165 are unreachable. That dead block contains the **only** `course.total_students += 1` update — so `Course.total_students` is **never incremented** anywhere that runs. Dashboard "popular courses" (`order_by("-total_students")`) and admin stats are therefore wrong. Either restore the increment in the live path or compute it dynamically with `Count`.

### H-2 — `LessonProgress` has two `Meta`/`__str__` definitions
`courses/models.py` lines 940–990: one class contains **two `class Meta` blocks and two `__str__` methods**. The second silently overrides the first (Python allows it; no warning). The two Metas disagree (`lesson__order` vs `-updated_at` ordering, different `verbose_name`s). Keep one.

### H-3 — Custom error pages are dead code, and their templates are missing
`accounts/views.py` defines `custom_400/403/404/500`, but `settings.py` has **no** `handler400/403/404/500` wiring — and `templates/errors/*.html` don't exist. Wire them into settings and create the four templates, or delete the handlers.

### H-4 — No rate limiting / lockout on login
`user_login` uses `AuthenticationForm` with unlimited attempts and no throttling. Standard Django protection is weak under DEBUGprod. Add `django-axes` (or similar) before going live, especially since there is **no email verification** despite the `is_verified` flag existing on the model.

### H-5 — Unvalidated file uploads
`FileField`/`ImageField` accept any bytes Django deems an image or whatever users send:
- `Lesson.video_file`, `Lesson.lesson_file`, `Attachment.file`, `Enrollment.certificate_file`, `CustomUser.profile_picture`, `Course.thumbnail`.
- `Attachment.file_type` is a free-choice dropdown constraint only.

**Risks:** stored-XSS via `text/html`/SVG attachments served from `/media/`, arbitrary extensions (`.zip`, `.exe`), and unbounded upload size.

**Fix:** validate MIME + extension with `django-cleanup`/custom `clean_*` on forms or `FileExtensionValidator` + `validate_content_type`, serve media with `X-Content-Type-Options: nosniff`, and cap sizes (`DATA_UPLOAD_MAX_MEMORY_SIZE`).

### H-6 — No pagination anywhere
`course_list`, `search_courses`, `category_courses`, `teacher_course_list`, `my_courses`, and all dashboards return **full querysets** to templates. With 1,000+ courses every page ships 1,000 cards and renders 5,000+ DOM nodes. Use `django.core.paginator.Paginator` / `ListView`.

---

## 5. 🟡 Medium Findings

| # | Finding | Detail |
|---|---|---|
| M-1 | Slug race condition | Uniqueness of `Course.slug` enforced only at form level (`clean_slug`); two concurrent submits with the same title → `IntegrityError`. Do a DB-level `select_for_update` loop or catch-and-retry append `-2`. Also slug is regenerated on **rename**, which breaks previously shared URLs. |
| M-2 | `Enrollment.save()` writes `COMPLETED` but never `completed_at` / certificate logic | Progress=100 flips status silently; certificate issuance is modeled but unreachable from any view. |
| M-3 | Redundant queries in dashboards | Admin dashboard issues ≥ 10 separate `count()` calls; student dashboard calls `latest_courses.exists()` **then** `latest_courses.count()` (two evaluations of a sliced qs). Aggregate with one `.aggregate()` per dashboard. |
| M-4 | `requirements.txt` drift | Pillow is **required** by `ImageField` (E210) and installed in venv, but missing from requirements. Fresh installs fail checks. Freeze from the actual venv. |
| M-5 | `db.sqlite3` leftover | Config uses PostgreSQL; the 128 KB SQLite file is orphaned data worth quarantining (it may contain seed users). |
| M-6 | No phone/email validation | `phone_number = CharField(max_length=15)` accepts anything; no `RegexValidator`, no uniqueness on `email` (`CustomUser.email` isn't marked unique). |
| M-7 | Tests are empty | Both `tests.py` files are boilerplate. Security-critical logic (role checks, lesson access, enrollment, registration) has **0% coverage**. |

---

## 6. 🔵 Low / Code Hygiene

1. **Separation-of-duties check repeated 7×** — every teacher//student view hand-rolls `if request.user.role != "TEACHER": … redirect`. Extract a `@role_required("TEACHER")` decorator.
2. **Mid-file duplicate imports** — `courses/views.py` re-imports `messages`, `login_required`, `get_object_or_404`, `redirect` at lines 1021–1023 and 1594–1598.
3. **Unused helpers** — `get_featured_courses`, `get_latest_courses`, `get_popular_courses` in `courses/views.py` are never called.
4. **Whitespace-inflated formatting** — ~2,500 lines of views where blank lines double the length; indentation jumps mid-statement (e.g. `accounts/views.py:197`, `330`, `477`, `783`, `courses/models.py:92`, `400`, `490`). Run Black/Ruff to normalize.
5. **Django admin has no `limit` guards for cross-role FKs on the form side** — admin trust is fine, but `Enrollment.student` for teacher-only pages relies purely on `request.user.role` (access control is centralized nowhere).
6. **CDN-only assets** — Bootstrap + Chart.js from `cdn.jsdelivr.net` with no SRI (`integrity=…`) attributes; add SRI or self-host.
7. **`lesson_player` FK filter is fragile-but-correct** — the queryset filter chain (`section__course__…`) is right; the `if not request.user.is_authenticated` check is dead (view is `@login_required`). Minor.
8. **Not a git repository** — no version control at all. `git init` is step one before anything else; enable branching + history. Consider adding `.gitignore` for `venv/`, `db.sqlite3`, `media/`, `__pycache__/`, `.env`.

---

## 7. What's Working Well ✅

- Custom user model is registered **before** first migration (no AUTH_USER_MODEL retrofit pain).
- `select_related`/`prefetch_related` used consistently on serialized querysets.
- Enrollment uniqueness at DB level (`unique_together student+course`, also `LessonProgress`).
- Correct URL ordering in `courses/urls.py` (static routes declared before the `<slug>` catch-all, with the detail route last — as the author noted).
- `CourseForm` has thorough domain validation (meta-length, discount ≤ price, YouTube/Vimeo-only video).
- Migrations are in sync (`makemigrations --check` clean) and `manage.py check` passes with zero issues.

---

## 8. Priority Action Plan

| Priority | Action | Effort |
|---|---|---|
| 1 | Remove `role` from registration form + template; force `STUDENT` in view | 15 min |
| 2 | Rotate SECRET_KEY & DB password; move them to `.env`; add `.env` + venv to gitignore; `git init` | 30 min |
| 3 | Create `teacher_course_list.html`, `search_results.html`, `category_courses.html` (or temporarily redirect those routes to `course_list`) | 1–2 h |
| 4 | Convert enrollment to POST + CSRF form; add `total_students` update via `F("total_students") + 1` in the live path | 30 min |
| 5 | Delete dead code (unreachable enroll block, custom error handlers or wire them + create error templates, unused helpers/templates) | 30 min |
| 6 | Fix duplicate `Meta`/`__str__` in `LessonProgress` | 5 min |
| 7 | Add upload validators + media hardening headers | 1 h |
| 8 | Split dev/prod settings; run `manage.py check --deploy` | 1 h |
| 9 | Add `django-axes`, pagination, email verification on `is_verified` | 2 h |
| 10 | Freeze real `requirements.txt` (include Pillow, django-axes, django-environ) | 15 min |
| 11 | Extract `@role_required` decorator; cleanup imports; format with Black | 1–2 h |
| 12 | Write tests for auth flow, role guards, lesson access, enrollment | 4–6 h |

---

*Report generated from static analysis — file-by-file review of all Python and template sources, plus Django system checks run against the configured venv.*
