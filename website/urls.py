from django.urls import include, path

from . import views

urlpatterns = [
    path("", views.page, {"slug": "home"}, name="home"),
    path("manage/", include("website.manage_urls")),
    path("booking/", views.booking, name="booking"),
    path("booking/<uuid:token>/", views.bill, name="booking-bill"),
    path("signup/", views.signup, name="devotee-signup"),
    path("login/", views.devotee_login, name="devotee-login"),
    path("forgot-password/", views.password_reset_by_details, name="devotee-forgot-password"),
    path("logout/", views.devotee_logout, name="devotee-logout"),
    path("my-bookings/", views.my_bookings, name="my-bookings"),
    path("account-settings/", views.account_settings, name="account-settings"),
    path("temple-calendar/", views.temple_calendar, name="temple-calendar"),
    path("set-intro/", views.set_intro, name="set-intro"),
    path("<slug:slug>/", views.page, name="page"),
]
