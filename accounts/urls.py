from django.urls import path

from . import views

app_name = "accounts"

urlpatterns = [

    # ==========================================
    # Authentication
    # ==========================================

    path(
        "register/",
        views.register,
        name="register",
    ),

    path(
        "login/",
        views.user_login,
        name="login",
    ),

    path(
        "logout/",
        views.user_logout,
        name="logout",
    ),

    path(
        "switch-account/",
        views.switch_account,
        name="switch_account",
    ),

    path(
        "password-change/",
        views.change_password,
        name="change_password",
    ),

    path(
        "google/login/",
        views.google_login,
        name="google_login",
    ),

    path(
        "google/callback/",
        views.google_callback,
        name="google_callback",
    ),

    # ==========================================
    # Dashboard
    # ==========================================

    path(
        "",
        views.dashboard,
        name="dashboard",
    ),

    # ==========================================
    # Profile
    # ==========================================

    path(
        "profile/",
        views.profile,
        name="profile",
    ),

]