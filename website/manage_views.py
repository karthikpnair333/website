"""A simple management area for temple staff, so they never need the Django admin.

Everything here is plain forms over the same models the admin uses.
"""
import io
from datetime import timedelta
from functools import wraps
from pathlib import Path

from django import forms
from django.contrib import messages
from django.contrib.auth.decorators import user_passes_test
from django.contrib.auth.forms import AuthenticationForm
from django.core.exceptions import PermissionDenied
from django.core.files.uploadedfile import InMemoryUploadedFile, UploadedFile
from django.db import transaction
from django.db.models import Q
from django.forms import inlineformset_factory, modelformset_factory
from django.http import Http404
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.utils import timezone
from django.views.decorators.http import require_POST
from PIL import Image, ImageOps

from . import whatsapp
from .models import Booking, Contact, Event, Notice, Offering, Page, Photo, Section, SiteSettings, Timing

staff_required = user_passes_test(lambda u: u.is_active and u.is_staff, login_url="manage-login")


def can(user, model, action="change"):
    return user.has_perm(f"website.{action}_{model._meta.model_name}")


def need(model, action="change"):
    """Staff only, and only with the matching permission."""
    def decorator(view):
        @staff_required
        @wraps(view)
        def wrapper(request, *args, **kwargs):
            if not can(request.user, model, action):
                raise PermissionDenied
            return view(request, *args, **kwargs)
        return wrapper
    return decorator


# ---------------------------------------------------------------- forms

def shrink(upload, limit=1600):
    """Phone photos are huge; keep uploads light so the site stays fast."""
    try:
        image = Image.open(upload)
        fmt = image.format
        if fmt not in ("JPEG", "PNG", "WEBP"):
            return upload
        if upload.size < 400_000 and max(image.size) <= limit:
            upload.seek(0)
            return upload
        image = ImageOps.exif_transpose(image)
        image.thumbnail((limit, limit))
        buffer = io.BytesIO()
        if fmt == "PNG":
            image.save(buffer, "PNG", optimize=True)
            extension, content_type = "png", "image/png"
        else:
            image.convert("RGB").save(buffer, "JPEG", quality=85, optimize=True)
            extension, content_type = "jpg", "image/jpeg"
    except Exception:
        upload.seek(0)
        return upload
    buffer.seek(0)
    name = f"{Path(upload.name).stem}.{extension}"
    return InMemoryUploadedFile(buffer, None, name, content_type, buffer.getbuffer().nbytes, None)


class StyledForm(forms.ModelForm):
    """Bootstrap look, date pickers, and automatic photo shrinking."""

    ROWS = {"body": 8, "intro": 4, "hero_text": 4}

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        for name, field in self.fields.items():
            if isinstance(field, forms.ImageField):
                field.widget = forms.FileInput(attrs={"accept": "image/*"})
            elif isinstance(field, forms.DateField):
                field.widget = forms.DateInput(format="%Y-%m-%d", attrs={"type": "date"})
            widget = field.widget
            if isinstance(widget, forms.CheckboxInput):
                widget.attrs["class"] = "form-check-input"
            elif isinstance(widget, forms.Select):
                widget.attrs["class"] = "form-select"
            else:
                widget.attrs["class"] = "form-control"
            if isinstance(widget, forms.Textarea):
                widget.attrs["rows"] = self.ROWS.get(name, 3)

    def clean(self):
        cleaned = super().clean()
        for name, field in self.fields.items():
            value = cleaned.get(name)
            if isinstance(field, forms.ImageField) and isinstance(value, UploadedFile):
                cleaned[name] = shrink(value)
        return cleaned

    def col(self, bound):
        widget = bound.field.widget
        limit = getattr(bound.field, "max_length", None)
        if bound.name in ("whatsapp_number", "whatsapp_label", "booking_menu_label"):
            return "col-12 col-md-6"
        if isinstance(widget, forms.Textarea):
            return "col-12"
        if isinstance(widget, forms.CheckboxInput):
            return "col-12 col-md-6" if len(str(bound.label)) > 20 else "col-6 col-md-3"
        if isinstance(widget, forms.NumberInput):
            return "col-6 col-md-2"
        if isinstance(widget, forms.DateInput):
            return "col-6 col-md-3"
        if limit and limit <= 60:
            return "col-6 col-md-3"
        return "col-12 col-md-6"

    def layout(self):
        items = []
        for name in self.fields:
            if name == "DELETE":
                continue
            bound = self[name]
            if not bound.is_hidden:
                items.append((bound, self.col(bound)))
        return items


