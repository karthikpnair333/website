import re
import uuid
from datetime import timedelta
from decimal import Decimal

from django.core.validators import RegexValidator
from django.conf import settings
from django.db import models
from django.utils import timezone

colour = RegexValidator(r"^#[0-9a-fA-F]{6}$", "#7a1f12 പോലെ ഒരു കളർ കോഡ് നൽകുക")


location = RegexValidator(r"^-?\d{1,2}(\.\d+)?,\s*-?\d{1,3}(\.\d+)?$", "9.4026852,76.4773359 പോലെ നൽകുക")
phone_chars = RegexValidator(r"^[+\d\s-]{10,16}$", "അക്കങ്ങൾ മാത്രം നൽകുക, ഉദാ: 919XXXXXXXXX")
MAP_LINK = "https://maps.app.goo.gl/sCDNsjPi7mXkoh6FA"


INTRO_STYLES = [
    ("door", "നട തുറക്കൽ (Temple doors)"),
    ("lamp", "ദീപം തെളിയൽ (Lighting lamps)"),
    ("flower", "പുഷ്പവൃഷ്ടി (Flower shower)"),
    ("none", "ആനിമേഷൻ വേണ്ട (None)"),
]


def text(label, default="", length=200):
    return models.CharField(label, max_length=length, default=default, blank=True)


