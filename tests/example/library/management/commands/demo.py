from django.contrib.auth import get_user_model
from django.core.management import call_command
from django.core.management.base import BaseCommand

from example.library import data as library
from example.shop import data as shop


class Command(BaseCommand):
    help = "Create the database of the example project with sample data and the user admin/admin."

    def handle(self, *args, **options) -> None:
        call_command("migrate", run_syncdb=True, verbosity=0)
        user = get_user_model().objects.filter(username="admin").first()
        if user is None:
            user = get_user_model().objects.create_superuser(
                "admin", "admin@example.com", "admin", first_name="Ada"
            )
        library.fill(user)
        shop.fill()
        shop.fill_inlines()
        self.stdout.write(self.style.SUCCESS("Ready. Sign in at /admin/ as admin with the password admin."))
