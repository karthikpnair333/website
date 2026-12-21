from django.conf import settings
from django.contrib.auth.models import Group, Permission
from django.core.files import File
from django.core.management.base import BaseCommand
from django.db import transaction

from website import content
from website.models import Contact, Event, Offering, Page, Photo, Section, SiteSettings, Timing

IMAGES = settings.BASE_DIR / "seed_images"


def attach(field, name):
    with open(IMAGES / name, "rb") as handle:
        field.save(name, File(handle), save=False)


class Command(BaseCommand):
    help = "Load the booklet content once. Never overwrites later edits."

    @transaction.atomic
    def handle(self, *args, **options):
        group, _ = Group.objects.get_or_create(name="വെബ്സൈറ്റ് എഡിറ്റർ")
        group.permissions.set(Permission.objects.filter(content_type__app_label="website"))

        if SiteSettings.objects.exists():
            self.stdout.write("Content already present, nothing changed.")
            return

        site = SiteSettings(**content.SITE)
        attach(site.hero_image, "cover.jpg")
        attach(site.logo, "idol.jpg")
        site.save()

        for number, (slug, menu, title, kind, intro, sections, pages) in enumerate(content.PAGES, 1):
            page = Page.objects.create(slug=slug, menu_title=menu, title=title, kind=kind,
                                       intro=intro, order=number * 10)
            for i, (heading, body) in enumerate(sections, 1):
                Section.objects.create(page=page, heading=heading, body=body, order=i * 10)
            for i, booklet_page in enumerate(pages, 1):
                photo = Photo(page=page, caption=f"പേജ് {booklet_page}", order=i * 10)
                attach(photo.image, f"page{booklet_page:02d}.jpg")
                photo.save()

        for i, (label, time) in enumerate(content.TIMINGS, 1):
            Timing.objects.create(label=label, time=time, order=i * 10)
        for i, (deity, name, details) in enumerate(content.OFFERINGS, 1):
            Offering.objects.create(deity=deity, name=name, details=details, order=i * 10)
        for i, (title, details) in enumerate(content.EVENTS, 1):
            Event.objects.create(title=title, details=details, order=i * 10)
        for i, (role, name, phones) in enumerate(content.CONTACTS, 1):
            Contact.objects.create(role=role, name=name, phones=phones, order=i * 10)
        self.stdout.write("Booklet content loaded.")