class SiteSettings(models.Model):
    """One row holding everything that appears on every page."""

    name = text("ക്ഷേത്രത്തിന്റെ പേര്", "ശ്രീ സർപ്പയക്ഷി ക്ഷേത്രം")
    subname = text("പേരിന് മുകളിലെ വരി", "ചാത്തനാട്ടുകാവ്")
    place = text("സ്ഥലം", "മിത്രക്കരി")
    hero_text = models.TextField("മുഖചിത്രത്തിനൊപ്പമുള്ള വാചകം", blank=True)
    hero_image = models.ImageField("മുഖചിത്രം", upload_to="site/", blank=True)
    logo = models.ImageField("ലോഗോ", upload_to="site/", blank=True)
    address = models.TextField("വിലാസം", blank=True)
    map_url = models.URLField("Google Maps ലിങ്ക്", default=MAP_LINK, blank=True)
    map_location = models.CharField("മാപ്പിലെ സ്ഥാനം (latitude,longitude)", max_length=50,
                                    default="9.4026852,76.4773359", blank=True, validators=[location])
    directions_label = text("ബട്ടൺ: വഴി കാണിക്കുക", "വഴി കാണിക്കുക (Directions)")
    footer_text = text("താഴത്തെ വരി", "സർപ്പയക്ഷിയമ്മ ശരണം", 300)

    bank_name = text("ബാങ്ക്, ശാഖ")
    bank_account = text("അക്കൗണ്ട് നമ്പർ")
    bank_ifsc = text("IFSC")
    upi_id = text("UPI ID", "")
    show_bank = models.BooleanField("ബാങ്ക് വിവരം സൈറ്റിൽ കാണിക്കുക", default=False)

    primary_colour = models.CharField("പ്രധാന നിറം", max_length=7, default="#6e1b10", validators=[colour])
    accent_colour = models.CharField("അലങ്കാര നിറം", max_length=7, default="#e3a21a", validators=[colour])
    background_colour = models.CharField("പശ്ചാത്തല നിറം", max_length=7, default="#fdf8ee", validators=[colour])
    custom_css = models.TextField("അധിക CSS (അറിയുമെങ്കിൽ മാത്രം)", blank=True)

    notice_label = text("തലക്കെട്ട്: അറിയിപ്പ്", "അറിയിപ്പ്")
    timing_label = text("തലക്കെട്ട്: നട സമയം", "നട തുറക്കുന്ന സമയം")
    offering_label = text("തലക്കെട്ട്: വഴിപാട്", "വഴിപാട്")
    detail_label = text("തലക്കെട്ട്: വിവരം", "വിവരം")
    price_label = text("തലക്കെട്ട്: നിരക്ക്", "നിരക്ക്")
    date_pending_label = text("തീയതി ഇല്ലാത്തപ്പോൾ", "തീയതി പിന്നീട് അറിയിക്കും")
    bank_label = text("തലക്കെട്ട്: ബാങ്ക്", "വഴിപാടിനും സംഭാവനയ്ക്കും ബാങ്ക് വിവരം")
    map_label = text("ബട്ടൺ: മാപ്പ്", "മാപ്പിൽ കാണുക")

    login_label = text("ലിങ്ക്: സ്റ്റാഫ് ലോഗിൻ", "സ്റ്റാഫ് ലോഗിൻ")
    admin_label = text("ലിങ്ക്: അഡ്മിൻ പാനൽ", "അഡ്മിൻ പാനൽ")
    edit_page_label = text("ബട്ടൺ: പേജ് തിരുത്തുക", "ഈ പേജ് തിരുത്തുക")
    edit_site_label = text("ബട്ടൺ: പൊതു വിവരം തിരുത്തുക", "പൊതു വിവരങ്ങൾ")
    account_label = text("അക്കൗണ്ട് നമ്പറിന്റെ തലക്കെട്ട്", "A/C")
    ifsc_label = text("IFSC തലക്കെട്ട്", "IFSC")
    currency_symbol = text("രൂപ ചിഹ്നം", "₹", 10)

    show_credit = models.BooleanField("ക്രെഡിറ്റ് ഭാഗം സൈറ്റിൽ കാണിക്കുക", default=True)
    credit_label = text("ക്രെഡിറ്റ്: ആദ്യ വരി", "Developed and maintained by -")
    credit_name = text("ക്രെഡിറ്റ്: സ്ഥാപനത്തിന്റെ പേര്", "AbaKus Solutions")
    credit_url = models.URLField("ക്രെഡിറ്റ് ബട്ടണിന്റെ ലിങ്ക് (hyperlink)", blank=True)

    online_booking = models.BooleanField("ഓൺലൈൻ വഴിപാട് ബുക്കിംഗ് ഫോം കാണിക്കുക", default=True)
    show_devotee_bookings = models.BooleanField("ഭക്തി: My Bookings കാണിക്കുക", default=True)
    show_devotee_settings = models.BooleanField("ഭക്തി: Account Settings കാണിക്കുക", default=True)
    show_devotee_contact = models.BooleanField("ഭക്തി: Contact Details കാണിക്കുക", default=True)
    show_temple_calendar = models.BooleanField("ടെംപിൾ കലണ്ടർ കാണിക്കുക", default=True)
    booking_menu_label = text("മെനു: ബുക്കിംഗ്", "വഴിപാട് ബുക്കിംഗ്", 60)
    whatsapp_number = models.CharField(
        "ക്ഷേത്രത്തിന്റെ WhatsApp നമ്പർ", max_length=20, blank=True, validators=[phone_chars],
        help_text="91 ചേർത്ത് നൽകുക, ഉദാ: 919XXXXXXXXX. ഒഴിച്ചിട്ടാൽ WhatsApp ബട്ടണുകൾ സൈറ്റിൽ കാണില്ല.")
    whatsapp_label = text("ബട്ടൺ: WhatsApp", "Book/Enquire through WhatsApp", 60)
    whatsapp_message = models.TextField(
        "WhatsApp തുറക്കുമ്പോൾ ആദ്യം വരുന്ന സന്ദേശം", blank=True,
        default="നമസ്കാരം, വഴിപാട് ബുക്ക് ചെയ്യാൻ ആഗ്രഹിക്കുന്നു.")
    whatsapp_bill_intro = models.TextField(
        "ബിൽ സന്ദേശത്തിന്റെ ആദ്യ വരി", blank=True,
        default="നമസ്കാരം {name}, താങ്കളുടെ വഴിപാട് ബുക്കിംഗ് സ്ഥിരീകരിച്ചിരിക്കുന്നു.",
        help_text="{name} എന്ന് എഴുതിയാൽ ഭക്തന്റെ പേര് തനിയെ വരും.")
    whatsapp_bill_footer = text("ബിൽ സന്ദേശത്തിന്റെ അവസാന വരി", "സർപ്പയക്ഷിയമ്മ ശരണം", 300)

    intro_style = models.CharField("തുടക്കത്തിലെ ആനിമേഷൻ", max_length=10, choices=INTRO_STYLES, default="door")
    intro_text = text("ആനിമേഷനിലെ വാചകം", "സർപ്പയക്ഷിയമ്മ ശരണം")
    skip_label = text("ബട്ടൺ: ആനിമേഷൻ ഒഴിവാക്കുക", "Skip")

    class Meta:
        verbose_name = verbose_name_plural = "1. പൊതു വിവരങ്ങളും ഡിസൈനും"

    def __str__(self):
        return "പൊതു വിവരങ്ങൾ"

    def save(self, *args, **kwargs):
        self.pk = 1
        super().save(*args, **kwargs)


