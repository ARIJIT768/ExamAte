from django.contrib import admin
from django.http import JsonResponse
from django.urls import include, path
from drf_spectacular.views import SpectacularAPIView, SpectacularRedocView, SpectacularSwaggerView


def health_check(_request):
    return JsonResponse({"status": "ok", "service": "examate-backend", "version": "2.0.0"})


urlpatterns = [
    path("admin/", admin.site.urls),
    path("api/health/", health_check, name="health-check"),
    # OpenAPI / Swagger documentation
    path("api/schema/", SpectacularAPIView.as_view(), name="schema"),
    path("api/docs/", SpectacularSwaggerView.as_view(url_name="schema"), name="swagger-ui"),
    path("api/redoc/", SpectacularRedocView.as_view(url_name="schema"), name="redoc"),
    # Domain API routes
    path("api/auth/", include("accounts.urls")),
    path("api/academics/", include("academics.urls")),
    path("api/documents/", include("documents.urls")),
    path("api/ingestion/", include("documents.ingestion_urls")),
    path("api/chat/", include("chat.urls")),
    path("api/ai/", include("ai_engine.urls")),
    path("api/gateway/", include("ai_gateway.urls")),
    path("api/generators/", include("generators.urls")),
    path("api/exports/", include("exports.urls")),
    path("api/billing/", include("billing.urls")),
]
