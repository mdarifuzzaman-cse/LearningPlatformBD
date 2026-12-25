from django.db import models
from django.conf import settings
from django.utils import timezone


# ==========================================================
# COURSE MODEL
# ==========================================================

class Course(models.Model):

    # ======================================================
    # CATEGORY
    # ======================================================

    CATEGORY_CHOICES = (

        ("Programming", "Programming"),
        ("Web Development", "Web Development"),
        ("Mobile App Development", "Mobile App Development"),
        ("Cyber Security", "Cyber Security"),
        ("Networking", "Networking"),
        ("Database", "Database"),
        ("Artificial Intelligence", "Artificial Intelligence"),
        ("Machine Learning", "Machine Learning"),
        ("Graphics Design", "Graphics Design"),
        ("Digital Marketing", "Digital Marketing"),
        ("English", "English"),
        ("Admission", "Admission"),
        ("SSC", "SSC"),
        ("HSC", "HSC"),
        ("BCS", "BCS"),
        ("Others", "Others"),

    )


    # ======================================================
    # LEVEL
    # ======================================================

    LEVEL_CHOICES = (

        ("Beginner", "Beginner"),
        ("Intermediate", "Intermediate"),
        ("Advanced", "Advanced"),

    )


    # ======================================================
    # LANGUAGE
    # ======================================================

    LANGUAGE_CHOICES = (

        ("Bangla", "Bangla"),
        ("English", "English"),
        ("Bangla + English", "Bangla + English"),

    )


    # ======================================================
    # BASIC INFORMATION
    # ======================================================

    title = models.CharField(
        max_length=200
    )

    title_bn = models.CharField(
        max_length=255,
        blank=True,
        help_text="Bangla course title (কোর্সের বাংলা শিরোনাম)",
    )

    chapter_number = models.PositiveSmallIntegerField(
        blank=True,
        null=True,
        help_text="HSC ICT Chapter Number (1-6)",
    )

    slug = models.SlugField(
        unique=True,
        blank=True,
        null=True,
    )

    short_description = models.CharField(
        max_length=300,
        blank=True,
    )

    short_description_bn = models.CharField(
        max_length=350,
        blank=True,
        help_text="Bangla short description (সংক্ষিপ্ত বিবরণ)",
    )

    description = models.TextField()

    teacher = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="courses",
        limit_choices_to={
            "role": "TEACHER"
        },
    )
        # ======================================================
    # COURSE MEDIA
    # ======================================================

    thumbnail = models.ImageField(
        upload_to="course_thumbnails/",
        blank=True,
        null=True,
    )

    preview_video = models.URLField(
        blank=True,
        null=True,
        help_text="YouTube / Vimeo Preview URL",
    )

    chapter_pdf = models.FileField(
        upload_to="course_pdfs/",
        blank=True,
        null=True,
        help_text="Chapter Textbook / Lecture PDF",
    )


    # ======================================================
    # COURSE DETAILS
    # ======================================================

    category = models.CharField(
        max_length=50,
        choices=CATEGORY_CHOICES,
        default="Programming",
    )

    level = models.CharField(
        max_length=20,
        choices=LEVEL_CHOICES,
        default="Beginner",
    )

    language = models.CharField(
        max_length=30,
        choices=LANGUAGE_CHOICES,
        default="Bangla",
    )

    duration = models.CharField(
        max_length=100,
        default="10 Hours",
    )


    # ======================================================
    # COURSE PRICE
    # ======================================================

    price = models.DecimalField(
        max_digits=8,
        decimal_places=2,
        default=0,
    )

    discount_price = models.DecimalField(
        max_digits=8,
        decimal_places=2,
        blank=True,
        null=True,
    )


    # ======================================================
    # COURSE STATISTICS
    # ======================================================

    rating = models.DecimalField(
        max_digits=3,
        decimal_places=1,
        default=5.0,
    )

    total_students = models.PositiveIntegerField(
        default=0,
    )

    total_reviews = models.PositiveIntegerField(
        default=0,
    )

    total_views = models.PositiveIntegerField(
        default=0,
    )


    # ======================================================
    # COURSE STATUS
    # ======================================================

    is_featured = models.BooleanField(
        default=False,
    )

    is_published = models.BooleanField(
        default=True,
    )

    is_active = models.BooleanField(
        default=True,
    )
        # ======================================================
    # SEO INFORMATION
    # ======================================================

    meta_title = models.CharField(
        max_length=255,
        blank=True,
    )

    meta_description = models.CharField(
        max_length=300,
        blank=True,
    )


    # ======================================================
    # DATE & TIME
    # ======================================================

    created_at = models.DateTimeField(
        auto_now_add=True,
    )

    updated_at = models.DateTimeField(
        auto_now=True,
    )


    # ======================================================
    # MODEL META
    # ======================================================

    class Meta:

        ordering = [
            models.F("chapter_number").asc(nulls_last=True),
            "-created_at",
        ]

        verbose_name = "Course"

        verbose_name_plural = "Courses"


    # ======================================================
    # STRING REPRESENTATION
    # ======================================================

    def __str__(self):

        return self.title


    # ======================================================
    # SAVE METHOD
    # ======================================================

    def save(self, *args, **kwargs):

        from .utils import generate_unique_slug

        if not self.slug:

            self.slug = generate_unique_slug(Course, self.title, instance=self)

        super().save(*args, **kwargs)


    # ======================================================
    # FINAL PRICE
    # ======================================================

    @property
    def final_price(self):

        if self.discount_price is not None and self.discount_price > 0:

            return self.discount_price

        return self.price


    # ======================================================
    # DISCOUNT AMOUNT
    # ======================================================

    @property
    def discount_amount(self):

        if self.discount_price is not None and self.price > self.discount_price:

            return self.price - self.discount_price

        return 0


    # ======================================================
    # DISCOUNT PERCENTAGE
    # ======================================================

    @property
    def discount_percentage(self):

        if self.discount_price and self.price > 0:

            return round(

                (
                    (self.price - self.discount_price)
                    / self.price
                ) * 100

            )

        return 0


    # ======================================================
    # FREE COURSE
    # ======================================================

    @property
    def is_free(self):

        return self.final_price == 0

    @property
    def preview_embed_url(self):

        from .utils import get_embed_video_url

        return get_embed_video_url(self.preview_video)

    @property
    def preview_youtube_id(self):

        from .utils import extract_youtube_id

        return extract_youtube_id(self.preview_video)

    @property
    def total_lessons_count(self):

        return Lesson.objects.filter(
            section__course=self,
            section__is_published=True,
            is_published=True,
        ).count()

    @property
    def mcq_count(self):

        return self.mcq_questions.filter(is_active=True).count()

    def update_rating_stats(self):

        from django.db.models import Avg

        agg = self.reviews.aggregate(avg=Avg("course_rating"))
        count = self.reviews.count()
        avg_val = round(agg["avg"], 1) if agg["avg"] is not None else 5.0
        Course.objects.filter(pk=self.pk).update(
            rating=avg_val,
            total_reviews=count,
        )
