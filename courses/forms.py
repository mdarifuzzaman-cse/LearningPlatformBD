from django import forms
from django.utils.text import slugify

from .models import (
    Course,
    CourseSection,
    Lesson,
    Attachment,
    LessonProgress,
    Payment,
    CourseReview,
    MCQQuestion,
    LibraryBook,
)
from .utils import generate_unique_slug
# ==========================================================
# COURSE FORM
# ==========================================================

class CourseForm(forms.ModelForm):

    """
    Professional Course Form

    Features
    --------
    • Bootstrap 5 Styling
    • Teacher Auto Assign
    • Slug Support
    • SEO Support
    • Preview Video
    • Active / Published Status
    """

    # =====================================
    # Constructor
    # =====================================

    def __init__(self, *args, **kwargs):

        self.user = kwargs.pop("user", None)

        super().__init__(*args, **kwargs)

        # ---------------------------------
        # Bootstrap Styling
        # ---------------------------------

        for field in self.fields.values():

            if isinstance(
                field.widget,
                (
                    forms.TextInput,
                    forms.NumberInput,
                    forms.URLInput,
                    forms.Textarea,
                    forms.ClearableFileInput,
                ),
            ):

                field.widget.attrs["class"] = "form-control"

            elif isinstance(
                field.widget,
                forms.Select,
            ):

                field.widget.attrs["class"] = "form-select"

            elif isinstance(
                field.widget,
                forms.CheckboxInput,
            ):

                field.widget.attrs["class"] = "form-check-input"

        # ---------------------------------
        # Teacher Auto Assign
        # ---------------------------------

        if self.user and self.user.role == "TEACHER":

            self.fields["teacher"].required = False

            self.fields["teacher"].widget = forms.HiddenInput()
    # =====================================
    # Meta
    # =====================================

    class Meta:

        model = Course

        fields = [

            # Basic Information
            "chapter_number",
            "title",
            "title_bn",
            "slug",
            "short_description",
            "short_description_bn",
            "description",

            # Teacher
            "teacher",

            # Media
            "thumbnail",
            "preview_video",
            "chapter_pdf",

            # Course Information
            "category",
            "level",
            "language",
            "duration",

            # Pricing
            "price",
            "discount_price",

            # SEO
            "meta_title",
            "meta_description",

            # Status
            "is_featured",
            "is_published",
            "is_active",

        ]

        labels = {

            "chapter_number": "HSC ICT Chapter Number (1-6)",
            "title": "Course Title (English)",
            "title_bn": "Course Title (বাংলায়)",
            "slug": "Course Slug",
            "short_description": "Short Description (English)",
            "short_description_bn": "Short Description (বাংলায়)",
            "description": "Course Description",

            "teacher": "Teacher",

            "thumbnail": "Course Thumbnail",
            "preview_video": "Preview Video URL",
            "chapter_pdf": "Chapter Book / Lecture PDF",

            "category": "Category",
            "level": "Difficulty Level",
            "language": "Language",
            "duration": "Course Duration",

            "price": "Original Price",
            "discount_price": "Discount Price",

            "meta_title": "SEO Meta Title",
            "meta_description": "SEO Meta Description",

            "is_featured": "Featured Course",
            "is_published": "Publish Course",
            "is_active": "Active Course",

        }

        help_texts = {

            "slug":
                "Leave empty to generate automatically.",

            "short_description":
                "Maximum 300 characters.",

            "preview_video":
                "Paste a YouTube or Vimeo URL.",

            "duration":
                "Example: 10 Hours, 25 Hours, 3 Months",

            "discount_price":
                "Leave empty if there is no discount.",

            "meta_title":
                "Recommended maximum 60 characters.",

            "meta_description":
                "Recommended maximum 160 characters.",

        }
        widgets = {

    # =====================================
    # Basic Information
    # =====================================

            "title": forms.TextInput(
                attrs={
                    "placeholder": "Enter Course Title",
                }
            ),

            "slug": forms.TextInput(
                attrs={
                    "placeholder": "course-slug",
                }
            ),

            "short_description": forms.TextInput(
                attrs={
                    "placeholder": "Write a short description...",
                }
            ),

            "description": forms.Textarea(
                attrs={
                    "rows": 6,
                    "placeholder": "Write full course description...",
                }
            ),

            # =====================================
            # Teacher
            # =====================================

            "teacher": forms.Select(),

            # =====================================
            # Media
            # =====================================

            "thumbnail": forms.ClearableFileInput(),

            "preview_video": forms.URLInput(
                attrs={
                    "placeholder": "https://youtube.com/...",
                }
            ),

            # =====================================
            # Course Information
            # =====================================

            "category": forms.Select(),

            "level": forms.Select(),

            "language": forms.Select(),

            "duration": forms.TextInput(
                attrs={
                    "placeholder": "Example: 20 Hours",
                }
            ),

            # =====================================
            # Pricing
            # =====================================

            "price": forms.NumberInput(
                attrs={
                    "step": "0.01",
                    "min": "0",
                    "placeholder": "Original Price",
                }
            ),

            "discount_price": forms.NumberInput(
                attrs={
                    "step": "0.01",
                    "min": "0",
                    "placeholder": "Discount Price",
                }
            ),

            # =====================================
            # SEO
            # =====================================

            "meta_title": forms.TextInput(
                attrs={
                    "placeholder": "SEO Meta Title",
                }
            ),

            "meta_description": forms.Textarea(
                attrs={
                    "rows": 3,
                    "placeholder": "SEO Meta Description...",
                }
            ),

            # =====================================
            # Status
            # =====================================

            "is_featured": forms.CheckboxInput(),

            "is_published": forms.CheckboxInput(),

            "is_active": forms.CheckboxInput(),

        }
                    # =====================================
    # Validation
    # =====================================

    def clean_title(self):

        title = self.cleaned_data.get("title")

        if not title:
            return title

        queryset = Course.objects.filter(
            title__iexact=title
        )

        if self.instance.pk:
            queryset = queryset.exclude(
                pk=self.instance.pk
            )

        if queryset.exists():

            raise forms.ValidationError(
                "A course with this title already exists."
            )

        return title


    # =====================================

    def clean_slug(self):

        slug = (self.cleaned_data.get("slug") or "").strip()

        title = self.cleaned_data.get("title")

        if not slug and title:

            slug = generate_unique_slug(Course, title, instance=self.instance)

        queryset = Course.objects.filter(
            slug=slug
        )

        if self.instance.pk:
            queryset = queryset.exclude(
                pk=self.instance.pk
            )

        if queryset.exists():

            raise forms.ValidationError(
                "This slug already exists. Please choose another one."
            )

        return slug


    # =====================================

    def clean_discount_price(self):

        price = self.cleaned_data.get("price")

        discount = self.cleaned_data.get("discount_price")

        if discount is None:
            return discount

        if discount < 0:

            raise forms.ValidationError(
                "Discount price cannot be negative."
            )

        if price is not None and discount > price:

            raise forms.ValidationError(
                "Discount price cannot be greater than original price."
            )

        return discount
        # =====================================
    # Meta Title Validation
    # =====================================

    def clean_meta_title(self):

        meta_title = self.cleaned_data.get("meta_title")

        if meta_title:

            meta_title = meta_title.strip()

            if len(meta_title) > 60:

                raise forms.ValidationError(
                    "Meta title should not exceed 60 characters."
                )

        return meta_title


    # =====================================
    # Meta Description Validation
    # =====================================

    def clean_meta_description(self):

        meta_description = self.cleaned_data.get("meta_description")

        if meta_description:

            meta_description = meta_description.strip()

            if len(meta_description) > 160:

                raise forms.ValidationError(
                    "Meta description should not exceed 160 characters."
                )

        return meta_description


    # =====================================
    # Preview Video Validation
    # =====================================

    def clean_preview_video(self):

        preview_video = self.cleaned_data.get("preview_video")

        if preview_video:

            preview_video = preview_video.strip()

            allowed_domains = [

                "youtube.com",
                "youtu.be",
                "vimeo.com",

            ]

            if not any(

                domain in preview_video.lower()

                for domain in allowed_domains

            ):

                raise forms.ValidationError(

                    "Only YouTube or Vimeo video links are allowed."

                )

        return preview_video


    # =====================================
    # Duration Validation
    # =====================================

    def clean_duration(self):

        duration = self.cleaned_data.get("duration")

        if duration:

            duration = duration.strip()

            if len(duration) < 3:

                raise forms.ValidationError(

                    "Please enter a valid course duration."

                )

        return duration
        # =====================================
    # Save Method
    # =====================================

    def save(self, commit=True):

        course = super().save(commit=False)

        # ---------------------------------
        # Auto Assign Teacher
        # ---------------------------------

        if (
            self.user
            and self.user.role == "TEACHER"
        ):
            course.teacher = self.user

        # ---------------------------------
        # Auto Generate Slug
        # ---------------------------------

        if not course.slug:

            course.slug = generate_unique_slug(Course, course.title, instance=course)

        # ---------------------------------
        # Auto SEO Title
        # ---------------------------------

        if not course.meta_title:

            course.meta_title = course.title

        # ---------------------------------
        # Auto SEO Description
        # ---------------------------------

        if not course.meta_description:

            if course.short_description:

                course.meta_description = (
                    course.short_description[:160]
                )

            else:

                course.meta_description = (
                    course.description[:160]
                )

        # ---------------------------------
        # Clean White Spaces
        # ---------------------------------

        if course.title:
            course.title = course.title.strip()

        if course.short_description:
            course.short_description = (
                course.short_description.strip()
            )

        if course.description:
            course.description = (
                course.description.strip()
            )

        if course.duration:
            course.duration = (
                course.duration.strip()
            )

        # ---------------------------------
        # Save
        # ---------------------------------

        if commit:

            course.save()

            self.save_m2m()

        return course
    # ==========================================================
