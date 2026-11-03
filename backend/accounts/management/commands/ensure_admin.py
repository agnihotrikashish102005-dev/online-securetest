import os

from django.core.management.base import BaseCommand

from accounts.models import User


class Command(BaseCommand):
    help = "ADMIN_USERNAME / ADMIN_PASSWORD env se admin banata hai (agar pehle se nahi hai)."

    def handle(self, *args, **options):
        username = os.getenv("ADMIN_USERNAME")
        password = os.getenv("ADMIN_PASSWORD")
        if not username or not password:
            self.stdout.write("ADMIN_USERNAME / ADMIN_PASSWORD set nahi hai, admin skip kiya.")
            return
        user, created = User.objects.get_or_create(
            username=username,
            defaults={
                "email": os.getenv("ADMIN_EMAIL", ""),
                "role": User.ROLE_ADMIN,
                "is_staff": True,
                "is_superuser": True,
            },
        )
        if created:
            user.set_password(password)
            user.save()
            self.stdout.write(self.style.SUCCESS(f"Admin '{username}' ban gaya."))
        else:
            self.stdout.write(f"Admin '{username}' pehle se hai, kuch nahi badla.")
