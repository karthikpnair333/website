from django.contrib.auth.models import User
from django.core.management import call_command
from django.core.management.base import BaseCommand


class Command(BaseCommand):
    help = "Ask for an admin account the first time only."

    def handle(self, *args, **options):
        if not User.objects.filter(is_superuser=True).exists():
            self.stdout.write("Create the main admin login (the password is hidden while you type).")
            call_command("createsuperuser")