# COURSE SECTION FORM
# ==========================================================

class CourseSectionForm(forms.ModelForm):

    class Meta:

        model = CourseSection

        fields = [
            "title",
            "order",
        ]

        widgets = {

            "title": forms.TextInput(
                attrs={
                    "class": "form-control",
                    "placeholder": "Section Title",
                }
            ),

            "order": forms.NumberInput(
                attrs={
                    "class": "form-control",
                    "min": 1,
                }
            ),

        }


# ==========================================================
# LESSON FORM
# ==========================================================

class LessonForm(forms.ModelForm):

    class Meta:

        model = Lesson

        fields = [

            "section",
            "title",
            "description",
            "video_url",
            "video_file",
            "lesson_file",
            "duration",
            "order",
            "is_preview",
            "is_free",
            "is_published",

        ]

        widgets = {

            "section": forms.Select(
                attrs={
                    "class": "form-select",
                }
            ),

            "title": forms.TextInput(
                attrs={
                    "class": "form-control",
                    "placeholder": "Lesson Title",
                }
            ),

            "description": forms.Textarea(
                attrs={
                    "class": "form-control",
                    "rows": 5,
                    "placeholder": "Lesson Description",
                }
            ),

            "video_url": forms.URLInput(
                attrs={
                    "class": "form-control",
                    "placeholder": "https://youtube.com/...",
                }
            ),

            "video_file": forms.ClearableFileInput(
                attrs={
                    "class": "form-control",
                }
            ),

            "lesson_file": forms.ClearableFileInput(
                attrs={
                    "class": "form-control",
                }
            ),

            "duration": forms.TextInput(
                attrs={
                    "class": "form-control",
                    "placeholder": "Example: 15 Minutes",
                }
            ),

            "order": forms.NumberInput(
                attrs={
                    "class": "form-control",
                    "min": 1,
                }
            ),

            "is_preview": forms.CheckboxInput(
                attrs={
                    "class": "form-check-input",
                }
            ),

            "is_free": forms.CheckboxInput(
                attrs={
                    "class": "form-check-input",
                }
            ),

            "is_published": forms.CheckboxInput(
                attrs={
                    "class": "form-check-input",
                }
            ),

        }
