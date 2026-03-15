from django.contrib import admin
from django.urls import include, path

urlpatterns = [
    path("admin/", admin.site.urls),
    path("api/auth/", include("jars.auth_urls")),
    path("api/jars/", include("jars.urls")),
]
