import tempfile


from django.test import TestCase


from django.test import override_settings


from django.urls import reverse


from . import certificates as certificate_service


from .models import (
    Course,
    Enrollment,
    Payment,
)


from .payments import (
    approve_payment,
    reject_payment,
)


from accounts.models import CustomUser


# ==========================================================
# MODEL TESTS
# ==========================================================

@override_settings(MEDIA_ROOT=tempfile.mkdtemp(prefix="lpbd_test_media_"))
class EnrollmentCompletionTests(TestCase):

    """
    Enrollment completion / certificate seeding behaviour.
    """

    def setUp(self):

        self.teacher = CustomUser.objects.create_user(
            username="teacher1",
            password="testpass123",
            role="TEACHER",
        )

        self.student = CustomUser.objects.create_user(
            username="student1",
            password="testpass123",
            role="STUDENT",
        )

        self.course = Course.objects.create(
            title="Basic Python Course",
            slug="basic-python-course",
            description="Test description",
            teacher=self.teacher,
            price=0,
            is_published=True,
            is_active=True,
        )

        self.enrollment = Enrollment.objects.create(
            student=self.student,
            course=self.course,
        )

    def test_completion_sets_status_and_time(self):

        self.enrollment.progress = 100

        self.enrollment.save()

        self.enrollment.refresh_from_db()

        self.assertEqual(
            self.enrollment.status,
            "COMPLETED",
        )

        self.assertIsNotNone(
            self.enrollment.completed_at,
        )

    def test_issue_certificate_idempotent(self):

        self.enrollment.progress = 100

        self.enrollment.save()

        issued_first = self.enrollment.issue_certificate()

        issued_second = self.enrollment.issue_certificate()

        self.assertTrue(issued_first)

        self.assertFalse(issued_second)

        self.assertTrue(self.enrollment.certificate_number.startswith("LPBD-"))

        self.assertTrue(self.enrollment.certificate_file)

    def test_issue_certificate_rejected_for_active(self):

        with self.assertRaises(ValueError):

            self.enrollment.issue_certificate()

    def test_certificate_number_unique(self):

        numbers = set()

        for _ in range(5):

            number = certificate_service._certificate_number(self.enrollment)

            self.assertNotIn(
                number,
                numbers,
            )

            numbers.add(number)


# ==========================================================
# VIEW TESTS
# ==========================================================

@override_settings(MEDIA_ROOT=tempfile.mkdtemp(prefix="lpbd_test_media_"))
class CertificateViewTests(TestCase):

    def setUp(self):

        self.teacher = CustomUser.objects.create_user(
            username="teacher1",
            password="testpass123",
            role="TEACHER",
        )

        self.student = CustomUser.objects.create_user(
            username="student1",
            password="testpass123",
            role="STUDENT",
        )

        self.other = CustomUser.objects.create_user(
            username="student2",
            password="testpass123",
            role="STUDENT",
        )

        self.course = Course.objects.create(
            title="Basic Python Course",
            slug="basic-python-course",
            description="Test description",
            teacher=self.teacher,
            price=0,
            is_published=True,
            is_active=True,
        )

        self.enrollment = Enrollment.objects.create(
            student=self.student,
            course=self.course,
            progress=100,
        )

    def _completed(self):

        self.enrollment.refresh_from_db()

        return self.enrollment

    def test_download_generates_pdf_once(self):

        self.client.login(
            username="student1",
            password="testpass123",
        )

        url = reverse(
            "courses:download_certificate",
            kwargs={"pk": self.enrollment.pk},
        )

        response = self.client.get(url)

        self.assertEqual(
            response.status_code,
            200,
        )

        self.assertEqual(
            response["Content-Type"],
            "application/pdf",
        )

        self.assertTrue(
            response.streaming
            or response.getvalue()
            or hasattr(response, "file_wrapper"),
        )

        self._completed()

        self.assertTrue(
            self.enrollment.certificate_issued,
        )

    def test_download_forbidden_for_other_students(self):

        self.client.login(
            username="student2",
            password="testpass123",
        )

        url = reverse(
            "courses:download_certificate",
            kwargs={"pk": self.enrollment.pk},
        )

        response = self.client.get(url)

        self.assertEqual(
            response.status_code,
            404,
        )

    def test_download_redirects_when_not_completed(self):

        self.enrollment.progress = 10

        self.enrollment.status = "ACTIVE"

        self.enrollment.save()

        self.client.login(
            username="student1",
            password="testpass123",
        )

        url = reverse(
            "courses:download_certificate",
            kwargs={"pk": self.enrollment.pk},
        )

        response = self.client.get(url)

        self.assertEqual(
            response.status_code,
            302,
        )

    def test_certificates_page_requires_login(self):

        url = reverse(
            "courses:my_certificates",
        )

        response = self.client.get(url)

        self.assertEqual(
            response.status_code,
            302,
        )

    def test_certificates_page_lists_completed(self):

        self.client.login(
            username="student1",
            password="testpass123",
        )

        url = reverse(
            "courses:my_certificates",
        )

        response = self.client.get(url)

        self.assertEqual(
            response.status_code,
            200,
        )

        self.assertContains(
            response,
            self.course.title,
        )

    def test_verify_page_public_and_valid(self):

        self._completed()

        self.enrollment.issue_certificate()

        url = reverse(
            "courses:verify_certificate_detail",
            kwargs={
                "certificate_number": self.enrollment.certificate_number,
            },
        )

        response = self.client.get(url)

        self.assertEqual(
            response.status_code,
            200,
        )

        self.assertContains(
            response,
            "Valid Certificate",
        )

    def test_verify_page_invalid_number(self):

        url = reverse(
            "courses:verify_certificate_detail",
            kwargs={"certificate_number": "LPBD-0000-0000-2000-FALSE0"},
        )

        response = self.client.get(url)

        self.assertEqual(
            response.status_code,
            200,
        )

        self.assertContains(
            response,
            "not found",
        )


