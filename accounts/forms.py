import re

from django import forms
from django.contrib.auth import password_validation
from django.contrib.auth.forms import (
    AuthenticationForm,
    UserCreationForm,
)
from django.core.exceptions import ValidationError
from django.db.models import Q

from .models import CustomUser
from .validators import normalize_phone_number


USERNAME_REGEX = re.compile(r"^[\w.@+-]+$")
BD_PHONE_REGEX = re.compile(r"^01[3-9]\d{8}$")
INTL_PHONE_REGEX = re.compile(r"^\+(?!88)[1-9]\d{9,13}$")


def _clean_username_value(raw_username, exclude_pk=None):
    username = (raw_username or "").strip()

    if len(username) < 3:
        raise forms.ValidationError(
            "Username must be at least 3 characters long."
        )

    if any(ch.isspace() for ch in username):
        raise forms.ValidationError(
            "Username cannot contain spaces."
        )

    if not USERNAME_REGEX.match(username):
        raise forms.ValidationError(
            "Username may contain only letters, numbers, and @/./+/-/_ characters."
        )

    qs = CustomUser.objects.filter(username__iexact=username)
    if exclude_pk is not None:
        qs = qs.exclude(pk=exclude_pk)
    if qs.exists():
        raise forms.ValidationError(
            "A user with that username already exists."
        )

    return username


def _clean_email_value(raw_email, exclude_pk=None):
    email = (raw_email or "").strip().lower()

    if not email:
        raise forms.ValidationError(
            "Email address is required."
        )

    qs = CustomUser.objects.filter(email__iexact=email)
    if exclude_pk is not None:
        qs = qs.exclude(pk=exclude_pk)
    if qs.exists():
        raise forms.ValidationError(
            "An account with this email address already exists."
        )

    return email


def _clean_phone_value(raw_phone, required=True, exclude_pk=None):
    raw_phone = (raw_phone or "").strip()

    if not raw_phone:
        if required:
            raise forms.ValidationError(
                "Phone number is required."
            )
        return ""

    normalized = normalize_phone_number(raw_phone)

    if not (BD_PHONE_REGEX.match(normalized) or INTL_PHONE_REGEX.match(normalized)):
        raise forms.ValidationError(
            "Please enter a valid Bangladeshi mobile number (e.g. 01712345678 or +8801712345678)."
        )

    phone_query = Q(phone_number=normalized)
    if BD_PHONE_REGEX.match(normalized):
        phone_query |= Q(phone_number=f"+88{normalized}") | Q(phone_number=f"88{normalized}")

    qs = CustomUser.objects.filter(phone_query)
    if exclude_pk is not None:
        qs = qs.exclude(pk=exclude_pk)
    if qs.exists():
        raise forms.ValidationError(
            "An account with this phone number already exists."
        )

    return normalized


# ==========================================================
# USER REGISTRATION FORM
# ==========================================================

