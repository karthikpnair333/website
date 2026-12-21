from datetime import timedelta

from django import forms
from django.contrib.auth.models import Group, User
from django.core.management import call_command
from django.test import TestCase, override_settings
from django.utils import timezone

from .models import Event, Page, SiteSettings


class SiteTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        import tempfile
        with override_settings(MEDIA_ROOT=tempfile.mkdtemp()):
            call_command("seed", verbosity=0)

    def test_every_page_opens(self):
        for page in Page.objects.all():
            self.assertEqual(self.client.get(page.get_absolute_url()).status_code, 200, page.slug)

    def test_bank_details_hidden_until_enabled(self):
        self.assertNotContains(self.client.get("/contact/"), "12420100056296")
        SiteSettings.objects.update(show_bank=True)
        self.assertContains(self.client.get("/contact/"), "12420100056296")

    def test_credit_link_is_set_from_admin(self):
        SiteSettings.objects.update(credit_url="https://example.com/")
        self.assertContains(self.client.get("/"), 'href="https://example.com/"')

    def test_directions_page_has_map(self):
        response = self.client.get("/vazhi/")
        self.assertContains(response, "output=embed")
        self.assertContains(response, "destination=9.4026852")

    def test_only_superuser_sees_and_uses_animation_selector(self):
        self.assertNotContains(self.client.get("/"), "set-intro")
        self.assertEqual(self.client.post("/set-intro/", {"style": "lamp"}).status_code, 403)
        self.client.force_login(User.objects.create_user("staff", password="x-Temple-9182", is_staff=True))
        self.assertNotContains(self.client.get("/"), "set-intro")
        self.assertEqual(self.client.post("/set-intro/", {"style": "lamp"}).status_code, 403)
        self.client.force_login(User.objects.create_superuser("chief", password="x-Temple-9182"))
        self.assertContains(self.client.get("/"), "set-intro")
        self.client.post("/set-intro/", {"style": "lamp"})
        self.assertContains(self.client.get("/"), "opening-lamp")

    def _editor(self):
        user = User.objects.create_user("editor", password="x-Temple-9182", is_staff=True)
        user.groups.add(Group.objects.get(name="വെബ്സൈറ്റ് എഡിറ്റർ"))
        self.client.force_login(user)

    def test_manage_needs_staff_login(self):
        self.assertRedirects(self.client.get("/manage/"), "/manage/login/?next=/manage/")
        self.client.force_login(User.objects.create_user("visitor", password="x-Temple-9182"))
        self.assertEqual(self.client.get("/manage/").status_code, 302)

    def test_manage_pages_open(self):
        self._editor()
        home = Page.objects.get(slug="home")
        for url in ["/manage/", "/manage/site/", "/manage/pages/", "/manage/pages/new/", f"/manage/pages/{home.pk}/",
                    "/manage/notices/", "/manage/timings/", "/manage/offerings/", "/manage/events/", "/manage/contacts/"]:
            self.assertEqual(self.client.get(url).status_code, 200, url)

    def test_credit_checkbox_hides_credit(self):
        self._editor()
        form = self.client.get("/manage/site/").context["form"]
        data = {}
        for name, field in form.fields.items():
            if isinstance(field, forms.ImageField):
                continue
            value = form[name].value()
            if isinstance(field, forms.BooleanField):
                if value:
                    data[name] = "on"
            else:
                data[name] = "" if value is None else value
        self.assertIn("show_credit", data)
        self.assertContains(self.client.get("/"), "AbaKus")
        del data["show_credit"]
        self.assertEqual(self.client.post("/manage/site/", data).status_code, 302)
        self.assertNotContains(self.client.get("/"), "AbaKus")
        self.assertFalse(SiteSettings.objects.get().show_credit)

    def test_add_notice_from_manage_page(self):
        self._editor()
        data = {"form-TOTAL_FORMS": "1", "form-INITIAL_FORMS": "0", "form-MIN_NUM_FORMS": "0",
                "form-MAX_NUM_FORMS": "1000", "form-0-message": "പുതിയ അറിയിപ്പ്", "form-0-order": "10",
                "form-0-published": "on"}
        self.assertEqual(self.client.post("/manage/notices/", data).status_code, 302)
        self.assertContains(self.client.get("/"), "പുതിയ അറിയിപ്പ്")

    def test_quick_notice(self):
        self._editor()
        self.client.post("/manage/notice/quick/", {"message": "ഇന്ന് നട അടച്ചിരിക്കും", "show_until": ""})
        self.assertContains(self.client.get("/"), "ഇന്ന് നട അടച്ചിരിക്കും")

    def test_new_page_and_reserved_address(self):
        self._editor()
        base = {"title": "ഗാലറി", "menu_title": "ഗാലറി", "slug": "gallery", "kind": "text", "intro": "",
                "order": "90", "published": "on"}
        self.assertEqual(self.client.post("/manage/pages/new/", base).status_code, 302)
        self.assertEqual(self.client.get("/gallery/").status_code, 200)
        self.assertEqual(self.client.post("/manage/pages/new/", {**base, "slug": "manage"}).status_code, 200)
        self.assertFalse(Page.objects.filter(slug="manage").exists())

    def test_home_page_cannot_be_deleted(self):
        self._editor()
        home = Page.objects.get(slug="home")
        self.client.post(f"/manage/pages/{home.pk}/delete/")
        self.assertTrue(Page.objects.filter(pk=home.pk).exists())

    def test_past_dates_are_not_shown(self):
        today = timezone.localdate()
        self.assertEqual(Event(start_date=today - timedelta(days=1)).date_text, "")
        self.assertNotEqual(Event(start_date=today).date_text, "")

    def test_admin_screens_open(self):
        self.client.force_login(User.objects.create_superuser("boss", password="x-Temple-9182"))
        for name in ["sitesettings", "page", "timing", "offering", "event", "notice", "contact"]:
            self.assertEqual(self.client.get(f"/admin/website/{name}/").status_code, 200, name)
        home = Page.objects.get(slug="home")
        self.assertEqual(self.client.get(f"/admin/website/page/{home.pk}/change/").status_code, 200)


class WhatsAppBookingTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        import tempfile
        with override_settings(MEDIA_ROOT=tempfile.mkdtemp()):
            call_command("seed", verbosity=0)

    def _form(self, **extra):
        from .models import Offering
        offering = Offering.objects.create(deity="ടെസ്റ്റ്", name="പുഷ്പാഞ്ജലി", price="50")
        return {"name": "രാമൻ", "phone": "98765 43210", "nakshatra": "കാർത്തിക", "address": "", "other": "",
                "offerings": [offering.pk], "preferred_date": "", "website": "", **extra}, offering

    def test_no_whatsapp_button_until_number_is_set(self):
        self.assertNotContains(self.client.get("/"), "wa.me")
        SiteSettings.objects.update(whatsapp_number="919876500000")
        page = self.client.get("/")
        self.assertContains(page, "https://wa.me/919876500000?text=")
        self.assertContains(self.client.get(Page.objects.filter(kind="offerings").first().get_absolute_url()), "wa.me/919876500000")

    def test_booking_creates_request_and_status_page(self):
        from .models import Booking
        data, offering = self._form()
        response = self.client.post("/booking/", data)
        entry = Booking.objects.get()
        self.assertRedirects(response, f"/booking/{entry.token}/")
        self.assertEqual(entry.phone, "919876543210")
        self.assertEqual(entry.status, "new")
        self.assertEqual(entry.amount, 50)
        self.assertContains(self.client.get(f"/booking/{entry.token}/"), "ബുക്കിംഗ് അഭ്യർത്ഥന ലഭിച്ചു")

    def test_spam_and_bad_numbers_rejected(self):
        from .models import Booking
        data, _ = self._form(website="http://spam")
        self.client.post("/booking/", data)
        data, _ = self._form(phone="123")
        self.client.post("/booking/", data)
        self.assertEqual(Booking.objects.count(), 0)

    def test_booking_form_can_be_switched_off(self):
        SiteSettings.objects.update(online_booking=False)
        self.assertEqual(self.client.get("/booking/").status_code, 404)

    def test_staff_sends_bill_only_after_confirming(self):
        from urllib.parse import parse_qs, urlparse
        from .models import Booking
        entry = Booking.objects.create(name="ലക്ഷ്മി", phone="919876543210", items="പുഷ്പാഞ്ജലി – ₹50", amount=50)
        user = User.objects.create_user("editor2", password="x-Temple-9182", is_staff=True)
        user.groups.add(Group.objects.get(name="വെബ്സൈറ്റ് എഡിറ്റർ"))
        self.client.force_login(user)
        self.assertEqual(self.client.get("/manage/bookings/").status_code, 200)
        self.assertEqual(self.client.get(f"/manage/bookings/{entry.pk}/").status_code, 200)
        self.client.post(f"/manage/bookings/{entry.pk}/send/")
        entry.refresh_from_db()
        self.assertIsNone(entry.bill_sent_at)
        self.client.post(f"/manage/bookings/{entry.pk}/status/", {"status": "confirmed"})
        response = self.client.post(f"/manage/bookings/{entry.pk}/send/")
        self.assertEqual(response.status_code, 302)
        target = urlparse(response["Location"])
        self.assertEqual((target.netloc, target.path), ("wa.me", "/919876543210"))
        text = parse_qs(target.query)["text"][0]
        self.assertIn("ലക്ഷ്മി", text)
        self.assertIn("₹50", text)
        entry.refresh_from_db()
        self.assertIsNotNone(entry.bill_sent_at)
        self.assertContains(self.client.get(f"/booking/{entry.token}/"), "ബിൽ")

    def test_visitors_cannot_use_staff_booking_pages(self):
        self.assertEqual(self.client.get("/manage/bookings/").status_code, 302)
        self.assertEqual(self.client.post("/manage/bookings/1/send/").status_code, 302)

    def test_number_cleaning(self):
        from .whatsapp import clean_number
        self.assertEqual(clean_number("098765 43210"), "919876543210")
        self.assertEqual(clean_number("+91 98765-43210"), "919876543210")
        self.assertEqual(clean_number("12345"), "")
