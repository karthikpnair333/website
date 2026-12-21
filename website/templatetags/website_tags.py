from django import template

from .. import whatsapp

register = template.Library()


@register.simple_tag(takes_context=True)
def wa_link(context, *names):
    """Link that opens WhatsApp to the temple. Empty when no number is set in the settings."""
    site = context["site"]
    return whatsapp.link(site.whatsapp_number, whatsapp.enquiry_text(site, [n for n in names if n]))