class CustomUserRegistrationForm(UserCreationForm):

    email = forms.EmailField(
        required=True,
        widget=forms.EmailInput(
            attrs={
                "class": "form-control",
                "placeholder": "Enter your email address",
                "autocomplete": "email",
            }
        ),
    )

    phone_number = forms.CharField(
        required=True,
        max_length=15,
        widget=forms.TextInput(
            attrs={
                "class": "form-control",
                "placeholder": "e.g. 01712345678",
                "inputmode": "tel",
                "autocomplete": "tel",
            }
        ),
    )

    class Meta:

        model = CustomUser

        fields = (
            "username",
            "first_name",
            "last_name",
            "email",
            "phone_number",
            "profile_picture",
            "password1",
            "password2",
        )

        widgets = {

            "username": forms.TextInput(
                attrs={
                    "class": "form-control",
                    "placeholder": "Enter your username (min. 3 characters)",
                    "autocomplete": "username",
                    "minlength": "3",
                }
            ),

            "first_name": forms.TextInput(
                attrs={
                    "class": "form-control",
                    "placeholder": "First name (shown on certificates)",
                }
            ),

            "last_name": forms.TextInput(
                attrs={
                    "class": "form-control",
                    "placeholder": "Last name (shown on certificates)",
                }
            ),

            "profile_picture": forms.ClearableFileInput(
                attrs={
                    "class": "form-control",
                    "accept": "image/*",
                }
            ),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)

        self.fields["username"].help_text = (
            "Minimum 3 characters. Letters, digits and @/./+/-/_ only (no spaces)."
        )

        self.fields["password1"].widget.attrs.update(
            {
                "class": "form-control",
                "placeholder": "Create a strong password (min. 8 characters)",
                "autocomplete": "new-password",
            }
        )

        self.fields["password2"].widget.attrs.update(
            {
                "class": "form-control",
                "placeholder": "Re-enter your password",
                "autocomplete": "new-password",
            }
        )

    def clean_username(self):
        return _clean_username_value(self.cleaned_data.get("username"))

    def clean_email(self):
        return _clean_email_value(self.cleaned_data.get("email"))

    def clean_phone_number(self):
        return _clean_phone_value(
            self.cleaned_data.get("phone_number"),
            required=True,
        )

    def validate_password_for_user(self, user, password_field_name="password1"):
        """
        Validate password1 against AUTH_PASSWORD_VALIDATORS and attach any
        password-policy errors directly to password1 (not password2), even when
        password1 and password2 do not yet match.
        """
        password = self.cleaned_data.get("password1")
        if not password:
            return

        # Build a temporary user context falling back to raw POST values if a
        # personal-info field failed its own validation, so similarity rules
        # are still enforced accurately.
        check_user = CustomUser(
            username=self.cleaned_data.get("username") or (self.data.get("username") or "").strip(),
            first_name=self.cleaned_data.get("first_name") or (self.data.get("first_name") or "").strip(),
            last_name=self.cleaned_data.get("last_name") or (self.data.get("last_name") or "").strip(),
            email=self.cleaned_data.get("email") or (self.data.get("email") or "").strip().lower(),
            phone_number=self.cleaned_data.get("phone_number") or (self.data.get("phone_number") or "").strip(),
        )

        try:
            password_validation.validate_password(password, check_user)
        except ValidationError as error:
            self.add_error("password1", error)


# ==========================================================
# LOGIN FORM
# ==========================================================

class LoginForm(AuthenticationForm):

    username = forms.CharField(
        widget=forms.TextInput(
            attrs={
                "class": "form-control",
                "placeholder": "Username",
                "autocomplete": "username",
            }
        )
    )

    password = forms.CharField(
        widget=forms.PasswordInput(
            attrs={
                "class": "form-control",
                "placeholder": "Password",
                "autocomplete": "current-password",
            }
        )
    )


# ==========================================================
# USER PROFILE UPDATE FORM
# ==========================================================

class UserProfileForm(forms.ModelForm):

    email = forms.EmailField(
        required=True,
        widget=forms.EmailInput(
            attrs={
                "class": "form-control",
                "placeholder": "Email address",
            }
        ),
    )

    class Meta:

        model = CustomUser

        fields = (
            "username",
            "first_name",
            "last_name",
            "email",
            "phone_number",
            "profile_picture",
        )

        widgets = {

            "username": forms.TextInput(
                attrs={
                    "class": "form-control",
                    "placeholder": "Username",
                }
            ),

            "first_name": forms.TextInput(
                attrs={
                    "class": "form-control",
                    "placeholder": "First name",
                }
            ),

            "last_name": forms.TextInput(
                attrs={
                    "class": "form-control",
                    "placeholder": "Last name",
                }
            ),

            "phone_number": forms.TextInput(
                attrs={
                    "class": "form-control",
                    "placeholder": "e.g. 01712345678",
                    "inputmode": "tel",
                }
            ),

            "profile_picture": forms.ClearableFileInput(
                attrs={
                    "class": "form-control",
                    "accept": "image/*",
                }
            ),
        }

    def clean_username(self):
        return _clean_username_value(
            self.cleaned_data.get("username"),
            exclude_pk=self.instance.pk,
        )

    def clean_email(self):
        return _clean_email_value(
            self.cleaned_data.get("email"),
            exclude_pk=self.instance.pk,
        )

    def clean_phone_number(self):
        return _clean_phone_value(
            self.cleaned_data.get("phone_number"),
            required=False,
            exclude_pk=self.instance.pk,
        )
