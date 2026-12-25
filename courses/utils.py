"""
Utility helpers for courses:
- YouTube / Vimeo URL parsing & embed URL generation (supports watch, playlist, youtu.be, shorts, embed)
- Unique slug generation (handles Bangla/Unicode titles cleanly)
- Student course progress recalculation & automatic certificate issuance
"""

import re
import secrets
from urllib.parse import parse_qs, urlparse

from django.utils import timezone
from django.utils.text import slugify


_YOUTUBE_ID_RE = re.compile(r"^[A-Za-z0-9_-]{11}$")
_VIMEO_ID_RE = re.compile(r"(?:vimeo\.com/(?:video/)?)(\d+)")


def extract_youtube_id(url):
    """
    Extract the 11-character YouTube video ID from any standard YouTube URL,
    including watch URLs with playlist params like:
    https://www.youtube.com/watch?v=61aazcX7fiA&list=PLgH5QX0i9K3rc4ZDQh0Rae_7s0CQxpT68&index=1
    """
    if not url:
        return None

    url = url.strip()
    try:
        parsed = urlparse(url)
    except ValueError:
        return None

    host = (parsed.netloc or "").lower()
    if host.startswith("www."):
        host = host[4:]

    video_id = None

    if host in ("youtube.com", "m.youtube.com", "music.youtube.com", "youtube-nocookie.com"):
        path = parsed.path or ""
        if path == "/watch" or path.startswith("/watch/"):
            query = parse_qs(parsed.query)
            candidates = query.get("v")
            if candidates:
                video_id = candidates[0]
        else:
            parts = [p for p in path.split("/") if p]
            if len(parts) >= 2 and parts[0] in ("embed", "shorts", "live", "v"):
                video_id = parts[1]
    elif host == "youtu.be":
        parts = [p for p in (parsed.path or "").split("/") if p]
        if parts:
            video_id = parts[0]

    if video_id and _YOUTUBE_ID_RE.match(video_id):
        return video_id

    return None


def get_embed_video_url(url):
    """
    Convert a YouTube or Vimeo link into a clean iframe embed URL.
    """
    if not url:
        return None

    url = url.strip()
    yt_id = extract_youtube_id(url)
    if yt_id:
        return f"https://www.youtube.com/embed/{yt_id}?rel=0&modestbranding=1&enablejsapi=1&fs=1&playsinline=1"

    vimeo_match = _VIMEO_ID_RE.search(url)
    if vimeo_match:
        return f"https://player.vimeo.com/video/{vimeo_match.group(1)}"

    return url


def get_youtube_thumbnail(url):
    """
    Return the YouTube HQ thumbnail URL for a YouTube video link, or None.
    """
    yt_id = extract_youtube_id(url)
    if yt_id:
        return f"https://img.youtube.com/vi/{yt_id}/hqdefault.jpg"
    return None


def generate_unique_slug(model_cls, title, instance=None, custom_slug=None):
    """
    Generate a unique ASCII slug for a Course (safe for duplicate titles and Bangla titles).
    """
    base = slugify(custom_slug or title or "")
    if not base:
        base = f"course-{secrets.token_hex(4)}"

    slug = base
    counter = 2
    while True:
        qs = model_cls.objects.filter(slug=slug)
        if instance is not None and instance.pk:
            qs = qs.exclude(pk=instance.pk)
        if not qs.exists():
            return slug
        slug = f"{base}-{counter}"
        counter += 1


def recalculate_enrollment_progress(enrollment):
    """
    Recalculate an enrollment's completion percentage from LessonProgress records.
    Automatically issues a completion certificate when progress reaches 100%.

    Returns (progress_percent, completed_count, total_count, newly_issued_cert).
    """
    from .models import Lesson, LessonProgress

    published_lessons = Lesson.objects.filter(
        section__course=enrollment.course,
        section__is_published=True,
        is_published=True,
    )
    total_count = published_lessons.count()

    if total_count == 0:
        return enrollment.progress, 0, 0, False

    completed_count = LessonProgress.objects.filter(
        student=enrollment.student,
        lesson__in=published_lessons,
        is_completed=True,
    ).count()

    progress = round((completed_count / total_count) * 100)
    if progress > 100:
        progress = 100

    enrollment.progress = progress
    enrollment.last_accessed = timezone.now()

    if progress < 100 and enrollment.status == "COMPLETED":
        enrollment.status = "ACTIVE"

    enrollment.save()

    newly_issued = False
    if enrollment.progress >= 100 and enrollment.status == "COMPLETED":
        if not enrollment.has_certificate:
            try:
                newly_issued = enrollment.issue_certificate()
            except Exception:
                newly_issued = False

    return progress, completed_count, total_count, newly_issued
