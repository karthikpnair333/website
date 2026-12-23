from datetime import timedelta
import base64
import io

from django import forms
from django.contrib.auth import login, logout
from django.contrib.auth.forms import AuthenticationForm
from django.contrib.auth.models import User
from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied
from django.db.models import Q
from django.http import Http404
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from django.views.decorators.http import require_POST

from . import whatsapp
from .models import (INTRO_STYLES, Booking, Contact, DevoteeProfile, Event, Notice, Offering, Page, SiteSettings, Timing,
                     price_value)


def page(request, slug):
    current = get_object_or_404(Page, slug=slug, published=True)
    context = {
        "page": current,
        "sections": current.sections.filter(published=True),
        "photos": current.photos.filter(published=True),
    }
    if slug == "home":
        context["notices"] = Notice.objects.filter(published=True).filter(
            Q(show_until__isnull=True) | Q(show_until__gte=timezone.localdate()))
    if slug == "home" or current.kind == "timings":
        context["timings"] = Timing.objects.filter(published=True)
    if current.kind == "offerings":
        context["offerings"] = Offering.objects.filter(published=True)
    if current.kind == "events":
        context["events"] = Event.objects.filter(published=True)
    if current.kind == "contacts":
        context["contacts"] = Contact.objects.filter(published=True)
    context["show_map"] = current.kind == "map" or current.slug == "vazhi"
    if slug == "home":
        settings_row = SiteSettings.objects.first() or SiteSettings()
        context["intro"] = settings_row.intro_style
        preview = request.GET.get("preview")
        if request.user.is_superuser:
            context["intro_choices"] = INTRO_STYLES
            context["intro_saved"] = settings_row.intro_style
            if preview in dict(INTRO_STYLES):
                context["intro"] = preview
                context["previewing"] = True
    return render(request, "website/page.html", context)


@require_POST
def set_intro(request):
    if not request.user.is_superuser:
        raise PermissionDenied
    style = request.POST.get("style")
    if style not in dict(INTRO_STYLES):
        return redirect("home")
    settings_row = SiteSettings.objects.first() or SiteSettings()
    settings_row.intro_style = style
    settings_row.save()
    return redirect(f"/?preview={style}")


# ---------------------------------------------------------------- online booking

class BookingForm(forms.Form):
    name = forms.CharField(label="പേര്", max_length=150)
    date_of_birth = forms.DateField(label="ജനന തീയതി", widget=forms.DateInput(attrs={"type": "date"}))
    phone = forms.CharField(label="WhatsApp നമ്പർ", max_length=20,
                            help_text="ബിൽ ഈ നമ്പറിലെ WhatsApp-ലേക്ക് അയയ്ക്കും")
    nakshatra = forms.CharField(label="നക്ഷത്രം", max_length=60, required=False)
    address = forms.CharField(label="വിലാസം", required=False, widget=forms.Textarea(attrs={"rows": 2}))
    offerings = forms.ModelMultipleChoiceField(
        label="വഴിപാടുകൾ", queryset=Offering.objects.none(), widget=forms.CheckboxSelectMultiple,
        error_messages={"required": "ഒരു വഴിപാടെങ്കിലും തിരഞ്ഞെടുക്കുക"})
    other = forms.CharField(label="മറ്റ് വഴിപാട് / കുറിപ്പ്", required=False, widget=forms.Textarea(attrs={"rows": 2}))
    preferred_date = forms.DateField(label="വഴിപാട് നടത്തേണ്ട തീയതി", required=False,
                                     widget=forms.DateInput(format="%Y-%m-%d", attrs={"type": "date"}))
    website = forms.CharField(required=False, widget=forms.HiddenInput)  # honeypot, humans leave it empty

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["offerings"].queryset = Offering.objects.filter(published=True)
        self.fields["offerings"].label_from_instance = (
            lambda o: f"{o.name} ({o.deity})" + (f" – ₹{o.price}" if o.price else ""))
        for name, field in self.fields.items():
            if not isinstance(field.widget, (forms.CheckboxSelectMultiple, forms.HiddenInput)):
                field.widget.attrs["class"] = "form-control"

    def clean_phone(self):
        number = whatsapp.clean_number(self.cleaned_data["phone"])
        if not number:
            raise forms.ValidationError("ശരിയായ മൊബൈൽ നമ്പർ നൽകുക, ഉദാ: 98765 43210")
        return number

    def clean_preferred_date(self):
        date = self.cleaned_data["preferred_date"]
        if date and date < timezone.localdate():
            raise forms.ValidationError("കഴിഞ്ഞുപോയ തീയതി നൽകരുത്")
        return date

    def clean_website(self):
        if self.cleaned_data["website"]:
            raise forms.ValidationError("spam")
        return ""

    def clean(self):
        cleaned = super().clean()
        phone = cleaned.get("phone")
        if phone:
            since = timezone.now() - timedelta(days=1)
            if Booking.objects.filter(phone=phone, created_at__gte=since).count() >= 5:
                raise forms.ValidationError("ഇന്ന് ഈ നമ്പറിൽ നിന്ന് ധാരാളം ബുക്കിംഗുകൾ വന്നു. ക്ഷേത്രത്തിൽ വിളിക്കുക.")
        return cleaned