class AttachmentForm(forms.ModelForm):

    class Meta:

        model = Attachment

        fields = [

            "lesson",
            "title",
            "file",

        ]

        widgets = {

            "lesson": forms.Select(
                attrs={
                    "class": "form-select",
                }
            ),

            "title": forms.TextInput(
                attrs={
                    "class": "form-control",
                    "placeholder": "Attachment Title",
                }
            ),

            "file": forms.ClearableFileInput(
                attrs={
                    "class": "form-control",
                }
            ),

        }


# ==========================================================
# LESSON PROGRESS FORM
# ==========================================================

class LessonProgressForm(forms.ModelForm):

    class Meta:

        model = LessonProgress

        fields = [

            "is_completed",

        ]

        widgets = {

            "is_completed": forms.CheckboxInput(
                attrs={
                    "class": "form-check-input",
                }
            ),

        }

        labels = {

            "is_completed": "Lesson Completed",

        }

        help_texts = {

            "is_completed": "Mark this lesson as completed.",

        }


# ==========================================================
# PAYMENT FORM
# ==========================================================

class PaymentForm(forms.ModelForm):

    """
    Student submits proof of a mobile-wallet transfer.

    Validation:
    - method / sender number / TrxID required
    - TrxID must be unique for the selected method
    - optional screenshot (image only)
    """

    class Meta:

        model = Payment

        fields = [

            "method",
            "sender_number",
            "trx_id",
            "screenshot",

        ]

        widgets = {

            "method": forms.Select(
                attrs={
                    "class": "form-select",
                },
            ),

            "sender_number": forms.TextInput(
                attrs={
                    "class": "form-control",
                    "placeholder": "e.g. 01712345678",
                },
            ),

            "trx_id": forms.TextInput(
                attrs={
                    "class": "form-control",
                    "placeholder": "e.g. 9H7B2K5QX1",
                },
            ),

            "screenshot": forms.ClearableFileInput(
                attrs={
                    "class": "form-control",
                    "accept": "image/*",
                },
            ),

        }

    def clean_trx_id(self):

        trx_id = (self.cleaned_data.get("trx_id") or "").strip()

        method = self.cleaned_data.get("method") or "BKASH"

        if not trx_id:

            raise forms.ValidationError(
                "Transaction ID is required."
            )

        if len(trx_id) < 4:

            raise forms.ValidationError(
                "Please enter a valid transaction ID."
            )

        queryset = Payment.objects.filter(
            method=method,
            trx_id__iexact=trx_id,
        )

        if self.instance.pk:

            queryset = queryset.exclude(pk=self.instance.pk)

        if queryset.exists():

            raise forms.ValidationError(
                "This transaction ID has already been submitted."
            )

        return trx_id

    def clean_sender_number(self):

        sender = (self.cleaned_data.get("sender_number") or "").strip()

        digits = "".join(ch for ch in sender if ch.isdigit())

        if len(digits) < 10:

            raise forms.ValidationError(
                "Please enter a valid wallet / mobile number."
            )

        return sender