RESERVED_SLUGS = {"manage", "admin", "set-intro", "static", "media", "booking"}


class PageForm(StyledForm):
    class Meta:
        model = Page
        fields = ["title", "menu_title", "intro", "order", "published"]

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        if self.instance.slug == "home":
            self.fields.pop("published", None)  # the home page must always show


class NewPageForm(PageForm):
    class Meta(PageForm.Meta):
        fields = ["title", "menu_title", "slug", "kind", "intro", "order", "published"]

    def clean_slug(self):
        slug = self.cleaned_data["slug"].lower()
        if slug in RESERVED_SLUGS:
            raise forms.ValidationError("ഈ വിലാസം ഉപയോഗിക്കാൻ കഴിയില്ല. മറ്റൊന്ന് നൽകുക.")
        return slug


class QuickNoticeForm(forms.Form):
    message = forms.CharField()
    show_until = forms.DateField(required=False)


COLOURS = ["primary_colour", "accent_colour", "background_colour"]

SITE_GROUPS = [
    ("🛕 ക്ഷേത്രം", ["name", "subname", "place", "hero_text", "hero_image", "logo", "footer_text"]),
    ("📍 വിലാസവും മാപ്പും", ["address", "map_url", "map_location"]),
    ("🏦 ബാങ്ക് / UPI വിവരം", ["show_bank", "bank_name", "bank_account", "bank_ifsc", "upi_id"]),
    ("🎨 നിറങ്ങൾ", COLOURS),
    ("✨ തുടക്ക ആനിമേഷനിലെ വാചകം", ["intro_text"]),
    ("👤 ഭക്ത മെനു / കലണ്ടർ", ["show_devotee_bookings", "show_devotee_settings", "show_devotee_contact", "show_temple_calendar"]),
    ("💬 WhatsApp-ഉം ഓൺലൈൻ ബുക്കിംഗും", ["whatsapp_number", "online_booking", "booking_menu_label", "whatsapp_label",
                                          "whatsapp_message", "whatsapp_bill_intro", "whatsapp_bill_footer"]),
    ("🏷 ക്രെഡിറ്റ് ബട്ടൺ", ["show_credit", "credit_label", "credit_name", "credit_url"]),
]
SITE_LABELS = [
    "notice_label", "timing_label", "offering_label", "detail_label", "price_label", "date_pending_label",
    "bank_label", "map_label", "directions_label", "login_label", "admin_label", "edit_page_label",
    "edit_site_label", "account_label", "ifsc_label", "currency_symbol", "skip_label",
]


class SiteForm(StyledForm):
    class Meta:
        model = SiteSettings
        fields = [n for _, names in SITE_GROUPS for n in names] + SITE_LABELS

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["show_credit"].help_text = "ടിക്ക് മാറ്റിയാൽ വെബ്സൈറ്റിന്റെ ഏറ്റവും താഴെയുള്ള ക്രെഡിറ്റ് ബട്ടൺ മറയും."
        self.fields["show_bank"].help_text = "ബാങ്ക് വിവരം ശരിയാണെന്ന് ഉറപ്പാക്കിയ ശേഷം മാത്രം ടിക്ക് ചെയ്യുക."
        for name in COLOURS:
            self.fields[name].widget = forms.TextInput(attrs={"type": "color", "class": "form-control form-control-color"})


class LoginForm(AuthenticationForm):
    error_messages = {
        **AuthenticationForm.error_messages,
        "invalid_login": "യൂസർനെയിമോ പാസ്‌വേഡോ ശരിയല്ല. വീണ്ടും ശ്രമിക്കുക.",
        "no_access": "ഈ അക്കൗണ്ടിന് മാനേജ് ചെയ്യാൻ അനുമതിയില്ല.",
    }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["username"].label = "യൂസർനെയിം"
        self.fields["password"].label = "പാസ്‌വേഡ്"
        self.fields["username"].widget.attrs.update({"class": "form-control form-control-lg", "autofocus": True})
        self.fields["password"].widget.attrs.update({"class": "form-control form-control-lg"})

    def confirm_login_allowed(self, user):
        super().confirm_login_allowed(user)
        if not user.is_staff:
            raise forms.ValidationError(self.error_messages["no_access"], code="no_access")


