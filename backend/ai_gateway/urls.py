from django.urls import path

from .views import AdminGatewayOverviewView, AdminProviderToggleView, StudentUsageView

urlpatterns = [
    path("usage/", StudentUsageView.as_view(), name="gateway-student-usage"),
    path("admin/overview/", AdminGatewayOverviewView.as_view(), name="gateway-admin-overview"),
    path("admin/providers/<slug:slug>/action/", AdminProviderToggleView.as_view(), name="gateway-admin-provider-action"),
]
