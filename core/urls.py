from django.conf.urls.i18n import i18n_patterns
from django.urls import include, path
from django.contrib import admin

urlpatterns = (
    [
        path("i18n/", include("django.conf.urls.i18n")),
    ]
    + i18n_patterns(
        path("admin/", admin.site.urls),
        path("", admin.site.urls)
    )
)