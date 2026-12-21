from .models import Page, SiteSettings


def site(request):
    return {
        "site": SiteSettings.objects.first() or SiteSettings(),
        "menu": Page.objects.filter(published=True),
    }
