from django.contrib.auth.views import LoginView, LogoutView
from django.urls import path

from . import manage_views as v

urlpatterns = [
    path("", v.dashboard, name="manage-home"),
    path("login/", LoginView.as_view(template_name="manage/login.html", authentication_form=v.LoginForm),
         name="manage-login"),
    path("logout/", LogoutView.as_view(), name="manage-logout"),
    path("notice/quick/", v.quick_notice, name="manage-quick-notice"),
    path("site/", v.site_settings, name="manage-site"),
    path("pages/", v.pages, name="manage-pages"),
    path("pages/new/", v.page_edit, name="manage-page-new"),
    path("pages/<int:pk>/", v.page_edit, name="manage-page"),
    path("pages/<int:pk>/delete/", v.page_delete, name="manage-page-delete"),
    path("bookings/", v.bookings, name="manage-bookings"),
    path("bookings/search/", v.booking_search, name="manage-booking-search"),
    path("bookings/<int:pk>/", v.booking_edit, name="manage-booking"),
    path("bookings/<int:pk>/status/", v.booking_status, name="manage-booking-status"),
    path("bookings/<int:pk>/send/", v.booking_send_bill, name="manage-booking-send"),
    path("<slug:key>/", v.table, name="manage-table"),
]