# ---------------------------------------------------------------- content

TABLES = {
    "notices": dict(
        model=Notice, icon="📢", title="അറിയിപ്പുകൾ",
        short="ഹോം പേജിൽ മുകളിൽ കാണിക്കുന്ന അറിയിപ്പുകൾ",
        blurb="ഹോം പേജിൽ മുകളിൽ കാണിക്കുന്ന അറിയിപ്പുകൾ. 'ഈ തീയതി വരെ' നൽകിയാൽ ആ ദിവസം കഴിഞ്ഞ് തനിയെ മറയും.",
        add="പുതിയ അറിയിപ്പ്", fields=["message", "show_until", "published", "order"]),
    "timings": dict(
        model=Timing, icon="🕰", title="നട സമയം",
        short="നട തുറക്കുന്നതും അടയ്ക്കുന്നതുമായ സമയം",
        blurb="ദർശന സമയവും ഹോം പേജിലെ നട സമയവും ഇവിടെ നിന്ന് മാറ്റാം.",
        add="പുതിയ സമയം", fields=["label", "time", "published", "order"]),
    "offerings": dict(
        model=Offering, icon="🪔", title="വഴിപാടുകളും നിരക്കും",
        short="വഴിപാടുകളുടെ പേര്, ഫലം, നിരക്ക്",
        blurb="ഓരോ വഴിപാടിന്റെയും പേര്, ഫലം, നിരക്ക് (₹) എന്നിവ മാറ്റാം. നിരക്ക് ഒഴിച്ചിട്ടാൽ '–' എന്ന് കാണിക്കും.",
        add="പുതിയ വഴിപാട്", fields=["deity", "name", "details", "price", "published", "order"]),
    "events": dict(
        model=Event, icon="🎉", title="വിശേഷ ദിവസങ്ങൾ",
        short="ഉത്സവം, പൂജ എന്നിവയുടെ തീയതികൾ",
        blurb="ഉത്സവം, പൂജ തുടങ്ങിയവയുടെ തീയതി ഓരോ വർഷവും ഇവിടെ പുതുക്കുക. തീയതി കഴിഞ്ഞാൽ അത് സൈറ്റിൽ നിന്ന് മറയും.",
        add="പുതിയ വിശേഷം", fields=["title", "start_date", "end_date", "details", "published", "order"]),
    "contacts": dict(
        model=Contact, icon="📞", title="ഭാരവാഹികളും ഫോണും",
        short="തന്ത്രി, മേൽശാന്തി, ഭാരവാഹികൾ, ഫോൺ നമ്പറുകൾ",
        blurb="ഒന്നിലധികം ഫോൺ നമ്പർ ഉണ്ടെങ്കിൽ കോമ (,) ഇട്ട് വേർതിരിക്കുക.",
        add="പുതിയ വ്യക്തി", fields=["role", "name", "phones", "published", "order"]),
}
KIND_TABLE = {"offerings": "offerings", "timings": "timings", "events": "events", "contacts": "contacts"}

class BookingForm(StyledForm):
    class Meta:
        model = Booking
        fields = ["status", "name", "phone", "nakshatra", "preferred_date", "items", "amount", "address", "notes"]

    def clean_phone(self):
        number = whatsapp.clean_number(self.cleaned_data["phone"])
        if not number:
            raise forms.ValidationError("ശരിയായ മൊബൈൽ നമ്പർ നൽകുക")
        return number


SectionFormSet = inlineformset_factory(
    Page, Section, form=StyledForm, fields=["heading", "body", "image", "order", "published"],
    extra=1, can_delete=True)
PhotoFormSet = inlineformset_factory(
    Page, Photo, form=StyledForm, fields=["image", "caption", "order", "published"],
    extra=1, can_delete=True)


# ---------------------------------------------------------------- views

