from django.contrib import admin
from django.urls import path, include
from django.conf import settings
from django.conf.urls.static import static

from apps.chatbot.views import ChatbotView

urlpatterns = [
    path("admin/", admin.site.urls),
    path("api/users/", include("apps.users.urls")),
    path("api/listings/", include("apps.listings.urls")),
    path("api/community/", include("apps.community.urls")),
    path("api/chatbot/query/", ChatbotView.as_view(), name="chatbot-query"),
    # Health check endpoints
    path("api/", include("apps.health.urls")),
]

# Media 파일 서빙 (개발 환경에서만)
if settings.DEBUG:
    urlpatterns += static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)