# ==========================================================
# ENROLLMENT MODEL
# ==========================================================

class Enrollment(models.Model):

    # ======================================================
    # ENROLLMENT STATUS
    # ======================================================

    STATUS_CHOICES = (

        ("ACTIVE", "Active"),

        ("COMPLETED", "Completed"),

        ("CANCELLED", "Cancelled"),

    )

    # ======================================================
    # PAYMENT STATUS
    # ======================================================

    PAYMENT_STATUS = (

        ("PENDING", "Pending"),

        ("PAID", "Paid"),

        ("FREE", "Free"),

    )

    # ======================================================
    # RELATIONSHIP
    # ======================================================

    student = models.ForeignKey(

        settings.AUTH_USER_MODEL,

        on_delete=models.CASCADE,

        related_name="enrollments",

        limit_choices_to={
            "role": "STUDENT",
        },

    )

    course = models.ForeignKey(

        Course,

        on_delete=models.CASCADE,

        related_name="enrollments",

    )

    # ======================================================
    # STATUS
    # ======================================================

    status = models.CharField(

        max_length=20,

        choices=STATUS_CHOICES,

        default="ACTIVE",

    )

    payment_status = models.CharField(

        max_length=20,

        choices=PAYMENT_STATUS,

        default="FREE",

    )

    # ======================================================
    # LEARNING PROGRESS
    # ======================================================

    progress = models.PositiveIntegerField(

        default=0,

        help_text="Course progress percentage (0-100)",

    )
        # ======================================================
    # LAST ACTIVITY
    # ======================================================

    last_accessed = models.DateTimeField(

        blank=True,

        null=True,

    )

    completed_at = models.DateTimeField(

        blank=True,

        null=True,

    )


    # ======================================================
    # CERTIFICATE
    # ======================================================

    certificate_issued = models.BooleanField(

        default=False,

    )

    certificate_number = models.CharField(

        max_length=100,

        blank=True,

    )

    certificate_file = models.FileField(

        upload_to="certificates/",

        blank=True,

        null=True,

    )


    # ======================================================
    # ENROLLMENT DATE
    # ======================================================

    enrolled_at = models.DateTimeField(

        auto_now_add=True,

    )

    updated_at = models.DateTimeField(

        auto_now=True,

    )


    # ======================================================
    # MODEL META
    # ======================================================

    class Meta:

        unique_together = (

            "student",

            "course",

        )

        ordering = [

            "-enrolled_at",

        ]

        verbose_name = "Enrollment"

        verbose_name_plural = "Enrollments"
            # ======================================================
    # STRING REPRESENTATION
    # ======================================================

    def __str__(self):

        return f"{self.student.username} → {self.course.title}"


    # ======================================================
    # SAVE METHOD
    # ======================================================

    def save(self, *args, **kwargs):

        # Progress কখনো 100 এর বেশি হবে না
        if self.progress > 100:

            self.progress = 100

        # Progress 100 হলে Completed
        if self.progress == 100:

            self.status = "COMPLETED"

            if self.completed_at is None:

                self.completed_at = timezone.now()

        super().save(*args, **kwargs)

    # ======================================================
    # CERTIFICATE
    # ======================================================

    def issue_certificate(self):
        """
        Generate and attach the completion certificate.

        Idempotent: returns False when a certificate already
        exists. Raises ValueError for unfinished enrollments.
        """

        from . import certificates

        if self.progress < 100 or self.status != "COMPLETED":

            raise ValueError(
                "Certificate can only be issued for a completed course."
            )

        if self.certificate_issued and self.certificate_file:

            return False

        certificates.generate_certificate_file(self)

        self.certificate_issued = True

        self.save(
            update_fields=[
                "certificate_issued",
                "certificate_number",
                "certificate_file",
            ],
        )

        return True

    @property
    def has_certificate(self):

        return bool(self.certificate_issued and self.certificate_file)


    # ======================================================
    # COMPLETED CHECK
    # ======================================================

    @property
    def is_completed(self):

        return self.progress >= 100


    # ======================================================
    # REMAINING PROGRESS
    # ======================================================

    @property
    def remaining_progress(self):

        return max(

            0,

            100 - self.progress,

        )


    # ======================================================
    # COMPLETION PERCENTAGE
    # ======================================================

    @property
    def completion_percentage(self):

        return self.progress
    # ==========================================================
