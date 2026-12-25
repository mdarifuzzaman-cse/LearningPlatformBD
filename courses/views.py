import json
import secrets

from django.conf import settings
from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.paginator import Paginator
from django.db.models import Avg, Count, F, Q
from django.http import FileResponse, JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.utils import timezone
from django.views.decorators.csrf import csrf_exempt

from accounts.models import CustomUser

from .forms import (
    CourseForm,
    CourseLessonForm,
    CourseReviewForm,
    CourseSectionForm,
    LibraryBookForm,
    MCQQuestionForm,
    PaymentForm,
)
from .models import (
    Course,
    CourseReview,
    CourseSection,
    Enrollment,
    IncomingPaymentSMS,
    Lesson,
    LessonProgress,
    LibraryBook,
    MCQQuestion,
    Payment,
    QuizAnswer,
    QuizAttempt,
)
from .payments import (
    approve_payment,
    record_and_match_incoming_sms,
    reject_payment,
    try_auto_verify_payment,
)
from .utils import generate_unique_slug, recalculate_enrollment_progress


# ==========================================================
# ROLE / PERMISSION HELPERS
# ==========================================================

def _is_admin(user):
    return (
        user.is_authenticated
        and (getattr(user, "role", "") == "ADMIN" or user.is_superuser or user.is_staff)
    )


def _is_teacher_or_admin(user):
    return user.is_authenticated and (getattr(user, "role", "") == "TEACHER" or _is_admin(user))


def _can_manage_course(user, course):
    if not user.is_authenticated:
        return False
    if _is_admin(user):
        return True
    return getattr(user, "role", "") == "TEACHER" and course.teacher_id == user.id


def _students_only(user):
    return getattr(user, "role", "") == "STUDENT"


def _student_has_course_access(user, course, enrollment):
    """
    True when an enrolled student has unlocked access to all lessons of `course`.
    """
    if enrollment is None:
        return False
    if enrollment.status not in ("ACTIVE", "COMPLETED"):
        return False
    if course.is_free:
        return True
    return enrollment.payment_status == "PAID"


# ==========================================================
# COURSE LIST (FILTER, SEARCH, SORT, PAGINATION)
# ==========================================================

