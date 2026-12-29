from django.urls import path

from . import views

app_name = "tickets"
urlpatterns = [
    path("api/health", views.health),
    path("api/auth/login", views.login),
    path("api/auth/logout", views.logout),
    path("api/tickets", views.tickets_collection),
    path("api/tickets/batch", views.tickets_batch),
    path("api/tickets/<int:ticket_id>", views.ticket_detail),
    path("api/tickets/<int:ticket_id>/comments", views.ticket_comments),
    path("api/customers", views.customers_collection),
    path("api/customers/<int:customer_id>", views.customer_detail),
    path("api/stats/overview", views.stats_overview),
]
