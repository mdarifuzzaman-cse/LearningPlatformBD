from django.urls import path

from . import views

app_name = "courses"

urlpatterns = [

    # ======================================================
    # PUBLIC COURSE PAGES
    # ======================================================

    path(
        "",
        views.course_list,
        name="course_list",
    ),

    # ======================================================
    # HSC ICT TEXTBOOK PDF LIBRARY & MCQ EXAMS
    # ======================================================

    path(
        "ict-book/",
        views.book_library,
        name="book_library",
    ),

    path(
        "ict-book/read/<int:pk>/<str:lang>/",
        views.read_library_book,
        name="read_library_book",
    ),

    path(
        "manage/books/",
        views.manage_books,
        name="manage_books",
    ),

    path(
        "manage/books/<int:pk>/edit/",
        views.edit_library_book,
        name="edit_library_book",
    ),

    path(
        "manage/books/<int:pk>/delete/",
        views.delete_library_book,
        name="delete_library_book",
    ),

    path(
        "mcq-result/<int:pk>/",
        views.mcq_attempt_detail,
        name="mcq_attempt_detail",
    ),

    path(
        "mcq/<int:pk>/delete/",
        views.delete_mcq,
        name="delete_mcq",
    ),

    path(
        "<slug:slug>/pdf/",
        views.course_pdf,
        name="course_pdf",
    ),

    path(
        "<slug:slug>/mcq-exam/",
        views.chapter_mcq_exam,
        name="chapter_mcq_exam",
    ),

    path(
        "<slug:slug>/manage-mcqs/",
        views.manage_mcqs,
        name="manage_mcqs",
    ),

    # ======================================================
    # TEACHER / ADMIN COURSE MANAGEMENT
    # ======================================================

    path(
        "teacher/",
        views.teacher_course_list,
        name="teacher_course_list",
    ),

    path(
        "create/",
        views.create_course,
        name="create_course",
    ),

    path(
        "<slug:slug>/edit/",
        views.update_course,
        name="update_course",
    ),

    path(
        "<slug:slug>/delete/",
        views.delete_course,
        name="delete_course",
    ),

    path(
        "<slug:slug>/publish/",
        views.toggle_course_publish,
        name="toggle_course_publish",
    ),

    path(
        "<slug:slug>/featured/",
        views.toggle_featured_course,
        name="toggle_featured_course",
    ),

    path(
        "<slug:slug>/curriculum/",
        views.manage_curriculum,
        name="manage_curriculum",
    ),

    path(
        "section/<int:section_id>/delete/",
        views.delete_section,
        name="delete_section",
    ),

    path(
        "lesson/<int:lesson_id>/edit/",
        views.edit_lesson,
        name="edit_lesson",
    ),

    path(
        "lesson/<int:lesson_id>/delete/",
        views.delete_lesson,
        name="delete_lesson",
    ),

    # ======================================================
    # STUDENT COURSE FEATURES
    # ======================================================

    path(
        "my-courses/",
        views.my_courses,
        name="my_courses",
    ),

    path(
        "<slug:slug>/enroll/",
        views.enroll_course,
        name="enroll_course",
    ),

    path(
        "<slug:slug>/review/",
        views.submit_review,
        name="submit_review",
    ),

    # ======================================================
    # SEARCH & CATEGORY
    # ======================================================

    path(
        "search/",
        views.search_courses,
        name="search_courses",
    ),

    path(
        "category/<str:category>/",
        views.category_courses,
        name="category_courses",
    ),

    # ======================================================
    # LESSON PLAYER & PROGRESS
    # ======================================================

    path(
        "lesson/<int:lesson_id>/",
        views.lesson_player,
        name="lesson_player",
    ),

    path(
        "lesson/<int:lesson_id>/complete/",
        views.complete_lesson,
        name="complete_lesson",
    ),

    # ======================================================
    # PAYMENTS
    # ======================================================

    path(
        "checkout/<slug:slug>/",
        views.checkout,
        name="checkout",
    ),

    path(
        "payments/",
        views.payment_history,
        name="payment_history",
    ),

    path(
        "payments/sms-webhook/",
        views.sms_payment_webhook,
        name="sms_payment_webhook",
    ),

    # ======================================================
    # ADMIN CONTROL PANEL (WEB UI)
    # ======================================================

    path(
        "manage/payments/",
        views.admin_payments,
        name="admin_payments",
    ),

    path(
        "manage/payments/<int:pk>/action/",
        views.admin_payment_action,
        name="admin_payment_action",
    ),

    path(
        "manage/payments/test-sms/",
        views.admin_test_sms,
        name="admin_test_sms",
    ),

    path(
        "manage/users/",
        views.admin_users,
        name="admin_users",
    ),

    path(
        "manage/users/<int:user_id>/update/",
        views.admin_update_user,
        name="admin_update_user",
    ),

    path(
        "manage/reviews/",
        views.admin_reviews,
        name="admin_reviews",
    ),

    path(
        "manage/reviews/<int:pk>/delete/",
        views.admin_delete_review,
        name="admin_delete_review",
    ),

    # ======================================================
    # CERTIFICATES
    # ======================================================

    path(
        "certificates/",
        views.my_certificates,
        name="my_certificates",
    ),

    path(
        "certificates/<int:pk>/view/",
        views.view_certificate,
        name="view_certificate",
    ),

    path(
        "certificates/<int:pk>/download/",
        views.download_certificate,
        name="download_certificate",
    ),

    path(
        "certificates/verify/",
        views.verify_certificate,
        name="verify_certificate",
    ),

    path(
        "certificates/verify/<str:certificate_number>/",
        views.verify_certificate,
        name="verify_certificate_detail",
    ),

    # ======================================================
    # COURSE DETAIL (Must remain last!)
    # ======================================================

    path(
        "<slug:slug>/",
        views.course_detail,
        name="course_detail",
    ),
]