# ==========================================================
# COURSE & TEACHER REVIEW FORM
# ==========================================================

class CourseReviewForm(forms.ModelForm):
    """
    Form for students to evaluate a course and its teacher.
    """

    class Meta:
        model = CourseReview
        fields = [
            "teacher_rating",
            "teaching_quality",
            "course_rating",
            "comment",
        ]
        labels = {
            "teacher_rating": "Teacher Evaluation (শিক্ষক মূল্যায়ণ)",
            "teaching_quality": "Teaching Clarity & Explanation (বোঝানোর মান)",
            "course_rating": "Overall Course Rating (কোর্স রেটিং)",
            "comment": "Your Feedback / Review (আপনার মতামত)",
        }
        widgets = {
            "teacher_rating": forms.Select(attrs={"class": "form-select"}),
            "teaching_quality": forms.Select(attrs={"class": "form-select"}),
            "course_rating": forms.Select(attrs={"class": "form-select"}),
            "comment": forms.Textarea(
                attrs={
                    "class": "form-control",
                    "rows": 3,
                    "placeholder": "শিক্ষকের পড়ানোর ধরন এবং কোর্সটি সম্পর্কে আপনার মতামত লিখুন...",
                }
            ),
        }


# ==========================================================
# CURRICULUM LESSON FORM (SCOPED TO A COURSE)
# ==========================================================

