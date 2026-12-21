from datetime import timedelta
import base64
import io

from django import forms
from django.core.exceptions import PermissionDenied
from django.db.models import Q
from django.http import Http404
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from django.views.decorators.http import require_POST

from . import whatsapp
from .models import (INTRO_STYLES, Booking, Contact, Event, Notice, Offering, Page, SiteSettings, Timing,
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
            preferred_date=data["preferred_date"])
        return redirect("booking-bill", token=created.token)
    return render(request, "website/booking.html", {"page": {"title": site.booking_menu_label}, "form": form})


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
