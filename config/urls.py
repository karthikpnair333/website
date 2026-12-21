from django.conf import settings
from django.conf.urls.static import static
from django.contrib import admin
from django.urls import include, path

admin.site.site_header = "ക്ഷേത്രം വെബ്സൈറ്റ് അഡ്മിൻ"
admin.site.site_title = "അഡ്മിൻ"
admin.site.index_title = "വെബ്സൈറ്റിൽ മാറ്റം വരുത്തുക"

urlpatterns = [
    path("admin/", admin.site.urls),
    path("", include("website.urls")),
]
# Uploaded photos (development). On a real server the web server serves /media/.
urlpatterns += static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)