# ==========================================================
# PAYMENT FLOW TESTS
# ==========================================================

class PaymentFlowTests(TestCase):

    def setUp(self):

        self.teacher = CustomUser.objects.create_user(
            username="teacher1",
            password="testpass123",
            role="TEACHER",
        )

        self.student = CustomUser.objects.create_user(
            username="student1",
            password="testpass123",
            role="STUDENT",
        )

        self.paid_course = Course.objects.create(
            title="Advanced Python Course",
            slug="advanced-python-course",
            description="Paid course",
            teacher=self.teacher,
            price=500,
            is_published=True,
            is_active=True,
        )

        self.free_course = Course.objects.create(
            title="Free Python Course",
            slug="free-python-course",
            description="Free course",
            teacher=self.teacher,
            price=0,
            is_published=True,
            is_active=True,
        )

        self.client.login(
            username="student1",
            password="testpass123",
        )

    # ------------------------------------------------------
    # Guard: paid courses cannot be enrolled for free
    # ------------------------------------------------------

    def test_paid_course_enroll_redirects_to_checkout(self):

        url = reverse(
            "courses:enroll_course",
            kwargs={"slug": self.paid_course.slug},
        )

        response = self.client.post(url)

        self.assertEqual(response.status_code, 302)

        self.assertIn(
            reverse(
                "courses:checkout",
                kwargs={"slug": self.paid_course.slug},
            ),
            response["Location"],
        )

        self.assertFalse(
            Enrollment.objects.filter(student=self.student).exists(),
        )

    def test_free_course_enroll_still_works(self):

        url = reverse(
            "courses:enroll_course",
            kwargs={"slug": self.free_course.slug},
        )

        response = self.client.post(url)

        self.assertEqual(response.status_code, 302)

        self.assertTrue(
            Enrollment.objects.filter(
                student=self.student,
                course=self.free_course,
            ).exists(),
        )

    # ------------------------------------------------------
    # Checkout
    # ------------------------------------------------------

    def test_checkout_page_renders(self):

        url = reverse(
            "courses:checkout",
            kwargs={"slug": self.paid_course.slug},
        )

        response = self.client.get(url)

        self.assertEqual(response.status_code, 200)

        self.assertContains(response, "Order Summary")

        self.assertContains(response, "৳ 500")

    def test_checkout_free_course_redirects_to_detail(self):

        url = reverse(
            "courses:checkout",
            kwargs={"slug": self.free_course.slug},
        )

        response = self.client.get(url)

        self.assertEqual(response.status_code, 302)

    def test_checkout_creates_pending_payment(self):

        url = reverse(
            "courses:checkout",
            kwargs={"slug": self.paid_course.slug},
        )

        response = self.client.post(
            url,
            {
                "method": "BKASH",
                "sender_number": "01712345678",
                "trx_id": "9H7B2K5QX1",
            },
        )

        self.assertEqual(response.status_code, 302)

        payment = Payment.objects.get(student=self.student)

        self.assertEqual(payment.status, "PENDING")

        self.assertEqual(payment.amount, self.paid_course.final_price)

        self.assertEqual(payment.method, "BKASH")

        # No access before approval
        self.assertFalse(
            Enrollment.objects.filter(student=self.student).exists(),
        )

    def test_duplicate_trx_rejected(self):

        Payment.objects.create(
            student=self.student,
            course=self.paid_course,
            amount=500,
            method="BKASH",
            sender_number="01712345678",
            trx_id="DUPLICATE1",
        )

        url = reverse(
            "courses:checkout",
            kwargs={"slug": self.paid_course.slug},
        )

        response = self.client.post(
            url,
            {
                "method": "BKASH",
                "sender_number": "01712345678",
                "trx_id": "DUPLICATE1",
            },
        )

        self.assertEqual(response.status_code, 200)

        self.assertEqual(
            Payment.objects.count(),
            1,
        )

    # ------------------------------------------------------
    # Approval / rejection service
    # ------------------------------------------------------

    def _payment(self):

        return Payment.objects.create(
            student=self.student,
            course=self.paid_course,
            amount=500,
            method="BKASH",
            sender_number="01712345678",
            trx_id="APPROVEME1",
        )

    def test_approval_grants_paid_access(self):

        payment = self._payment()

        changed = approve_payment(payment, reviewer=self.teacher)

        self.assertTrue(changed)

        payment.refresh_from_db()

        self.assertEqual(payment.status, "PAID")

        self.assertIsNotNone(payment.enrollment)

        enrollment = payment.enrollment

        self.assertEqual(enrollment.payment_status, "PAID")

        self.assertEqual(enrollment.status, "ACTIVE")

        # Public student counter incremented exactly once
        self.paid_course.refresh_from_db()

        self.assertEqual(self.paid_course.total_students, 1)

        # Approval is idempotent
        self.assertFalse(
            approve_payment(payment, reviewer=self.teacher),
        )

        self.paid_course.refresh_from_db()

        self.assertEqual(self.paid_course.total_students, 1)

    def test_rejection_grants_nothing(self):

        payment = self._payment()

        changed = reject_payment(payment, reviewer=self.teacher)

        self.assertTrue(changed)

        payment.refresh_from_db()

        self.assertEqual(payment.status, "REJECTED")

        self.assertIsNone(payment.enrollment)

        self.assertFalse(
            Enrollment.objects.filter(student=self.student).exists(),
        )

    # ------------------------------------------------------
    # History page
    # ------------------------------------------------------

    def test_payment_history_lists_payments(self):

        payment = self._payment()

        url = reverse("courses:payment_history")

        response = self.client.get(url)

        self.assertEqual(response.status_code, 200)

        self.assertContains(response, payment.trx_id)

    def test_payment_history_requires_login(self):

        self.client.logout()

        url = reverse("courses:payment_history")

        response = self.client.get(url)

        self.assertEqual(response.status_code, 302)


