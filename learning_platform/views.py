from django.shortcuts import redirect
from django.utils.http import url_has_allowed_host_and_scheme


def set_language(request, lang):
    """
    Toggle website language between Bangla ('bn') and English ('en').
    Persists in the user's session and redirects back safely.
    """
    if lang in ("bn", "en"):
        request.session["site_lang"] = lang

    next_url = request.GET.get("next") or request.META.get("HTTP_REFERER") or "/"
    if not url_has_allowed_host_and_scheme(
        url=next_url,
        allowed_hosts={request.get_host()},
        require_https=request.is_secure(),
    ):
        next_url = "/"

    return redirect(next_url)
