from pathlib import Path

from django.conf import settings
from django.db import migrations


def sync_available_library_books(apps, schema_editor):
    LibraryBook = apps.get_model("courses", "LibraryBook")
    media_root = Path(settings.MEDIA_ROOT)

    # 1. Remove placeholder writers whose PDFs are not available
    LibraryBook.objects.filter(
        pdf_file_bn__in=("", None),
        pdf_file_en__in=("", None),
    ).exclude(
        author_en__in=(
            "National Curriculum & Textbook Board (NCTB)",
            "Mahbubur Rahman",
        )
    ).delete()

    nctb_bn = "books/HSC_ICT_11_12_Full_Book_2026_2027.pdf"
    nctb_en = "books/en/NCTB_HSC_ICT_English_Version_2026_2027.pdf"
    mahbub_bn = "books/bn/HSC_ICT_Mahbubur_Rahman_2026.pdf"
    py4e_en = "books/en/Python_for_Everybody_Charles_Severance.pdf"
    thinkpy_en = "books/en/Think_Python_2e_Allen_Downey.pdf"

    books_data = [
        {
            "lookup": {"author_en": "National Curriculum & Textbook Board (NCTB)"},
            "defaults": {
                "title_bn": "তথ্য ও যোগাযোগ প্রযুক্তি (একাদশ-দ্বাদশ শ্রেণি — বোর্ড বই)",
                "title_en": "Information and Communication Technology (HSC Board Textbook)",
                "author_bn": "জাতীয় শিক্ষাক্রম ও পাঠ্যপুস্তক বোর্ড (NCTB)",
                "publisher_bn": "এনসিটিবি, বাংলাদেশ",
                "publisher_en": "NCTB, Bangladesh",
                "edition": "2026-2027",
                "language_version": "BILINGUAL",
                "description_bn": "একাদশ-দ্বাদশ শ্রেণির জাতীয় শিক্ষাক্রম ও পাঠ্যপুস্তক বোর্ড (NCTB) প্রণীত মূল পাঠ্যবই। বাংলা ও ইংরেজি উভয় ভার্সনের বোর্ড সিলেবাস অনুযায়ী সম্পূর্ণ ৬টি অধ্যায়।",
                "description_en": "Official NCTB Higher Secondary (Class 11–12) ICT textbook covering all 6 chapters according to the revised 2026–2027 national syllabus (Bangla & English Versions).",
                "pdf_file_bn": nctb_bn if (media_root / nctb_bn).exists() else "",
                "pdf_file_en": nctb_en if (media_root / nctb_en).exists() else "",
                "display_order": 1,
                "is_featured": True,
                "is_published": True,
            },
        },
        {
            "lookup": {"author_en": "Mahbubur Rahman"},
            "defaults": {
                "title_bn": "তথ্য ও যোগাযোগ প্রযুক্তি (একাদশ-দ্বাদশ শ্রেণি)",
                "title_en": "Information and Communication Technology (HSC)",
                "author_bn": "মাহবুবুর রহমান",
                "publisher_bn": "সিস্টেক পাবলিকেশনস",
                "publisher_en": "Systech Publications",
                "edition": "2026",
                "language_version": "BN",
                "description_bn": "বোর্ড পরীক্ষার সৃজনশীল (CQ) ও বহুনির্বাচনি (MCQ) প্রস্তুতির জন্য অত্যন্ত জনপ্রিয় এবং কলেজ পর্যায়ে বহুল ব্যবহৃত HSC ICT পাঠ্যবই (২০২৬ সংস্করণ)।",
                "description_en": "Widely adopted college-level HSC ICT textbook by Mahbubur Rahman (2026 Edition) with thorough Creative Question (CQ) and MCQ exam preparation.",
                "pdf_file_bn": mahbub_bn if (media_root / mahbub_bn).exists() else "",
                "pdf_file_en": "",
                "display_order": 2,
                "is_featured": True,
                "is_published": True,
            },
        },
        {
            "lookup": {"author_en": "Dr. Charles R. Severance"},
            "defaults": {
                "title_bn": "পাইথন ফর এভরিবডি — প্রোগ্রামিং রেফারেন্স (HSC ICT অধ্যায় ৫)",
                "title_en": "Python for Everybody: Exploring Data in Python 3 (HSC ICT Ch. 5 Reference)",
                "author_bn": "ড. চার্লস আর. সেভারেন্স (ইউনিভার্সিটি অব মিশিগান)",
                "publisher_bn": "ওপেন-লাইসেন্স সংস্করণ (CC BY-NC-SA)",
                "publisher_en": "University of Michigan — Open License (CC BY-NC-SA)",
                "edition": "Python 3",
                "language_version": "EN",
                "description_bn": "একাদশ-দ্বাদশ শ্রেণির নতুন সিলেবাসের ৫ম অধ্যায় (পাইথন প্রোগ্রামিং) ও ডেটাবেজ অনুশীলনের জন্য আন্তর্জাতিক মানের ফ্রি ওপেন-লাইসেন্সড ইংরেজি রেফারেন্স বই।",
                "description_en": "World-renowned open-license (CC BY-NC-SA) English textbook ideal for HSC ICT Chapter 5 (Python Programming) and Chapter 6 (SQL/Database) practice.",
                "pdf_file_bn": "",
                "pdf_file_en": py4e_en if (media_root / py4e_en).exists() else "",
                "display_order": 3,
                "is_featured": True,
                "is_published": True,
            },
        },
        {
            "lookup": {"author_en": "Allen B. Downey"},
            "defaults": {
                "title_bn": "থিংক পাইথন — কম্পিউটার সায়েন্স ও প্রোগ্রামিং (HSC ICT অধ্যায় ৫)",
                "title_en": "Think Python: How to Think Like a Computer Scientist (2nd Ed.)",
                "author_bn": "অ্যালেন বি. ডাউনি (গ্রিন টি প্রেস)",
                "publisher_bn": "গ্রিন টি প্রেস — ওপেন-লাইসেন্স (CC BY-NC)",
                "publisher_en": "Green Tea Press — Open License (CC BY-NC)",
                "edition": "2nd Edition",
                "language_version": "EN",
                "description_bn": "পাইথন প্রোগ্রামিংয়ের মৌলিক ধারণা, ফাংশন, লুপ, অ্যালগরিদম ও সমস্যা সমাধান শেখার জন্য জনপ্রিয় ওপেন-লাইসেন্সড ইংরেজি বই।",
                "description_en": "Popular open-license (CC BY-NC) computer science & Python programming textbook covering fundamentals, loops, functions, data structures, and problem solving.",
                "pdf_file_bn": "",
                "pdf_file_en": thinkpy_en if (media_root / thinkpy_en).exists() else "",
                "display_order": 4,
                "is_featured": False,
                "is_published": True,
            },
        },
    ]

    for entry in books_data:
        defaults = entry["defaults"]
        has_pdf = bool(defaults["pdf_file_bn"] or defaults["pdf_file_en"])
        if has_pdf:
            LibraryBook.objects.update_or_create(**entry["lookup"], defaults=defaults)
        else:
            # In test environments with temp MEDIA_ROOT where media files aren't present,
            # still keep the NCTB entry only if already created, or clean up empty ones.
            pass


def noop_reverse(apps, schema_editor):
    pass


class Migration(migrations.Migration):

    dependencies = [
        ("courses", "0010_seed_library_books"),
    ]

    operations = [
        migrations.RunPython(
            sync_available_library_books,
            reverse_code=noop_reverse,
        ),
    ]
