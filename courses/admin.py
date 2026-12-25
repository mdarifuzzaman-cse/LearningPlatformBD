from django.contrib import admin

from django.contrib import messages

from .models import (

    Course,
    CourseSection,
    Lesson,
    Attachment,
    Enrollment,
    LessonProgress,
    Payment,
    CourseReview,
    MCQQuestion,
    QuizAttempt,
    QuizAnswer,
    LibraryBook,
    IncomingPaymentSMS,

)
# ==========================================================
# ATTACHMENT INLINE
# ==========================================================

class AttachmentInline(admin.TabularInline):
    """
    Inline Attachment Management
    """

    model = Attachment

    extra = 1

    fields = (
        "title",
        "file",
    )

    show_change_link = True

    verbose_name = "Attachment"

    verbose_name_plural = "Attachments"
# ==========================================================
# LESSON INLINE
# ==========================================================

class LessonInline(admin.StackedInline):
    """
    Lesson Inline
    """

    model = Lesson

    extra = 1

    fields = (

        "title",
        "description",

        "video_url",
        "video_file",

        "lesson_file",

        "duration",

        "is_preview",
        "is_free",
        "is_published",

        "order",

    )

    readonly_fields = ()

    show_change_link = True

    verbose_name = "Lesson"

    verbose_name_plural = "Lessons"
# ==========================================================
# COURSE SECTION INLINE
# ==========================================================

class CourseSectionInline(admin.TabularInline):

    """
    Course Section Inline

    Each Course can contain
    multiple sections.
    """

    model = CourseSection

    extra = 1

    fields = (

        "title",
        "order",

    )

    ordering = (

        "order",

    )

    show_change_link = True

    verbose_name = "Course Section"

    verbose_name_plural = "Course Sections"
    # ==========================================================
# COURSE ADMIN
# ==========================================================

@admin.register(Course)
class CourseAdmin(admin.ModelAdmin):

    """
    Professional Course Admin
    """

    list_display = (

        "title",
        "teacher",
        "category",
        "level",
        "price",
        "discount_price",
        "rating",
        "total_students",
        "is_featured",
        "is_published",
        "is_active",
        "created_at",

    )

    list_filter = (

        "category",
        "level",
        "language",
        "is_featured",
        "is_published",
        "is_active",
        "created_at",

    )

    search_fields = (

        "title",
        "teacher__username",
        "teacher__email",
        "short_description",
        "description",

    )

    ordering = (

        "-created_at",

    )

    list_per_page = 20

    date_hierarchy = "created_at"

    readonly_fields = (

        "created_at",
        "updated_at",
        "rating",
        "total_students",
        "total_views",
        "total_reviews",

    )

    prepopulated_fields = {

        "slug": ("title",),

    }

    inlines = [

        CourseSectionInline,

    ]

    fieldsets = (

        (

            "Course Information",

            {

                "fields": (

                    "chapter_number",
                    "title",
                    "title_bn",
                    "slug",
                    "teacher",
                    "short_description",
                    "short_description_bn",
                    "description",

                )

            },

        ),

        (

            "Media",

            {

                "fields": (

                    "thumbnail",
                    "preview_video",
                    "chapter_pdf",

                )

            },

        ),

        (

            "Course Details",

            {

                "fields": (

                    "category",
                    "level",
                    "language",
                    "duration",

                )

            },

        ),

        (

            "Pricing",

            {

                "fields": (

                    "price",
                    "discount_price",

                )

            },

        ),

        (

            "SEO",

            {

                "fields": (

                    "meta_title",
                    "meta_description",

                )

            },

        ),

        (

            "Statistics",

            {

                "fields": (

                    "rating",
                    "total_students",
                    "total_views",
                    "total_reviews",

                )

            },

        ),

        (

            "Status",

            {

                "fields": (

                    "is_featured",
                    "is_published",
                    "is_active",

                )

            },

        ),

        (

            "Dates",

            {

                "fields": (

                    "created_at",
                    "updated_at",

                )

            },

        ),

    )
    # ==========================================================
# ENROLLMENT ADMIN
# ==========================================================