@staff_required
def dashboard(request):
    user = request.user
    cards = []
    if can(user, SiteSettings):
        cards.append(dict(icon="🛕", title="ക്ഷേത്ര വിവരങ്ങൾ", url=reverse("manage-site"), count=None,
                          short="പേര്, ലോഗോ, മുഖചിത്രം, വിലാസം, മാപ്പ്, ബാങ്ക്, നിറങ്ങൾ"))
    if can(user, Page):
        cards.append(dict(icon="📄", title="പേജുകളും എഴുത്തും", url=reverse("manage-pages"), count=Page.objects.count(),
                          short="ഐതിഹ്യം, ദേവതകൾ, ആചാരങ്ങൾ തുടങ്ങിയ പേജുകളിലെ എഴുത്തും ഫോട്ടോയും"))
    for key, cfg in TABLES.items():
        if can(user, cfg["model"]):
            cards.append(dict(icon=cfg["icon"], title=cfg["title"], short=cfg["short"],
                              url=reverse("manage-table", args=[key]), count=cfg["model"].objects.count()))
    if can(user, Booking):
        cards.append(dict(icon="🧾", title="ഓൺലൈൻ ബുക്കിംഗുകൾ", url=reverse("manage-bookings"),
                          count=Booking.objects.filter(status="new").count(), new=True,
                          short="ഭക്തരുടെ ബുക്കിംഗുകൾ സ്ഥിരീകരിച്ച് WhatsApp-ൽ ബിൽ അയയ്ക്കുക"))
    stale = []
    if can(user, Event):
        stale = [e for e in Event.objects.filter(published=True) if not e.date_text]
    return render(request, "manage/dashboard.html", {
        "cards": cards,
        "stale_events": stale,
        "can_notice": can(user, Notice, "add"),
    })


@staff_required
def table(request, key):
    cfg = TABLES.get(key)
    if cfg is None:
        raise Http404
    model = cfg["model"]
    if not can(request.user, model):
        raise PermissionDenied
    FormSet = modelformset_factory(model, form=StyledForm, fields=cfg["fields"], extra=1,
                                   can_delete=can(request.user, model, "delete"))
    if request.method == "POST":
        formset = FormSet(request.POST, request.FILES)
        if formset.is_valid():
            formset.save()
            messages.success(request, "സേവ് ചെയ്തു. വെബ്സൈറ്റിൽ മാറ്റം ഉടൻ കാണാം.")
            return redirect("manage-table", key=key)
    else:
        formset = FormSet()
    return render(request, "manage/table.html", {"cfg": cfg, "key": key, "formset": formset})


@need(Notice, "add")
@require_POST
def quick_notice(request):
    form = QuickNoticeForm(request.POST)
    if form.is_valid():
        Notice.objects.create(message=form.cleaned_data["message"].strip(),
                              show_until=form.cleaned_data["show_until"], order=0)
        messages.success(request, "അറിയിപ്പ് ചേർത്തു. ഹോം പേജിൽ മുകളിൽ കാണാം.")
    else:
        messages.error(request, "അറിയിപ്പ് എഴുതുക. തീയതി ഉണ്ടെങ്കിൽ ശരിയായി നൽകുക.")
    return redirect("manage-home")


@need(SiteSettings)
def site_settings(request):
    instance = SiteSettings.objects.first() or SiteSettings()
    if request.method == "POST":
        form = SiteForm(request.POST, request.FILES, instance=instance)
        if form.is_valid():
            form.save()
            messages.success(request, "ക്ഷേത്ര വിവരങ്ങൾ സേവ് ചെയ്തു.")
            return redirect("manage-site")
    else:
        form = SiteForm(instance=instance)
    groups = [(title, [(form[n], form.col(form[n])) for n in names]) for title, names in SITE_GROUPS]
    labels = [(form[n], form.col(form[n])) for n in SITE_LABELS]
    return render(request, "manage/site.html", {"form": form, "groups": groups, "labels": labels})


@need(Page)
def pages(request):
    return render(request, "manage/pages.html", {
        "pages": Page.objects.all(),
        "can_add": can(request.user, Page, "add"),
    })


@staff_required
def page_edit(request, pk=None):
    page = get_object_or_404(Page, pk=pk) if pk else None
    if not can(request.user, Page, "change" if page else "add"):
        raise PermissionDenied
    posting = request.method == "POST"
    form = (PageForm if page else NewPageForm)(request.POST if posting else None, instance=page)
    sections = photos = None
    if page:
        data = (request.POST, request.FILES) if posting else (None, None)
        sections = SectionFormSet(*data, instance=page)
        photos = PhotoFormSet(*data, instance=page)
    if posting:
        checks = [form.is_valid()]
        if page:
            checks += [sections.is_valid(), photos.is_valid()]
        if all(checks):
            with transaction.atomic():
                saved = form.save()
                if page:
                    sections.save()
                    photos.save()
            messages.success(request, "പേജ് സേവ് ചെയ്തു." if page else "പേജ് ഉണ്ടാക്കി. ഇനി ഭാഗങ്ങളും ഫോട്ടോകളും ചേർക്കാം.")
            return redirect("manage-page", pk=saved.pk)
    table_key = KIND_TABLE.get(page.kind) if page else None
    return render(request, "manage/page_edit.html", {
        "page": page, "form": form, "sections": sections, "photos": photos,
        "table_key": table_key, "table_title": TABLES[table_key]["title"] if table_key else "",
        "can_delete": bool(page) and page.slug != "home" and can(request.user, Page, "delete"),
    })


