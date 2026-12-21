"""WhatsApp "click to chat" helpers.

No WhatsApp API is used. We only build https://wa.me/<number>?text=<message> links.
A person taps the link, WhatsApp (app or WhatsApp Web) opens with the message already
typed, and that person presses Send. Nothing is ever sent automatically.
"""
from urllib.parse import quote

from .models import only_digits


def clean_number(raw, country_code="91"):
    """'98765 43210' -> '919876543210'. Returns '' if it cannot be a real number."""
    digits = only_digits(raw)
    if digits.startswith("00"):
        digits = digits[2:]
    if len(digits) == 11 and digits.startswith("0"):
        digits = digits[1:]
    if len(digits) == 10:
        digits = country_code + digits
    return digits if 11 <= len(digits) <= 15 else ""


def link(number, text=""):
    number = clean_number(number)
    if not number:
        return ""
    return f"https://wa.me/{number}" + (f"?text={quote(text)}" if text else "")


def enquiry_text(site, offering_names=(), booking=None):
    """What a devotee sends to the temple."""
    lines = [site.whatsapp_message.strip() or "നമസ്കാരം"]
    if booking is not None:
        lines += ["", f"ബുക്കിംഗ് നം: {booking.bill_no}", f"പേര്: {booking.name}"]
        if booking.nakshatra:
            lines.append(f"നക്ഷത്രം: {booking.nakshatra}")
        lines.append("വഴിപാടുകൾ:\n" + booking.items)
        if booking.preferred_date:
            lines.append("തീയതി: " + booking.preferred_date.strftime("%d-%m-%Y"))
    elif offering_names:
        lines += ["", "വഴിപാട്: " + ", ".join(offering_names)]
    return "\n".join(lines)


def bill_text(site, booking, bill_url=""):
    """What the temple sends to the devotee. The bill is written out in full so the
    message is complete even when the website is not reachable from the internet."""
    paid = "പണം ലഭിച്ചു ✔" if booking.status == "paid" else "പണം അടയ്ക്കാൻ ബാക്കി"
    lines = [
        (site.whatsapp_bill_intro or "").replace("{name}", booking.name).strip(),
        "",
        f"🛕 {site.name}, {site.place}",
        f"ബിൽ നം: {booking.bill_no}",
        "തീയതി: " + booking.created_at.astimezone().strftime("%d-%m-%Y"),
        f"പേര്: {booking.name}",
    ]
    if booking.nakshatra:
        lines.append(f"നക്ഷത്രം: {booking.nakshatra}")
    if booking.preferred_date:
        lines.append("വഴിപാട് തീയതി: " + booking.preferred_date.strftime("%d-%m-%Y"))
    lines += ["വഴിപാടുകൾ:", booking.items,
              f"ആകെ: {site.currency_symbol}{booking.amount_text}", f"സ്ഥിതി: {paid}"]
    if bill_url:
        lines += ["", "ബിൽ കാണാൻ: " + bill_url]
    if site.whatsapp_bill_footer:
        lines += ["", site.whatsapp_bill_footer]
    return "\n".join(lines)
