from datetime import timedelta
from django.core.management.base import BaseCommand
from django.utils import timezone
from website.models import Booking

class Command(BaseCommand):
    help = "Delete booking records older than seven days. Schedule this command daily."
    def handle(self, *args, **options):
        old = Booking.objects.filter(created_at__lt=timezone.now() - timedelta(days=7))
        count = old.count()
        old.delete()
        self.stdout.write(self.style.SUCCESS(f"Removed {count} expired booking(s)."))