class CourseLessonForm(forms.ModelForm):
    """
    Create/Edit a YouTube lesson inside a specific course.
    """

    def __init__(self, *args, course=None, **kwargs):
        super().__init__(*args, **kwargs)
        if course is not None:
            self.fields["section"].queryset = CourseSection.objects.filter(course=course).order_by("order")

    class Meta:
        model = Lesson
        fields = [
            "section",
            "title",
            "description",
            "video_url",
            "lesson_file",
            "duration",
            "order",
            "is_preview",
            "is_free",
            "is_published",
        ]
        labels = {
            "section": "Section / Module",
            "title": "Lesson Title (ক্লাসের শিরোনাম)",
            "description": "Lesson Description",
            "video_url": "YouTube Video Link",
            "lesson_file": "Lecture Sheet / PDF (Optional)",
            "duration": "Duration (e.g. 12:30)",
            "order": "Order",
            "is_preview": "Free Preview (ফ্রি প্রিভিউ)",
            "is_free": "Free Lesson",
            "is_published": "Published",
        }
        widgets = {
            "section": forms.Select(attrs={"class": "form-select"}),
            "title": forms.TextInput(attrs={"class": "form-control", "placeholder": "e.g. Lecture 1: Introduction"}),
            "description": forms.Textarea(attrs={"class": "form-control", "rows": 3, "placeholder": "What students will learn in this video..."}),
            "video_url": forms.URLInput(attrs={"class": "form-control", "placeholder": "https://www.youtube.com/watch?v=..."}),
            "lesson_file": forms.ClearableFileInput(attrs={"class": "form-control"}),
            "duration": forms.TextInput(attrs={"class": "form-control", "placeholder": "15:00"}),
            "order": forms.NumberInput(attrs={"class": "form-control", "min": 1}),
            "is_preview": forms.CheckboxInput(attrs={"class": "form-check-input"}),
            "is_free": forms.CheckboxInput(attrs={"class": "form-check-input"}),
            "is_published": forms.CheckboxInput(attrs={"class": "form-check-input"}),
        }

    def clean_video_url(self):
        video_url = (self.cleaned_data.get("video_url") or "").strip()
        if video_url:
            allowed_domains = ("youtube.com", "youtu.be", "vimeo.com")
            if not any(d in video_url.lower() for d in allowed_domains):
                raise forms.ValidationError(
                    "Please enter a valid YouTube (youtube.com / youtu.be) or Vimeo link."
                )
        return video_url


# ==========================================================
# MCQ QUESTION FORM (FOR TEACHERS & ADMINS)
# ==========================================================

class MCQQuestionForm(forms.ModelForm):
    """
    Create or edit a bilingual MCQ question inside a course chapter.
    """

    class Meta:
        model = MCQQuestion
        fields = [
            "order",
            "question_bn",
            "question_en",
            "option_a_bn",
            "option_a_en",
            "option_b_bn",
            "option_b_en",
            "option_c_bn",
            "option_c_en",
            "option_d_bn",
            "option_d_en",
            "correct_option",
            "explanation_bn",
            "explanation_en",
            "is_active",
        ]
        widgets = {
            "order": forms.NumberInput(attrs={"class": "form-control", "min": 1}),
            "question_bn": forms.Textarea(attrs={"class": "form-control", "rows": 2, "placeholder": "বাংলায় প্রশ্ন লিখুন..."}),
            "question_en": forms.Textarea(attrs={"class": "form-control", "rows": 2, "placeholder": "Question in English (optional)..."}),
            "option_a_bn": forms.TextInput(attrs={"class": "form-control", "placeholder": "অপশন ক (বাংলা)"}),
            "option_a_en": forms.TextInput(attrs={"class": "form-control", "placeholder": "Option A (English)"}),
            "option_b_bn": forms.TextInput(attrs={"class": "form-control", "placeholder": "অপশন খ (বাংলা)"}),
            "option_b_en": forms.TextInput(attrs={"class": "form-control", "placeholder": "Option B (English)"}),
            "option_c_bn": forms.TextInput(attrs={"class": "form-control", "placeholder": "অপশন গ (বাংলা)"}),
            "option_c_en": forms.TextInput(attrs={"class": "form-control", "placeholder": "Option C (English)"}),
            "option_d_bn": forms.TextInput(attrs={"class": "form-control", "placeholder": "অপশন ঘ (বাংলা)"}),
            "option_d_en": forms.TextInput(attrs={"class": "form-control", "placeholder": "Option D (English)"}),
            "correct_option": forms.Select(attrs={"class": "form-select"}),
            "explanation_bn": forms.Textarea(attrs={"class": "form-control", "rows": 2, "placeholder": "সঠিক উত্তরের ব্যাখ্যা (বাংলা)..."}),
            "explanation_en": forms.Textarea(attrs={"class": "form-control", "rows": 2, "placeholder": "Explanation (English)..."}),
            "is_active": forms.CheckboxInput(attrs={"class": "form-check-input"}),
        }


# ==========================================================
# MULTI-WRITER LIBRARY BOOK UPLOAD FORM
# ==========================================================

