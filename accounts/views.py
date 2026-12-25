# ==========================================================
# Learning Platform BD
# accounts/views.py
# Professional Version
# Django 5.2+
# ==========================================================

import json
import re
import secrets
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode
from urllib.request import Request, urlopen

from django.conf import settings
from django.shortcuts import (
    render,
    redirect,
    get_object_or_404,
)

from django.contrib import messages

from django.contrib.auth import (
    login,
    logout,
    update_session_auth_hash,
)

from django.contrib.auth.decorators import login_required
from django.contrib.auth.forms import PasswordChangeForm
from django.urls import reverse
from django.utils.http import url_has_allowed_host_and_scheme

from django.db.models import (
    Count,
    Avg,
    Q,
    Sum,
)

from django.utils import timezone

from .models import CustomUser

from .forms import (
    CustomUserRegistrationForm,
    LoginForm,
    UserProfileForm,
)

from courses.models import (
    Course,
    CourseReview,
    Enrollment,
    MCQQuestion,
    Payment,
    QuizAttempt,
)


# ==========================================================
# HOME PAGE
# ==========================================================

def home(request):
    """
    10 Minute School style Home Page with live courses, categories,
    Free & Paid highlights, top teachers, and student evaluations.
    """
    published_courses = (
        Course.objects.filter(is_published=True, is_active=True)
        .select_related("teacher")
        .annotate(
            lesson_count=Count(
                "sections__lessons",
                filter=Q(
                    sections__is_published=True,
                    sections__lessons__is_published=True,
                ),
                distinct=True,
            )
        )
    )

    featured_courses = published_courses.filter(is_featured=True).order_by("chapter_number", "-created_at")[:6]
    if not featured_courses:
        featured_courses = published_courses.order_by("chapter_number", "-total_students", "-created_at")[:6]

    chapter_courses = (
        published_courses.filter(chapter_number__isnull=False)
        .annotate(
            active_mcq_count=Count(
                "mcq_questions",
                filter=Q(mcq_questions__is_active=True),
                distinct=True,
            )
        )
        .order_by("chapter_number")[:6]
    )
    total_mcqs = MCQQuestion.objects.filter(is_active=True).count()

    latest_courses = published_courses.order_by("-created_at")[:8]
    free_courses = published_courses.filter(price=0).order_by("-total_students", "-created_at")[:4]
    paid_courses = published_courses.filter(price__gt=0).order_by("-total_students", "-created_at")[:4]

    top_teachers = (
        CustomUser.objects.filter(role="TEACHER")
        .annotate(
            course_count=Count("courses", filter=Q(courses__is_published=True), distinct=True),
            avg_rating=Avg("teacher_reviews__teacher_rating"),
            review_count=Count("teacher_reviews", distinct=True),
        )
        .filter(course_count__gt=0)
        .order_by("-course_count", "id")[:6]
    )

    recent_reviews = (
        CourseReview.objects.select_related("student", "course", "teacher")
        .order_by("-updated_at")[:6]
    )

    context = {
        "featured_courses": featured_courses,
        "chapter_courses": chapter_courses,
        "total_mcqs": total_mcqs,
        "latest_courses": latest_courses,
        "free_courses": free_courses,
        "paid_courses": paid_courses,
        "top_teachers": top_teachers,
        "recent_reviews": recent_reviews,
        "categories": Course.CATEGORY_CHOICES[:8],
        "total_courses": published_courses.count(),
        "total_students": CustomUser.objects.filter(role="STUDENT").count(),
        "total_teachers": CustomUser.objects.filter(role="TEACHER").count(),
        "total_certificates": Enrollment.objects.filter(certificate_issued=True).count(),
    }

    return render(
        request,
        "home.html",
        context,
    )


# ==========================================================
# USER REGISTRATION
# ==========================================================

def register(request):
    """
    Register New User
    """

    if request.method == "POST":

        form = CustomUserRegistrationForm(
            request.POST,
            request.FILES,
        )

        if form.is_valid():

            user = form.save(commit=False)

            # Public registration always creates a STUDENT account.
            # Teacher / Admin accounts are assigned via the admin panel.
            user.role = "STUDENT"

            user.save()

            messages.success(
                request,
                "Registration completed successfully. Please login."
            )

            return redirect("accounts:login")

        messages.error(
            request,
            "Please correct the errors below."
        )

    else:

        form = CustomUserRegistrationForm()

    context = {

        "form": form,

    }

    return render(

        request,

        "accounts/register.html",

        context,

    )


