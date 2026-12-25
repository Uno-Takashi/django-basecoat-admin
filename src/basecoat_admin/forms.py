from django.contrib.admin.forms import AdminAuthenticationForm


class AuthenticationForm(AdminAuthenticationForm):
    """The login form. Subclass it and set `LOGIN["form"]` to change it."""
