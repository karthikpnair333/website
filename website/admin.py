from django.contrib import admin

from .models import Booking, Contact, Event, Notice, Offering, Page, Photo, Section, SiteSettings, Timing


@admin.register(SiteSettings)
class SiteSettingsAdmin(admin.ModelAdmin):
    # Only the superuser may change the opening animation.
    def get_readonly_fields(self, request, obj=None):
        return [] if request.user.is_superuser else ["intro_style"]

    def has_add_permission(self, request):
        return super().has_add_permission(request) and not SiteSettings.objects.exists()

    def has_delete_permission(self, request, obj=None):
        return False


class SectionInline(admin.StackedInline):
    model = Section
    extra = 0


class PhotoInline(admin.TabularInline):
    model = Photo
    extra = 0


@admin.register(Page)
class PageAdmin(admin.ModelAdmin):
    list_display = ["title", "menu_title", "order", "published"]
    list_editable = ["menu_title", "order", "published"]
    inlines = [SectionInline, PhotoInline]

    # The site needs its home page, so it cannot be deleted or renamed.
    def has_delete_permission(self, request, obj=None):
        if obj is not None and obj.slug == "home":
            return False
        return super().has_delete_permission(request, obj)

    def delete_queryset(self, request, queryset):
        queryset.exclude(slug="home").delete()

    def get_readonly_fields(self, request, obj=None):
        return ["slug"] if obj is not None and obj.slug == "home" else []


@admin.register(Timing)
class TimingAdmin(admin.ModelAdmin):
    list_display = ["label", "time", "order", "published"]
    list_editable = ["time", "order", "published"]


@admin.register(Offering)
class OfferingAdmin(admin.ModelAdmin):
    list_display = ["name", "deity", "price", "order", "published"]
    list_editable = ["price", "order", "published"]
    list_filter = ["deity"]
    search_fields = ["name", "deity"]


@admin.register(Event)
class EventAdmin(admin.ModelAdmin):
    list_display = ["title", "start_date", "end_date", "order", "published"]
    list_editable = ["start_date", "end_date", "order", "published"]


@admin.register(Notice)
class NoticeAdmin(admin.ModelAdmin):
    list_display = ["__str__", "show_until", "order", "published"]
    list_editable = ["show_until", "order", "published"]


@admin.register(Contact)
class ContactAdmin(admin.ModelAdmin):
    list_display = ["role", "name", "phones", "order", "published"]
    list_editable = ["name", "phones", "order", "published"]


@admin.register(Booking)
class BookingAdmin(admin.ModelAdmin):
    list_display = ["bill_no", "name", "phone", "amount", "status", "preferred_date", "bill_sent_at"]
    list_filter = ["status"]
    search_fields = ["name", "phone", "items"]
    readonly_fields = ["token", "created_at", "bill_sent_at"]