# ==========================================================
# YOUTUBE EMBED, PROGRESS -> CERTIFICATE, REVIEWS & ADMIN TESTS
# ==========================================================

from .models import CourseReview, CourseSection, Lesson
from .utils import extract_youtube_id, get_embed_video_url


@override_settings(MEDIA_ROOT=tempfile.mkdtemp(prefix="lpbd_test_media_e2e_"))
class LearningPlatformEndToEndTests(TestCase):

    def setUp(self):
        self.admin = CustomUser.objects.create_superuser(
            username="admin_e2e",
            email="admin@example.com",
            password="testpass123",
            role="ADMIN",
        )
        self.teacher = CustomUser.objects.create_user(
            username="teacher_e2e",
            email="teacher@example.com",
            password="testpass123",
            role="TEACHER",
            first_name="Anisul",
            last_name="Islam",
        )
        self.student = CustomUser.objects.create_user(
            username="student_e2e",
            email="student@example.com",
            password="testpass123",
            role="STUDENT",
            first_name="Rahim",
            last_name="Uddin",
        )
        self.course = Course.objects.create(
            title="HSC ICT Complete Playlist",
            slug="hsc-ict-complete-playlist",
            description="Full YouTube embedded course",
            teacher=self.teacher,
            price=500,
            is_published=True,
            is_active=True,
        )
        self.section = CourseSection.objects.create(
            course=self.course,
            title="Chapter 1: Number Systems",
            order=1,
        )
        self.yt_playlist_url = (
            "https://www.youtube.com/watch?v=61aazcX7fiA"
            "&list=PLgH5QX0i9K3rc4ZDQh0Rae_7s0CQxpT68&index=1"
        )
        self.lesson1 = Lesson.objects.create(
            section=self.section,
            title="Lecture 1: Intro",
            video_url=self.yt_playlist_url,
            duration="12:30",
            order=1,
            is_preview=True,
            is_published=True,
        )
        self.lesson2 = Lesson.objects.create(
            section=self.section,
            title="Lecture 2: Deep Dive",
            video_url="https://youtu.be/dQw4w9WgXcQ",
            duration="15:00",
            order=2,
            is_preview=False,
            is_published=True,
        )

    def test_youtube_url_parser_handles_playlist_and_short_urls(self):
        self.assertEqual(extract_youtube_id(self.yt_playlist_url), "61aazcX7fiA")
        self.assertEqual(extract_youtube_id("https://youtu.be/61aazcX7fiA?si=abc"), "61aazcX7fiA")
        self.assertEqual(extract_youtube_id("https://www.youtube.com/shorts/61aazcX7fiA"), "61aazcX7fiA")
        embed_url = get_embed_video_url(self.yt_playlist_url)
        self.assertIn("https://www.youtube.com/embed/61aazcX7fiA", embed_url)
        self.assertIn("fs=1", embed_url)
        self.assertIn("playsinline=1", embed_url)

    def test_lesson_player_iframe_fills_container_and_allows_fullscreen(self):
        Enrollment.objects.create(
            student=self.student,
            course=self.course,
            payment_status="PAID",
            status="ACTIVE",
        )
        self.client.login(username="student_e2e", password="testpass123")
        resp = self.client.get(reverse("courses:lesson_player", kwargs={"lesson_id": self.lesson1.id}))
        self.assertEqual(resp.status_code, 200)
        self.assertNotContains(resp, 'id="ytPlayerContainer"')
        self.assertContains(resp, 'id="ytIframe"')
        self.assertContains(resp, 'width="100%"')
        self.assertContains(resp, 'height="100%"')
        self.assertContains(resp, 'web-share; fullscreen"')
        self.assertContains(resp, 'id="fullscreenBtn"')
        self.assertContains(resp, 'id="theaterModeBtn"')

    def test_full_paid_flow_nagad_to_youtube_to_certificate_and_teacher_review(self):
        # 1. Student submits Nagad payment
        self.client.login(username="student_e2e", password="testpass123")
        resp = self.client.post(
            reverse("courses:checkout", kwargs={"slug": self.course.slug}),
            {"method": "NAGAD", "sender_number": "01812345678", "trx_id": "NAGAD998877"},
        )
        self.assertEqual(resp.status_code, 302)
        payment = Payment.objects.get(trx_id="NAGAD998877")
        self.assertEqual(payment.status, "PENDING")

        # 2. Locked paid lesson redirects student before approval
        locked = self.client.get(reverse("courses:lesson_player", kwargs={"lesson_id": self.lesson2.id}))
        self.assertEqual(locked.status_code, 302)

        # 3. Admin approves Nagad payment from web UI
        self.client.login(username="admin_e2e", password="testpass123")
        approve_resp = self.client.post(
            reverse("courses:admin_payment_action", kwargs={"pk": payment.pk}),
            {"action": "approve"},
        )
        self.assertEqual(approve_resp.status_code, 302)
        payment.refresh_from_db()
        self.assertEqual(payment.status, "PAID")

        # 4. Student opens lesson 1 and sees clean YouTube embed iframe
        self.client.login(username="student_e2e", password="testpass123")
        player1 = self.client.get(reverse("courses:lesson_player", kwargs={"lesson_id": self.lesson1.id}))
        self.assertEqual(player1.status_code, 200)
        self.assertContains(player1, "https://www.youtube.com/embed/61aazcX7fiA")

        # 5. Student completes lesson 1 (50%) and lesson 2 (100% -> auto certificate!)
        r1 = self.client.post(
            reverse("courses:complete_lesson", kwargs={"lesson_id": self.lesson1.id}),
            {"mode": "complete"},
            HTTP_X_REQUESTED_WITH="XMLHttpRequest",
        )
        self.assertEqual(r1.status_code, 200)
        self.assertEqual(r1.json()["progress"], 50)
        self.assertFalse(r1.json()["course_completed"])

        r2 = self.client.post(
            reverse("courses:complete_lesson", kwargs={"lesson_id": self.lesson2.id}),
            {"mode": "complete"},
            HTTP_X_REQUESTED_WITH="XMLHttpRequest",
        )
        self.assertEqual(r2.status_code, 200)
        data = r2.json()
        self.assertEqual(data["progress"], 100)
        self.assertTrue(data["course_completed"])
        self.assertTrue(data["certificate_issued"])
        self.assertTrue(data["certificate_number"].startswith("LPBD-"))

        # 6. Completed student can still re-watch paid lessons & view printable certificate
        rewatch = self.client.get(reverse("courses:lesson_player", kwargs={"lesson_id": self.lesson2.id}))
        self.assertEqual(rewatch.status_code, 200)

        enrollment = Enrollment.objects.get(student=self.student, course=self.course)
        cert_view = self.client.get(reverse("courses:view_certificate", kwargs={"pk": enrollment.pk}))
        self.assertEqual(cert_view.status_code, 200)
        self.assertContains(cert_view, enrollment.certificate_number)

        # 7. Student evaluates the Teacher and Course
        rev_resp = self.client.post(
            reverse("courses:submit_review", kwargs={"slug": self.course.slug}),
            {
                "teacher_rating": 5,
                "teaching_quality": 5,
                "course_rating": 4,
                "comment": "অসাধারণ ক্লাস ছিল, স্যার খুব সুন্দর বোঝান!",
            },
        )
        self.assertEqual(rev_resp.status_code, 302)
        self.course.refresh_from_db()
        self.assertEqual(self.course.total_reviews, 1)
        self.assertEqual(float(self.course.rating), 4.0)
        self.assertTrue(CourseReview.objects.filter(student=self.student, teacher=self.teacher).exists())

    def test_teacher_and_admin_can_manage_curriculum(self):
        # Teacher adds a new YouTube lesson via curriculum builder
        self.client.login(username="teacher_e2e", password="testpass123")
        url = reverse("courses:manage_curriculum", kwargs={"slug": self.course.slug})
        resp = self.client.post(
            url,
            {
                "action": "add_lesson",
                "section": self.section.id,
                "title": "Lecture 3: Practice",
                "video_url": self.yt_playlist_url,
                "duration": "10:00",
                "order": 3,
                "is_published": "on",
            },
        )
        self.assertEqual(resp.status_code, 302)
        self.assertTrue(Lesson.objects.filter(title="Lecture 3: Practice").exists())

        # Admin can also access manage_curriculum and create_course
        self.client.login(username="admin_e2e", password="testpass123")
        self.assertEqual(self.client.get(url).status_code, 200)
        self.assertEqual(self.client.get(reverse("courses:create_course")).status_code, 200)
        self.assertEqual(self.client.get(reverse("courses:admin_users")).status_code, 200)
        self.assertEqual(self.client.get(reverse("courses:admin_payments")).status_code, 200)