class Ordered(models.Model):
    order = models.PositiveIntegerField("ക്രമം", default=10)
    published = models.BooleanField("സൈറ്റിൽ കാണിക്കുക", default=True)

    class Meta:
        abstract = True
        ordering = ["order", "id"]


class Page(Ordered):
    KINDS = [
        ("text", "സാധാരണ പേജ്"),
        ("offerings", "വഴിപാട് പട്ടിക ഉള്ളത്"),
        ("timings", "സമയവിവര പട്ടിക ഉള്ളത്"),
        ("events", "വിശേഷ ദിവസങ്ങൾ ഉള്ളത്"),
        ("contacts", "ബന്ധപ്പെടാനുള്ളവരുടെ പട്ടിക ഉള്ളത്"),
        ("map", "വഴിയും Google Map-ഉം ഉള്ളത്"),
    ]
    title = models.CharField("തലക്കെട്ട്", max_length=200)
    menu_title = models.CharField("മെനുവിലെ പേര്", max_length=60)
    slug = models.SlugField("വിലാസം (ഇംഗ്ലീഷിൽ)", unique=True, help_text="'home' എന്നത് ആദ്യ പേജാണ്")
    kind = models.CharField("പേജ് തരം", max_length=20, choices=KINDS, default="text")
    intro = models.TextField("ആമുഖം", blank=True)

    class Meta(Ordered.Meta):
        verbose_name = "പേജ്"
        verbose_name_plural = "2. പേജുകളും ഉള്ളടക്കവും"

    def __str__(self):
        return self.title

    def get_absolute_url(self):
        from django.urls import reverse
        return reverse("home") if self.slug == "home" else reverse("page", args=[self.slug])


class Section(Ordered):
    page = models.ForeignKey(Page, models.CASCADE, related_name="sections", verbose_name="പേജ്")
    heading = models.CharField("ഉപതലക്കെട്ട്", max_length=200, blank=True)
    body = models.TextField("വിവരണം", blank=True, help_text="ഖണ്ഡികകൾക്കിടയിൽ ഒരു വരി ഒഴിച്ചിടുക")
    image = models.ImageField("ചിത്രം", upload_to="sections/", blank=True)

    class Meta(Ordered.Meta):
        verbose_name = "ഭാഗം"
        verbose_name_plural = "ഭാഗങ്ങൾ"

    def __str__(self):
        return self.heading or f"ഭാഗം {self.order}"


class Photo(Ordered):
    page = models.ForeignKey(Page, models.CASCADE, related_name="photos", verbose_name="പേജ്")
    image = models.ImageField("ചിത്രം", upload_to="photos/")
    caption = models.CharField("അടിക്കുറിപ്പ്", max_length=200, blank=True)

    class Meta(Ordered.Meta):
        verbose_name = "ഫോട്ടോ"
        verbose_name_plural = "ഫോട്ടോകൾ"

    def __str__(self):
        return self.caption or self.image.name


class Timing(Ordered):
    label = models.CharField("വിവരണം", max_length=150)
    time = models.CharField("സമയം", max_length=60)

    class Meta(Ordered.Meta):
        verbose_name = "സമയം"
        verbose_name_plural = "3. നട സമയം"

    def __str__(self):
        return f"{self.label} {self.time}"


class Offering(Ordered):
    deity = models.CharField("ദേവത", max_length=100)
    name = models.CharField("വഴിപാട്", max_length=200)
    details = models.TextField("വിവരം / ഫലം", blank=True)
    price = models.CharField("നിരക്ക് (₹)", max_length=30, blank=True)

    class Meta(Ordered.Meta):
        verbose_name = "വഴിപാട്"
        verbose_name_plural = "4. വഴിപാടുകളും നിരക്കും"

    def __str__(self):
        return f"{self.deity}: {self.name}"


