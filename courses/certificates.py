"""
Certificate PDF generation service.

Builds a printable "Certificate of Completion" (A4, landscape)
with ReportLab and attaches it to an Enrollment record.

Design notes
------------
- Pure-Python (ReportLab): no system dependencies on Windows.
- Uses a Unicode font (Nirmala UI / Vrinda, shipped with Windows)
  when Bangla or other non-Latin characters appear in the data,
  otherwise the standard Helvetica family.
- Certificate numbers are formatted "LPBD-<course>-<student>-<year>-<key>"
  and are checked for uniqueness before being written to the record.
"""

import secrets

import string

from io import BytesIO

from django.core.files.base import ContentFile

from django.utils import timezone

from reportlab.lib.pagesizes import A4, landscape

from reportlab.lib.units import mm

from reportlab.lib.colors import HexColor, white

from reportlab.lib.utils import ImageReader

from reportlab.pdfgen import canvas

from reportlab.pdfbase import pdfmetrics

from reportlab.pdfbase.ttfonts import TTFont


# ==========================================================
# COLOR PALETTE
# ==========================================================

NAVY = HexColor("#1d3557")

BLUE = HexColor("#457b9d")

GOLD = HexColor("#d4af37")

INK = HexColor("#2b2d42")

MUTED = HexColor("#6c757d")


# ==========================================================
# FONT HELPERS
# ==========================================================

_FONT_CANDIDATES = (
    # Bangla capable fonts commonly available on Windows
    r"C:\Windows\Fonts\Nirmala.ttf",
    r"C:\Windows\Fonts\Vrinda.ttf",
    # Generic Unicode fallbacks
    r"C:\Windows\Fonts\segoeui.ttf",
    r"C:\Windows\Fonts\arial.ttf",
)


def _load_unicode_font():

    """Register a Unicode TTF font when available. Returns (name, bold_name)."""

    for path in _FONT_CANDIDATES:

        try:

            pdfmetrics.registerFont(TTFont("CertFont", path))

            return ("CertFont", "CertFont")

        except Exception:

            continue

    return None


_UNICODE_FONT = None

_UNICODE_FONT_TRIED = False


def has_unicode(text):

    return any(ord(ch) > 127 for ch in (text or ""))


def _document_needs_unicode(texts):

    return any(has_unicode(t) for t in texts if t)


def _safe_latin(text):

    """Guard for Helvetica: replace glyphs outside Latin-1."""

    return (text or "").encode("latin-1", "replace").decode("latin-1")


# ==========================================================
# HELPERS
# ==========================================================

def _fit_text(c, text, font, start_size, min_size, max_width):

    """Return a font size that keeps text within max_width."""

    size = start_size

    while size > min_size and pdfmetrics.stringWidth(text, font, size) > max_width:

        size -= 1

    return size


def _draw_centered_text(c, text, y, font, size, color=INK):

    c.setFont(font, size)

    c.setFillColor(color)

    c.drawCentredString(c._pagesize[0] / 2, y, text)


def _certificate_number(enrollment):

    from .models import Enrollment

    allowed = string.ascii_uppercase + string.digits

    while True:

        key = "".join(secrets.choice(allowed) for _ in range(6))

        number = "LPBD-{:04d}-{:04d}-{}-{}".format(
            enrollment.course_id,
            enrollment.student_id,
            timezone.localdate().year,
            key,
        )

        if not Enrollment.objects.filter(
            certificate_number=number
        ).exists():

            return number


# ==========================================================
# PDF BUILDER
# ==========================================================

