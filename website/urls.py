from django.urls import include, path

from . import views

urlpatterns = [
    path("", views.page, {"slug": "home"}, name="home"),
    path("manage/", include("website.manage_urls")),
    path("booking/", views.booking, name="booking"),
    path("booking/<uuid:token>/", views.bill, name="booking-bill"),
    path("set-intro/", views.set_intro, name="set-intro"),
    path("<slug:slug>/", views.page, name="page"),
]