# ==========================================================
# USER LOGIN
# ==========================================================

def user_login(request):
    """
    User Login
    """

    if request.user.is_authenticated:
        return redirect("accounts:dashboard")

    if request.method == "POST":

        form = LoginForm(

            request,

            data=request.POST,

        )

        if form.is_valid():

            user = form.get_user()

            login(

                request,

                user,

            )

            messages.success(

                request,

                f"Welcome back, {user.username}!"

            )

            return redirect(

                "accounts:dashboard"

            )

    else:

        form = LoginForm()

    context = {

        "form": form,

    }

    return render(

        request,

        "accounts/login.html",

        context,

    )


# ==========================================================
# ROLE BASED DASHBOARD
# ==========================================================

@login_required
def dashboard(request):
    """
    Role Based Dashboard Routing

    ADMIN
    TEACHER
    STUDENT
    """

    role = request.user.role
        # =====================================================
    # ADMIN DASHBOARD
    # =====================================================

    if role == "ADMIN" or request.user.is_superuser:

        # ------------------------------------------
        # User Statistics
        # ------------------------------------------

        total_users = CustomUser.objects.count()

        total_admins = CustomUser.objects.filter(
            role="ADMIN"
        ).count()

        total_teachers = CustomUser.objects.filter(
            role="TEACHER"
        ).count()

        total_students = CustomUser.objects.filter(
            role="STUDENT"
        ).count()

        # ------------------------------------------
        # Course Statistics
        # ------------------------------------------

        total_courses = Course.objects.count()

        published_courses = Course.objects.filter(
            is_published=True
        ).count()

        draft_courses = Course.objects.filter(
            is_published=False
        ).count()

        total_enrollments = Enrollment.objects.count()

        # ------------------------------------------
        # Recent Users
        # ------------------------------------------

        recent_users = (
            CustomUser.objects
            .order_by("-date_joined")[:5]
        )

        # ------------------------------------------
        # Recent Courses
        # ------------------------------------------

        recent_courses = (
            Course.objects
            .select_related("teacher")
            .order_by("-created_at")[:6]
        )

        # ------------------------------------------
        # Analytics
        # ------------------------------------------

        if total_courses > 0:

            published_percentage = round(
                (published_courses / total_courses) * 100,
                1,
            )

            draft_percentage = round(
                (draft_courses / total_courses) * 100,
                1,
            )

            average_students = round(
                total_enrollments / total_courses,
                1,
            )

        else:

            published_percentage = 0

            draft_percentage = 0

            average_students = 0

        # ------------------------------------------
        # Overall Score
        # ------------------------------------------

        overall_score = round(

            (
                published_percentage * 0.60
            )
            +
            (
                min(average_students * 10, 40)
            ),

            1,

        )

        # ------------------------------------------
        # Chart
        # ------------------------------------------

        chart_labels = [

            "Users",

            "Teachers",

            "Students",

            "Courses",

        ]

        chart_values = [

            total_users,

            total_teachers,

            total_students,

            total_courses,

        ]
                # ==========================================
        # System Activity
        # ==========================================

        activities = []

        for course in recent_courses[:5]:

            if course.is_published:

                activities.append({

                    "title": f'Course "{course.title}" published',

                    "status": "Published",

                    "icon": "📚",

                    "color": "success",

                    "date": course.created_at,

                })

            else:

                activities.append({

                    "title": f'Course "{course.title}" saved as draft',

                    "status": "Draft",

                    "icon": "📝",

                    "color": "warning",

                    "date": course.created_at,

                })

        # ==========================================
        # Notifications
        # ==========================================

        notifications = []

        if total_users > 0:

            notifications.append({

                "icon": "👥",

                "message": f"{total_users} registered users found.",

                "type": "primary",

            })

        if total_courses > 0:

            notifications.append({

                "icon": "📚",

                "message": f"{total_courses} total courses available.",

                "type": "success",

            })

        if draft_courses > 0:

            notifications.append({

                "icon": "📝",

                "message": f"{draft_courses} course(s) are still draft.",

                "type": "warning",

            })

        if total_enrollments > 0:

            notifications.append({

                "icon": "🎓",

                "message": f"{total_enrollments} student enrollments completed.",

                "type": "info",

            })

        # ==========================================
        # Admin Payments, Certificates & Reviews
        # ==========================================

        pending_payments = (
            Payment.objects.filter(status="PENDING")
            .select_related("student", "course")
            .order_by("-created_at")[:10]
        )
        pending_payments_count = Payment.objects.filter(status="PENDING").count()
        total_revenue = (
            Payment.objects.filter(status="PAID").aggregate(total=Sum("amount"))["total"] or 0
        )
        total_certificates = Enrollment.objects.filter(certificate_issued=True).count()
        total_reviews = CourseReview.objects.count()
        recent_reviews = (
            CourseReview.objects.select_related("student", "course", "teacher")
            .order_by("-updated_at")[:5]
        )

        # ==========================================
        # Admin Dashboard Context
        # ==========================================

        context = {

            "total_users": total_users,

            "total_admins": total_admins,

            "total_teachers": total_teachers,

            "total_students": total_students,

            "total_courses": total_courses,

            "published_courses": published_courses,

            "draft_courses": draft_courses,

            "total_enrollments": total_enrollments,

            "pending_payments": pending_payments,

            "pending_payments_count": pending_payments_count,

            "total_revenue": total_revenue,

            "total_certificates": total_certificates,

            "total_reviews": total_reviews,

            "recent_reviews": recent_reviews,

            "published_percentage": published_percentage,

            "draft_percentage": draft_percentage,

            "average_students": average_students,

            "overall_score": overall_score,

            "recent_users": recent_users,

            "recent_courses": recent_courses,

            "activities": activities,

            "notifications": notifications,

            "chart_labels": chart_labels,

            "chart_values": chart_values,

        }

        return render(

            request,

            "accounts/admin_dashboard.html",

            context,

        )
            # =====================================================
    # TEACHER DASHBOARD
    # =====================================================

    elif role == "TEACHER":

        # ------------------------------------------
        # Course Statistics
        # ------------------------------------------

        total_courses = Course.objects.filter(
            teacher=request.user
        ).count()

        published_courses = Course.objects.filter(
            teacher=request.user,
            is_published=True
        ).count()

        draft_courses = Course.objects.filter(
            teacher=request.user,
            is_published=False
        ).count()

        # ------------------------------------------
        # Student Statistics
        # ------------------------------------------

        total_students = (

            Enrollment.objects.filter(

                course__teacher=request.user

            )

            .values("student")

            .distinct()

            .count()

        )

        total_enrollments = Enrollment.objects.filter(

            course__teacher=request.user

        ).count()

        # ------------------------------------------
        # Recent Courses
        # ------------------------------------------

        recent_courses = (

            Course.objects

            .filter(

                teacher=request.user

            )

            .order_by(

                "-created_at"

            )[:6]

        )

        # ------------------------------------------
        # Analytics
        # ------------------------------------------

        if total_courses > 0:

            published_percentage = round(

                (published_courses / total_courses) * 100,

                1,

            )

            draft_percentage = round(

                (draft_courses / total_courses) * 100,

                1,

            )

            average_students = round(

                total_students / total_courses,

                1,

            )

        else:

            published_percentage = 0

            draft_percentage = 0

            average_students = 0

        # ------------------------------------------
        # Overall Performance Score
        # ------------------------------------------

        overall_score = round(

            (

                published_percentage * 0.60

            )

            +

            (

                min(

                    average_students * 10,

                    40,

                )

            ),

            1,

        )

        # ------------------------------------------
        # Chart Data
        # ------------------------------------------

        chart_labels = [

            "Published",

            "Draft",

            "Students",

            "Enrollments",

        ]

        chart_values = [

            published_courses,

            draft_courses,

            total_students,

            total_enrollments,

        ]
                # ==========================================
        # Teacher Activity Timeline
        # ==========================================

        activities = []

        for course in recent_courses:

            activities.append({

                "title": course.title,

                "status": (
                    "Published"
                    if course.is_published
                    else "Draft"
                ),

                "icon": (
                    "✅"
                    if course.is_published
                    else "📝"
                ),

                "color": (
                    "success"
                    if course.is_published
                    else "warning"
                ),

                "date": course.created_at,

            })

        # ==========================================
        # Teacher Notifications
        # ==========================================

        notifications = []

        if published_courses > 0:

            notifications.append({

                "icon": "✅",

                "message": f"You have {published_courses} published course(s).",

                "type": "success",

            })

        if draft_courses > 0:

            notifications.append({

                "icon": "📝",

                "message": f"You have {draft_courses} draft course(s).",

                "type": "warning",

            })

        if total_students > 0:

            notifications.append({

                "icon": "👨‍🎓",

                "message": f"{total_students} student(s) enrolled in your courses.",

                "type": "info",

            })

        if total_courses == 0:

            notifications.append({

                "icon": "📚",

                "message": "Create your first course to start teaching.",

                "type": "primary",

            })

        # ==========================================
        # Teacher Evaluations & Ratings
        # ==========================================

        teacher_reviews_qs = CourseReview.objects.filter(teacher=request.user).select_related(
            "student", "course"
        )
        teacher_review_agg = teacher_reviews_qs.aggregate(
            avg_teacher=Avg("teacher_rating"),
            avg_quality=Avg("teaching_quality"),
            avg_course=Avg("course_rating"),
        )
        avg_teacher_rating = (
            round(teacher_review_agg["avg_teacher"], 1)
            if teacher_review_agg["avg_teacher"] is not None
            else 5.0
        )
        avg_teaching_quality = (
            round(teacher_review_agg["avg_quality"], 1)
            if teacher_review_agg["avg_quality"] is not None
            else 5.0
        )
        total_reviews = teacher_reviews_qs.count()
        recent_reviews = teacher_reviews_qs.order_by("-updated_at")[:6]

        # ==========================================
        # Teacher Dashboard Context
        # ==========================================

        context = {

            "total_courses": total_courses,

            "published_courses": published_courses,

            "draft_courses": draft_courses,

            "total_students": total_students,

            "total_enrollments": total_enrollments,

            "recent_courses": recent_courses,

            "avg_teacher_rating": avg_teacher_rating,

            "avg_teaching_quality": avg_teaching_quality,

            "total_reviews": total_reviews,

            "recent_reviews": recent_reviews,

            "published_percentage": published_percentage,

            "draft_percentage": draft_percentage,

            "average_students": average_students,

            "overall_score": overall_score,

            "activities": activities,

            "notifications": notifications,

            "chart_labels": chart_labels,

            "chart_values": chart_values,

        }

        return render(

            request,

            "accounts/teacher_dashboard.html",

            context,

        )

    # =====================================================
    # STUDENT DASHBOARD
    # =====================================================

    else:
                # ==========================================
        # Student Statistics
        # ==========================================

        total_enrolled_courses = (

            Enrollment.objects.filter(

                student=request.user

            ).count()

        )

        total_courses = (

            Course.objects.filter(

                is_published=True

            ).count()

        )

        total_teachers = (

            CustomUser.objects.filter(

                role="TEACHER"

            ).count()

        )

        total_students = (

            CustomUser.objects.filter(

                role="STUDENT"

            ).count()

        )

        # ==========================================
        # Recent Enrollments
        # ==========================================

        recent_enrollments = (

            Enrollment.objects

            .filter(

                student=request.user

            )

            .select_related(

                "course",

                "course__teacher",

            )

            .order_by(

                "-enrolled_at"

            )[:5]

        )

        # ==========================================
        # Latest Published Courses
        # ==========================================

        latest_courses = (

            Course.objects

            .filter(

                is_published=True

            )

            .select_related(

                "teacher"

            )

            .order_by(

                "-created_at"

            )[:6]

        )

        # ==========================================
        # Student Analytics
        # ==========================================

        if total_courses > 0:

            enrollment_percentage = round(

                (

                    total_enrolled_courses

                    /

                    total_courses

                ) * 100,

                1,

            )

        else:

            enrollment_percentage = 0

        # ==========================================
        # Student Progress (Real DB Queries)
        # ==========================================

        student_enrollments = Enrollment.objects.filter(student=request.user)
        completed_courses = student_enrollments.filter(status="COMPLETED").count()
        in_progress_courses = student_enrollments.filter(status="ACTIVE").count()
        total_certificates = student_enrollments.filter(certificate_issued=True).count()
        pending_payments_count = Payment.objects.filter(
            student=request.user, status="PENDING"
        ).count()
        recent_quiz_attempts = list(
            QuizAttempt.objects.filter(student=request.user)
            .select_related("course")
            .order_by("-submitted_at")[:5]
        )
        total_quiz_attempts = QuizAttempt.objects.filter(student=request.user).count()
        best_quiz_agg = QuizAttempt.objects.filter(student=request.user).aggregate(
            avg_score=Avg("score_percent")
        )
        avg_quiz_score = round(best_quiz_agg["avg_score"], 1) if best_quiz_agg["avg_score"] is not None else 0
        if total_enrolled_courses > 0:
            avg_prog = student_enrollments.aggregate(avg=Avg("progress"))["avg"] or 0
            completion_percentage = round(avg_prog, 1)
        else:
            completion_percentage = 0

        # ==========================================
        # Chart Data
        # ==========================================

        chart_labels = [

            "Enrolled",

            "Available",

        ]

        chart_values = [

            total_enrolled_courses,

            max(

                total_courses - total_enrolled_courses,

                0,

            ),

        ]
                # ==========================================
        # Student Notifications
        # ==========================================

        notifications = []

        if total_enrolled_courses > 0:

            notifications.append({

                "icon": "📚",

                "message":
                    f"You are enrolled in {total_enrolled_courses} course(s).",

                "type": "success",

            })

        else:

            notifications.append({

                "icon": "🚀",

                "message":
                    "Start learning by enrolling in your first course.",

                "type": "primary",

            })

        if latest_courses.exists():

            notifications.append({

                "icon": "🆕",

                "message":
                    f"{latest_courses.count()} latest course(s) are available.",

                "type": "info",

            })

        # ==========================================
        # Student Dashboard Context
        # ==========================================

        context = {

            "total_enrolled_courses":
                total_enrolled_courses,

            "total_courses":
                total_courses,

            "total_teachers":
                total_teachers,

            "total_students":
                total_students,

            "recent_enrollments":
                recent_enrollments,

            "latest_courses":
                latest_courses,

            "enrollment_percentage":
                enrollment_percentage,

            "recent_quiz_attempts":
                recent_quiz_attempts,

            "total_quiz_attempts":
                total_quiz_attempts,

            "avg_quiz_score":
                avg_quiz_score,

            "completed_courses":
                completed_courses,

            "in_progress_courses":
                in_progress_courses,

            "completion_percentage":
                completion_percentage,

            "total_certificates":
                total_certificates,

            "pending_payments_count":
                pending_payments_count,

            "notifications":
                notifications,

            "chart_labels":
                chart_labels,

            "chart_values":
                chart_values,

        }

        return render(

            request,

            "accounts/student_dashboard.html",

            context,

        )