# ==========================================================
# BILINGUAL SWITCHER, PDF LIBRARY & 20-MCQ AUTO-GRADING TESTS
# ==========================================================

from django.core.management import call_command
from .models import MCQQuestion, QuizAnswer, QuizAttempt


class BilingualPdfAndMcqTests(TestCase):

    def setUp(self):
        self.teacher = CustomUser.objects.create_user(
            username="ict_teacher",
            password="testpass123",
            role="TEACHER",
        )
        self.student = CustomUser.objects.create_user(
            username="ict_student",
            password="testpass123",
            role="STUDENT",
        )
        self.course = Course.objects.create(
            chapter_number=5,
            title="Chapter 5: Programming Language (Python)",
            title_bn="অধ্যায় ৫: প্রোগ্রামিং ভাষা (পাইথন)",
            slug="test-ch5-python",
            description="Python chapter course",
            teacher=self.teacher,
            price=0,
            is_published=True,
            is_active=True,
        )
        for i in range(1, 21):
            MCQQuestion.objects.create(
                course=self.course,
                order=i,
                question_bn=f"পাইথন প্রশ্ন {i}",
                question_en=f"Python Question {i}",
                option_a_bn="অপশন ক",
                option_a_en="Option A",
                option_b_bn="অপশন খ",
                option_b_en="Option B",
                option_c_bn="অপশন গ",
                option_c_en="Option C",
                option_d_bn="অপশন ঘ",
                option_d_en="Option D",
                correct_option="A",
                explanation_bn="সঠিক উত্তর ক।",
                explanation_en="Correct answer is A.",
                is_active=True,
            )

    def test_language_switcher_toggles_bangla_and_english(self):
        # Default is Bangla
        resp_bn = self.client.get(reverse("home"))
        self.assertEqual(resp_bn.status_code, 200)
        self.assertContains(resp_bn, "অধ্যায়ভিত্তিক কোর্স")

        # Switch to English
        sw_en = self.client.get(reverse("set_language", kwargs={"lang": "en"}) + "?next=/")
        self.assertEqual(sw_en.status_code, 302)
        self.assertEqual(self.client.session["site_lang"], "en")
        resp_en = self.client.get(reverse("home"))
        self.assertContains(resp_en, "Master HSC ICT")
        self.assertContains(resp_en, "Full ICT Book PDF")

        # Switch back to Bangla
        sw_bn = self.client.get(reverse("set_language", kwargs={"lang": "bn"}) + "?next=/")
        self.assertEqual(sw_bn.status_code, 302)
        self.assertEqual(self.client.session["site_lang"], "bn")

    def test_book_library_and_chapter_pdf_pages_render(self):
        lib_resp = self.client.get(reverse("courses:book_library"))
        self.assertEqual(lib_resp.status_code, 200)
        self.assertContains(lib_resp, self.course.title_bn)

        pdf_resp = self.client.get(reverse("courses:course_pdf", kwargs={"slug": self.course.slug}))
        self.assertEqual(pdf_resp.status_code, 200)

    def test_20_mcq_exam_auto_grades_correct_wrong_and_unanswered(self):
        self.client.login(username="ict_student", password="testpass123")
        exam_url = reverse("courses:chapter_mcq_exam", kwargs={"slug": self.course.slug})

        # GET exam renders all 20 questions
        get_resp = self.client.get(exam_url)
        self.assertEqual(get_resp.status_code, 200)
        self.assertEqual(get_resp.context["total_questions"], 20)

        # Answer 14 correctly (A), 4 wrongly (B), leave 2 unanswered
        questions = list(self.course.mcq_questions.order_by("order"))
        payload = {}
        for idx, q in enumerate(questions):
            if idx < 14:
                payload[f"q_{q.id}"] = "A"
            elif idx < 18:
                payload[f"q_{q.id}"] = "B"

        post_resp = self.client.post(exam_url, payload)
        self.assertEqual(post_resp.status_code, 200)
        self.assertEqual(post_resp.context["correct_count"], 14)
        self.assertEqual(post_resp.context["wrong_count"], 4)
        self.assertEqual(post_resp.context["unanswered_count"], 2)
        self.assertEqual(post_resp.context["score_percent"], 70.0)
        self.assertEqual(post_resp.context["grade"], "A")
        self.assertTrue(post_resp.context["passed"])

        attempt = QuizAttempt.objects.get(student=self.student, course=self.course)
        self.assertEqual(attempt.correct_count, 14)
        self.assertEqual(attempt.wrong_count, 4)
        self.assertEqual(attempt.unanswered_count, 2)
        self.assertEqual(QuizAnswer.objects.filter(attempt=attempt).count(), 20)

        # Past attempt detail page is accessible
        detail_resp = self.client.get(reverse("courses:mcq_attempt_detail", kwargs={"pk": attempt.pk}))
        self.assertEqual(detail_resp.status_code, 200)
        self.assertContains(detail_resp, "70%")

    def test_teacher_can_manage_mcqs_and_seed_command_creates_120_mcqs(self):
        self.client.login(username="ict_teacher", password="testpass123")
        manage_url = reverse("courses:manage_mcqs", kwargs={"slug": self.course.slug})
        self.assertEqual(self.client.get(manage_url).status_code, 200)

        # Run seed_hsc_ict command in test DB -> 6 chapters, 116 unique lessons, 120 active MCQs
        Course.objects.all().delete()
        call_command("seed_hsc_ict")
        self.assertEqual(Course.objects.filter(chapter_number__isnull=False).count(), 6)
        self.assertEqual(MCQQuestion.objects.filter(is_active=True).count(), 120)
        all_video_urls = set()
        for ch in Course.objects.filter(chapter_number__isnull=False):
            self.assertEqual(ch.mcq_questions.filter(is_active=True).count(), 20)
            self.assertGreaterEqual(ch.total_lessons_count, 15)
            for url in Lesson.objects.filter(section__course=ch).values_list("video_url", flat=True):
                all_video_urls.add(url)
        self.assertEqual(len(all_video_urls), 116)

    def test_paid_course_strictly_locks_videos_pdf_and_mcq_until_payment_approved(self):
        paid_course = Course.objects.create(
            chapter_number=2,
            title="Paid Chapter 2",
            title_bn="পেইড অধ্যায় ২",
            slug="paid-ch2-locked-test",
            description="Paid networking chapter",
            teacher=self.teacher,
            price=150,
            is_published=True,
            is_active=True,
        )
        sec = CourseSection.objects.create(course=paid_course, title="Module 1", order=1)
        paid_lesson = Lesson.objects.create(
            section=sec,
            title="Paid Lesson 1",
            video_url="https://www.youtube.com/watch?v=61aazcX7fiA",
            order=1,
            is_preview=False,
            is_free=False,
            is_published=True,
        )
        MCQQuestion.objects.create(
            course=paid_course,
            order=1,
            question_bn="টেস্ট প্রশ্ন",
            option_a_bn="ক",
            option_b_bn="খ",
            option_c_bn="গ",
            option_d_bn="ঘ",
            correct_option="A",
        )

        # Logged-in unpaid student is blocked from paid video, paid PDF, and paid MCQ exam
        self.client.login(username="ict_student", password="testpass123")
        checkout_url = reverse("courses:checkout", kwargs={"slug": paid_course.slug})

        r_vid = self.client.get(reverse("courses:lesson_player", kwargs={"lesson_id": paid_lesson.id}))
        self.assertEqual(r_vid.status_code, 302)
        self.assertIn(checkout_url, r_vid["Location"])

        r_pdf = self.client.get(reverse("courses:course_pdf", kwargs={"slug": paid_course.slug}))
        self.assertEqual(r_pdf.status_code, 302)
        self.assertIn(checkout_url, r_pdf["Location"])

        r_mcq = self.client.get(reverse("courses:chapter_mcq_exam", kwargs={"slug": paid_course.slug}))
        self.assertEqual(r_mcq.status_code, 302)
        self.assertIn(checkout_url, r_mcq["Location"])

        # Checkout displays updated personal bKash and Nagad numbers
        r_chk = self.client.get(checkout_url)
        self.assertEqual(r_chk.status_code, 200)
        self.assertContains(r_chk, "01746-974946")
        self.assertContains(r_chk, "01939-931139")

        # After admin approves payment, video + PDF + MCQ all unlock!
        payment = Payment.objects.create(
            student=self.student,
            course=paid_course,
            amount=150,
            method="BKASH",
            sender_number="01711112222",
            trx_id="BKASHUNLOCK1",
        )
        approve_payment(payment, reviewer=self.teacher)
        self.assertEqual(
            self.client.get(reverse("courses:lesson_player", kwargs={"lesson_id": paid_lesson.id})).status_code,
            200,
        )
        self.assertEqual(
            self.client.get(reverse("courses:course_pdf", kwargs={"slug": paid_course.slug})).status_code,
            200,
        )
        self.assertEqual(
            self.client.get(reverse("courses:chapter_mcq_exam", kwargs={"slug": paid_course.slug})).status_code,
            200,
        )


