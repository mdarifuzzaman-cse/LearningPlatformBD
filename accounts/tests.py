from django.test import TestCase
from django.urls import reverse

from .forms import CustomUserRegistrationForm, UserProfileForm
from .models import CustomUser


class RegistrationValidationTests(TestCase):
    def setUp(self):
        self.existing_user = CustomUser.objects.create_user(
            username="existinguser",
            email="existing@example.com",
            password="ExistingUser@987!",
            phone_number="01711111111",
        )

    def _valid_payload(self, **overrides):
        data = {
            "username": "student_rahim",
            "email": "rahim.ict@example.com",
            "phone_number": "01712345678",
            "password1": "Tr4in!ng#2026",
            "password2": "Tr4in!ng#2026",
        }
        data.update(overrides)
        return data

    # ----------------------------------------------------------
    # Valid Registration
    # ----------------------------------------------------------

    def test_valid_registration_form_and_phone_normalization(self):
        form = CustomUserRegistrationForm(
            data=self._valid_payload(
                email="  Rahim.ICT@Example.COM  ",
                phone_number="+8801712-345678",
            )
        )
        self.assertTrue(form.is_valid(), form.errors)
        self.assertEqual(form.cleaned_data["email"], "rahim.ict@example.com")
        self.assertEqual(form.cleaned_data["phone_number"], "01712345678")

    def test_valid_registration_view_creates_student_and_allows_login(self):
        response = self.client.post(
            reverse("accounts:register"),
            data=self._valid_payload(),
        )
        self.assertRedirects(response, reverse("accounts:login"))
        user = CustomUser.objects.get(username="student_rahim")
        self.assertEqual(user.role, "STUDENT")
        self.assertEqual(user.email, "rahim.ict@example.com")
        self.assertEqual(user.phone_number, "01712345678")
        self.assertTrue(user.check_password("Tr4in!ng#2026"))

    # ----------------------------------------------------------
    # Password Rule 1: Not too similar to personal information
    # ----------------------------------------------------------

    def test_password_similar_to_username_exact_and_substring_rejected(self):
        for pw in ("arifrahman1", "arif@2026!", "MyArif#99"):
            form = CustomUserRegistrationForm(
                data=self._valid_payload(
                    username="arif",
                    password1=pw,
                    password2=pw,
                )
            )
            self.assertFalse(form.is_valid(), f"Expected '{pw}' to be rejected")
            self.assertIn("password1", form.errors)

    def test_password_similar_to_email_rejected(self):
        form = CustomUserRegistrationForm(
            data=self._valid_payload(
                email="mahmudul.hasan@gmail.com",
                password1="mahmudul#2026",
                password2="mahmudul#2026",
            )
        )
        self.assertFalse(form.is_valid())
        self.assertIn("password1", form.errors)

    def test_password_similar_to_phone_number_rejected(self):
        for pw in ("a01712345678", "Pass01712345678!", "My#12345678"):
            form = CustomUserRegistrationForm(
                data=self._valid_payload(
                    phone_number="01712345678",
                    password1=pw,
                    password2=pw,
                )
            )
            self.assertFalse(form.is_valid(), f"Expected '{pw}' to be rejected")
            self.assertIn("password1", form.errors)

    # ----------------------------------------------------------
    # Password Rule 2: At least 8 characters (no space bypass)
    # ----------------------------------------------------------

    def test_short_password_rejected_on_password1(self):
        form = CustomUserRegistrationForm(
            data=self._valid_payload(password1="Ab3#x9", password2="Ab3#x9")
        )
        self.assertFalse(form.is_valid())
        self.assertIn("password1", form.errors)
        self.assertNotIn("password2", form.errors)

    def test_whitespace_only_and_edge_space_passwords_rejected(self):
        for pw in ("        ", "   ab12 ", " Tr4in!ng#2026"):
            form = CustomUserRegistrationForm(
                data=self._valid_payload(password1=pw, password2=pw)
            )
            self.assertFalse(form.is_valid(), f"Expected '{pw!r}' to be rejected")
            self.assertIn("password1", form.errors)

    # ----------------------------------------------------------
    # Password Rule 3: Not a commonly used password
    # ----------------------------------------------------------

    def test_common_passwords_rejected(self):
        for pw in ("password123", "qwerty123", "bangladesh", "iloveyou"):
            form = CustomUserRegistrationForm(
                data=self._valid_payload(password1=pw, password2=pw)
            )
            self.assertFalse(form.is_valid(), f"Expected '{pw}' to be rejected")
            self.assertIn("password1", form.errors)

    # ----------------------------------------------------------
    # Password Rule 4: Not entirely numeric
    # ----------------------------------------------------------

    def test_numeric_only_password_rejected(self):
        form = CustomUserRegistrationForm(
            data=self._valid_payload(password1="83920174", password2="83920174")
        )
        self.assertFalse(form.is_valid())
        self.assertIn("password1", form.errors)

    # ----------------------------------------------------------
    # Confirm Password & Independent password1 Error Reporting
    # ----------------------------------------------------------

    def test_password_mismatch_still_reports_password1_rule_errors(self):
        form = CustomUserRegistrationForm(
            data=self._valid_payload(password1="1234", password2="5678")
        )
        self.assertFalse(form.is_valid())
        self.assertIn("password1", form.errors)
        self.assertIn("password2", form.errors)

    def test_strong_password_with_mismatch_reports_only_password2(self):
        form = CustomUserRegistrationForm(
            data=self._valid_payload(
                password1="Tr4in!ng#2026",
                password2="Different#2026",
            )
        )
        self.assertFalse(form.is_valid())
        self.assertNotIn("password1", form.errors)
        self.assertIn("password2", form.errors)

    # ----------------------------------------------------------
    # Username, Email Address & Phone Number Validation
    # ----------------------------------------------------------

    def test_username_min_length_and_case_insensitive_uniqueness(self):
        short_form = CustomUserRegistrationForm(data=self._valid_payload(username="ab"))
        self.assertFalse(short_form.is_valid())
        self.assertIn("username", short_form.errors)

        dup_form = CustomUserRegistrationForm(
            data=self._valid_payload(username="ExistingUser")
        )
        self.assertFalse(dup_form.is_valid())
        self.assertIn("username", dup_form.errors)

    def test_email_case_insensitive_uniqueness(self):
        form = CustomUserRegistrationForm(
            data=self._valid_payload(email="EXISTING@Example.com")
        )
        self.assertFalse(form.is_valid())
        self.assertIn("email", form.errors)

    def test_phone_number_required_format_and_uniqueness(self):
        for bad_phone in ("", "hello-world", "017123", "01212345678", "017123456789"):
            form = CustomUserRegistrationForm(
                data=self._valid_payload(phone_number=bad_phone)
            )
            self.assertFalse(form.is_valid(), f"Expected phone '{bad_phone}' to fail")
            self.assertIn("phone_number", form.errors)

        dup_phone = CustomUserRegistrationForm(
            data=self._valid_payload(phone_number="+8801711111111")
        )
        self.assertFalse(dup_phone.is_valid())
        self.assertIn("phone_number", dup_phone.errors)

    # ----------------------------------------------------------
    # Profile Form Consistency
    # ----------------------------------------------------------

    def test_profile_form_allows_own_values_and_blocks_duplicates(self):
        other = CustomUser.objects.create_user(
            username="otheruser",
            email="other@example.com",
            password="OtherUser@987!",
            phone_number="01822222222",
        )

        own_form = UserProfileForm(
            data={
                "username": self.existing_user.username,
                "first_name": "Existing",
                "last_name": "User",
                "email": self.existing_user.email,
                "phone_number": "+8801711111111",
            },
            instance=self.existing_user,
        )
        self.assertTrue(own_form.is_valid(), own_form.errors)

        dup_form = UserProfileForm(
            data={
                "username": self.existing_user.username,
                "email": other.email,
                "phone_number": other.phone_number,
            },
            instance=self.existing_user,
        )
        self.assertFalse(dup_form.is_valid())
        self.assertIn("email", dup_form.errors)
        self.assertIn("phone_number", dup_form.errors)