# ==========================================================
# USER PROFILE
# ==========================================================

@login_required
def profile(request):
    """
    User Profile
    """

    if request.method == "POST":

        form = UserProfileForm(

            request.POST,

            request.FILES,

            instance=request.user,

        )

        if form.is_valid():

            form.save()

            messages.success(

                request,

                "Profile updated successfully."

            )

            return redirect(

                "accounts:profile"

            )

        messages.error(

            request,

            "Please correct the errors below."

        )

    else:

        form = UserProfileForm(

            instance=request.user,

        )

    # ==========================================
    # Extra Statistics
    # ==========================================

    total_courses = 0

    total_students = 0

    total_enrolled_courses = 0

    total_certificates = 0

    if request.user.role == "TEACHER":

        total_courses = Course.objects.filter(

            teacher=request.user

        ).count()

        total_students = (

            Enrollment.objects.filter(

                course__teacher=request.user

            )

            .values("student")

            .distinct()

            .count()

        )

    elif request.user.role == "STUDENT":

        total_enrolled_courses = (

            Enrollment.objects.filter(

                student=request.user

            ).count()

        )

        total_certificates = (

            Enrollment.objects.filter(

                student=request.user,

                certificate_issued=True,

            ).count()

        )

    context = {

        "form": form,

        "total_courses": total_courses,

        "total_students": total_students,

        "total_enrolled_courses": total_enrolled_courses,

        "total_certificates": total_certificates,

    }

    return render(

        request,

        "accounts/profile.html",

        context,

    )
    # ==========================================================