# COURSE SECTION MODEL
# ==========================================================

class CourseSection(models.Model):

    # ======================================================
    # RELATIONSHIP
    # ======================================================

    course = models.ForeignKey(

        Course,

        on_delete=models.CASCADE,

        related_name="sections",

    )


    # ======================================================
    # BASIC INFORMATION
    # ======================================================

    title = models.CharField(

        max_length=200,

    )

    description = models.TextField(

        blank=True,

    )


    # ======================================================
    # ORDER
    # ======================================================

    order = models.PositiveIntegerField(

        default=1,

    )


    # ======================================================
    # STATUS
    # ======================================================

    is_published = models.BooleanField(

        default=True,

    )


    # ======================================================
    # DATE
    # ======================================================

    created_at = models.DateTimeField(

        auto_now_add=True,

    )

    updated_at = models.DateTimeField(

        auto_now=True,

    )


    # ======================================================
    # MODEL META
    # ======================================================

    class Meta:

        ordering = [

            "order",

        ]

        verbose_name = "Course Section"

        verbose_name_plural = "Course Sections"


    # ======================================================
    # STRING
    # ======================================================

    def __str__(self):

        return f"{self.course.title} → {self.title}"
# ==========================================================
# LESSON MODEL
# ==========================================================

class Lesson(models.Model):

    # ======================================================
    # RELATIONSHIP
    # ======================================================

    section = models.ForeignKey(
        CourseSection,
        on_delete=models.CASCADE,
        related_name="lessons",
    )

    # ======================================================
    # BASIC INFORMATION
    # ======================================================

    title = models.CharField(
        max_length=200,
    )

    description = models.TextField(
        blank=True,
    )

    # ======================================================
    # VIDEO
    # ======================================================

    video_url = models.URLField(
        blank=True,
        null=True,
        help_text="YouTube / Vimeo Video URL",
    )

    video_file = models.FileField(
        upload_to="lesson_videos/",
        blank=True,
        null=True,
    )

    # ======================================================
    # LESSON FILE
    # ======================================================

    lesson_file = models.FileField(
        upload_to="lesson_files/",
        blank=True,
        null=True,
    )

    # ======================================================
    # LESSON DETAILS
    # ======================================================

    duration = models.CharField(
        max_length=50,
        default="00:00",
    )

    order = models.PositiveIntegerField(
        default=1,
    )

    # ======================================================
    # ACCESS SETTINGS
    # ======================================================

    is_preview = models.BooleanField(
        default=False,
    )

    is_free = models.BooleanField(
        default=False,
    )

    is_published = models.BooleanField(
        default=True,
    )

    # ======================================================
    # DATE
    # ======================================================

    created_at = models.DateTimeField(
        auto_now_add=True,
    )

    updated_at = models.DateTimeField(
        auto_now=True,
    )

    # ======================================================
    # META
    # ======================================================

    class Meta:

        ordering = ["order"]

        verbose_name = "Lesson"

        verbose_name_plural = "Lessons"

    # ======================================================
    # STRING
    # ======================================================

    def __str__(self):

        return f"{self.section.title} → {self.title}"

    @property
    def youtube_video_id(self):

        from .utils import extract_youtube_id

        return extract_youtube_id(self.video_url)

    @property
    def embed_video_url(self):

        from .utils import get_embed_video_url

        return get_embed_video_url(self.video_url)

    @property
    def youtube_thumbnail_url(self):

        from .utils import get_youtube_thumbnail

        return get_youtube_thumbnail(self.video_url)