# ==========================================================
# MULTI-WRITER BILINGUAL BOOK LIBRARY TESTS
# ==========================================================

from django.core.files.uploadedfile import SimpleUploadedFile
from .models import LibraryBook


@override_settings(MEDIA_ROOT=tempfile.mkdtemp(prefix="lpbd_test_books_"))
class MultiWriterBookLibraryTests(TestCase):

    def setUp(self):
        self.admin = CustomUser.objects.create_superuser(
            username="book_admin",
            email="bookadmin@example.com",
            password="BookAdmin@123",
            role="ADMIN",
        )
        self.student = CustomUser.objects.create_user(
            username="book_student",
            email="bookstudent@example.com",
            password="BookStudent@123",
            role="STUDENT",
        )

    def test_seeded_writers_appear_in_book_library(self):
        # Only writers with actual PDF files are kept; unavailable placeholder writers are removed
        self.assertFalse(LibraryBook.objects.filter(author_en="Engr. Mujibur Rahman").exists())
        self.assertFalse(LibraryBook.objects.filter(author_en="Prokash Kumar Das & Co-Authors").exists())
        self.assertFalse(LibraryBook.objects.filter(author_en="Prof. Dr. Md. Shafiqul Islam & Co-Authors").exists())

        resp = self.client.get(reverse("courses:book_library"))
        self.assertEqual(resp.status_code, 200)
        self.assertContains(resp, "জাতীয় শিক্ষাক্রম ও পাঠ্যপুস্তক বোর্ড (NCTB)")
        self.assertContains(resp, "মাহবুবুর রহমান")
        self.assertContains(resp, "ড. চার্লস আর. সেভারেন্স")
        self.assertContains(resp, "অ্যালেন বি. ডাউনি")
        self.assertNotContains(resp, "শীঘ্রই আসছে")

        # Verify NCTB has both Bangla & English PDFs attached
        nctb = LibraryBook.objects.get(author_en="National Curriculum & Textbook Board (NCTB)")
        self.assertTrue(nctb.has_bn_pdf)
        self.assertTrue(nctb.has_en_pdf)

        # Verify Mahbubur Rahman has 2026 Bangla PDF attached
        mahbub = LibraryBook.objects.get(author_en="Mahbubur Rahman")
        self.assertTrue(mahbub.has_bn_pdf)

    def test_student_cannot_access_book_management(self):
        self.client.login(username="book_student", password="BookStudent@123")
        resp = self.client.get(reverse("courses:manage_books"))
        self.assertRedirects(resp, reverse("courses:book_library"))

    def test_admin_can_upload_bilingual_pdfs_and_read_both_versions(self):
        self.client.login(username="book_admin", password="BookAdmin@123")
        bn_pdf = SimpleUploadedFile("ict_bn.pdf", b"%PDF-1.4 Bangla Sample", content_type="application/pdf")
        en_pdf = SimpleUploadedFile("ict_en.pdf", b"%PDF-1.4 English Sample", content_type="application/pdf")

        resp = self.client.post(
            reverse("courses:manage_books"),
            data={
                "title_bn": "উচ্চ মাধ্যমিক আইসিটি গাইড",
                "title_en": "HSC ICT Reference Guide",
                "author_bn": "ড. আনিসুল ইসলাম",
                "author_en": "Dr. Anisul Islam",
                "publisher_bn": "টেক পাবলিকেশনস",
                "publisher_en": "Tech Publications",
                "edition": "2026-2027",
                "language_version": "BILINGUAL",
                "display_order": 1,
                "is_featured": "on",
                "is_published": "on",
                "pdf_file_bn": bn_pdf,
                "pdf_file_en": en_pdf,
            },
        )
        self.assertRedirects(resp, reverse("courses:manage_books"))

        book = LibraryBook.objects.get(author_en="Dr. Anisul Islam")
        self.assertTrue(book.has_bn_pdf)
        self.assertTrue(book.has_en_pdf)

        # Read Bangla Version
        r_bn = self.client.get(reverse("courses:read_library_book", kwargs={"pk": book.pk, "lang": "bn"}))
        self.assertEqual(r_bn.status_code, 200)
        self.assertContains(r_bn, book.pdf_file_bn.url)

        # Read English Version
        r_en = self.client.get(reverse("courses:read_library_book", kwargs={"pk": book.pk, "lang": "en"}))
        self.assertEqual(r_en.status_code, 200)
        self.assertContains(r_en, book.pdf_file_en.url)

        # Search by writer in library
        r_search = self.client.get(reverse("courses:book_library") + "?version=en&q=Anisul")
        self.assertEqual(r_search.status_code, 200)
        self.assertContains(r_search, "ড. আনিসুল ইসলাম")

    def test_non_pdf_upload_is_rejected(self):
        self.client.login(username="book_admin", password="BookAdmin@123")
        bad_file = SimpleUploadedFile("malware.txt", b"not a pdf", content_type="text/plain")
        resp = self.client.post(
            reverse("courses:manage_books"),
            data={
                "title_bn": "টেস্ট বই",
                "author_bn": "টেস্ট লেখক",
                "language_version": "BN",
                "display_order": 10,
                "is_published": "on",
                "pdf_file_bn": bad_file,
            },
        )
        self.assertEqual(resp.status_code, 200)
        self.assertFalse(LibraryBook.objects.filter(author_bn="টেস্ট লেখক").exists())