class SignupForm(forms.Form):
    username = forms.CharField(label="യൂസർനെയിം", max_length=150)
    password = forms.CharField(label="പാസ്‌വേഡ്", min_length=8, widget=forms.PasswordInput)
    password2 = forms.CharField(label="പാസ്‌വേഡ് വീണ്ടും", widget=forms.PasswordInput)
    name = forms.CharField(label="പേര്", max_length=150)
    phone = forms.CharField(label="ഫോൺ നമ്പർ", max_length=20)
    nakshatra = forms.CharField(label="നക്ഷത്രം", max_length=60, required=False)
    address = forms.CharField(label="വിലാസം", required=False, widget=forms.Textarea(attrs={"rows": 2}))

    def clean_username(self):
        username = self.cleaned_data["username"].strip()
        if User.objects.filter(username__iexact=username).exists():
            raise forms.ValidationError("ഈ യൂസർനെയിം ഇതിനകം ഉപയോഗിച്ചിട്ടുണ്ട്.")
        return username

    def clean(self):
        data = super().clean()
        if data.get("password") != data.get("password2"):
            raise forms.ValidationError("രണ്ട് പാസ്‌വേഡുകളും ഒരുപോലെ ആയിരിക്കണം.")
        return data


def booking(request):
    site = SiteSettings.objects.first() or SiteSettings()
    if not site.online_booking:
        raise Http404
    initial = {}
    preselect = request.GET.get("offering")
    if preselect and preselect.isdigit():
        initial["offerings"] = [int(preselect)]
    form = BookingForm(request.POST or None, initial=initial)
    if request.method == "POST" and form.is_valid():
        data = form.cleaned_data
        chosen = list(data["offerings"])
        lines = [f"{o.name} ({o.deity})" + (f" – {site.currency_symbol}{o.price}" if o.price else "") for o in chosen]
        if data["other"]:
            lines.append(data["other"].strip())
        prices = [price_value(o.price) for o in chosen]
        amount = sum(prices) if prices and all(p is not None for p in prices) else None
        created = Booking.objects.create(
            name=data["name"].strip(), phone=data["phone"], nakshatra=data["nakshatra"].strip(),
            address=data["address"].strip(), items="\n".join(lines), amount=amount,
            devotee=request.user if request.user.is_authenticated else None,
            preferred_date=data["preferred_date"])
        return redirect("booking-bill", token=created.token)
    return render(request, "website/booking.html", {"page": {"title": site.booking_menu_label}, "form": form})


def signup(request):
    form = SignupForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        data = form.cleaned_data
        user = User.objects.create_user(username=data["username"], password=data["password"])
        profile = user.devotee_profile if hasattr(user, "devotee_profile") else None
        if profile is None:
            from .models import DevoteeProfile
            DevoteeProfile.objects.create(user=user, name=data["name"], date_of_birth=data["date_of_birth"], phone=data["phone"],
                                          nakshatra=data["nakshatra"], address=data["address"])
        login(request, user)
        return redirect("my-bookings")
    return render(request, "website/signup.html", {"page": {"title": "സൈൻ അപ്പ്"}, "form": form})


def devotee_login(request):
    form = AuthenticationForm(request, data=request.POST or None)
    if request.method == "POST" and form.is_valid():
        login(request, form.get_user())
        return redirect(request.GET.get("next") or "my-bookings")
    return render(request, "website/devotee_login.html", {"page": {"title": "ലോഗിൻ"}, "form": form})