class Attachment(models.Model):

    # ======================================================
    # RELATIONSHIP
    # ======================================================

    lesson = models.ForeignKey(

        Lesson,

        on_delete=models.CASCADE,

        related_name="attachments",

    )


    # ======================================================
    # BASIC INFORMATION
    # ======================================================

    title = models.CharField(

        max_length=200,

    )


    # ======================================================
    # FILE
    # ======================================================

    file = models.FileField(

        upload_to="lesson_attachments/",

    )


    # ======================================================
    # FILE TYPE
    # ======================================================

    FILE_TYPE_CHOICES = (

        ("PDF", "PDF"),

        ("DOC", "DOC"),

        ("PPT", "PPT"),

        ("ZIP", "ZIP"),

        ("IMAGE", "Image"),

        ("OTHER", "Other"),

    )

    file_type = models.CharField(

        max_length=20,

        choices=FILE_TYPE_CHOICES,

        default="PDF",

    )


    # ======================================================
    # STATUS
    # ======================================================

    is_downloadable = models.BooleanField(

        default=True,

    )


    # ======================================================
    # DATE
    # ======================================================

    created_at = models.DateTimeField(

        auto_now_add=True,

    )


    # ======================================================
    # MODEL META
    # ======================================================

    class Meta:

        ordering = [

            "title",

        ]

        verbose_name = "Attachment"

        verbose_name_plural = "Attachments"


    # ======================================================
    # STRING
    # ======================================================

    def __str__(self):

        return f"{self.lesson.title} → {self.title}"
    # ==========================================================