# USER LOGOUT
# ==========================================================

@login_required
def user_logout(request):
    """
    Logout Current User
    """

    logout(request)

    messages.success(

        request,

        "You have been logged out successfully."

    )

    return redirect(

        "accounts:login"

    )


# ==========================================================
# SWITCH / ADD ANOTHER ACCOUNT
# ==========================================================

def switch_account(request):
    """
    Sign out the current user cleanly and send them to the login page
    so they can sign into another account or create a new one.
    """
    if request.user.is_authenticated:
        logout(request)
        messages.info(
            request,
            "আপনি বর্তমান অ্যাকাউন্ট থেকে সাইন আউট হয়েছেন। এখন অন্য অ্যাকাউন্টে লগইন অথবা নতুন অ্যাকাউন্ট তৈরি করুন।",
        )
    return redirect("accounts:login")


# ==========================================================
# CHANGE PASSWORD
# ==========================================================

@login_required
def change_password(request):
    """
    Allow logged-in users to update their password while enforcing
    all configured AUTH_PASSWORD_VALIDATORS.
    """
    if request.method == "POST":
        form = PasswordChangeForm(request.user, request.POST)
        if form.is_valid():
            user = form.save()
            update_session_auth_hash(request, user)
            messages.success(
                request,
                "আপনার পাসওয়ার্ড সফলভাবে পরিবর্তন করা হয়েছে।",
            )
            return redirect("accounts:profile")
        messages.error(request, "অনুগ্রহ করে নিচের ত্রুটিগুলো সংশোধন করুন।")
    else:
        form = PasswordChangeForm(request.user)

    for field in form.fields.values():
        field.widget.attrs.update({"class": "form-control"})

    return render(
        request,
        "accounts/change_password.html",
        {"form": form},
    )