class LibraryBookForm(forms.ModelForm):
    """
    Upload or edit a writer's HSC ICT textbook (supports both Bangla & English PDFs).
    """

    class Meta:
        model = LibraryBook
        fields = [
            "title_bn",
            "title_en",
            "author_bn",
            "author_en",
            "publisher_bn",
            "publisher_en",
            "edition",
            "language_version",
            "description_bn",
            "description_en",
            "cover_image",
            "pdf_file_bn",
            "pdf_file_en",
            "display_order",
            "is_featured",
            "is_published",
        ]
        labels = {
            "title_bn": "বইয়ের নাম (বাংলা) *",
            "title_en": "Book Title (English)",
            "author_bn": "লেখকের নাম (বাংলা) *",
            "author_en": "Writer / Author Name (English)",
            "publisher_bn": "প্রকাশনী (বাংলা)",
            "publisher_en": "Publisher (English)",
            "edition": "সংস্করণ / শিক্ষাবর্ষ (Edition)",
            "language_version": "ভার্সন (Language Version)",
            "description_bn": "সংক্ষিপ্ত বিবরণ (বাংলা)",
            "description_en": "Short Description (English)",
            "cover_image": "বইয়ের কভার ছবি (Optional)",
            "pdf_file_bn": "বাংলা ভার্সন PDF ফাইল",
            "pdf_file_en": "English Version PDF File",
            "display_order": "প্রদর্শন ক্রম (Order)",
            "is_featured": "বিশেষ / সেরা বই (Featured)",
            "is_published": "প্রকাশিত (Published)",
        }
        widgets = {
            "title_bn": forms.TextInput(
                attrs={
                    "class": "form-control",
                    "placeholder": "যেমন: তথ্য ও যোগাযোগ প্রযুক্তি (একাদশ-দ্বাদশ শ্রেণি)",
                }
            ),
            "title_en": forms.TextInput(
                attrs={
                    "class": "form-control",
                    "placeholder": "e.g. Information and Communication Technology (HSC)",
                }
            ),
            "author_bn": forms.TextInput(
                attrs={
                    "class": "form-control",
                    "placeholder": "যেমন: প্রকৌশলী মুজিবুর রহমান / মাহবুবুর রহমান",
                }
            ),
            "author_en": forms.TextInput(
                attrs={
                    "class": "form-control",
                    "placeholder": "e.g. Engr. Mujibur Rahman / Mahbubur Rahman",
                }
            ),
            "publisher_bn": forms.TextInput(
                attrs={
                    "class": "form-control",
                    "placeholder": "যেমন: সিস্টেক পাবলিকেশনস",
                }
            ),
            "publisher_en": forms.TextInput(
                attrs={
                    "class": "form-control",
                    "placeholder": "e.g. Systech Publications",
                }
            ),
            "edition": forms.TextInput(
                attrs={
                    "class": "form-control",
                    "placeholder": "2026-2027",
                }
            ),
            "language_version": forms.Select(attrs={"class": "form-select"}),
            "description_bn": forms.Textarea(
                attrs={
                    "class": "form-control",
                    "rows": 2,
                    "placeholder": "বইটির বিশেষত্ব বা সংক্ষিপ্ত বিবরণ লিখুন...",
                }
            ),
            "description_en": forms.Textarea(
                attrs={
                    "class": "form-control",
                    "rows": 2,
                    "placeholder": "Brief description in English (optional)...",
                }
            ),
            "cover_image": forms.ClearableFileInput(
                attrs={
                    "class": "form-control",
                    "accept": "image/*",
                }
            ),
            "pdf_file_bn": forms.ClearableFileInput(
                attrs={
                    "class": "form-control",
                    "accept": ".pdf,application/pdf",
                }
            ),
            "pdf_file_en": forms.ClearableFileInput(
                attrs={
                    "class": "form-control",
                    "accept": ".pdf,application/pdf",
                }
            ),
            "display_order": forms.NumberInput(
                attrs={
                    "class": "form-control",
                    "min": 1,
                }
            ),
            "is_featured": forms.CheckboxInput(attrs={"class": "form-check-input"}),
            "is_published": forms.CheckboxInput(attrs={"class": "form-check-input"}),
        }

    def _validate_pdf(self, field_name):
        uploaded = self.cleaned_data.get(field_name)
        if uploaded and hasattr(uploaded, "name"):
            name = uploaded.name.lower()
            if not name.endswith(".pdf"):
                raise forms.ValidationError("শুধুমাত্র PDF ফাইল (.pdf) আপলোড করা যাবে।")
            max_bytes = 250 * 1024 * 1024
            if getattr(uploaded, "size", 0) > max_bytes:
                raise forms.ValidationError("PDF ফাইলটি সর্বোচ্চ 250 MB হতে পারবে।")
        return uploaded

    def clean_pdf_file_bn(self):
        return self._validate_pdf("pdf_file_bn")

    def clean_pdf_file_en(self):
        return self._validate_pdf("pdf_file_en")
