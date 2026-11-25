
from django.contrib import admin
from django.conf import settings
from django.conf.urls.static import static
from django.urls import include, path

from core import views as core_views

urlpatterns = [
    path("admin/", admin.site.urls),

    path("accounts/", include("accounts.urls")),

    path("clubs/", include("clubs.urls")),

    path("memberships/", include("memberships.urls")),
    path("notifications/", include("notifications.urls")),
    path("events/", include("events.urls")),
    path("organizations/", include("organizations.urls")),
    path("messages/", include("communications.urls")),
    path("search/", include("discovery.urls")),
    path("analytics/", include("analytics.urls")),
    path("administration/", include("moderation.urls")),
    path("health/", core_views.health_check, name="health"),

    path("", core_views.home_view, name="home"),
]

if settings.DEBUG:
    urlpatterns += static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)

handler400 = "core.views.bad_request"
handler403 = "core.views.permission_denied"
handler404 = "core.views.page_not_found"
handler500 = "core.views.server_error"