@admin.register(Enrollment)
class EnrollmentAdmin(admin.ModelAdmin):

    """
    Professional Enrollment Admin
    """

    actions = ("issue_certificates_action",)

    list_display = (

        "student",
        "course",
        "status",
        "progress",
        "payment_status",
        "certificate_issued",
        "certificate_number",
        "enrolled_at",
        "completed_at",

    )

    list_filter = (

        "status",
        "payment_status",
        "certificate_issued",
        "enrolled_at",

    )

    search_fields = (

        "student__username",
        "student__email",
        "course__title",
        "certificate_number",

    )

    ordering = (

        "-enrolled_at",

    )

    list_per_page = 25

    date_hierarchy = "enrolled_at"

    readonly_fields = (

        "enrolled_at",
        "updated_at",
        "last_accessed",

    )

    fieldsets = (

        (

            "Enrollment Information",

            {

                "fields": (

                    "student",
                    "course",
                    "status",

                )

            },

        ),

        (

            "Learning Progress",

            {

                "fields": (

                    "progress",
                    "last_accessed",
                    "completed_at",

                )

            },

        ),

        (

            "Payment",

            {

                "fields": (

                    "payment_status",

                )

            },

        ),

        (

            "Certificate",

            {

                "fields": (

                    "certificate_issued",
                    "certificate_number",
                    "certificate_file",

                )

            },

        ),

        (

            "Dates",

            {

                "fields": (

                    "enrolled_at",
                    "updated_at",

                )

            },

        ),

    )

    # ======================================================
    # CERTIFICATE ACTIONS
    # ======================================================

    def issue_certificates_action(self, request, queryset):
        """
        Bulk-issue completed certificates from the admin.
        """

        issued = 0

        skipped = 0

        for enrollment in queryset:

            try:

                if enrollment.issue_certificate():

                    issued += 1

                else:

                    skipped += 1

            except ValueError:

                skipped += 1

        if issued:

            self.message_user(
                request,
                f"{issued} certificate(s) generated.",
                messages.SUCCESS,
            )

        if skipped:

            self.message_user(
                request,
                f"{skipped} enrollment(s) skipped (not completed or already issued).",
                messages.WARNING,
            )

    issue_certificates_action.short_description = (
        "🎓 Issue certificates for selected enrollments"
    )
    # ==========================================================
# COURSE SECTION ADMIN
# ==========================================================

@admin.register(CourseSection)
class CourseSectionAdmin(admin.ModelAdmin):

    list_display = (

        "title",
        "course",
        "order",

    )

    list_filter = (

        "course",

    )

    search_fields = (

        "title",
        "course__title",

    )

    ordering = (

        "course",
        "order",

    )


# ==========================================================
# LESSON ADMIN
# ==========================================================

@admin.register(Lesson)
class LessonAdmin(admin.ModelAdmin):

    list_display = (

        "title",
        "section",
        "duration",
        "is_preview",
        "is_free",
        "is_published",
        "order",

    )

    list_filter = (

        "is_preview",
        "is_free",
        "is_published",
        "section__course",

    )

    search_fields = (

        "title",
        "section__title",
        "section__course__title",

    )

    ordering = (

        "section",
        "order",

    )

    list_per_page = 25

    inlines = [

        AttachmentInline,

    ]

# ==========================================================
# ATTACHMENT ADMIN
# ==========================================================

@admin.register(Attachment)
class AttachmentAdmin(admin.ModelAdmin):

    list_display = (

        "title",
        "lesson",

    )

    list_filter = (

        "lesson__section__course",

    )

    search_fields = (

        "title",
        "lesson__title",
        "lesson__section__title",
        "lesson__section__course__title",

    )

    ordering = (

        "lesson",

        "title",

    )

    list_per_page = 30

# ==========================================================
# LESSON PROGRESS ADMIN
# ==========================================================

@admin.register(LessonProgress)
class LessonProgressAdmin(admin.ModelAdmin):

    list_display = (

        "student",
        "lesson",
        "is_completed",
        "watch_time",
        "completed_at",

    )

    list_filter = (

        "is_completed",

    )

    search_fields = (

        "student__username",
        "student__email",

        "lesson__title",

    )

    ordering = (

        "-completed_at",

    )

    list_per_page = 30

    readonly_fields = (

        "completed_at",

    )


# ==========================================================
# PAYMENT ADMIN
# ==========================================================

from .payments import (
    approve_payment,
    reject_payment,
)