def build_certificate_pdf(enrollment):

    """
    Render the certificate to a BytesIO.

    All information is derived from the enrollment — nothing
    is passed from untrusted input except the stored fields.
    """

    global _UNICODE_FONT, _UNICODE_FONT_TRIED

    student = enrollment.student

    course = enrollment.course

    teacher = course.teacher

    student_name = (
        student.get_full_name()
        or student.first_name
        or student.username
    )

    course_title = course.title

    teacher_name = (
        teacher.get_full_name()
        or teacher.first_name
        or teacher.username
    ) if teacher else "Learning Platform BD"

    completed_date = "Issued " + timezone.localdate().strftime("%d %B %Y")

    cert_number = enrollment.certificate_number or "PENDING"

    texts = [student_name, course_title, teacher_name]

    if not _UNICODE_FONT_TRIED:

        _UNICODE_FONT = _load_unicode_font()

        _UNICODE_FONT_TRIED = True

    # Unicode (Bangla) data needs the TTF font; Helvetica otherwise.
    if _UNICODE_FONT and _document_needs_unicode(texts):

        base_font, bold_font = _UNICODE_FONT[0], _UNICODE_FONT[0]

        student_name = student_name

        course_title = course_title

        teacher_name = teacher_name

    else:

        base_font, bold_font = "Helvetica", "Helvetica-Bold"

        student_name = _safe_latin(student_name)

        course_title = _safe_latin(course_title)

        teacher_name = _safe_latin(teacher_name)

    buffer = BytesIO()

    page_w, page_h = landscape(A4)  # 841.89 x 595.27

    c = canvas.Canvas(buffer, pagesize=landscape(A4))

    # ------------------------------------------------------
    # Background & double border
    # ------------------------------------------------------

    c.setFillColor(white)

    c.rect(0, 0, page_w, page_h, fill=1, stroke=0)

    c.setStrokeColor(NAVY)

    c.setLineWidth(3)

    c.rect(14, 14, page_w - 28, page_h - 28)

    c.setStrokeColor(GOLD)

    c.setLineWidth(1.2)

    c.rect(22, 22, page_w - 44, page_h - 44)

    # Corner accents
    c.setStrokeColor(GOLD)
    c.setLineWidth(2)
    c.line(page_w - 100, page_h - 40, page_w - 40, page_h - 40)
    c.line(page_w - 40, page_h - 40, page_w - 40, page_h - 100)
    c.line(page_w - 100, 40, page_w - 40, 40)
    c.line(page_w - 40, 40, page_w - 40, 100)
    c.line(40, page_h - 40, 100, page_h - 40)
    c.line(40, page_h - 40, 40, page_h - 100)
    c.line(40, 40, 100, 40)
    c.line(40, 40, 40, 100)

    # ------------------------------------------------------
    # Seal (top center)
    # ------------------------------------------------------

    cx = page_w / 2

    seal_r = 15 * mm

    c.setFillColor(GOLD)

    c.circle(cx, page_h - 55, seal_r, fill=1, stroke=0)

    c.setFillColor(NAVY)

    c.circle(cx, page_h - 55, seal_r - 2.2 * mm, fill=1, stroke=0)

    c.setFillColor(GOLD)

    c.setFont("Helvetica-Bold", 13)

    c.drawCentredString(cx, page_h - 60, "LPBD")

    c.setFont("Helvetica-Bold", 8)

    c.drawCentredString(cx, page_h - 70, str(timezone.localdate().year))

    # ------------------------------------------------------
    # Header & body
    # ------------------------------------------------------

    _draw_centered_text(
        c, "CERTIFICATE OF COMPLETION", page_h - 110,
        "Times-Bold", 30, NAVY,
    )

    _draw_centered_text(
        c, "Learning Platform BD", page_h - 128,
        "Helvetica", 13, BLUE,
    )

    _draw_centered_text(
        c, "This is to certify that", page_h - 165,
        base_font, 14, MUTED,
    )

    # Student name (auto-fit)
    name_size = _fit_text(
        c, student_name, bold_font, 34, 18, (
            page_w - 60*mm
        ),
    )

    _draw_centered_text(
        c, student_name, page_h - 200, bold_font, name_size, INK,
    )

    c.setStrokeColor(GOLD)

    c.setLineWidth(1)

    c.line(
        60*mm, page_h - 212,
        page_w - 60*mm, page_h - 212,
    )

    _draw_centered_text(
        c, "has successfully completed the course",
        page_h - 240, base_font, 13, MUTED,
    )

    title_size = _fit_text(
        c, course_title, bold_font, 22, 12, (
            page_w - 40*mm
        ),
    )

    _draw_centered_text(
        c, course_title, page_h - 270, bold_font, title_size, BLUE,
    )

    # ------------------------------------------------------
    # Meta strip (level · language · duration)
    # ------------------------------------------------------

    meta = " · ".join(
        part
        for part in (course.level, course.language, course.duration)
        if part
    )

    _draw_centered_text(
        c, _safe_latin(meta), page_h - 292, base_font, 11, MUTED,
    )

    # ------------------------------------------------------
    # Signature blocks
    # ------------------------------------------------------

    def signature(line_x, label, value):

        c.setStrokeColor(INK)

        c.setLineWidth(1)

        c.line(line_x, 80, line_x + 160, 80)

        c.setFont(bold_font, 11)

        c.setFillColor(INK)

        c.drawCentredString(line_x + 80, 65, value)

        c.setFont(base_font, 9)

        c.setFillColor(MUTED)

        c.drawCentredString(line_x + 80, 52, label)

    signature(30*mm, "Course Instructor", teacher_name)

    signature(page_w - 30*mm - 160, "Certificate Number", cert_number)

    # Date bottom-left of center
    _draw_centered_text(
        c, completed_date, page_h - 310, base_font, 10, MUTED,
    )

    c.showPage()

    c.save()

    buffer.seek(0)

    return buffer


# ==========================================================
# PUBLIC API
# ==========================================================

def generate_certificate_file(enrollment, certificate_number=None):

    """

    Attach a generated PDF to the enrollment in memory

    (assign certificate_number + certificate_file). The caller

    is responsible for saving the enrollment afterwards — or use

    Enrollment.issue_certificate() which saves atomically.

    """

    if certificate_number == None:

        certificate_number = _certificate_number(enrollment)

    enrollment.certificate_number = certificate_number

    buffer = build_certificate_pdf(enrollment)

    enrollment.certificate_file.save(

        f"certificate_{certificate_number}.pdf",

        ContentFile(buffer.read()),

        save=False,

    )

    return enrollment
