import re

from django.contrib.auth.password_validation import (
    MinimumLengthValidator,
    UserAttributeSimilarityValidator,
)
from django.core.exceptions import ValidationError
from django.utils.translation import gettext as _


def normalize_phone_number(raw_phone):
    """
    Normalize a phone number by stripping whitespace, hyphens, and parentheses.
    Bangladeshi numbers with +880 or 880 prefix are normalized to the standard
    11-digit local format (01XXXXXXXXX).
    """
    if not raw_phone:
        return ""

    cleaned = re.sub(r"[\s\-()]+", "", str(raw_phone).strip())

    if cleaned.startswith("+880") and len(cleaned) == 14:
        return "0" + cleaned[4:]
    if cleaned.startswith("880") and len(cleaned) == 13:
        return "0" + cleaned[3:]

    return cleaned


class EnhancedUserAttributeSimilarityValidator(UserAttributeSimilarityValidator):
    """
    Extends Django's UserAttributeSimilarityValidator to:
    - Include phone_number by default alongside username, first_name, last_name, email.
    - Catch direct substring reuse of username, email local-part, names, or phone digits
      even when the password is long enough to slip under SequenceMatcher's ratio threshold.
    """

    DEFAULT_USER_ATTRIBUTES = (
        "username",
        "first_name",
        "last_name",
        "email",
        "phone_number",
    )

    def __init__(self, user_attributes=DEFAULT_USER_ATTRIBUTES, max_similarity=0.6, min_part_length=3):
        super().__init__(user_attributes=user_attributes, max_similarity=max_similarity)
        self.min_part_length = min_part_length

    def validate(self, password, user=None):
        if not user:
            return

        # 1. Run Django's built-in fuzzy similarity check first.
        super().validate(password, user=user)

        # 2. Catch exact substring inclusion of personal info (case-insensitive).
        lower_password = password.lower()
        digits_only_password = re.sub(r"\D+", "", password)

        field_labels = {
            "username": "username",
            "first_name": "first name",
            "last_name": "last name",
            "email": "email address",
            "phone_number": "phone number",
        }

        for attr_name in self.user_attributes:
            raw_value = getattr(user, attr_name, None)
            if not raw_value or not isinstance(raw_value, str):
                continue

            label = field_labels.get(attr_name, attr_name.replace("_", " "))

            if attr_name == "phone_number":
                phone_norm = normalize_phone_number(raw_value)
                phone_digits = re.sub(r"\D+", "", phone_norm)
                candidates = set()
                if len(phone_digits) >= 6:
                    candidates.add(phone_digits)
                    if len(phone_digits) >= 8:
                        candidates.add(phone_digits[-8:])
                for candidate in candidates:
                    if candidate in lower_password or candidate in digits_only_password:
                        raise ValidationError(
                            _("The password is too similar to the %(verbose_name)s."),
                            code="password_too_similar",
                            params={"verbose_name": label},
                        )
                continue

            value = raw_value.strip().lower()
            if attr_name == "email" and "@" in value:
                value = value.split("@", 1)[0]

            parts = [p for p in re.split(r"[\W_]+", value) if len(p) >= self.min_part_length]
            if len(value) >= self.min_part_length and value not in parts:
                parts.insert(0, value)

            for part in parts:
                if part in lower_password:
                    raise ValidationError(
                        _("The password is too similar to the %(verbose_name)s."),
                        code="password_too_similar",
                        params={"verbose_name": label},
                    )


class StrictMinimumLengthValidator(MinimumLengthValidator):
    """
    Extends Django's MinimumLengthValidator to block blank/whitespace-only
    passwords and leading/trailing space padding.
    """

    def validate(self, password, user=None):
        if not password or not password.strip():
            raise ValidationError(
                _("Your password can’t be empty or contain only spaces."),
                code="password_whitespace_only",
            )

        if password != password.strip():
            raise ValidationError(
                _("Your password can’t start or end with spaces."),
                code="password_leading_trailing_space",
            )

        super().validate(password, user=user)