# ==========================================================
# GOOGLE OAUTH 2.0 LOGIN / SIGN-UP
# ==========================================================

def _build_unique_username_from_email(email):
    base = re.sub(r"[^A-Za-z0-9_.-]+", "", (email.split("@", 1)[0] or "user"))
    if len(base) < 3:
        base = f"{base}user"
    base = base[:24]
    candidate = base
    counter = 1
    while CustomUser.objects.filter(username__iexact=candidate).exists():
        candidate = f"{base}{counter}"
        counter += 1
    return candidate


def _get_google_redirect_uri(request):
    configured = getattr(settings, "GOOGLE_OAUTH_REDIRECT_URI", "").strip()
    if configured:
        return configured
    return request.build_absolute_uri(reverse("accounts:google_callback"))


def google_login(request):
    """
    Start Google OAuth 2.0 authorization code flow (select_account prompt).
    Requires GOOGLE_OAUTH_CLIENT_ID and GOOGLE_OAUTH_CLIENT_SECRET in .env.
    """
    client_id = getattr(settings, "GOOGLE_OAUTH_CLIENT_ID", "").strip()
    client_secret = getattr(settings, "GOOGLE_OAUTH_CLIENT_SECRET", "").strip()

    if not client_id or not client_secret:
        messages.warning(
            request,
            "Google Login চালু করতে .env ফাইলে GOOGLE_OAUTH_CLIENT_ID এবং GOOGLE_OAUTH_CLIENT_SECRET যোগ করুন। "
            "এখন ইমেইল/ইউজারনেম ও পাসওয়ার্ড দিয়ে লগইন করতে পারেন।",
        )
        return redirect("accounts:login")

    state = secrets.token_urlsafe(32)
    request.session["google_oauth_state"] = state

    next_url = (request.GET.get("next") or "").strip()
    if next_url and url_has_allowed_host_and_scheme(
        url=next_url,
        allowed_hosts={request.get_host()},
        require_https=request.is_secure(),
    ):
        request.session["google_oauth_next"] = next_url
    else:
        request.session.pop("google_oauth_next", None)

    params = urlencode(
        {
            "client_id": client_id,
            "redirect_uri": _get_google_redirect_uri(request),
            "response_type": "code",
            "scope": "openid email profile",
            "state": state,
            "access_type": "online",
            "prompt": "select_account",
        }
    )
    return redirect(f"https://accounts.google.com/o/oauth2/v2/auth?{params}")