def course_list(request):
    """
    Public course catalog with search, category, language, level,
    Free/Paid filter, sorting, and pagination.
    """
    courses_qs = (
        Course.objects.filter(
            is_published=True,
            is_active=True,
        )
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

    search = (request.GET.get("search") or "").strip()
    if search:
        courses_qs = courses_qs.filter(
            Q(title__icontains=search)
            | Q(title_bn__icontains=search)
            | Q(short_description__icontains=search)
            | Q(short_description_bn__icontains=search)
            | Q(description__icontains=search)
            | Q(category__icontains=search)
            | Q(teacher__username__icontains=search)
            | Q(teacher__first_name__icontains=search)
            | Q(teacher__last_name__icontains=search)
        )

    category = (request.GET.get("category") or "").strip()
    if category:
        courses_qs = courses_qs.filter(category=category)

    language = (request.GET.get("language") or "").strip()
    if language:
        courses_qs = courses_qs.filter(language=language)

    level = (request.GET.get("level") or "").strip()
    if level:
        courses_qs = courses_qs.filter(level=level)

    price = (request.GET.get("price") or "").strip()
    if price == "Free":
        courses_qs = courses_qs.filter(price=0)
    elif price == "Paid":
        courses_qs = courses_qs.filter(price__gt=0)

    sort = (request.GET.get("sort") or "latest").strip()
    sort_map = {
        "latest": ("-created_at",),
        "oldest": ("created_at",),
        "price_low": ("price", "-created_at"),
        "price_high": ("-price", "-created_at"),
        "popular": ("-total_students", "-rating"),
        "rating": ("-rating", "-total_reviews"),
    }
    courses_qs = courses_qs.order_by(*sort_map.get(sort, ("-created_at",)))

    total_courses = courses_qs.count()
    paginator = Paginator(courses_qs, 12)
    page_number = request.GET.get("page")
    page_obj = paginator.get_page(page_number)

    start_index = page_obj.start_index() if total_courses else 0
    end_index = page_obj.end_index() if total_courses else 0

    featured_courses = (
        Course.objects.filter(
            is_featured=True,
            is_published=True,
            is_active=True,
        )
        .select_related("teacher")
        .order_by("-created_at")[:6]
    )

    context = {
        "courses": page_obj,
        "page_obj": page_obj,
        "featured_courses": featured_courses,
        "search": search,
        "selected_category": category,
        "selected_language": language,
        "selected_level": level,
        "selected_price": price,
        "selected_sort": sort,
        "categories": Course.CATEGORY_CHOICES,
        "languages": Course.LANGUAGE_CHOICES,
        "levels": Course.LEVEL_CHOICES,
        "total_courses": total_courses,
        "start_index": start_index,
        "end_index": end_index,
    }

    return render(request, "courses/course_list.html", context)


# ==========================================================
# COURSE DETAILS + CURRICULUM + TEACHER EVALUATION
# ==========================================================

def course_detail(request, slug):
    """
    Course landing page with YouTube preview, clickable lessons,
    enrollment/payment CTA, student progress, certificate banner,
    and teacher/course evaluation & reviews.
    """
    course_qs = Course.objects.select_related("teacher")
    if _is_teacher_or_admin(request.user):
        course = get_object_or_404(course_qs, slug=slug)
        if (not course.is_published or not course.is_active) and not _can_manage_course(request.user, course):
            course = get_object_or_404(course_qs, slug=slug, is_published=True, is_active=True)
    else:
        course = get_object_or_404(course_qs, slug=slug, is_published=True, is_active=True)

    sections = list(
        CourseSection.objects.filter(course=course, is_published=True)
        .prefetch_related("lessons")
        .order_by("order")
    )

    published_lessons = []
    for section in sections:
        section_lessons = [l for l in section.lessons.all() if l.is_published]
        section.published_lessons = section_lessons
        published_lessons.extend(section_lessons)

    first_lesson = published_lessons[0] if published_lessons else None

    related_courses = (
        Course.objects.filter(
            category=course.category,
            is_published=True,
            is_active=True,
        )
        .exclude(id=course.id)
        .select_related("teacher")
        .order_by("-created_at")[:4]
    )

    # Enrollment, progress, payment status
    is_enrolled = False
    has_full_access = False
    enrollment = None
    pending_payment = None
    completed_lesson_ids = set()
    next_lesson = first_lesson

    can_manage = _can_manage_course(request.user, course)

    if request.user.is_authenticated:
        enrollment = Enrollment.objects.filter(
            student=request.user,
            course=course,
        ).first()
        if enrollment and _student_has_course_access(request.user, course, enrollment):
            is_enrolled = True
            has_full_access = True
            completed_lesson_ids = set(
                LessonProgress.objects.filter(
                    student=request.user,
                    lesson__in=published_lessons,
                    is_completed=True,
                ).values_list("lesson_id", flat=True)
            )
            for l in published_lessons:
                if l.id not in completed_lesson_ids:
                    next_lesson = l
                    break

        if not is_enrolled and request.user.role == "STUDENT":
            pending_payment = Payment.objects.filter(
                student=request.user,
                course=course,
                status="PENDING",
            ).first()

    if can_manage:
        has_full_access = True

    # Teacher stats & ratings
    teacher_total_courses = Course.objects.filter(
        teacher=course.teacher,
        is_published=True,
    ).count()
    teacher_total_students = (
        Enrollment.objects.filter(course__teacher=course.teacher)
        .values("student")
        .distinct()
        .count()
    )
    teacher_rating_agg = CourseReview.objects.filter(teacher=course.teacher).aggregate(
        avg_teacher=Avg("teacher_rating"),
        avg_quality=Avg("teaching_quality"),
        total=Count("id"),
    )
    teacher_avg_rating = (
        round(teacher_rating_agg["avg_teacher"], 1)
        if teacher_rating_agg["avg_teacher"] is not None
        else 5.0
    )
    teacher_total_reviews = teacher_rating_agg["total"] or 0

    # Course reviews & student evaluation form
    reviews = list(course.reviews.select_related("student").all())
    course_teacher_avg = course.reviews.aggregate(
        avg_teacher=Avg("teacher_rating"),
        avg_quality=Avg("teaching_quality"),
    )
    course_teacher_rating = (
        round(course_teacher_avg["avg_teacher"], 1)
        if course_teacher_avg["avg_teacher"] is not None
        else teacher_avg_rating
    )

    user_review = None
    review_form = None
    can_review = False
    if request.user.is_authenticated and is_enrolled and request.user.role == "STUDENT":
        can_review = True
        user_review = CourseReview.objects.filter(
            student=request.user,
            course=course,
        ).first()
        review_form = CourseReviewForm(instance=user_review)

    mcq_count = course.mcq_questions.filter(is_active=True).count()
    recent_quiz_attempts = []
    best_quiz_attempt = None
    if request.user.is_authenticated:
        recent_quiz_attempts = list(
            QuizAttempt.objects.filter(student=request.user, course=course).order_by("-submitted_at")[:5]
        )
        best_quiz_attempt = (
            QuizAttempt.objects.filter(student=request.user, course=course)
            .order_by("-score_percent", "-submitted_at")
            .first()
        )

    course_includes = [
        f"{len(published_lessons)} HD YouTube Video Lesson(s) playable inside the platform",
        f"Chapter Textbook PDF Reader & Download" if course.chapter_pdf else "Downloadable Lecture Sheets & Study Materials",
        f"{mcq_count} Interactive Chapter MCQ Exam with Instant Result" if mcq_count else "Interactive Self-Assessment Quizzes",
        f"Course Duration: {course.duration}",
        "Official Printable & Verifiable PDF Certificate upon 100% completion",
        "Instant Free Access" if course.is_free else "Easy bKash & Nagad Payment Support",
    ]

    context = {
        "course": course,
        "sections": sections,
        "published_lessons": published_lessons,
        "total_lessons": len(published_lessons),
        "first_lesson": first_lesson,
        "next_lesson": next_lesson,
        "related_courses": related_courses,
        "is_enrolled": is_enrolled,
        "has_full_access": has_full_access,
        "can_manage": can_manage,
        "enrollment": enrollment,
        "pending_payment": pending_payment,
        "completed_lesson_ids": completed_lesson_ids,
        "discount_amount": course.discount_amount,
        "teacher_total_courses": teacher_total_courses,
        "teacher_total_students": teacher_total_students,
        "teacher_avg_rating": teacher_avg_rating,
        "teacher_total_reviews": teacher_total_reviews,
        "course_teacher_rating": course_teacher_rating,
        "course_includes": course_includes,
        "reviews": reviews,
        "user_review": user_review,
        "review_form": review_form,
        "can_review": can_review,
        "mcq_count": mcq_count,
        "recent_quiz_attempts": recent_quiz_attempts,
        "best_quiz_attempt": best_quiz_attempt,
    }

    return render(request, "courses/course_detail.html", context)


# ==========================================================
# STUDENT TEACHER & COURSE EVALUATION (REVIEW)
# ==========================================================

@login_required
def submit_review(request, slug):
    """
    Enrolled students can submit or update their evaluation of the teacher & course.
    """
    course = get_object_or_404(Course, slug=slug, is_published=True, is_active=True)

    if request.method != "POST":
        return redirect("courses:course_detail", slug=course.slug)

    if request.user.role != "STUDENT":
        messages.error(request, "Only enrolled students can evaluate teachers and courses.")
        return redirect("courses:course_detail", slug=course.slug)

    enrollment = Enrollment.objects.filter(student=request.user, course=course).first()
    if not _student_has_course_access(request.user, course, enrollment):
        messages.error(request, "Please enroll in this course before evaluating the teacher.")
        return redirect("courses:course_detail", slug=course.slug)

    existing_review = CourseReview.objects.filter(student=request.user, course=course).first()
    form = CourseReviewForm(request.POST, instance=existing_review)

    if form.is_valid():
        review = form.save(commit=False)
        review.student = request.user
        review.course = course
        review.teacher = course.teacher
        review.save()
        messages.success(
            request,
            "ধন্যবাদ! আপনার শিক্ষক মূল্যায়ণ এবং কোর্স রিভিউ সফলভাবে সংরক্ষিত হয়েছে।",
        )
    else:
        messages.error(request, "Please check the rating fields and try again.")

    next_url = request.POST.get("next")
    if next_url and next_url.startswith("/"):
        return redirect(next_url)
    return redirect("courses:course_detail", slug=course.slug)


# ==========================================================
# TEACHER / ADMIN COURSE LIST
# ==========================================================

@login_required
def teacher_course_list(request):
    """
    Course management list:
    - Teachers see their own courses
    - Admins see ALL courses across the platform
    """
    if not _is_teacher_or_admin(request.user):
        messages.error(request, "You are not authorized to access this page.")
        return redirect("accounts:dashboard")

    if _is_admin(request.user):
        courses = Course.objects.select_related("teacher").all()
    else:
        courses = Course.objects.select_related("teacher").filter(teacher=request.user)

    courses = courses.annotate(
        lesson_count=Count("sections__lessons", distinct=True),
        review_count=Count("reviews", distinct=True),
    ).order_by("-created_at")

    search = (request.GET.get("search") or "").strip()
    if search:
        courses = courses.filter(
            Q(title__icontains=search)
            | Q(category__icontains=search)
            | Q(short_description__icontains=search)
            | Q(teacher__username__icontains=search)
        )

    total_courses = courses.count()
    published_courses = courses.filter(is_published=True).count()
    draft_courses = courses.filter(is_published=False).count()
    featured_courses = courses.filter(is_featured=True).count()

    context = {
        "courses": courses,
        "search": search,
        "total_courses": total_courses,
        "published_courses": published_courses,
        "draft_courses": draft_courses,
        "featured_courses": featured_courses,
        "is_admin_view": _is_admin(request.user),
    }

    return render(request, "courses/teacher_course_list.html", context)


# ==========================================================
# CREATE COURSE (TEACHER & ADMIN)
# ==========================================================

@login_required
def create_course(request):
    if not _is_teacher_or_admin(request.user):
        messages.error(request, "Only teachers and admins can create courses.")
        return redirect("accounts:dashboard")

    if request.method == "POST":
        form = CourseForm(request.POST, request.FILES, user=request.user)
        if form.is_valid():
            course = form.save(commit=False)
            if request.user.role == "TEACHER" and not _is_admin(request.user):
                course.teacher = request.user
            elif not course.teacher_id:
                course.teacher = request.user
            if not course.slug:
                course.slug = generate_unique_slug(Course, course.title)
            course.save()

            # Create a default first section so teacher can add YouTube videos immediately
            CourseSection.objects.create(
                course=course,
                title="Module 1: Course Lectures",
                order=1,
            )

            messages.success(
                request,
                f'Course "{course.title}" created! Now add your YouTube video lessons below.',
            )
            return redirect("courses:manage_curriculum", slug=course.slug)
    else:
        form = CourseForm(user=request.user)

    context = {
        "form": form,
        "page_title": "Create Course",
    }
    return render(request, "courses/course_form.html", context)


# ==========================================================
# UPDATE COURSE (TEACHER OWNER & ADMIN)
# ==========================================================

@login_required
def update_course(request, slug):
    course = get_object_or_404(Course, slug=slug)

    if not _is_teacher_or_admin(request.user):
        messages.error(request, "Only teachers and admins can update courses.")
        return redirect("accounts:dashboard")

    if not _can_manage_course(request.user, course):
        messages.error(request, "You do not have permission to edit this course.")
        return redirect("courses:teacher_course_list")

    if request.method == "POST":
        form = CourseForm(request.POST, request.FILES, instance=course, user=request.user)
        if form.is_valid():
            updated = form.save(commit=False)
            if request.user.role == "TEACHER" and not _is_admin(request.user):
                updated.teacher = request.user
            if not updated.slug:
                updated.slug = generate_unique_slug(Course, updated.title, instance=updated)
            updated.save()
            messages.success(request, "Course updated successfully.")
            return redirect("courses:teacher_course_list")
    else:
        form = CourseForm(instance=course, user=request.user)

    context = {
        "form": form,
        "course": course,
        "page_title": "Update Course",
    }
    return render(request, "courses/course_form.html", context)


# ==========================================================
# DELETE COURSE (TEACHER OWNER & ADMIN)
# ==========================================================

@login_required
def delete_course(request, slug):
    course = get_object_or_404(Course, slug=slug)

    if not _is_teacher_or_admin(request.user):
        messages.error(request, "Only teachers and admins can delete courses.")
        return redirect("accounts:dashboard")

    if not _can_manage_course(request.user, course):
        messages.error(request, "You do not have permission to delete this course.")
        return redirect("courses:teacher_course_list")

    if request.method == "POST":
        course_title = course.title
        course.delete()
        messages.success(request, f'"{course_title}" has been deleted successfully.')
        return redirect("courses:teacher_course_list")

    context = {
        "course": course,
        "page_title": "Delete Course",
    }
    return render(request, "courses/course_confirm_delete.html", context)


# ==========================================================
# PUBLISH / UNPUBLISH COURSE (TEACHER OWNER & ADMIN)
# ==========================================================

@login_required
def toggle_course_publish(request, slug):
    course = get_object_or_404(Course, slug=slug)

    if not _can_manage_course(request.user, course):
        messages.error(request, "You do not have permission to modify this course.")
        return redirect("accounts:dashboard")

    if request.method != "POST":
        return redirect("courses:teacher_course_list")

    course.is_published = not course.is_published
    course.save(update_fields=["is_published"])

    if course.is_published:
        messages.success(request, f'"{course.title}" has been published successfully.')
    else:
        messages.warning(request, f'"{course.title}" has been moved to Draft.')

    return redirect("courses:teacher_course_list")


# ==========================================================
# FEATURED COURSE TOGGLE (TEACHER OWNER & ADMIN)
# ==========================================================

@login_required
def toggle_featured_course(request, slug):
    course = get_object_or_404(Course, slug=slug)

    if not _can_manage_course(request.user, course):
        messages.error(request, "You do not have permission to modify this course.")
        return redirect("accounts:dashboard")

    if request.method != "POST":
        return redirect("courses:teacher_course_list")

    course.is_featured = not course.is_featured
    course.save(update_fields=["is_featured"])

    if course.is_featured:
        messages.success(request, f'"{course.title}" is now a Featured Course.')
    else:
        messages.info(request, f'"{course.title}" has been removed from Featured Courses.')

    return redirect("courses:teacher_course_list")


# ==========================================================
# CURRICULUM BUILDER (SECTIONS & YOUTUBE LESSONS)
# ==========================================================

@login_required
def manage_curriculum(request, slug):
    """
    Allows Teacher (owner) and Admin to add/edit/delete sections
    and YouTube video lessons directly from the web UI.
    """
    course = get_object_or_404(Course, slug=slug)

    if not _can_manage_course(request.user, course):
        messages.error(request, "You do not have permission to manage this course's curriculum.")
        return redirect("accounts:dashboard")

    sections = (
        CourseSection.objects.filter(course=course)
        .prefetch_related("lessons")
        .order_by("order")
    )

    section_form = CourseSectionForm(initial={"order": sections.count() + 1})
    lesson_form = CourseLessonForm(course=course, initial={"order": 1, "is_published": True})

    if request.method == "POST":
        action = request.POST.get("action")

        if action == "add_section":
            section_form = CourseSectionForm(request.POST)
            if section_form.is_valid():
                section = section_form.save(commit=False)
                section.course = course
                section.save()
                messages.success(request, f'Section "{section.title}" added successfully.')
                return redirect("courses:manage_curriculum", slug=course.slug)

        elif action == "add_lesson":
            lesson_form = CourseLessonForm(request.POST, request.FILES, course=course)
            if lesson_form.is_valid():
                lesson = lesson_form.save()
                messages.success(
                    request,
                    f'YouTube Lesson "{lesson.title}" added to "{lesson.section.title}".',
                )
                return redirect("courses:manage_curriculum", slug=course.slug)
            else:
                messages.error(request, "Please check the lesson fields below.")

    total_lessons = Lesson.objects.filter(section__course=course).count()

    context = {
        "course": course,
        "sections": sections,
        "section_form": section_form,
        "lesson_form": lesson_form,
        "total_lessons": total_lessons,
    }
    return render(request, "courses/manage_curriculum.html", context)


@login_required
def delete_section(request, section_id):
    section = get_object_or_404(CourseSection.objects.select_related("course"), pk=section_id)
    course = section.course

    if not _can_manage_course(request.user, course):
        messages.error(request, "Permission denied.")
        return redirect("accounts:dashboard")

    if request.method == "POST":
        title = section.title
        section.delete()
        messages.success(request, f'Section "{title}" deleted.')

    return redirect("courses:manage_curriculum", slug=course.slug)


@login_required
def edit_lesson(request, lesson_id):
    lesson = get_object_or_404(
        Lesson.objects.select_related("section", "section__course"),
        pk=lesson_id,
    )
    course = lesson.section.course

    if not _can_manage_course(request.user, course):
        messages.error(request, "Permission denied.")
        return redirect("accounts:dashboard")

    if request.method == "POST":
        form = CourseLessonForm(request.POST, request.FILES, instance=lesson, course=course)
        if form.is_valid():
            form.save()
            messages.success(request, f'Lesson "{lesson.title}" updated successfully.')
            return redirect("courses:manage_curriculum", slug=course.slug)
    else:
        form = CourseLessonForm(instance=lesson, course=course)

    context = {
        "course": course,
        "lesson": lesson,
        "form": form,
    }
    return render(request, "courses/edit_lesson.html", context)


@login_required
def delete_lesson(request, lesson_id):
    lesson = get_object_or_404(
        Lesson.objects.select_related("section", "section__course"),
        pk=lesson_id,
    )
    course = lesson.section.course

    if not _can_manage_course(request.user, course):
        messages.error(request, "Permission denied.")
        return redirect("accounts:dashboard")

    if request.method == "POST":
        title = lesson.title
        lesson.delete()
        messages.success(request, f'Lesson "{title}" deleted.')

    return redirect("courses:manage_curriculum", slug=course.slug)


# ==========================================================
# STUDENT ENROLLMENT (FREE COURSES)
# ==========================================================

@login_required
def enroll_course(request, slug):
    course = get_object_or_404(Course, slug=slug, is_published=True, is_active=True)

    if request.method != "POST":
        return redirect("courses:course_detail", slug=course.slug)

    if request.user.role != "STUDENT":
        messages.error(request, "Only students can enroll in courses.")
        return redirect("courses:course_detail", slug=course.slug)

    if not course.is_free:
        messages.error(
            request,
            f'"{course.title}" is a paid course. Please complete the bKash/Nagad payment first.',
        )
        return redirect("courses:checkout", slug=course.slug)

    enrollment, created = Enrollment.objects.get_or_create(
        student=request.user,
        course=course,
        defaults={
            "payment_status": "FREE",
            "status": "ACTIVE",
        },
    )

    if created:
        Course.objects.filter(pk=course.pk).update(
            total_students=F("total_students") + 1,
        )
        messages.success(request, f'Successfully enrolled in "{course.title}"! Start watching now.')
    else:
        messages.info(request, "You are already enrolled in this course.")

    return redirect("courses:course_detail", slug=course.slug)


# ==========================================================
# MY COURSES (STUDENT)
# ==========================================================

@login_required
def my_courses(request):
    if request.user.role != "STUDENT":
        messages.error(request, "Only students can access My Courses.")
        return redirect("accounts:dashboard")

    enrollments = (
        Enrollment.objects.filter(student=request.user)
        .select_related("course", "course__teacher")
        .order_by("-enrolled_at")
    )

    total_courses = enrollments.count()
    completed_courses = enrollments.filter(status="COMPLETED").count()
    active_courses = enrollments.filter(status="ACTIVE").count()

    context = {
        "enrollments": enrollments,
        "total_courses": total_courses,
        "completed_courses": completed_courses,
        "active_courses": active_courses,
    }
    return render(request, "courses/my_courses.html", context)


# ==========================================================
# COURSE SEARCH & CATEGORY FILTER
# ==========================================================

def search_courses(request):
    keyword = (request.GET.get("q") or "").strip()

    courses = Course.objects.filter(is_published=True, is_active=True)

    if keyword:
        courses = courses.filter(
            Q(title__icontains=keyword)
            | Q(short_description__icontains=keyword)
            | Q(description__icontains=keyword)
            | Q(category__icontains=keyword)
            | Q(teacher__username__icontains=keyword)
        )

    courses = courses.select_related("teacher").order_by("-created_at")

    context = {
        "courses": courses,
        "keyword": keyword,
        "result_count": courses.count(),
    }
    return render(request, "courses/search_results.html", context)


def category_courses(request, category):
    courses = (
        Course.objects.filter(
            category=category,
            is_published=True,
            is_active=True,
        )
        .select_related("teacher")
        .order_by("-created_at")
    )

    featured_courses = (
        Course.objects.filter(
            category=category,
            is_featured=True,
            is_published=True,
            is_active=True,
        )
        .order_by("-created_at")[:6]
    )

    context = {
        "courses": courses,
        "featured_courses": featured_courses,
        "selected_category": category,
        "categories": Course.CATEGORY_CHOICES,
        "total_courses": courses.count(),
    }
    return render(request, "courses/category_courses.html", context)


# ==========================================================
# HELPER FUNCTIONS
# ==========================================================

def get_featured_courses(limit=6):
    return (
        Course.objects.filter(is_featured=True, is_published=True, is_active=True)
        .select_related("teacher")
        .order_by("-created_at")[:limit]
    )


def get_latest_courses(limit=8):
    return (
        Course.objects.filter(is_published=True, is_active=True)
        .select_related("teacher")
        .order_by("-created_at")[:limit]
    )


def get_popular_courses(limit=8):
    return (
        Course.objects.filter(is_published=True, is_active=True)
        .select_related("teacher")
        .order_by("-total_students", "-rating")[:limit]
    )


# ==========================================================
# PAYMENT / CHECKOUT (bKash & Nagad)
# ==========================================================

@login_required
def checkout(request, slug):
    course = get_object_or_404(Course, slug=slug, is_published=True, is_active=True)

    if request.user.role != "STUDENT":
        messages.error(request, "Only students can purchase courses.")
        return redirect("courses:course_detail", slug=course.slug)

    if course.is_free:
        messages.info(request, "This course is free — use the Enroll button.")
        return redirect("courses:course_detail", slug=course.slug)

    existing = Enrollment.objects.filter(
        student=request.user,
        course=course,
        payment_status="PAID",
    ).first()
    if existing:
        messages.info(request, "You already have access to this course.")
        return redirect("courses:course_detail", slug=course.slug)

    pending_payment = Payment.objects.filter(
        student=request.user,
        course=course,
        status="PENDING",
    ).first()

    if request.method == "POST":
        form = PaymentForm(request.POST, request.FILES)
        if form.is_valid():
            payment = form.save(commit=False)
            payment.student = request.user
            payment.course = course
            payment.amount = course.final_price
            payment.save()

            if try_auto_verify_payment(payment):
                messages.success(
                    request,
                    "🎉 পেমেন্ট স্বয়ংক্রিয়ভাবে যাচাই (Auto-Verified) হয়েছে! আপনার পেইড কোর্সটি এখনই আনলক হয়েছে।",
                )
                return redirect("courses:course_detail", slug=course.slug)

            messages.success(
                request,
                "পেমেন্ট তথ্য সফলভাবে জমা হয়েছে! SMS যাচাই অথবা এডমিন অনুমোদনের সাথে সাথেই কোর্সটি আনলক হয়ে যাবে।",
            )
            return redirect("courses:payment_history")

        messages.error(request, "Please correct the errors below.")
    else:
        form = PaymentForm()

    context = {
        "course": course,
        "form": form,
        "pending_payment": pending_payment,
        "payment_numbers": settings.PAYMENT_NUMBERS,
        "discount_amount": course.discount_amount,
    }
    return render(request, "courses/checkout.html", context)


@login_required
def payment_history(request):
    if request.user.role != "STUDENT":
        messages.error(request, "Only students have a payment history.")
        return redirect("accounts:dashboard")

    payments = (
        Payment.objects.filter(student=request.user)
        .select_related("course")
        .order_by("-created_at")
    )

    context = {
        "payments": payments,
        "pending_count": payments.filter(status="PENDING").count(),
        "paid_count": payments.filter(status="PAID").count(),
        "rejected_count": payments.filter(status="REJECTED").count(),
    }
    return render(request, "courses/payment_history.html", context)


# ==========================================================
# CERTIFICATES (LIST, VIEW, DOWNLOAD PDF, PUBLIC VERIFY)
# ==========================================================

@login_required
def my_certificates(request):
    if not _students_only(request.user):
        messages.error(request, "Only students can access certificates.")
        return redirect("accounts:dashboard")

    completed = (
        Enrollment.objects.filter(
            student=request.user,
            status="COMPLETED",
        )
        .select_related("course", "course__teacher")
        .order_by("-completed_at")
    )

    issued = completed.filter(certificate_issued=True)

    context = {
        "completed_enrollments": completed,
        "total_certificates": issued.count(),
        "pending_certificates": completed.count() - issued.count(),
    }
    return render(request, "courses/certificates.html", context)


@login_required
def view_certificate(request, pk):
    """
    Printable web preview of a student's completion certificate.
    """
    if _is_admin(request.user):
        enrollment = get_object_or_404(
            Enrollment.objects.select_related("student", "course", "course__teacher"),
            pk=pk,
        )
    else:
        enrollment = get_object_or_404(
            Enrollment.objects.select_related("student", "course", "course__teacher"),
            pk=pk,
            student=request.user,
        )

    if enrollment.status != "COMPLETED" or enrollment.progress < 100:
        messages.error(request, "Complete 100% of the course videos to unlock your certificate.")
        return redirect("courses:my_courses")

    if not enrollment.has_certificate:
        try:
            enrollment.issue_certificate()
        except ValueError:
            pass

    context = {
        "enrollment": enrollment,
    }
    return render(request, "courses/certificate_view.html", context)


@login_required
def download_certificate(request, pk):
    if _is_admin(request.user):
        enrollment = get_object_or_404(Enrollment, pk=pk)
    else:
        enrollment = get_object_or_404(Enrollment, pk=pk, student=request.user)

    if enrollment.status != "COMPLETED" or enrollment.progress < 100:
        messages.error(
            request,
            "You need to complete the course before the certificate is available.",
        )
        return redirect("courses:my_courses")

    if not enrollment.has_certificate:
        try:
            enrollment.issue_certificate()
        except ValueError:
            pass

    if not enrollment.has_certificate:
        messages.error(
            request,
            "Certificate could not be generated. Please contact support.",
        )
        return redirect("courses:my_courses")

    filename = f"Certificate-{enrollment.certificate_number}.pdf"
    return FileResponse(
        enrollment.certificate_file.open("rb"),
        as_attachment=True,
        filename=filename,
        content_type="application/pdf",
    )


def verify_certificate(request, certificate_number=None):
    if request.method == "POST":
        submitted = (request.POST.get("certificate_number") or "").strip()
        if not submitted:
            messages.warning(request, "Please enter a certificate number to verify.")
            return redirect("courses:verify_certificate")
        return redirect(
            "courses:verify_certificate_detail",
            certificate_number=submitted,
        )

    enrollment = None
    searched = False

    if certificate_number:
        searched = True
        enrollment = (
            Enrollment.objects.select_related(
                "student",
                "course",
                "course__teacher",
            )
            .filter(certificate_number__iexact=certificate_number.strip())
            .first()
        )

    context = {
        "enrollment": enrollment,
        "searched": searched,
        "certificate_number": certificate_number or "",
    }
    return render(request, "courses/certificate_verify.html", context)


# ==========================================================
# LESSON PLAYER (EMBEDDED YOUTUBE + PLAYLIST + PROGRESS)
# ==========================================================

def lesson_player(request, lesson_id):
    """
    In-site YouTube video player with full course playlist sidebar,
    automatic & manual completion tracking, certificate unlock,
    and quick teacher evaluation.
    """
    lesson = get_object_or_404(
        Lesson.objects.select_related("section", "section__course", "section__course__teacher"),
        id=lesson_id,
    )
    course = lesson.section.course
    can_manage = _can_manage_course(request.user, course)

    if not can_manage and (
        not lesson.is_published
        or not lesson.section.is_published
        or not course.is_published
        or not course.is_active
    ):
        messages.error(request, "This lesson is currently unavailable.")
        return redirect("courses:course_detail", slug=course.slug)

    enrollment = None
    has_full_access = can_manage

    if request.user.is_authenticated and request.user.role == "STUDENT":
        enrollment = Enrollment.objects.filter(
            student=request.user,
            course=course,
        ).first()
        if _student_has_course_access(request.user, course, enrollment):
            has_full_access = True

    is_open_lesson = course.is_free

    if not has_full_access and not is_open_lesson:
        if not request.user.is_authenticated:
            messages.info(
                request,
                "এই পেইড কোর্সের ভিডিও দেখতে প্রথমে লগইন করুন এবং বিকাশ (01746-974946) বা নগদ (01939-931139)-এ পেমেন্ট করে ভর্তি হন।",
            )
            return redirect(f"{reverse('accounts:login')}?next={request.path}")
        if not course.is_free:
            messages.error(
                request,
                "🔒 এই পেইড কোর্সটি এখনো আনলক হয়নি। বিকাশ (01746-974946) বা নগদ (01939-931139) দিয়ে পেমেন্ট সম্পন্ন করুন।",
            )
            return redirect("courses:checkout", slug=course.slug)
        messages.error(request, "Please enroll in this course to watch this lesson.")
        return redirect("courses:course_detail", slug=course.slug)

    # Auto-update last accessed timestamp
    if enrollment and has_full_access:
        Enrollment.objects.filter(pk=enrollment.pk).update(last_accessed=timezone.now())

    # Playlist sections & lessons
    sections = list(
        CourseSection.objects.filter(course=course, is_published=True)
        .prefetch_related("lessons")
        .order_by("order")
    )
    flat_lessons = []
    for sec in sections:
        sec_lessons = [l for l in sec.lessons.all() if l.is_published or can_manage]
        sec.published_lessons = sec_lessons
        flat_lessons.extend(sec_lessons)

    # Prev / Next lessons
    prev_lesson = None
    next_lesson = None
    for idx, item in enumerate(flat_lessons):
        if item.id == lesson.id:
            if idx > 0:
                prev_lesson = flat_lessons[idx - 1]
            if idx + 1 < len(flat_lessons):
                next_lesson = flat_lessons[idx + 1]
            break

    # Student progress
    completed_lesson_ids = set()
    is_lesson_completed = False
    completed_count = 0
    total_lessons = len(flat_lessons)
    progress_percent = enrollment.progress if enrollment else 0

    if request.user.is_authenticated and enrollment and has_full_access:
        completed_lesson_ids = set(
            LessonProgress.objects.filter(
                student=request.user,
                lesson__in=flat_lessons,
                is_completed=True,
            ).values_list("lesson_id", flat=True)
        )
        is_lesson_completed = lesson.id in completed_lesson_ids
        completed_count = len(completed_lesson_ids)

    # Student review form
    user_review = None
    review_form = None
    if request.user.is_authenticated and enrollment and has_full_access and request.user.role == "STUDENT":
        user_review = CourseReview.objects.filter(student=request.user, course=course).first()
        review_form = CourseReviewForm(instance=user_review)

    attachments = lesson.attachments.filter(is_downloadable=True)

    context = {
        "lesson": lesson,
        "course": course,
        "sections": sections,
        "enrollment": enrollment,
        "has_full_access": has_full_access,
        "can_manage": can_manage,
        "can_complete": bool(request.user.is_authenticated and enrollment and has_full_access),
        "completed_lesson_ids": completed_lesson_ids,
        "is_lesson_completed": is_lesson_completed,
        "completed_count": completed_count,
        "total_lessons": total_lessons,
        "progress_percent": progress_percent,
        "prev_lesson": prev_lesson,
        "next_lesson": next_lesson,
        "attachments": attachments,
        "user_review": user_review,
        "review_form": review_form,
    }
    return render(request, "courses/lesson_player.html", context)


# ==========================================================
# MARK LESSON COMPLETE -> AUTO PROGRESS & CERTIFICATE
# ==========================================================

@login_required
def complete_lesson(request, lesson_id):
    """
    Marks (or toggles) a lesson as completed for an enrolled student,
    updates course progress, and auto-issues the PDF certificate at 100%.
    Supports both normal POST forms and AJAX JSON calls (from YouTube onEnded).
    """
    is_ajax = (
        request.headers.get("X-Requested-With") == "XMLHttpRequest"
        or "application/json" in request.headers.get("Accept", "")
    )

    if request.method != "POST":
        return redirect("courses:lesson_player", lesson_id=lesson_id)

    lesson = get_object_or_404(
        Lesson.objects.select_related("section", "section__course"),
        id=lesson_id,
        is_published=True,
    )
    course = lesson.section.course

    if request.user.role != "STUDENT":
        if is_ajax:
            return JsonResponse({"ok": False, "error": "Only students can track lesson progress."}, status=403)
        messages.error(request, "Only students can track lesson progress.")
        return redirect("courses:lesson_player", lesson_id=lesson.id)

    enrollment = Enrollment.objects.filter(student=request.user, course=course).first()
    if not _student_has_course_access(request.user, course, enrollment):
        if is_ajax:
            return JsonResponse({"ok": False, "error": "Enrollment required."}, status=403)
        messages.error(request, "Please enroll in this course first.")
        return redirect("courses:course_detail", slug=course.slug)

    mode = (request.POST.get("mode") or "complete").strip().lower()
    lp, _ = LessonProgress.objects.get_or_create(student=request.user, lesson=lesson)

    if mode == "toggle":
        lp.is_completed = not lp.is_completed
    else:
        lp.is_completed = True

    lp.completed_at = timezone.now() if lp.is_completed else None
    lp.save(update_fields=["is_completed", "completed_at", "updated_at"])

    progress, completed_count, total_count, newly_issued = recalculate_enrollment_progress(enrollment)
    enrollment.refresh_from_db()

    if is_ajax:
        return JsonResponse(
            {
                "ok": True,
                "is_completed": lp.is_completed,
                "progress": progress,
                "completed_count": completed_count,
                "total_count": total_count,
                "course_completed": enrollment.status == "COMPLETED",
                "certificate_issued": enrollment.has_certificate,
                "certificate_number": enrollment.certificate_number,
                "certificate_download_url": (
                    reverse("courses:download_certificate", kwargs={"pk": enrollment.pk})
                    if enrollment.status == "COMPLETED"
                    else ""
                ),
                "certificate_view_url": (
                    reverse("courses:view_certificate", kwargs={"pk": enrollment.pk})
                    if enrollment.status == "COMPLETED"
                    else ""
                ),
            }
        )

    if enrollment.status == "COMPLETED" and newly_issued:
        messages.success(
            request,
            f"🎉 অভিনন্দন! আপনি \"{course.title}\" কোর্সের সকল ভিডিও সফলভাবে শেষ করেছেন এবং আপনার সনদ ({enrollment.certificate_number}) তৈরি হয়ে গেছে!",
        )
    elif lp.is_completed:
        messages.success(
            request,
            f'✅ "{lesson.title}" completed! Course progress: {progress}%.',
        )
    else:
        messages.info(request, f'"{lesson.title}" marked as incomplete ({progress}%).')

    go_next = request.POST.get("next_lesson_id")
    if go_next and go_next.isdigit():
        return redirect("courses:lesson_player", lesson_id=int(go_next))
    return redirect("courses:lesson_player", lesson_id=lesson.id)


# ==========================================================
# ADMIN WEB CONTROL PANEL (PAYMENTS, USERS, REVIEWS)
# ==========================================================

@login_required
def admin_payments(request):
    if not _is_admin(request.user):
        messages.error(request, "Admin access required.")
        return redirect("accounts:dashboard")

    status_filter = (request.GET.get("status") or "").strip().upper()
    method_filter = (request.GET.get("method") or "").strip().upper()

    payments = Payment.objects.select_related("student", "course", "reviewed_by").all()
    if status_filter in ("PENDING", "PAID", "REJECTED"):
        payments = payments.filter(status=status_filter)
    if method_filter in ("BKASH", "NAGAD", "ROCKET", "BANK"):
        payments = payments.filter(method=method_filter)

    all_payments = Payment.objects.all()
    recent_sms_logs = IncomingPaymentSMS.objects.select_related(
        "matched_payment",
        "matched_payment__student",
        "matched_payment__course",
    )[:20]

    context = {
        "payments": payments,
        "status_filter": status_filter,
        "method_filter": method_filter,
        "pending_count": all_payments.filter(status="PENDING").count(),
        "paid_count": all_payments.filter(status="PAID").count(),
        "rejected_count": all_payments.filter(status="REJECTED").count(),
        "auto_verified_count": all_payments.filter(
            status="PAID",
            reviewer_note__istartswith="Auto-verified",
        ).count(),
        "unmatched_sms_count": IncomingPaymentSMS.objects.filter(status="UNMATCHED").count(),
        "recent_sms_logs": recent_sms_logs,
        "sms_webhook_configured": bool(getattr(settings, "SMS_WEBHOOK_SECRET", "")),
        "sms_webhook_url": request.build_absolute_uri(reverse("courses:sms_payment_webhook")),
    }
    return render(request, "courses/admin_payments.html", context)


@csrf_exempt
def sms_payment_webhook(request):
    """
    Authenticated webhook called by the admin's Android SMS Forwarder / MacroDroid app
    whenever an incoming bKash / Nagad / Rocket payment SMS arrives.
    """
    if request.method != "POST":
        return JsonResponse({"ok": False, "error": "POST method required."}, status=405)

    expected_secret = getattr(settings, "SMS_WEBHOOK_SECRET", "").strip()
    if not expected_secret:
        return JsonResponse(
            {"ok": False, "error": "SMS_WEBHOOK_SECRET is not configured on the server."},
            status=503,
        )

    payload = {}
    content_type = (request.content_type or "").lower()
    if "application/json" in content_type:
        try:
            payload = json.loads(request.body.decode("utf-8") or "{}")
            if not isinstance(payload, dict):
                payload = {}
        except (ValueError, UnicodeDecodeError):
            return JsonResponse({"ok": False, "error": "Invalid JSON body."}, status=400)
    else:
        payload = request.POST.dict()

    auth_header = (request.headers.get("Authorization") or "").strip()
    bearer_secret = auth_header[7:].strip() if auth_header.lower().startswith("bearer ") else ""
    provided_secret = (
        (request.headers.get("X-Webhook-Secret") or "").strip()
        or bearer_secret
        or str(payload.get("secret") or "").strip()
        or (request.GET.get("secret") or "").strip()
    )

    if not provided_secret or not secrets.compare_digest(expected_secret, provided_secret):
        return JsonResponse({"ok": False, "error": "Invalid webhook secret."}, status=403)

    sms_sender = (
        payload.get("sender")
        or payload.get("sms_sender")
        or payload.get("from")
        or ""
    )
    raw_message = (
        payload.get("message")
        or payload.get("text")
        or payload.get("body")
        or payload.get("sms_body")
        or ""
    )

    if not str(raw_message).strip():
        return JsonResponse({"ok": False, "error": "SMS message text is required."}, status=400)

    sms_record, matched_payment, auto_approved = record_and_match_incoming_sms(
        raw_message=str(raw_message),
        sms_sender=str(sms_sender),
    )

    return JsonResponse(
        {
            "ok": True,
            "sms_id": sms_record.pk,
            "status": sms_record.status,
            "method": sms_record.method,
            "trx_id": sms_record.trx_id,
            "amount": str(sms_record.amount),
            "auto_approved": auto_approved,
            "matched_payment_id": matched_payment.pk if matched_payment else None,
        }
    )


@login_required
def admin_test_sms(request):
    """
    Allow admins to simulate/test an incoming bKash or Nagad SMS directly
    from the Admin Payments dashboard.
    """
    if not _is_admin(request.user):
        messages.error(request, "Admin access required.")
        return redirect("accounts:dashboard")

    if request.method == "POST":
        sms_sender = (request.POST.get("sms_sender") or "").strip()
        raw_message = (request.POST.get("raw_message") or "").strip()
        if not raw_message:
            messages.error(request, "অনুগ্রহ করে টেস্ট করার জন্য একটি bKash/Nagad SMS টেক্সট লিখুন।")
            return redirect("courses:admin_payments")

        sms_record, matched_payment, auto_approved = record_and_match_incoming_sms(
            raw_message=raw_message,
            sms_sender=sms_sender,
        )
        if auto_approved and matched_payment:
            messages.success(
                request,
                f"🤖 Auto-Verified! TrxID {sms_record.trx_id} (Tk {sms_record.amount}) মিলে যাওয়ায় "
                f"{matched_payment.student.username}-এর '{matched_payment.course.title}' কোর্স স্বয়ংক্রিয়ভাবে আনলক হয়েছে!",
            )
        elif sms_record.status == "UNMATCHED":
            messages.info(
                request,
                f"📥 SMS সংরক্ষিত হয়েছে ({sms_record.get_method_display()} | TrxID: {sms_record.trx_id} | Tk {sms_record.amount})। "
                "শিক্ষার্থী এই TrxID দিয়ে Checkout সাবমিট করলেই কোর্স সাথে সাথে অটো-আনলক হবে!",
            )
        else:
            messages.warning(
                request,
                "⚠️ এই মেসেজটি বৈধ ইনকামিং bKash/Nagad পেমেন্ট SMS হিসেবে শনাক্ত হয়নি (Ignored)।",
            )

    return redirect("courses:admin_payments")


@login_required
def admin_payment_action(request, pk):
    if not _is_admin(request.user):
        messages.error(request, "Admin access required.")
        return redirect("accounts:dashboard")

    if request.method != "POST":
        return redirect("courses:admin_payments")

    payment = get_object_or_404(Payment.objects.select_related("student", "course"), pk=pk)
    action = (request.POST.get("action") or "").strip().lower()
    note = (request.POST.get("note") or "").strip()

    if action == "approve":
        if approve_payment(payment, reviewer=request.user, note=note or "Approved by admin"):
            messages.success(
                request,
                f"✅ Payment {payment.trx_id} approved! {payment.student.username} now has full access to {payment.course.title}.",
            )
        else:
            messages.info(request, "This payment was already processed.")
    elif action == "reject":
        if reject_payment(payment, reviewer=request.user, note=note or "Rejected by admin"):
            messages.warning(request, f"❌ Payment {payment.trx_id} has been rejected.")
        else:
            messages.info(request, "This payment was already processed.")

    next_url = request.POST.get("next")
    if next_url and next_url.startswith("/"):
        return redirect(next_url)
    return redirect("courses:admin_payments")


@login_required
def admin_users(request):
    if not _is_admin(request.user):
        messages.error(request, "Admin access required.")
        return redirect("accounts:dashboard")

    role_filter = (request.GET.get("role") or "").strip().upper()
    search = (request.GET.get("search") or "").strip()

    users = CustomUser.objects.all().order_by("-date_joined")
    if role_filter in ("ADMIN", "TEACHER", "STUDENT"):
        users = users.filter(role=role_filter)
    if search:
        users = users.filter(
            Q(username__icontains=search)
            | Q(email__icontains=search)
            | Q(first_name__icontains=search)
            | Q(last_name__icontains=search)
            | Q(phone_number__icontains=search)
        )

    context = {
        "users": users,
        "role_filter": role_filter,
        "search": search,
        "total_users": CustomUser.objects.count(),
        "total_admins": CustomUser.objects.filter(role="ADMIN").count(),
        "total_teachers": CustomUser.objects.filter(role="TEACHER").count(),
        "total_students": CustomUser.objects.filter(role="STUDENT").count(),
    }
    return render(request, "courses/admin_users.html", context)


@login_required
def admin_update_user(request, user_id):
    if not _is_admin(request.user):
        messages.error(request, "Admin access required.")
        return redirect("accounts:dashboard")

    if request.method != "POST":
        return redirect("courses:admin_users")

    target = get_object_or_404(CustomUser, pk=user_id)
    new_role = (request.POST.get("role") or "").strip().upper()
    action = (request.POST.get("action") or "update_role").strip()

    if action == "update_role" and new_role in ("ADMIN", "TEACHER", "STUDENT"):
        if target.pk == request.user.pk and new_role != "ADMIN":
            messages.warning(request, "You cannot downgrade your own Admin account.")
        else:
            target.role = new_role
            if new_role == "ADMIN":
                target.is_staff = True
            target.save(update_fields=["role", "is_staff"])
            messages.success(request, f'Updated {target.username} role to {new_role}.')
    elif action == "toggle_active":
        if target.pk == request.user.pk:
            messages.warning(request, "You cannot deactivate your own account.")
        else:
            target.is_active = not target.is_active
            target.save(update_fields=["is_active"])
            messages.success(
                request,
                f'{target.username} is now {"Active" if target.is_active else "Inactive"}.',
            )
    elif action == "toggle_verified":
        target.is_verified = not target.is_verified
        target.save(update_fields=["is_verified"])
        messages.success(
            request,
            f'{target.username} verification set to {"Verified" if target.is_verified else "Unverified"}.',
        )

    return redirect("courses:admin_users")


@login_required
def admin_reviews(request):
    if not _is_admin(request.user):
        messages.error(request, "Admin access required.")
        return redirect("accounts:dashboard")

    reviews = CourseReview.objects.select_related("student", "course", "teacher").all()
    context = {
        "reviews": reviews,
        "total_reviews": reviews.count(),
    }
    return render(request, "courses/admin_reviews.html", context)


@login_required
def admin_delete_review(request, pk):
    if not _is_admin(request.user):
        messages.error(request, "Admin access required.")
        return redirect("accounts:dashboard")

    if request.method == "POST":
        review = get_object_or_404(CourseReview, pk=pk)
        review.delete()
        messages.success(request, "Review deleted successfully.")

    return redirect("courses:admin_reviews")


# ==========================================================
# HSC ICT FULL BOOK PDF LIBRARY & CHAPTER PDF READER
# ==========================================================

def _user_has_paid_course_access(user, course):
    """
    Returns True if the course is Free, OR the user is Admin/Owner Teacher,
    OR the student has an approved PAID enrollment for this course.
    """
    if course.is_free:
        return True
    if _can_manage_course(user, course):
        return True
    if user.is_authenticated and getattr(user, "role", "") == "STUDENT":
        enrollment = Enrollment.objects.filter(student=user, course=course).first()
        return _student_has_course_access(user, course, enrollment)
    return False


def book_library(request):
    """
    Hosts the full NCTB HSC ICT (Class 11-12) 2026-2027 textbook PDF
    for in-browser reading & download alongside all 6 chapter PDFs
    and direct links to each chapter's 20-MCQ exam and course.
    """
    chapter_courses = list(
        Course.objects.filter(is_published=True, is_active=True)
        .select_related("teacher")
        .annotate(
            active_mcq_count=Count(
                "mcq_questions",
                filter=Q(mcq_questions__is_active=True),
                distinct=True,
            ),
            lesson_count=Count(
                "sections__lessons",
                filter=Q(
                    sections__is_published=True,
                    sections__lessons__is_published=True,
                ),
                distinct=True,
            ),
        )
        .order_by(F("chapter_number").asc(nulls_last=True), "id")
    )

    best_scores = {}
    paid_course_ids = set()
    if request.user.is_authenticated:
        for att in QuizAttempt.objects.filter(student=request.user).order_by("-score_percent"):
            if att.course_id not in best_scores:
                best_scores[att.course_id] = att
        if request.user.role == "STUDENT":
            paid_course_ids = set(
                Enrollment.objects.filter(
                    student=request.user,
                    status__in=("ACTIVE", "COMPLETED"),
                    payment_status="PAID",
                ).values_list("course_id", flat=True)
            )

    for ch in chapter_courses:
        ch.best_attempt = best_scores.get(ch.id)
        ch.user_unlocked = (
            ch.is_free
            or _can_manage_course(request.user, ch)
            or (ch.id in paid_course_ids)
        )

    total_mcqs = MCQQuestion.objects.filter(is_active=True).count()

    # Multi-writer bilingual books (Bangla & English versions)
    selected_version = (request.GET.get("version") or "all").strip().lower()
    if selected_version not in ("all", "bn", "en"):
        selected_version = "all"
    search_query = (request.GET.get("q") or "").strip()

    has_bn_q = Q(pdf_file_bn__isnull=False) & ~Q(pdf_file_bn="")
    has_en_q = Q(pdf_file_en__isnull=False) & ~Q(pdf_file_en="")

    available_books_qs = LibraryBook.objects.filter(is_published=True).filter(has_bn_q | has_en_q)
    books_qs = available_books_qs
    if selected_version == "bn":
        books_qs = books_qs.filter(has_bn_q)
    elif selected_version == "en":
        books_qs = books_qs.filter(has_en_q)

    if search_query:
        books_qs = books_qs.filter(
            Q(title_bn__icontains=search_query)
            | Q(title_en__icontains=search_query)
            | Q(author_bn__icontains=search_query)
            | Q(author_en__icontains=search_query)
            | Q(publisher_bn__icontains=search_query)
            | Q(publisher_en__icontains=search_query)
        )

    library_books = list(books_qs)
    total_books_count = available_books_qs.count()
    bn_ready_count = available_books_qs.filter(has_bn_q).count()
    en_ready_count = available_books_qs.filter(has_en_q).count()

    context = {
        "chapter_courses": chapter_courses,
        "total_mcqs": total_mcqs,
        "library_books": library_books,
        "selected_version": selected_version,
        "search_query": search_query,
        "total_books_count": total_books_count,
        "bn_ready_count": bn_ready_count,
        "en_ready_count": en_ready_count,
        "can_manage_books": _is_teacher_or_admin(request.user),
    }
    return render(request, "courses/book_library.html", context)


def read_library_book(request, pk, lang="bn"):
    """
    In-browser PDF reader for any writer's Bangla or English Version book.
    """
    book = get_object_or_404(LibraryBook, pk=pk)
    if not book.is_published and not _is_teacher_or_admin(request.user):
        messages.error(request, "এই বইটি বর্তমানে প্রকাশিত নয়।")
        return redirect("courses:book_library")

    lang = (lang or "bn").lower()
    if lang not in ("bn", "en"):
        lang = "bn"

    pdf_file = book.pdf_file_bn if lang == "bn" else book.pdf_file_en
    if not (pdf_file and pdf_file.name):
        # Fallback to the other version if available
        alt_lang = "en" if lang == "bn" else "bn"
        alt_pdf = book.pdf_file_en if lang == "bn" else book.pdf_file_bn
        if alt_pdf and alt_pdf.name:
            lang = alt_lang
            pdf_file = alt_pdf
        else:
            messages.info(
                request,
                "এই বইটির PDF এখনো আপলোড করা হয়নি। অ্যাডমিন বা শিক্ষক বই পরিচালনা প্যানেল থেকে PDF আপলোড করতে পারবেন।",
            )
            return redirect("courses:book_library")

    other_books = LibraryBook.objects.filter(is_published=True).exclude(pk=book.pk)[:6]

    context = {
        "book": book,
        "active_lang": lang,
        "pdf_url": pdf_file.url,
        "other_books": other_books,
        "can_manage_books": _is_teacher_or_admin(request.user),
    }
    return render(request, "courses/library_book_reader.html", context)


@login_required
def manage_books(request):
    """
    Admin & Teacher multi-writer book upload & management panel.
    Supports uploading both Bangla Version and English Version PDFs per writer.
    """
    if not _is_teacher_or_admin(request.user):
        messages.error(request, "শুধুমাত্র অ্যাডমিন ও শিক্ষক বই আপলোড ও পরিচালনা করতে পারবেন।")
        return redirect("courses:book_library")

    if request.method == "POST":
        form = LibraryBookForm(request.POST, request.FILES)
        if form.is_valid():
            book = form.save(commit=False)
            book.uploaded_by = request.user
            book.save()
            messages.success(
                request,
                f"📚 '{book.title_bn} — {book.author_bn}' সফলভাবে লাইব্রেরিতে যুক্ত হয়েছে!",
            )
            return redirect("courses:manage_books")
        messages.error(request, "অনুগ্রহ করে ফর্মের ত্রুটিগুলো সংশোধন করুন।")
    else:
        form = LibraryBookForm()

    books = LibraryBook.objects.all()
    context = {
        "form": form,
        "books": books,
        "editing_book": None,
    }
    return render(request, "courses/manage_books.html", context)


@login_required
def edit_library_book(request, pk):
    """
    Edit a writer's book details or upload/replace its Bangla / English PDF files.
    """
    if not _is_teacher_or_admin(request.user):
        messages.error(request, "শুধুমাত্র অ্যাডমিন ও শিক্ষক বই সম্পাদনা করতে পারবেন।")
        return redirect("courses:book_library")

    book = get_object_or_404(LibraryBook, pk=pk)

    if request.method == "POST":
        form = LibraryBookForm(request.POST, request.FILES, instance=book)
        if form.is_valid():
            form.save()
            messages.success(
                request,
                f"✅ '{book.title_bn} — {book.author_bn}' সফলভাবে আপডেট হয়েছে!",
            )
            return redirect("courses:manage_books")
        messages.error(request, "অনুগ্রহ করে ফর্মের ত্রুটিগুলো সংশোধন করুন।")
    else:
        form = LibraryBookForm(instance=book)

    books = LibraryBook.objects.all()
    context = {
        "form": form,
        "books": books,
        "editing_book": book,
    }
    return render(request, "courses/manage_books.html", context)


@login_required
def delete_library_book(request, pk):
    """
    Delete a book entry from the multi-writer library (POST only).
    """
    if not _is_teacher_or_admin(request.user):
        messages.error(request, "আপনার এই কাজটি করার অনুমতি নেই।")
        return redirect("courses:book_library")

    if request.method == "POST":
        book = get_object_or_404(LibraryBook, pk=pk)
        title = f"{book.title_bn} — {book.author_bn}"
        book.delete()
        messages.success(request, f"🗑️ '{title}' লাইব্রেরি থেকে মুছে ফেলা হয়েছে।")

    return redirect("courses:manage_books")


def course_pdf(request, slug):
    """
    In-site chapter PDF viewer & download page.
    Free chapters are open to everyone; Paid chapters require approved payment.
    """
    course = get_object_or_404(
        Course.objects.select_related("teacher"),
        slug=slug,
        is_published=True,
        is_active=True,
    )
    if not _user_has_paid_course_access(request.user, course):
        if not request.user.is_authenticated:
            messages.info(
                request,
                "🔒 এই পেইড অধ্যায়ের PDF পড়তে প্রথমে লগইন করুন এবং বিকাশ/নগদ পেমেন্ট সম্পন্ন করুন।",
            )
            return redirect(f"{reverse('accounts:login')}?next={request.path}")
        messages.warning(
            request,
            "🔒 এই পেইড অধ্যায়ের PDF ও সকল সুবিধা আনলক করতে বিকাশ (01746-974946) বা নগদ (01939-931139)-এ পেমেন্ট করুন।",
        )
        return redirect("courses:checkout", slug=course.slug)

    mcq_count = course.mcq_questions.filter(is_active=True).count()
    first_lesson = (
        Lesson.objects.filter(
            section__course=course,
            section__is_published=True,
            is_published=True,
        )
        .order_by("section__order", "order")
        .first()
    )

    context = {
        "course": course,
        "mcq_count": mcq_count,
        "first_lesson": first_lesson,
    }
    return render(request, "courses/course_pdf.html", context)


# ==========================================================
# CHAPTER 20-MCQ EXAM & INSTANT AUTO-GRADING
# ==========================================================

def _compute_grade(score_percent):
    pct = float(score_percent)
    if pct >= 80:
        return "A+"
    if pct >= 70:
        return "A"
    if pct >= 60:
        return "A-"
    if pct >= 50:
        return "B"
    if pct >= 40:
        return "C"
    if pct >= 33:
        return "D"
    return "F"


def chapter_mcq_exam(request, slug):
    """
    Interactive 20-question MCQ exam for each HSC ICT chapter.
    Free chapters are open to everyone; Paid chapters require approved payment.
    Immediately auto-grades on submit, showing total correct, total wrong,
    unanswered count, percentage, grade, and question-by-question review.
    Saves QuizAttempt history for logged-in users.
    """
    course = get_object_or_404(
        Course.objects.select_related("teacher"),
        slug=slug,
        is_published=True,
        is_active=True,
    )
    if not _user_has_paid_course_access(request.user, course):
        if not request.user.is_authenticated:
            messages.info(
                request,
                "🔒 এই পেইড অধ্যায়ের ২০-MCQ পরীক্ষা দিতে প্রথমে লগইন করুন এবং বিকাশ/নগদ পেমেন্ট সম্পন্ন করুন।",
            )
            return redirect(f"{reverse('accounts:login')}?next={request.path}")
        messages.warning(
            request,
            "🔒 এই পেইড অধ্যায়ের MCQ পরীক্ষা দিতে বিকাশ (01746-974946) বা নগদ (01939-931139)-এ পেমেন্ট করে ভর্তি হন।",
        )
        return redirect("courses:checkout", slug=course.slug)

    questions = list(course.mcq_questions.filter(is_active=True).order_by("order", "id"))
    can_manage = _can_manage_course(request.user, course)

    past_attempts = []
    if request.user.is_authenticated:
        past_attempts = list(
            QuizAttempt.objects.filter(student=request.user, course=course).order_by("-submitted_at")[:5]
        )

    if request.method == "POST":
        if not questions:
            messages.warning(request, "No MCQ questions are available for this chapter yet.")
            return redirect("courses:course_detail", slug=course.slug)

        total_questions = len(questions)
        correct_count = 0
        wrong_count = 0
        unanswered_count = 0
        review_items = []

        for q in questions:
            selected = (request.POST.get(f"q_{q.id}") or "").strip().upper()
            if selected not in ("A", "B", "C", "D"):
                selected = ""

            if not selected:
                unanswered_count += 1
                is_correct = False
                status = "unanswered"
            elif selected == q.correct_option:
                correct_count += 1
                is_correct = True
                status = "correct"
            else:
                wrong_count += 1
                is_correct = False
                status = "wrong"

            review_items.append(
                {
                    "question": q,
                    "selected": selected,
                    "correct": q.correct_option,
                    "is_correct": is_correct,
                    "status": status,
                }
            )

        score_percent = round((correct_count / total_questions) * 100, 2) if total_questions else 0
        passed = score_percent >= 40

        attempt = None
        if request.user.is_authenticated:
            attempt = QuizAttempt.objects.create(
                student=request.user,
                course=course,
                total_questions=total_questions,
                correct_count=correct_count,
                wrong_count=wrong_count,
                unanswered_count=unanswered_count,
                score_percent=score_percent,
                passed=passed,
            )
            QuizAnswer.objects.bulk_create(
                [
                    QuizAnswer(
                        attempt=attempt,
                        question=item["question"],
                        selected_option=item["selected"],
                        is_correct=item["is_correct"],
                    )
                    for item in review_items
                ]
            )
            past_attempts = list(
                QuizAttempt.objects.filter(student=request.user, course=course).order_by("-submitted_at")[:5]
            )

        context = {
            "course": course,
            "attempt": attempt,
            "total_questions": total_questions,
            "correct_count": correct_count,
            "wrong_count": wrong_count,
            "unanswered_count": unanswered_count,
            "score_percent": score_percent,
            "passed": passed,
            "grade": _compute_grade(score_percent),
            "review_items": review_items,
            "past_attempts": past_attempts,
        }
        return render(request, "courses/mcq_result.html", context)

    context = {
        "course": course,
        "questions": questions,
        "total_questions": len(questions),
        "past_attempts": past_attempts,
        "can_manage": can_manage,
    }
    return render(request, "courses/mcq_exam.html", context)


@login_required
def mcq_attempt_detail(request, pk):
    """
    Review a previously submitted MCQ exam attempt.
    """
    attempt = get_object_or_404(
        QuizAttempt.objects.select_related("student", "course", "course__teacher"),
        pk=pk,
    )
    if attempt.student_id != request.user.id and not _can_manage_course(request.user, attempt.course):
        messages.error(request, "You do not have permission to view this exam result.")
        return redirect("accounts:dashboard")

    answers = attempt.answers.select_related("question").order_by("question__order", "id")
    review_items = []
    for ans in answers:
        if not ans.selected_option:
            status = "unanswered"
        elif ans.is_correct:
            status = "correct"
        else:
            status = "wrong"
        review_items.append(
            {
                "question": ans.question,
                "selected": ans.selected_option,
                "correct": ans.question.correct_option,
                "is_correct": ans.is_correct,
                "status": status,
            }
        )

    past_attempts = list(
        QuizAttempt.objects.filter(student=attempt.student, course=attempt.course).order_by("-submitted_at")[:5]
    )

    context = {
        "course": attempt.course,
        "attempt": attempt,
        "total_questions": attempt.total_questions,
        "correct_count": attempt.correct_count,
        "wrong_count": attempt.wrong_count,
        "unanswered_count": attempt.unanswered_count,
        "score_percent": float(attempt.score_percent),
        "passed": attempt.passed,
        "grade": attempt.grade,
        "review_items": review_items,
        "past_attempts": past_attempts,
    }
    return render(request, "courses/mcq_result.html", context)


@login_required
def manage_mcqs(request, slug):
    """
    Teacher (course owner) & Admin web interface to manage MCQ questions.
    """
    course = get_object_or_404(Course, slug=slug)
    if not _can_manage_course(request.user, course):
        messages.error(request, "You do not have permission to manage MCQs for this course.")
        return redirect("courses:course_detail", slug=course.slug)

    questions = course.mcq_questions.all().order_by("order", "id")
    next_order = questions.count() + 1

    if request.method == "POST":
        form = MCQQuestionForm(request.POST)
        if form.is_valid():
            q = form.save(commit=False)
            q.course = course
            q.save()
            messages.success(request, f"MCQ #{q.order} added successfully!")
            return redirect("courses:manage_mcqs", slug=course.slug)
        messages.error(request, "Please check the MCQ form fields.")
    else:
        form = MCQQuestionForm(initial={"order": next_order, "is_active": True})

    context = {
        "course": course,
        "questions": questions,
        "form": form,
    }
    return render(request, "courses/manage_mcqs.html", context)


@login_required
def delete_mcq(request, pk):
    question = get_object_or_404(MCQQuestion.objects.select_related("course"), pk=pk)
    course = question.course
    if not _can_manage_course(request.user, course):
        messages.error(request, "Permission denied.")
        return redirect("courses:course_detail", slug=course.slug)

    if request.method == "POST":
        question.delete()
        messages.success(request, "MCQ question deleted.")
    return redirect("courses:manage_mcqs", slug=course.slug)