from django.test import override_settings


class ModernNavigationAndAccountMenuTests(TestCase):
    def setUp(self):
        self.student = CustomUser.objects.create_user(
            username="roton_student",
            email="roton@example.com",
            password="StrongPassword@2026",
            first_name="Roton",
            role="STUDENT",
        )

    def test_logged_in_navbar_has_more_drawer_and_google_style_profile_card(self):
        self.client.login(username="roton_student", password="StrongPassword@2026")
        resp = self.client.get(reverse("home"))
        self.assertEqual(resp.status_code, 200)
        self.assertContains(resp, 'id="moreMenuDrawer"')
        self.assertContains(resp, 'id="accountMenuTrigger"')
        self.assertContains(resp, 'id="accountPopupCard"')
        self.assertContains(resp, reverse("accounts:change_password"))
        self.assertContains(resp, reverse("accounts:google_login"))
        self.assertContains(resp, reverse("accounts:switch_account"))
        self.assertContains(resp, reverse("accounts:logout"))

    def test_switch_account_logs_out_and_redirects_to_login(self):
        self.client.login(username="roton_student", password="StrongPassword@2026")
        resp = self.client.get(reverse("accounts:switch_account"))
        self.assertRedirects(resp, reverse("accounts:login"))
        self.assertFalse(resp.wsgi_request.user.is_authenticated)

    def test_change_password_enforces_validators_and_updates_password(self):
        self.client.login(username="roton_student", password="StrongPassword@2026")

        # Weak password rejected
        bad = self.client.post(
            reverse("accounts:change_password"),
            data={
                "old_password": "StrongPassword@2026",
                "new_password1": "12345678",
                "new_password2": "12345678",
            },
        )
        self.assertEqual(bad.status_code, 200)

        # Strong password accepted
        ok = self.client.post(
            reverse("accounts:change_password"),
            data={
                "old_password": "StrongPassword@2026",
                "new_password1": "NewSecure#Pass99",
                "new_password2": "NewSecure#Pass99",
            },
        )
        self.assertRedirects(ok, reverse("accounts:profile"))
        self.student.refresh_from_db()
        self.assertTrue(self.student.check_password("NewSecure#Pass99"))

    @override_settings(GOOGLE_OAUTH_CLIENT_ID="", GOOGLE_OAUTH_CLIENT_SECRET="")
    def test_google_login_gracefully_redirects_when_unconfigured(self):
        resp = self.client.get(reverse("accounts:google_login"))
        self.assertRedirects(resp, reverse("accounts:login"))

    @override_settings(
        GOOGLE_OAUTH_CLIENT_ID="test-client-id.apps.googleusercontent.com",
        GOOGLE_OAUTH_CLIENT_SECRET="test-secret",
    )
    def test_google_login_redirects_to_google_with_state_and_callback_rejects_bad_state(self):
        resp = self.client.get(reverse("accounts:google_login"))
        self.assertEqual(resp.status_code, 302)
        self.assertTrue(resp["Location"].startswith("https://accounts.google.com/o/oauth2/v2/auth?"))
        self.assertIn("prompt=select_account", resp["Location"])
        self.assertIn("google_oauth_state", self.client.session)

        bad_cb = self.client.get(reverse("accounts:google_callback") + "?state=wrong&code=abc")
        self.assertRedirects(bad_cb, reverse("accounts:login"))
