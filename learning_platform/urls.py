from django.contrib import admin
from django.urls import path, include, re_path

from django.conf import settings
from django.views.static import serve

from accounts.views import home
from learning_platform.views import set_language

urlpatterns = [
    path("", home, name="home"),

    path("language/<str:lang>/", set_language, name="set_language"),

    path("admin/", admin.site.urls),

    path("accounts/", include("accounts.urls")),

    path("courses/", include("courses.urls")),
]

# ==========================================================
# PUBLIC MEDIA
# ==========================================================
# Served by Django because a WSGI server (waitress) fronts the
# app directly on this machine. Move to nginx / a CDN when the
# deployment outgrows the local network.
# ==========================================================

urlpatterns += [
    re_path(
        r"^media/(?P<path>.*)$",
        serve,
        {"document_root": settings.MEDIA_ROOT},
    ),
]