# LESSON PROGRESS MODEL
# ==========================================================

class LessonProgress(models.Model):

    # ======================================================
    # RELATIONSHIP
    # ======================================================

    student = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="lesson_progress",
        limit_choices_to={"role": "STUDENT"},
    )

    lesson = models.ForeignKey(
        Lesson,
        on_delete=models.CASCADE,
        related_name="progress",
    )

    # ======================================================
    # PROGRESS
    # ======================================================

    is_completed = models.BooleanField(
        default=False,
    )

    watch_time = models.PositiveIntegerField(
        default=0,
        help_text="Watch time in seconds",
    )

    completed_at = models.DateTimeField(
        blank=True,
        null=True,
    )

    # ======================================================
    # DATE
    # ======================================================

    created_at = models.DateTimeField(
        auto_now_add=True,
    )

    updated_at = models.DateTimeField(
        auto_now=True,
    )

    # ======================================================
    # MODEL META
    # ======================================================

    class Meta:

        ordering = ["lesson__order"]

        unique_together = ("student", "lesson")

        verbose_name = "Lesson Progress"

        verbose_name_plural = "Lesson Progress"

    # ======================================================
    # STRING
    # ======================================================

    def __str__(self):

        return f"{self.student.username} → {self.lesson.title}"


# ==========================================================
# PAYMENT MODEL
# ==========================================================

class Payment(models.Model):

    # ======================================================
    # CHOICES
    # ======================================================

    METHOD_CHOICES = (
        ("BKASH", "bKash"),
        ("NAGAD", "Nagad"),
        ("ROCKET", "Rocket"),
        ("BANK", "Bank Transfer"),
    )

    STATUS_CHOICES = (
        ("PENDING", "Pending Review"),
        ("PAID", "Paid"),
        ("REJECTED", "Rejected"),
    )

    # ======================================================
    # RELATIONSHIPS
    # ======================================================

    student = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="payments",
        limit_choices_to={"role": "STUDENT"},
    )

    course = models.ForeignKey(
        Course,
        on_delete=models.CASCADE,
        related_name="payments",
    )

    enrollment = models.ForeignKey(
        "Enrollment",
        on_delete=models.CASCADE,
        related_name="payments",
        null=True,
        blank=True,
        help_text="Set after the payment is approved.",
    )

    # ======================================================
    # TRANSACTION
    # ======================================================

    amount = models.DecimalField(
        max_digits=8,
        decimal_places=2,
    )

    method = models.CharField(
        max_length=20,
        choices=METHOD_CHOICES,
        default="BKASH",
    )

    sender_number = models.CharField(
        max_length=30,
        help_text="The mobile wallet number you sent money from.",
    )

    trx_id = models.CharField(
        max_length=40,
        help_text="Transaction ID (TrxID) received by SMS.",
    )

    screenshot = models.ImageField(
        upload_to="payment_screenshots/",
        blank=True,
        null=True,
    )

    # ======================================================
    # REVIEW
    # ======================================================

    status = models.CharField(
        max_length=20,
        choices=STATUS_CHOICES,
        default="PENDING",
    )

    reviewer_note = models.TextField(
        blank=True,
    )

    reviewed_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="reviewed_payments",
    )

    reviewed_at = models.DateTimeField(
        null=True,
        blank=True,
    )

    # ======================================================
    # DATES
    # ======================================================

    created_at = models.DateTimeField(
        auto_now_add=True,
    )

    updated_at = models.DateTimeField(
        auto_now=True,
    )

    # ======================================================
    # META
    # ======================================================

    class Meta:

        ordering = ["-created_at"]

        # A TrxID may only be used once per wallet type.
        unique_together = ("method", "trx_id")

        verbose_name = "Payment"

        verbose_name_plural = "Payments"

    def __str__(self):

        return (
            f"{self.student.username} → {self.course.title} "
            f"[{self.status}]"
        )