def google_callback(request):
    """
    Handle Google OAuth 2.0 callback, verify state, fetch verified Google
    profile, and sign in or auto-create a STUDENT account.
    """
    if request.GET.get("error"):
        messages.warning(request, "Google লগইন বাতিল করা হয়েছে।")
        return redirect("accounts:login")

    expected_state = request.session.pop("google_oauth_state", None)
    returned_state = request.GET.get("state")
    code = request.GET.get("code")

    if not expected_state or not returned_state or not secrets.compare_digest(expected_state, returned_state):
        messages.error(request, "Google লগইন সেশন যাচাই করা যায়নি। অনুগ্রহ করে আবার চেষ্টা করুন।")
        return redirect("accounts:login")

    if not code:
        messages.error(request, "Google থেকে অথরাইজেশন কোড পাওয়া যায়নি।")
        return redirect("accounts:login")

    client_id = getattr(settings, "GOOGLE_OAUTH_CLIENT_ID", "").strip()
    client_secret = getattr(settings, "GOOGLE_OAUTH_CLIENT_SECRET", "").strip()

    try:
        token_payload = urlencode(
            {
                "code": code,
                "client_id": client_id,
                "client_secret": client_secret,
                "redirect_uri": _get_google_redirect_uri(request),
                "grant_type": "authorization_code",
            }
        ).encode("utf-8")
        token_req = Request(
            "https://oauth2.googleapis.com/token",
            data=token_payload,
            headers={"Content-Type": "application/x-www-form-urlencoded"},
            method="POST",
        )
        with urlopen(token_req, timeout=15) as resp:
            token_data = json.loads(resp.read().decode("utf-8"))

        access_token = token_data.get("access_token")
        if not access_token:
            raise ValueError("Missing access token")

        userinfo_req = Request(
            "https://www.googleapis.com/oauth2/v3/userinfo",
            headers={"Authorization": f"Bearer {access_token}"},
        )
        with urlopen(userinfo_req, timeout=15) as resp:
            profile_data = json.loads(resp.read().decode("utf-8"))
    except (HTTPError, URLError, ValueError, KeyError):
        messages.error(request, "Google সার্ভারের সাথে সংযোগ করতে সমস্যা হয়েছে। পরে আবার চেষ্টা করুন।")
        return redirect("accounts:login")

    email = (profile_data.get("email") or "").strip().lower()
    email_verified = bool(profile_data.get("email_verified"))

    if not email or not email_verified:
        messages.error(request, "ভেরিফায়েড Google ইমেইল পাওয়া যায়নি।")
        return redirect("accounts:login")

    user = CustomUser.objects.filter(email__iexact=email).first()
    if user is None:
        user = CustomUser(
            username=_build_unique_username_from_email(email),
            email=email,
            first_name=(profile_data.get("given_name") or "")[:150],
            last_name=(profile_data.get("family_name") or "")[:150],
            role="STUDENT",
            is_verified=True,
        )
        user.set_unusable_password()
        user.save()
    else:
        changed = False
        if not user.is_verified:
            user.is_verified = True
            changed = True
        if not user.first_name and profile_data.get("given_name"):
            user.first_name = profile_data["given_name"][:150]
            changed = True
        if not user.last_name and profile_data.get("family_name"):
            user.last_name = profile_data["family_name"][:150]
            changed = True
        if changed:
            user.save()

    if not user.is_active:
        messages.error(request, "এই অ্যাকাউন্টটি নিষ্ক্রিয় করা আছে।")
        return redirect("accounts:login")

    login(request, user, backend="django.contrib.auth.backends.ModelBackend")
    messages.success(request, f"Google দিয়ে সফলভাবে লগইন হয়েছে — স্বাগতম, {user.get_full_name() or user.username}!")

    next_url = request.session.pop("google_oauth_next", None)
    if next_url and url_has_allowed_host_and_scheme(
        url=next_url,
        allowed_hosts={request.get_host()},
        require_https=request.is_secure(),
    ):
        return redirect(next_url)

    return redirect("accounts:dashboard")


# ==========================================================
# CUSTOM ERROR PAGES
# ==========================================================

def custom_400(request, exception):
    """
    Bad Request
    """

    return render(

        request,

        "errors/400.html",

        status=400,

    )


def custom_403(request, exception):
    """
    Permission Denied
    """

    return render(

        request,

        "errors/403.html",

        status=403,

    )


def custom_404(request, exception):
    """
    Page Not Found
    """

    return render(

        request,

        "errors/404.html",

        status=404,

    )


def custom_500(request):
    """
    Internal Server Error
    """

    return render(

        request,

        "errors/500.html",

        status=500,

    )
# ==========================================================
# END OF FILE
# accounts/views.py
# ==========================================================