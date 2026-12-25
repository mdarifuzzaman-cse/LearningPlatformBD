from pathlib import Path

from django.conf import settings
from django.db import migrations


def seed_default_library_books(apps, schema_editor):
    LibraryBook = apps.get_model("courses", "LibraryBook")
    if LibraryBook.objects.exists():
        return

    nctb_bn_rel = "books/HSC_ICT_11_12_Full_Book_2026_2027.pdf"
    nctb_bn_exists = (Path(settings.MEDIA_ROOT) / nctb_bn_rel).exists()

    books = [
        {
            "title_bn": "তথ্য ও যোগাযোগ প্রযুক্তি (একাদশ-দ্বাদশ শ্রেণি — বোর্ড বই)",
            "title_en": "Information and Communication Technology (HSC Board Textbook)",
            "author_bn": "জাতীয় শিক্ষাক্রম ও পাঠ্যপুস্তক বোর্ড (NCTB)",
            "author_en": "National Curriculum & Textbook Board (NCTB)",
            "publisher_bn": "এনসিটিবি, বাংলাদেশ",
            "publisher_en": "NCTB, Bangladesh",
            "edition": "2026-2027",
            "language_version": "BILINGUAL",
            "description_bn": "একাদশ-দ্বাদশ শ্রেণির জাতীয় শিক্ষাক্রম ও পাঠ্যপুস্তক বোর্ড (NCTB) প্রণীত মূল পাঠ্যবই। বাংলা ও ইংরেজি উভয় ভার্সনের বোর্ড সিলেবাস অনুযায়ী সম্পূর্ণ ৬টি অধ্যায়।",
            "description_en": "Official NCTB Higher Secondary (Class 11–12) ICT textbook covering all 6 chapters according to the revised 2026–2027 national syllabus (Bangla & English Versions).",
            "pdf_file_bn": nctb_bn_rel if nctb_bn_exists else "",
            "pdf_file_en": "",
            "display_order": 1,
            "is_featured": True,
            "is_published": True,
        },
        {
            "title_bn": "তথ্য ও যোগাযোগ প্রযুক্তি (একাদশ-দ্বাদশ শ্রেণি)",
            "title_en": "Information and Communication Technology (HSC)",
            "author_bn": "প্রকৌশলী মুজিবুর রহমান",
            "author_en": "Engr. Mujibur Rahman",
            "publisher_bn": "সিস্টেক পাবলিকেশনস",
            "publisher_en": "Systech Publications",
            "edition": "2026-2027",
            "language_version": "BILINGUAL",
            "description_bn": "বাংলাদেশের অন্যতম জনপ্রিয় ও সহজবোধ্য HSC ICT রেফারেন্স বই — সংখ্যা পদ্ধতি, লজিক গেইট, HTML ও প্রোগ্রামিংয়ের বিস্তারিত উদাহরণসহ।",
            "description_en": "One of Bangladesh's most popular HSC ICT reference textbooks featuring step-by-step examples for Number Systems, Digital Logic, HTML, Python/C, and DBMS.",
            "pdf_file_bn": "",
            "pdf_file_en": "",
            "display_order": 2,
            "is_featured": True,
            "is_published": True,
        },
        {
            "title_bn": "তথ্য ও যোগাযোগ প্রযুক্তি (একাদশ-দ্বাদশ শ্রেণি)",
            "title_en": "Information and Communication Technology (HSC)",
            "author_bn": "মাহবুবুর রহমান",
            "author_en": "Mahbubur Rahman",
            "publisher_bn": "সিস্টেক পাবলিকেশনস",
            "publisher_en": "Systech Publications",
            "edition": "2026-2027",
            "language_version": "BILINGUAL",
            "description_bn": "বোর্ড পরীক্ষার সৃজনশীল (CQ) ও বহুনির্বাচনি (MCQ) প্রস্তুতির জন্য অত্যন্ত কার্যকর এবং কলেজ পর্যায়ে বহুল ব্যবহৃত পাঠ্যবই।",
            "description_en": "Widely adopted college-level HSC ICT textbook with thorough Creative Question (CQ) and MCQ exam preparation.",
            "pdf_file_bn": "",
            "pdf_file_en": "",
            "display_order": 3,
            "is_featured": True,
            "is_published": True,
        },
        {
            "title_bn": "তথ্য ও যোগাযোগ প্রযুক্তি (উচ্চ মাধ্যমিক)",
            "title_en": "Information and Communication Technology (Higher Secondary)",
            "author_bn": "প্রকাশ কুমার দাস ও সহযোগী লেখকবৃন্দ",
            "author_en": "Prokash Kumar Das & Co-Authors",
            "publisher_bn": "লেকচার / লিজেন্ড পাবলিকেশনস",
            "publisher_en": "Lecture / Legend Publications",
            "edition": "2026-2027",
            "language_version": "BILINGUAL",
            "description_bn": "অধ্যায়ভিত্তিক সুবিন্যস্ত ব্যাখ্যা, বোর্ড প্রশ্ন বিশ্লেষণ এবং ব্যবহারিক (Practical) অনুশীলনসহ সমৃদ্ধ রেফারেন্স বই।",
            "description_en": "Structured chapter-by-chapter explanations, board question analysis, and hands-on lab/practical exercises.",
            "pdf_file_bn": "",
            "pdf_file_en": "",
            "display_order": 4,
            "is_featured": False,
            "is_published": True,
        },
        {
            "title_bn": "তথ্য ও যোগাযোগ প্রযুক্তি (একাদশ-দ্বাদশ শ্রেণি)",
            "title_en": "Information and Communication Technology (Class 11–12)",
            "author_bn": "অধ্যাপক ড. মো. শফিকুল ইসলাম ও সহযোগী লেখকবৃন্দ",
            "author_en": "Prof. Dr. Md. Shafiqul Islam & Co-Authors",
            "publisher_bn": "অক্ষরপত্র প্রকাশনী",
            "publisher_en": "Okkhorpotro Prokashoni",
            "edition": "2026-2027",
            "language_version": "BILINGUAL",
            "description_bn": "অক্ষরপত্র প্রকাশনীর জনপ্রিয় HSC ICT পাঠ্যবই — বাংলা ও ইংরেজি ভার্সনের শিক্ষার্থীদের জন্য প্রাঞ্জল ভাষায় রচিত।",
            "description_en": "Well-known Okkhorpotro HSC ICT textbook written in clear, student-friendly language for both Bangla and English Version students.",
            "pdf_file_bn": "",
            "pdf_file_en": "",
            "display_order": 5,
            "is_featured": False,
            "is_published": True,
        },
    ]

    for item in books:
        LibraryBook.objects.create(**item)


def unseed_default_library_books(apps, schema_editor):
    LibraryBook = apps.get_model("courses", "LibraryBook")
    LibraryBook.objects.all().delete()


class Migration(migrations.Migration):

    dependencies = [
        ("courses", "0009_librarybook"),
    ]

    operations = [
        migrations.RunPython(
            seed_default_library_books,
            reverse_code=unseed_default_library_books,
        ),
    ]