class Event(Ordered):
    title = models.CharField("വിശേഷം", max_length=200)
    start_date = models.DateField("തീയതി (തുടക്കം)", null=True, blank=True)
    end_date = models.DateField("തീയതി (അവസാനം)", null=True, blank=True)
    details = models.TextField("വിവരം", blank=True)

    class Meta(Ordered.Meta):
        verbose_name = "വിശേഷ ദിവസം"
        verbose_name_plural = "5. വിശേഷ ദിവസങ്ങളും തീയതികളും"

    def __str__(self):
        return self.title

    def clean(self):
        from django.core.exceptions import ValidationError
        if self.end_date and not self.start_date:
            raise ValidationError({"start_date": "തുടക്ക തീയതി നൽകുക"})
        if self.end_date and self.end_date < self.start_date:
            raise ValidationError({"end_date": "അവസാന തീയതി തുടക്കത്തിന് മുമ്പാകരുത്"})

    @property
    def date_text(self):
        """Empty once the date has passed, so old dates never stay on the site."""
        last = self.end_date or self.start_date
        if not self.start_date or last < timezone.localdate():
            return ""
        shown = self.start_date.strftime("%d-%m-%Y")
        if self.end_date and self.end_date != self.start_date:
            shown += " – " + self.end_date.strftime("%d-%m-%Y")
        return shown


class Notice(Ordered):
    message = models.TextField("അറിയിപ്പ്")
    show_until = models.DateField("ഈ തീയതി വരെ കാണിക്കുക", null=True, blank=True)

    class Meta(Ordered.Meta):
        verbose_name = "അറിയിപ്പ്"
        verbose_name_plural = "6. അറിയിപ്പുകൾ"

    def __str__(self):
        return self.message[:60]


class Contact(Ordered):
    role = models.CharField("സ്ഥാനം", max_length=150)
    name = models.CharField("പേര്", max_length=150)
    phones = models.CharField("ഫോൺ (കോമ ഇട്ട്)", max_length=150, blank=True)

    class Meta(Ordered.Meta):
        verbose_name = "വ്യക്തി"
        verbose_name_plural = "7. ഭാരവാഹികളും ഫോൺ നമ്പറും"

    def __str__(self):
        return f"{self.role}: {self.name}"

    @property
    def phone_list(self):
        return [p.strip() for p in self.phones.split(",") if p.strip()]


def only_digits(value):
    return re.sub(r"\D", "", value or "")


def price_value(text_value):
    """'₹1,000' -> Decimal(1000). Anything that is not a plain number gives None."""
    cleaned = re.sub(r"[₹,\s]|Rs\.?", "", text_value or "")
    return Decimal(cleaned) if re.fullmatch(r"\d+(\.\d{1,2})?", cleaned) else None


class Booking(models.Model):
    """An online booking request. The temple confirms it, then sends the bill on WhatsApp."""

    STATUS = [("pending", "Pending / കാത്തിരിക്കുന്നു"), ("paid", "Paid / പണം ലഭിച്ചു"),
              ("verified", "Verified / സ്ഥിരീകരിച്ചു"), ("cancelled", "റദ്ദാക്കി")]
    token = models.UUIDField(default=uuid.uuid4, unique=True, editable=False)
    devotee = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True,
                                related_name="temple_bookings", verbose_name="ഭക്ത അക്കൗണ്ട്")
    created_at = models.DateTimeField("ബുക്ക് ചെയ്ത സമയം", default=timezone.now)
    name = models.CharField("പേര്", max_length=150)
    phone = models.CharField("WhatsApp നമ്പർ", max_length=15,
                             help_text="91 ഉൾപ്പെടെ അക്കങ്ങൾ മാത്രം. ബിൽ ഈ നമ്പറിലേക്ക് അയയ്ക്കും.")
    nakshatra = models.CharField("നക്ഷത്രം", max_length=60, blank=True)
    address = models.TextField("വിലാസം", blank=True)
    items = models.TextField("വഴിപാടുകൾ", help_text="ഓരോ വഴിപാടും ഓരോ വരിയിൽ")
    amount = models.DecimalField("ആകെ തുക (₹)", max_digits=10, decimal_places=2, null=True, blank=True)
    preferred_date = models.DateField("വഴിപാട് നടത്തേണ്ട തീയതി", null=True, blank=True)
    notes = models.TextField("കുറിപ്പ്", blank=True)
    status = models.CharField("സ്ഥിതി", max_length=10, choices=STATUS, default="pending")
    bill_sent_at = models.DateTimeField("ബിൽ അയച്ച സമയം", null=True, blank=True)

    class Meta:
        ordering = ["-created_at", "-id"]
        verbose_name = "ബുക്കിംഗ്"
        verbose_name_plural = "8. ഓൺലൈൻ ബുക്കിംഗുകൾ"

    def __str__(self):
        return f"{self.bill_no} {self.name}"

    @property
    def bill_no(self):
        return f"CHK{self.pk:03d}" if self.pk else ""

    @property
    def has_bill(self):
        return self.amount is not None and not self.is_expired

    @property
    def is_expired(self):
        return self.created_at < timezone.now() - timedelta(days=7)

    @property
    def expires_at(self):
        return self.created_at + timedelta(days=7)

    @property
    def amount_text(self):
        if self.amount is None:
            return ""
        return f"{self.amount:,.2f}".removesuffix(".00")


