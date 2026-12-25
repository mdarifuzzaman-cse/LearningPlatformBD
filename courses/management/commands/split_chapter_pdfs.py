from pathlib import Path
from django.conf import settings
from django.core.management.base import BaseCommand
from pypdf import PdfWriter


CHAPTER_RANGES = [
    ("chapter_1_ict_world_bd.pdf", 6, 54),
    ("chapter_2_communication_networking.pdf", 54, 95),
    ("chapter_3_number_system_digital_devices.pdf", 95, 131),
    ("chapter_4_web_design_html.pdf", 131, 167),
    ("chapter_5_programming_python.pdf", 167, 217),
    ("chapter_6_database_management.pdf", 217, 250),
]


class Command(BaseCommand):
    help = "Splits the full HSC ICT textbook PDF into 6 chapter PDFs if not already present."

    def handle(self, *args, **options):
        media_root = Path(settings.MEDIA_ROOT)
        full_pdf = media_root / "books" / "HSC_ICT_11_12_Full_Book_2026_2027.pdf"
        out_dir = media_root / "course_pdfs"
        out_dir.mkdir(parents=True, exist_ok=True)

        if not full_pdf.exists():
            self.stdout.write(self.style.WARNING(f"Full textbook PDF not found at {full_pdf}; skipping split."))
            return

        created = 0
        for filename, start_idx, end_idx in CHAPTER_RANGES:
            dest = out_dir / filename
            if dest.exists() and dest.stat().st_size > 1024:
                continue
            writer = PdfWriter()
            writer.append(str(full_pdf), pages=(start_idx, end_idx))
            writer.compress_identical_objects(remove_duplicates=True, remove_unreferenced=True)
            with open(dest, "wb") as fh:
                writer.write(fh)
            created += 1
            self.stdout.write(f"Generated {filename} ({len(writer.pages)} pages)")

        self.stdout.write(self.style.SUCCESS(f"Chapter PDF check complete ({created} generated)."))