@admin.register(Payment)
class PaymentAdmin(admin.ModelAdmin):

    """
    Payment review panel: approve or reject submitted TrxIDs.
    """

    actions = (
        "approve_payments_action",
        "reject_payments_action",
    )

    list_display = (
        "student",
        "course",
        "amount",
        "method",
        "trx_id",
        "sender_number",
        "status",
        "created_at",
        "reviewed_at",
    )

    list_filter = (
        "status",
        "method",
        "created_at",
    )

    search_fields = (
        "student__username",
        "student__email",
        "course__title",
        "trx_id",
        "sender_number",
    )

    ordering = ("-created_at",)

    list_per_page = 25

    date_hierarchy = "created_at"

    readonly_fields = (
        "reviewed_by",
        "reviewed_at",
        "created_at",
        "updated_at",
    )

    fieldsets = (
        (
            "Transaction",
            {
                "fields": (
                    "student",
                    "course",
                    "amount",
                    "method",
                    "sender_number",
                    "trx_id",
                    "screenshot",
                )
            },
        ),
        (
            "Review",
            {
                "fields": (
                    "status",
                    "reviewer_note",
                    "reviewed_by",
                    "reviewed_at",
                    "enrollment",
                )
            },
        ),
        (
            "Dates",
            {
                "fields": (
                    "created_at",
                    "updated_at",
                )
            },
        ),
    )

    # ------------------------------------------------------
    # Actions
    # ------------------------------------------------------

    def approve_payments_action(self, request, queryset):

        approved = 0

        for payment in queryset:

            if approve_payment(payment, reviewer=request.user):

                approved += 1

        self.message_user(
            request,
            f"{approved} payment(s) approved — course access granted.",
            messages.SUCCESS,
        )

    approve_payments_action.short_description = (
        "✅ Approve selected payments (grant access)"
    )

    def reject_payments_action(self, request, queryset):

        rejected = 0

        for payment in queryset:

            if reject_payment(payment, reviewer=request.user):

                rejected += 1

        self.message_user(
            request,
            f"{rejected} payment(s) rejected.",
            messages.WARNING,
        )

    reject_payments_action.short_description = (
        "❌ Reject selected payments"
    )


# ==========================================================
# COURSE & TEACHER REVIEW ADMIN
# ==========================================================

@admin.register(CourseReview)
class CourseReviewAdmin(admin.ModelAdmin):

    list_display = (
        "student",
        "course",
        "teacher",
        "teacher_rating",
        "teaching_quality",
        "course_rating",
        "updated_at",
    )

    list_filter = (
        "teacher_rating",
        "course_rating",
        "teacher",
        "course",
    )

    search_fields = (
        "student__username",
        "teacher__username",
        "course__title",
        "comment",
    )

    ordering = ("-updated_at",)


# ==========================================================
# MCQ QUESTION & QUIZ ATTEMPT ADMIN
# ==========================================================

@admin.register(MCQQuestion)
class MCQQuestionAdmin(admin.ModelAdmin):

    list_display = (
        "course",
        "order",
        "question_bn",
        "correct_option",
        "is_active",
    )

    list_filter = (
        "course",
        "correct_option",
        "is_active",
    )

    search_fields = (
        "question_bn",
        "question_en",
        "course__title",
        "course__title_bn",
    )

    ordering = ("course", "order")


class QuizAnswerInline(admin.TabularInline):

    model = QuizAnswer
    extra = 0
    readonly_fields = ("question", "selected_option", "is_correct")


@admin.register(QuizAttempt)
class QuizAttemptAdmin(admin.ModelAdmin):

    list_display = (
        "student",
        "course",
        "correct_count",
        "wrong_count",
        "total_questions",
        "score_percent",
        "passed",
        "submitted_at",
    )

    list_filter = (
        "course",
        "passed",
        "submitted_at",
    )

    search_fields = (
        "student__username",
        "course__title",
    )

    readonly_fields = ("submitted_at",)

    inlines = [QuizAnswerInline]


@admin.register(LibraryBook)
class LibraryBookAdmin(admin.ModelAdmin):

    list_display = (
        "title_bn",
        "author_bn",
        "publisher_bn",
        "edition",
        "language_version",
        "is_featured",
        "is_published",
        "display_order",
    )

    list_filter = (
        "language_version",
        "is_featured",
        "is_published",
    )

    search_fields = (
        "title_bn",
        "title_en",
        "author_bn",
        "author_en",
        "publisher_bn",
        "publisher_en",
    )

    ordering = ("-is_featured", "display_order", "-created_at")


@admin.register(IncomingPaymentSMS)
class IncomingPaymentSMSAdmin(admin.ModelAdmin):

    list_display = (
        "method",
        "trx_id",
        "amount",
        "sender_number",
        "status",
        "matched_payment",
        "received_at",
    )

    list_filter = (
        "method",
        "status",
        "received_at",
    )

    search_fields = (
        "trx_id",
        "sender_number",
        "sms_sender",
        "raw_message",
    )

    readonly_fields = ("received_at", "matched_at")

    ordering = ("-received_at",)


# ==========================================================
# DJANGO ADMIN PANEL CUSTOMIZATION
# ==========================================================

admin.site.site_header = "Learning Platform BD Administration"

admin.site.site_title = "Learning Platform BD Admin Portal"

admin.site.index_title = "Welcome to Learning Platform BD Admin Dashboard"


# ==========================================================
# END OF FILE
# ==========================================================