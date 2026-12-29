from django.urls import path

from .views import CreateCheckoutOrderView, MySubscriptionsView, PlanListView, RazorpayWebhookView

urlpatterns = [
    path("plans/", PlanListView.as_view(), name="billing-plans"),
    path("checkout/", CreateCheckoutOrderView.as_view(), name="billing-checkout"),
    path("webhook/", RazorpayWebhookView.as_view(), name="billing-webhook"),
    path("subscriptions/", MySubscriptionsView.as_view(), name="billing-subscriptions"),
]
