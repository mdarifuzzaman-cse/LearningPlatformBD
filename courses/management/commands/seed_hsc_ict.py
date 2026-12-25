import math
import os
from django.core.management.base import BaseCommand
from django.db import transaction

from accounts.models import CustomUser
from courses.models import Course, CourseSection, Lesson, MCQQuestion
from .hsc_ict_data import CHAPTER_COURSES, CHAPTER_MCQS
from .hsc_ict_videos import CHAPTER_VIDEOS


class Command(BaseCommand):
    help = (
        "Seeds the 6 official HSC ICT (Class 11-12, 2026-2027 NCTB) chapter courses with "
        "unique AI thumbnails, unique teacher portraits, 18-22 unique YouTube video lessons "
        "per chapter (116 total), split chapter PDFs, and 120 authentic bilingual MCQs."
    )

    @transaction.atomic
    def handle(self, *args, **options):
        # On a fresh cloud DB, auto-provision the Admin & 6 Chapter Teachers safely
        if not CustomUser.objects.filter(role="ADMIN").exists() and not CustomUser.objects.filter(is_superuser=True).exists():
            admin_pass = os.environ.get("ADMIN_INITIAL_PASSWORD", "Admin@12345")
            CustomUser.objects.create_superuser(
                username="mdarifuzzaman-cse",
                email="admin@learningplatformbd.com",
                password=admin_pass,
                role="ADMIN",
                first_name="Md. Arifuzzaman",
                last_name="Admin",
            )
            self.stdout.write("Created default cloud Admin: mdarifuzzaman-cse")

        teacher_pass = os.environ.get("TEACHER_INITIAL_PASSWORD", "Teacher@12345")
        if not CustomUser.objects.filter(role="TEACHER").exists():
            for ch_data in CHAPTER_COURSES:
                uname = ch_data["teacher_username"]
                fname, lname = ch_data.get("teacher_full_name", (uname, ""))
                t_obj, created = CustomUser.objects.get_or_create(
                    username=uname,
                    defaults={
                        "email": f"{uname.lower()}@learningplatformbd.com",
                        "role": "TEACHER",
                        "first_name": fname,
                        "last_name": lname,
                        "profile_picture": ch_data.get("teacher_avatar", ""),
                        "is_verified": True,
                    },
                )
                if created:
                    t_obj.set_password(teacher_pass)
                    t_obj.save(update_fields=["password"])

        fallback_teacher = (
            CustomUser.objects.filter(role="TEACHER").order_by("id").first()
            or CustomUser.objects.filter(role="ADMIN").order_by("id").first()
        )
        if not fallback_teacher:
            self.stderr.write(
                self.style.ERROR("No TEACHER or ADMIN user found. Please create one first.")
            )
            return

        created_courses = 0
        updated_courses = 0
        total_lessons_synced = 0
        total_mcqs_synced = 0

        for ch_data in CHAPTER_COURSES:
            ch_num = ch_data["chapter_number"]
            teacher = CustomUser.objects.filter(username=ch_data["teacher_username"]).first()
            if teacher:
                # Ensure role is TEACHER and assign unique AI instructor portrait
                changed_fields = []
                if teacher.role != "TEACHER" and not teacher.is_superuser:
                    teacher.role = "TEACHER"
                    changed_fields.append("role")
                if ch_data.get("teacher_avatar"):
                    teacher.profile_picture = ch_data["teacher_avatar"]
                    changed_fields.append("profile_picture")
                if ch_data.get("teacher_full_name") and not teacher.first_name:
                    teacher.first_name, teacher.last_name = ch_data["teacher_full_name"]
                    changed_fields.extend(["first_name", "last_name"])
                if changed_fields:
                    teacher.save(update_fields=changed_fields)
            else:
                teacher = fallback_teacher
                if ch_data.get("teacher_avatar") and not teacher.profile_picture:
                    teacher.profile_picture = ch_data["teacher_avatar"]
                    teacher.save(update_fields=["profile_picture"])

            # Locate existing course carefully to preserve enrollments
            course = Course.objects.filter(chapter_number=ch_num).first()
            if not course:
                course = Course.objects.filter(slug=ch_data["slug"]).first()
            if not course and ch_data.get("existing_id_hint"):
                hint_course = Course.objects.filter(pk=ch_data["existing_id_hint"]).first()
                if hint_course and (hint_course.chapter_number in (None, ch_num)):
                    course = hint_course

            is_free_course = (ch_data["price"] == 0)

            if course:
                course.chapter_number = ch_num
                course.title = ch_data["title"]
                course.title_bn = ch_data["title_bn"]
                if not course.slug or course.slug in ("abc", "xyz"):
                    course.slug = ch_data["slug"]
                course.short_description = ch_data["short_description"]
                course.short_description_bn = ch_data["short_description_bn"]
                course.description = ch_data["description"]
                course.teacher = teacher
                course.category = ch_data["category"]
                course.level = ch_data["level"]
                course.language = ch_data["language"]
                course.duration = ch_data["duration"]
                course.price = ch_data["price"]
                course.discount_price = ch_data["discount_price"]
                course.chapter_pdf = ch_data["chapter_pdf"]
                course.thumbnail = ch_data["thumbnail"]
                # Never expose a free preview video on paid courses
                course.preview_video = None if not is_free_course else None
                course.is_featured = ch_data["is_featured"]
                course.is_published = True
                course.is_active = True
                course.save()
                updated_courses += 1
            else:
                course = Course.objects.create(
                    chapter_number=ch_num,
                    slug=ch_data["slug"],
                    title=ch_data["title"],
                    title_bn=ch_data["title_bn"],
                    short_description=ch_data["short_description"],
                    short_description_bn=ch_data["short_description_bn"],
                    description=ch_data["description"],
                    teacher=teacher,
                    category=ch_data["category"],
                    level=ch_data["level"],
                    language=ch_data["language"],
                    duration=ch_data["duration"],
                    price=ch_data["price"],
                    discount_price=ch_data["discount_price"],
                    chapter_pdf=ch_data["chapter_pdf"],
                    thumbnail=ch_data["thumbnail"],
                    preview_video=None,
                    is_featured=ch_data["is_featured"],
                    is_published=True,
                    is_active=True,
                )
                created_courses += 1

            # Sync 18-22 unique real YouTube lessons grouped into 3 modules
            videos = CHAPTER_VIDEOS.get(ch_num, [])
            if videos:
                # Replace old small placeholder curriculum cleanly if < 15 lessons
                existing_lesson_count = Lesson.objects.filter(section__course=course).count()
                if existing_lesson_count < 15:
                    course.sections.all().delete()
                    sec_titles = ch_data.get("section_titles") or [
                        f"অধ্যায় {ch_num} — মডিউল ১",
                        f"অধ্যায় {ch_num} — মডিউল ২",
                        f"অধ্যায় {ch_num} — মডিউল ৩",
                    ]
                    chunk_size = math.ceil(len(videos) / len(sec_titles))
                    lesson_global_idx = 1
                    for sec_idx, sec_title in enumerate(sec_titles, start=1):
                        chunk = videos[(sec_idx - 1) * chunk_size : sec_idx * chunk_size]
                        if not chunk:
                            continue
                        section = CourseSection.objects.create(
                            course=course,
                            title=sec_title,
                            order=sec_idx,
                            is_published=True,
                        )
                        for local_idx, vid in enumerate(chunk, start=1):
                            Lesson.objects.create(
                                section=section,
                                title=f"ক্লাস {lesson_global_idx}: {vid['title']}",
                                video_url=f"https://www.youtube.com/watch?v={vid['id']}",
                                duration=vid.get("duration", "15:00"),
                                order=local_idx,
                                is_preview=is_free_course,
                                is_free=is_free_course,
                                is_published=True,
                            )
                            lesson_global_idx += 1
                            total_lessons_synced += 1
                else:
                    # Enforce paid lock flags on existing lessons of paid courses
                    if not is_free_course:
                        Lesson.objects.filter(section__course=course).update(
                            is_preview=False,
                            is_free=False,
                        )
                    total_lessons_synced += existing_lesson_count

            # Sync exactly 20 authentic bilingual MCQs for this chapter
            mcq_rows = CHAPTER_MCQS.get(ch_num, [])
            for idx, row in enumerate(mcq_rows, start=1):
                (
                    q_bn, q_en,
                    a_bn, a_en,
                    b_bn, b_en,
                    c_bn, c_en,
                    d_bn, d_en,
                    correct,
                    exp_bn, exp_en,
                ) = row
                MCQQuestion.objects.update_or_create(
                    course=course,
                    order=idx,
                    defaults={
                        "question_bn": q_bn,
                        "question_en": q_en,
                        "option_a_bn": a_bn,
                        "option_a_en": a_en,
                        "option_b_bn": b_bn,
                        "option_b_en": b_en,
                        "option_c_bn": c_bn,
                        "option_c_en": c_en,
                        "option_d_bn": d_bn,
                        "option_d_en": d_en,
                        "correct_option": correct,
                        "explanation_bn": exp_bn,
                        "explanation_en": exp_en,
                        "is_active": True,
                    },
                )
                total_mcqs_synced += 1

            self.stdout.write(
                f"Ch.{ch_num} ({'FREE' if is_free_course else f'PAID ৳{course.final_price}'}) | "
                f"Teacher: {teacher.username} | Videos: {course.total_lessons_count} | MCQs: 20 | Thumbnail: {course.thumbnail.name}"
            )

        self.stdout.write(
            self.style.SUCCESS(
                f"HSC ICT Seeding Complete: {created_courses} created, {updated_courses} updated, "
                f"{total_lessons_synced} unique lessons, {total_mcqs_synced} MCQs."
            )
        )