# ==========================================================
# COURSE & TEACHER REVIEW / EVALUATION MODEL
# ==========================================================

class CourseReview(models.Model):
    """
    Student evaluation for both the course and its teacher.
    One review per student per course (editable).
    """

    RATING_CHOICES = (
        (5, "5 - Excellent (অসাধারণ)"),
        (4, "4 - Very Good (খুব ভালো)"),
        (3, "3 - Good (ভালো)"),
        (2, "2 - Fair (মোটামুটি)"),
        (1, "1 - Needs Improvement (উন্নতি প্রয়োজন)"),
    )

    course = models.ForeignKey(
        Course,
        on_delete=models.CASCADE,
        related_name="reviews",
    )

    teacher = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="teacher_reviews",
    )

    student = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="course_reviews",
        limit_choices_to={"role": "STUDENT"},
    )

    course_rating = models.PositiveSmallIntegerField(
        choices=RATING_CHOICES,
        default=5,
        help_text="Overall course rating (1-5)",
    )

    teacher_rating = models.PositiveSmallIntegerField(
        choices=RATING_CHOICES,
        default=5,
        help_text="Teacher evaluation rating (1-5)",
    )

    teaching_quality = models.PositiveSmallIntegerField(
        choices=RATING_CHOICES,
        default=5,
        help_text="Clarity & teaching style rating (1-5)",
    )

    comment = models.TextField(
        blank=True,
        help_text="Share your feedback about the teacher and course.",
    )

    created_at = models.DateTimeField(auto_now_add=True)

    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        unique_together = ("student", "course")
        ordering = ["-updated_at"]
        verbose_name = "Course & Teacher Review"
        verbose_name_plural = "Course & Teacher Reviews"

    def save(self, *args, **kwargs):
        if self.course_id:
            self.teacher_id = self.course.teacher_id
        super().save(*args, **kwargs)
        self.course.update_rating_stats()

    def delete(self, *args, **kwargs):
        course = self.course
        super().delete(*args, **kwargs)
        course.update_rating_stats()

    def __str__(self):
        return (
            f"{self.student.username} rated {self.course.title} "
            f"(Course: {self.course_rating}/5, Teacher: {self.teacher_rating}/5)"
        )


# ==========================================================
# CHAPTER MCQ EXAM MODELS
# ==========================================================

class MCQQuestion(models.Model):
    """
    Bilingual multiple-choice question tied to a course/chapter.
    Each HSC ICT chapter has 20 active MCQs aligned with the NCTB textbook.
    """

    OPTION_CHOICES = (
        ("A", "A"),
        ("B", "B"),
        ("C", "C"),
        ("D", "D"),
    )

    course = models.ForeignKey(
        Course,
        on_delete=models.CASCADE,
        related_name="mcq_questions",
    )

    order = models.PositiveSmallIntegerField(default=1)

    question_bn = models.TextField(
        help_text="Question text in Bangla (বাংলায় প্রশ্ন)",
    )

    question_en = models.TextField(
        blank=True,
        help_text="Question text in English",
    )

    option_a_bn = models.CharField(max_length=300)
    option_a_en = models.CharField(max_length=300, blank=True)

    option_b_bn = models.CharField(max_length=300)
    option_b_en = models.CharField(max_length=300, blank=True)

    option_c_bn = models.CharField(max_length=300)
    option_c_en = models.CharField(max_length=300, blank=True)

    option_d_bn = models.CharField(max_length=300)
    option_d_en = models.CharField(max_length=300, blank=True)

    correct_option = models.CharField(
        max_length=1,
        choices=OPTION_CHOICES,
        default="A",
    )

    explanation_bn = models.TextField(
        blank=True,
        help_text="Brief answer explanation in Bangla",
    )

    explanation_en = models.TextField(
        blank=True,
        help_text="Brief answer explanation in English",
    )

    is_active = models.BooleanField(default=True)

    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["order", "id"]
        verbose_name = "MCQ Question"
        verbose_name_plural = "MCQ Questions"

    def __str__(self):
        return f"Ch.{self.course.chapter_number or self.course_id} Q{self.order}: {self.question_bn[:55]}"


