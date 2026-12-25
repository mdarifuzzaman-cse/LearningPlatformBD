from django import template

register = template.Library()


@register.simple_tag(takes_context=True)
def bi(context, bn_text, en_text):
    """
    Return Bangla text when site_lang == 'bn', otherwise English text.
    Usage: {% load lang_tags %} {% bi "হোম" "Home" %}
    """
    if context.get("site_lang", "bn") == "bn":
        return bn_text
    return en_text


@register.simple_tag(takes_context=True)
def course_title(context, course):
    if not course:
        return ""
    if context.get("site_lang", "bn") == "bn" and getattr(course, "title_bn", ""):
        return course.title_bn
    return course.title


@register.simple_tag(takes_context=True)
def course_desc(context, course):
    if not course:
        return ""
    if context.get("site_lang", "bn") == "bn" and getattr(course, "short_description_bn", ""):
        return course.short_description_bn
    return course.short_description or course.description


@register.simple_tag(takes_context=True)
def mcq_text(context, question, field_name="question"):
    """
    Returns localized field from MCQQuestion: question, explanation, option_a..d
    """
    if not question:
        return ""
    lang = context.get("site_lang", "bn")
    primary = getattr(question, f"{field_name}_{lang}", "")
    fallback = getattr(question, f"{field_name}_{'en' if lang == 'bn' else 'bn'}", "")
    return primary or fallback


@register.simple_tag(takes_context=True)
def mcq_option(context, question, letter):
    """
    Returns localized option text for letter in ('A', 'B', 'C', 'D').
    """
    if not question or not letter:
        return ""
    key = f"option_{letter.lower()}"
    return mcq_text(context, question, key)


@register.simple_tag(takes_context=True)
def book_field(context, book, field_name="title"):
    """
    Returns localized field from LibraryBook: title, author, publisher, description.
    Falls back cleanly if the secondary language field is blank.
    """
    if not book:
        return ""
    lang = context.get("site_lang", "bn")
    primary = getattr(book, f"{field_name}_{lang}", "")
    fallback = getattr(book, f"{field_name}_{'en' if lang == 'bn' else 'bn'}", "")
    return primary or fallback