# ==========================================================
# bKash / NAGAD SMS AUTO-VERIFICATION + MANUAL FALLBACK TESTS
# ==========================================================

import json
from decimal import Decimal
from .models import IncomingPaymentSMS
from .payments import parse_payment_sms


class SMSPaymentAutoVerificationTests(TestCase):

    def setUp(self):
        self.admin = CustomUser.objects.create_superuser(
            username="sms_admin",
            email="smsadmin@example.com",
            password="AdminPassword@2026",
            role="ADMIN",
        )
        self.teacher = CustomUser.objects.create_user(
            username="sms_teacher",
            email="smsteacher@example.com",
            password="TeacherPassword@2026",
            role="TEACHER",
        )
        self.student = CustomUser.objects.create_user(
            username="sms_student",
            email="smsstudent@example.com",
            password="StudentPassword@2026",
            role="STUDENT",
        )
        self.course = Course.objects.create(
            title="HSC ICT Chapter 5 Python",
            slug="hsc-ict-ch5-python",
            description="Paid course",
            teacher=self.teacher,
            price=200,
            is_published=True,
            is_active=True,
        )

    def test_sms_parser_handles_bkash_nagad_and_blocks_debits_and_otps(self):
        bkash_msg = (
            "You have received Tk 200.00 from 01712345678. Fee Tk 0.00. "
            "Balance Tk 15,500.00. TrxID 9H7B2K5QX1 at 20/12/2026 21:05"
        )
        p1 = parse_payment_sms(bkash_msg, sms_sender="bKash")
        self.assertTrue(p1["is_credit"])
        self.assertEqual(p1["method"], "BKASH")
        self.assertEqual(p1["amount"], Decimal("200.00"))
        self.assertEqual(p1["trx_id"], "9H7B2K5QX1")
        self.assertEqual(p1["sender_number"], "01712345678")

        nagad_msg = (
            "Money Received. Amount: Tk 250.00 Sender: 01812345678 "
            "Ref: N/A TxnID: 72K9M4P8Q1 Balance: Tk 1200.00"
        )
        p2 = parse_payment_sms(nagad_msg, sms_sender="NAGAD")
        self.assertTrue(p2["is_credit"])
        self.assertEqual(p2["method"], "NAGAD")
        self.assertEqual(p2["amount"], Decimal("250.00"))
        self.assertEqual(p2["trx_id"], "72K9M4P8Q1")
        self.assertEqual(p2["sender_number"], "01812345678")

        # Outgoing Cash Out & OTP must be rejected
        cashout = parse_payment_sms("Cash Out Tk 500.00 to 01712345678 successful. TrxID OUT123456", sms_sender="bKash")
        self.assertFalse(cashout["is_credit"])

        otp = parse_payment_sms("Your bKash verification code is 123456. Never share OTP.", sms_sender="bKash")
        self.assertFalse(otp["is_credit"])

    @override_settings(SMS_WEBHOOK_SECRET="top-secret-token-2026")
    def test_webhook_rejects_bad_secret(self):
        url = reverse("courses:sms_payment_webhook")
        r_bad = self.client.post(
            url,
            data=json.dumps({"sender": "bKash", "message": "hello"}),
            content_type="application/json",
            HTTP_X_WEBHOOK_SECRET="wrong-secret",
        )
        self.assertEqual(r_bad.status_code, 403)

    @override_settings(SMS_WEBHOOK_SECRET="top-secret-token-2026")
    def test_flow_a_sms_first_then_student_checkout_auto_unlocks_instantly(self):
        # 1. Phone forwards bKash SMS first
        webhook_resp = self.client.post(
            reverse("courses:sms_payment_webhook"),
            data=json.dumps({
                "sender": "bKash",
                "message": "You have received Tk 200.00 from 01712345678. Fee Tk 0.00. Balance Tk 2000.00. TrxID AUTOFLOWA1",
            }),
            content_type="application/json",
            HTTP_X_WEBHOOK_SECRET="top-secret-token-2026",
        )
        self.assertEqual(webhook_resp.status_code, 200)
        self.assertEqual(webhook_resp.json()["status"], "UNMATCHED")

        # 2. Student submits checkout with that TrxID -> instantly PAID & redirected to course!
        self.client.login(username="sms_student", password="StudentPassword@2026")
        chk_resp = self.client.post(
            reverse("courses:checkout", kwargs={"slug": self.course.slug}),
            data={
                "method": "BKASH",
                "sender_number": "01712345678",
                "trx_id": "autoflowa1",
            },
        )
        self.assertRedirects(chk_resp, reverse("courses:course_detail", kwargs={"slug": self.course.slug}))

        payment = Payment.objects.get(trx_id__iexact="AUTOFLOWA1")
        self.assertEqual(payment.status, "PAID")
        self.assertIn("Auto-verified", payment.reviewer_note)
        self.assertTrue(
            Enrollment.objects.filter(student=self.student, course=self.course, payment_status="PAID").exists()
        )
        sms = IncomingPaymentSMS.objects.get(trx_id="AUTOFLOWA1")
        self.assertEqual(sms.status, "MATCHED")
        self.assertEqual(sms.matched_payment_id, payment.pk)

    @override_settings(SMS_WEBHOOK_SECRET="top-secret-token-2026")
    def test_flow_b_checkout_first_then_nagad_sms_auto_unlocks(self):
        # 1. Student submits checkout before SMS arrives -> stays PENDING
        self.client.login(username="sms_student", password="StudentPassword@2026")
        chk_resp = self.client.post(
            reverse("courses:checkout", kwargs={"slug": self.course.slug}),
            data={
                "method": "NAGAD",
                "sender_number": "01812345678",
                "trx_id": "NAGADFLOWB2",
            },
        )
        self.assertRedirects(chk_resp, reverse("courses:payment_history"))
        payment = Payment.objects.get(trx_id="NAGADFLOWB2")
        self.assertEqual(payment.status, "PENDING")

        # 2. Seconds later, Nagad SMS arrives via webhook -> auto-approves!
        webhook_resp = self.client.post(
            reverse("courses:sms_payment_webhook"),
            data=json.dumps({
                "sender": "NAGAD",
                "message": "Money Received. Amount: Tk 200.00 Sender: 01812345678 TxnID: NAGADFLOWB2 Balance: Tk 900.00",
            }),
            content_type="application/json",
            HTTP_X_WEBHOOK_SECRET="top-secret-token-2026",
        )
        self.assertEqual(webhook_resp.status_code, 200)
        self.assertTrue(webhook_resp.json()["auto_approved"])

        payment.refresh_from_db()
        self.assertEqual(payment.status, "PAID")
        self.assertTrue(
            Enrollment.objects.filter(student=self.student, course=self.course, payment_status="PAID").exists()
        )

    @override_settings(SMS_WEBHOOK_SECRET="top-secret-token-2026")
    def test_underpayment_does_not_auto_approve_and_manual_approval_still_works(self):
        # SMS received only Tk 100 for a Tk 200 course -> must NOT auto-approve!
        self.client.post(
            reverse("courses:sms_payment_webhook"),
            data=json.dumps({
                "sender": "bKash",
                "message": "You have received Tk 100.00 from 01712345678. TrxID SHORTPAY11",
            }),
            content_type="application/json",
            HTTP_X_WEBHOOK_SECRET="top-secret-token-2026",
        )
        self.client.login(username="sms_student", password="StudentPassword@2026")
        self.client.post(
            reverse("courses:checkout", kwargs={"slug": self.course.slug}),
            data={"method": "BKASH", "sender_number": "01712345678", "trx_id": "SHORTPAY11"},
        )
        payment = Payment.objects.get(trx_id="SHORTPAY11")
        self.assertEqual(payment.status, "PENDING")

        # Manual Admin Approval still works as fallback!
        self.client.login(username="sms_admin", password="AdminPassword@2026")
        resp = self.client.post(
            reverse("courses:admin_payment_action", kwargs={"pk": payment.pk}),
            data={"action": "approve"},
        )
        self.assertEqual(resp.status_code, 302)
        payment.refresh_from_db()
        self.assertEqual(payment.status, "PAID")
        self.assertEqual(payment.reviewed_by, self.admin)