class QuizAttempt(models.Model):
    """
    Stores each student's MCQ exam submission with instant auto-graded scores.
    """

    student = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="quiz_attempts",
    )

    course = models.ForeignKey(
        Course,
        on_delete=models.CASCADE,
        related_name="quiz_attempts",
    )

    total_questions = models.PositiveSmallIntegerField(default=20)
    correct_count = models.PositiveSmallIntegerField(default=0)
    wrong_count = models.PositiveSmallIntegerField(default=0)
    unanswered_count = models.PositiveSmallIntegerField(default=0)

    score_percent = models.DecimalField(
        max_digits=5,
        decimal_places=2,
        default=0,
    )

    passed = models.BooleanField(default=False)

    submitted_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-submitted_at"]
        verbose_name = "MCQ Exam Attempt"
        verbose_name_plural = "MCQ Exam Attempts"

    @property
    def grade(self):
        pct = float(self.score_percent)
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

    def __str__(self):
        return (
            f"{self.student.username} - {self.course.title}: "
            f"{self.correct_count}/{self.total_questions} ({self.score_percent}%)"
        )


class QuizAnswer(models.Model):
    """
    Individual question response for a QuizAttempt so students can review every answer.
    """

    attempt = models.ForeignKey(
        QuizAttempt,
        on_delete=models.CASCADE,
        related_name="answers",
    )

    question = models.ForeignKey(
        MCQQuestion,
        on_delete=models.CASCADE,
    )

    selected_option = models.CharField(
        max_length=1,
        blank=True,
    )

    is_correct = models.BooleanField(default=False)

    class Meta:
        ordering = ["question__order", "id"]
        verbose_name = "Quiz Answer"
        verbose_name_plural = "Quiz Answers"

    def __str__(self):
        return f"Attempt #{self.attempt_id} Q{self.question.order}: {self.selected_option or '-'}"


# ==========================================================
# MULTI-WRITER BILINGUAL BOOK LIBRARY MODEL
# ==========================================================