class PasswordResetByDetailsForm(forms.Form):
    username = forms.CharField(label="യൂസർനെയിം", max_length=150)
    date_of_birth = forms.DateField(label="ജനന തീയതി", widget=forms.DateInput(attrs={"type": "date"}))
    nakshatra = forms.CharField(label="നക്ഷത്രം", max_length=60)
    password = forms.CharField(label="പുതിയ പാസ്‌വേഡ്", min_length=8, widget=forms.PasswordInput)
    password2 = forms.CharField(label="പാസ്‌വേഡ് വീണ്ടും", widget=forms.PasswordInput)
    def clean(self):
        data = super().clean()
        if data.get("password") != data.get("password2"):
            raise forms.ValidationError("രണ്ട് പാസ്‌വേഡുകളും ഒരുപോലെ ആയിരിക്കണം.")
        return data

def password_reset_by_details(request):
    form = PasswordResetByDetailsForm(request.POST or None)
    attempts = request.session.get("password_reset_attempts", 0)
    if request.method == "POST" and attempts >= 5:
        form.add_error(None, "വളരെയധികം ശ്രമങ്ങൾ. പിന്നീട് വീണ്ടും ശ്രമിക്കുക.")
    elif request.method == "POST" and form.is_valid():
        request.session["password_reset_attempts"] = attempts + 1
        data = form.cleaned_data
        user = User.objects.filter(username__iexact=data["username"]).first()
        profile = getattr(user, "devotee_profile", None) if user else None
        if profile and profile.date_of_birth == data["date_of_birth"] and profile.nakshatra.casefold().strip() == data["nakshatra"].casefold().strip():
            user.set_password(data["password"]); user.save(update_fields=["password"])
            request.session["password_reset_attempts"] = 0
            return redirect("devotee-login")
        form.add_error(None, "വിവരങ്ങൾ പൊരുത്തപ്പെടുന്നില്ല.")
    return render(request, "website/password_reset_details.html", {"page": {"title": "പാസ്‌വേഡ് മാറ്റുക"}, "form": form})


def devotee_logout(request):
    logout(request)
    return redirect("home")


@login_required(login_url="devotee-login")
def my_bookings(request):
    rows = Booking.objects.filter(devotee=request.user)
    return render(request, "website/my_bookings.html", {"page": {"title": "എന്റെ ബുക്കിംഗുകൾ"}, "bookings": rows})


@login_required(login_url="devotee-login")
def account_settings(request):
    profile, _ = DevoteeProfile.objects.get_or_create(user=request.user, defaults={"name": request.user.username})
    if request.method == "POST":
        profile.name = request.POST.get("name", "").strip()
        profile.date_of_birth = request.POST.get("date_of_birth") or None
        profile.nakshatra = request.POST.get("nakshatra", "").strip()
        profile.phone = request.POST.get("phone", "").strip()
        profile.address = request.POST.get("address", "").strip()
        profile.save()
        return redirect("account-settings")
    return render(request, "website/account_settings.html", {"page": {"title": "Account Settings"}, "profile": profile})


@login_required(login_url="devotee-login")
def temple_calendar(request):
    events = Event.objects.filter(published=True).order_by("start_date", "order")
    return render(request, "website/temple_calendar.html", {"page": {"title": "Temple Calendar"}, "events": events})


def bill(request, token):
    entry = get_object_or_404(Booking, token=token, created_at__gte=timezone.now() - timedelta(days=7))
    site = SiteSettings.objects.first() or SiteSettings()
    payment_qr = ""
    if site.upi_id and entry.amount is not None:
        import qrcode
        payload = f"upi://pay?pa={site.upi_id}&pn={site.name}&am={entry.amount_text}&cu=INR"
        image = qrcode.make(payload)
        buffer = io.BytesIO()
        image.save(buffer, format="PNG")
        payment_qr = "data:image/png;base64," + base64.b64encode(buffer.getvalue()).decode("ascii")
    return render(request, "website/bill.html", {
        "page": {"title": f"ബിൽ {entry.bill_no}"},
        "b": entry,
        "payment_qr": (f"upi://pay?pa={site.upi_id}&pn={site.name}&am={entry.amount_text}&cu=INR" if site.upi_id and entry.amount is not None else ""),
        "wa_to_temple": whatsapp.link(site.whatsapp_number, whatsapp.enquiry_text(site, booking=entry)),
        "payment_qr": payment_qr,
    })