class DevoteeProfile(models.Model):
    user = models.OneToOneField(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="devotee_profile")
    name = models.CharField("പേര്", max_length=150)
    age = models.PositiveSmallIntegerField("പ്രായം", null=True, blank=True)
    date_of_birth = models.DateField("ജനന തീയതി", null=True, blank=True)
    nakshatra = models.CharField("നക്ഷത്രം", max_length=60, blank=True)
    address = models.TextField("വിലാസം", blank=True)
    phone = models.CharField("ഫോൺ നമ്പർ", max_length=20, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = "ഭക്ത പ്രൊഫൈൽ"
        verbose_name_plural = "ഭക്ത പ്രൊഫൈലുകൾ"


class Enquiry(models.Model):
    name = models.CharField("പേര്", max_length=150)
    phone = models.CharField("ഫോൺ", max_length=30, blank=True)
    email = models.EmailField("ഇമെയിൽ", blank=True)
    subject = models.CharField("വിഷയം", max_length=200)
    message = models.TextField("സന്ദേശം")
    status = models.CharField("നില", max_length=20, choices=[("new", "പുതിയത്"), ("replied", "മറുപടി നൽകി"), ("closed", "അടച്ചു")], default="new")
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]
        verbose_name = "പൊതു ചോദ്യം"
        verbose_name_plural = "പൊതു ചോദ്യങ്ങൾ"


class AstrologyResource(models.Model):
    title = models.CharField("തലക്കെട്ട്", max_length=200)
    description = models.TextField("വിവരണം", blank=True)
    document = models.FileField("ജ്യോതിഷ ഡാറ്റ / രേഖ", upload_to="astrology/", blank=True)
    content = models.TextField("റഫറൻസ് എഴുത്ത്", blank=True)
    enabled = models.BooleanField("ഉപയോഗിക്കുക", default=True)
    uploaded_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = "ജ്യോതിഷ റഫറൻസ്"
        verbose_name_plural = "ജ്യോതിഷ റഫറൻസുകൾ"


class AstrologyRequest(models.Model):
    STATUS = [("new", "പുതിയത്"), ("paid", "പണം ലഭിച്ചു"), ("completed", "ഫലം തയ്യാറായി"), ("cancelled", "റദ്ദാക്കി")]
    devotee = models.ForeignKey(DevoteeProfile, on_delete=models.SET_NULL, null=True, blank=True, related_name="astrology_requests")
    name = models.CharField("പേര്", max_length=150)
    birth_date = models.DateField("ജനന തീയതി")
    birth_time = models.TimeField("ജനന സമയം", null=True, blank=True)
    birth_place = models.CharField("ജനന സ്ഥലം", max_length=150, blank=True)
    nakshatra = models.CharField("നക്ഷത്രം", max_length=60)
    request_type = models.CharField("സേവനം", max_length=100, default="ജാതക പ്രവചനം")
    result = models.TextField("പ്രവചനം", blank=True)
    status = models.CharField("നില", max_length=20, choices=STATUS, default="new")
    fee = models.DecimalField("ഫീസ്", max_digits=10, decimal_places=2, default=0)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]
        verbose_name = "ജ്യോതിഷ അഭ്യർത്ഥന"
        verbose_name_plural = "ജ്യോതിഷ അഭ്യർത്ഥനകൾ"