class LibraryBook(models.Model):
    """
    Multi-writer HSC ICT textbook & reference book library.
    Supports both Bangla Version PDF and English Version PDF per writer/book.
    """

    VERSION_CHOICES = (
        ("BILINGUAL", "Bangla & English (উভয় ভার্সন)"),
        ("BN", "Bangla Version (বাংলা ভার্সন)"),
        ("EN", "English Version (ইংরেজি ভার্সন)"),
    )

    title_bn = models.CharField(
        max_length=255,
        help_text="Book title in Bangla (বাংলায় বইয়ের নাম)",
    )

    title_en = models.CharField(
        max_length=255,
        blank=True,
        help_text="Book title in English",
    )

    author_bn = models.CharField(
        max_length=255,
        help_text="Writer / Author name in Bangla (লেখকের নাম)",
    )

    author_en = models.CharField(
        max_length=255,
        blank=True,
        help_text="Writer / Author name in English",
    )

    publisher_bn = models.CharField(
        max_length=200,
        blank=True,
        help_text="Publisher name in Bangla (প্রকাশনী)",
    )

    publisher_en = models.CharField(
        max_length=200,
        blank=True,
        help_text="Publisher name in English",
    )

    edition = models.CharField(
        max_length=80,
        default="2026-2027",
        blank=True,
        help_text="Edition or academic session (e.g. 2026-2027)",
    )

    language_version = models.CharField(
        max_length=20,
        choices=VERSION_CHOICES,
        default="BILINGUAL",
    )

    description_bn = models.TextField(
        blank=True,
        help_text="Short summary of the book in Bangla",
    )

    description_en = models.TextField(
        blank=True,
        help_text="Short summary of the book in English",
    )

    cover_image = models.ImageField(
        upload_to="books/covers/",
        blank=True,
        null=True,
    )

    pdf_file_bn = models.FileField(
        upload_to="books/bn/",
        blank=True,
        null=True,
        help_text="Bangla Version PDF file (বাংলা ভার্সন পিডিএফ)",
    )

    pdf_file_en = models.FileField(
        upload_to="books/en/",
        blank=True,
        null=True,
        help_text="English Version PDF file (ইংরেজি ভার্সন পিডিএফ)",
    )

    display_order = models.PositiveSmallIntegerField(default=10)

    is_featured = models.BooleanField(default=False)

    is_published = models.BooleanField(default=True)

    uploaded_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="uploaded_books",
    )

    created_at = models.DateTimeField(auto_now_add=True)

    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-is_featured", "display_order", "-created_at"]
        verbose_name = "Library Book (Writer Textbook)"
        verbose_name_plural = "Library Books (Multi-Writer)"

    @property
    def has_bn_pdf(self):
        return bool(self.pdf_file_bn and self.pdf_file_bn.name)

    @property
    def has_en_pdf(self):
        return bool(self.pdf_file_en and self.pdf_file_en.name)

    @property
    def has_any_pdf(self):
        return self.has_bn_pdf or self.has_en_pdf

    @property
    def effective_version(self):
        if self.has_bn_pdf and self.has_en_pdf:
            return "BILINGUAL"
        if self.has_bn_pdf:
            return "BN"
        if self.has_en_pdf:
            return "EN"
        return self.language_version

    def __str__(self):
        return f"{self.title_bn} — {self.author_bn}"


# ==========================================================
# INCOMING PAYMENT SMS LOG (bKash / Nagad AUTO-VERIFICATION)
# ==========================================================

class IncomingPaymentSMS(models.Model):
    """
    Stores verified incoming bKash / Nagad / Rocket payment SMS messages
    forwarded from the admin's Android phone for automatic course unlocking.
    Works alongside manual admin approval as a dual verification system.
    """

    METHOD_CHOICES = (
        ("BKASH", "bKash"),
        ("NAGAD", "Nagad"),
        ("ROCKET", "Rocket"),
        ("UNKNOWN", "Unknown"),
    )

    STATUS_CHOICES = (
        ("UNMATCHED", "Unmatched (Ready for Checkout)"),
        ("MATCHED", "Matched & Auto-Approved"),
        ("IGNORED", "Ignored (Non-Payment SMS)"),
    )

    method = models.CharField(
        max_length=20,
        choices=METHOD_CHOICES,
        default="UNKNOWN",
    )

    sms_sender = models.CharField(
        max_length=60,
        blank=True,
        help_text="SMS sender ID from phone (e.g. bKash, NAGAD, 16216)",
    )

    sender_number = models.CharField(
        max_length=30,
        blank=True,
        help_text="Parsed student wallet number from SMS",
    )

    trx_id = models.CharField(
        max_length=60,
        blank=True,
        db_index=True,
        help_text="Parsed Transaction ID (TrxID / TxnID)",
    )

    amount = models.DecimalField(
        max_digits=10,
        decimal_places=2,
        default=0,
        help_text="Parsed received amount in BDT",
    )

    raw_message = models.TextField(
        help_text="Original SMS body forwarded by Android SMS app",
    )

    status = models.CharField(
        max_length=20,
        choices=STATUS_CHOICES,
        default="UNMATCHED",
    )

    matched_payment = models.OneToOneField(
        Payment,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="matched_sms",
    )

    received_at = models.DateTimeField(auto_now_add=True)

    matched_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["-received_at"]
        verbose_name = "Incoming Payment SMS"
        verbose_name_plural = "Incoming Payment SMS Logs"

    def __str__(self):
        return f"[{self.method}] TrxID: {self.trx_id or 'N/A'} | Tk {self.amount} ({self.status})"
