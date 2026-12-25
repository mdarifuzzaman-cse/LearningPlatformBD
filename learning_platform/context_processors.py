from pathlib import Path
from django.conf import settings


FULL_BOOK_REL_PATH = "books/HSC_ICT_11_12_Full_Book_2026_2027.pdf"


def site_language(request):
    """
    Exposes session-backed bilingual language state ('bn' or 'en')
    and full HSC ICT textbook PDF availability to all templates.
    """
    lang = request.session.get("site_lang", "bn")
    if lang not in ("bn", "en"):
        lang = "bn"

    full_book_path = Path(settings.MEDIA_ROOT) / FULL_BOOK_REL_PATH
    full_book_available = full_book_path.exists()
    google_oauth_enabled = bool(
        getattr(settings, "GOOGLE_OAUTH_CLIENT_ID", "")
        and getattr(settings, "GOOGLE_OAUTH_CLIENT_SECRET", "")
    )

    return {
        "site_lang": lang,
        "is_bn": lang == "bn",
        "other_lang": "en" if lang == "bn" else "bn",
        "full_book_available": full_book_available,
        "full_book_url": f"{settings.MEDIA_URL}{FULL_BOOK_REL_PATH}" if full_book_available else "",
        "google_oauth_enabled": google_oauth_enabled,
    }