@need(Page, "delete")
@require_POST
def page_delete(request, pk):
    page = get_object_or_404(Page, pk=pk)
    if page.slug == "home":
        messages.error(request, "ഹോം പേജ് നീക്കം ചെയ്യാൻ കഴിയില്ല.")
        return redirect("manage-page", pk=pk)
    page.delete()
    messages.success(request, "പേജ് നീക്കം ചെയ്തു.")
    return redirect("manage-pages")


# ---------------------------------------------------------------- bookings

@need(Booking)
def bookings(request):
    status = request.GET.get("status", "")
    query = request.GET.get("q", "").strip()
    rows = Booking.objects.filter(created_at__gte=timezone.now() - timedelta(days=7))
    if status in dict(Booking.STATUS):
        rows = rows.filter(status=status)
    if query:
        rows = rows.filter(Q(name__icontains=query) | Q(phone__icontains=query) | Q(items__icontains=query))
    return render(request, "manage/bookings.html", {
        "rows": rows[:300], "status": status, "q": query, "statuses": Booking.STATUS,
        "new_count": Booking.objects.filter(status="pending").count(),
    })


@need(Booking)
def booking_search(request):
    query = request.GET.get("q", "").strip()
    entry = None
    if query:
        entry = Booking.objects.filter(created_at__gte=timezone.now() - timedelta(days=7)).filter(
            Q(token__iexact=query) | Q(pk__iexact=query) | Q(name__icontains=query)).first()
    return render(request, "manage/booking_search.html", {"q": query, "b": entry})


@need(Booking)
def booking_edit(request, pk):
    entry = get_object_or_404(Booking, pk=pk)
    form = BookingForm(request.POST or None, instance=entry)
    if request.method == "POST" and form.is_valid():
        form.save()
        messages.success(request, "സേവ് ചെയ്തു.")
        return redirect("manage-bookings")
    return render(request, "manage/booking_edit.html", {"form": form, "b": entry})


@need(Booking)
@require_POST
def booking_status(request, pk):
    entry = get_object_or_404(Booking, pk=pk)
    new = request.POST.get("status")
    if new in dict(Booking.STATUS):
        entry.status = new
        entry.save(update_fields=["status"])
        messages.success(request, f"{entry.bill_no}: {entry.get_status_display()}")
        if new == "verified" and request.POST.get("send_whatsapp") == "1":
            site = SiteSettings.objects.first() or SiteSettings()
            bill_url = request.build_absolute_uri(reverse("booking-bill", args=[entry.token]))
            return redirect(whatsapp.link(entry.phone, whatsapp.bill_text(site, entry, bill_url)))
    return redirect(request.POST.get("next") or "manage-bookings")


@need(Booking)
@require_POST
def booking_send_bill(request, pk):
    """Marks the bill as sent, then opens WhatsApp with the bill typed in. The staff member presses Send."""
    entry = get_object_or_404(Booking, pk=pk)
    if entry.status not in ("paid", "verified") or not entry.has_bill:
        messages.error(request, "ബിൽ അയയ്ക്കാൻ പണം ലഭിച്ചതായി രേഖപ്പെടുത്തി ബുക്കിംഗ് സ്ഥിരീകരിക്കുക.")
        return redirect("manage-bookings")
    site = SiteSettings.objects.first() or SiteSettings()
    url = ""
    if request.get_host().split(":")[0] not in ("127.0.0.1", "localhost"):
        url = request.build_absolute_uri(reverse("booking-bill", args=[entry.token]))
    entry.bill_sent_at = timezone.now()
    entry.save(update_fields=["bill_sent_at"])
    return redirect(whatsapp.link(entry.phone, whatsapp.bill_text(site, entry, url)))
