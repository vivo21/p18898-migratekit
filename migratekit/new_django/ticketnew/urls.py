from django.urls import path

from tickets import views

handler404 = "tickets.exceptions.json_404"
handler500 = "tickets.exceptions.json_500"

urlpatterns = [
    path("api/health", views.health, name="health"),
    path("api/auth/login", views.login, name="login"),
    path("api/auth/logout", views.logout, name="logout"),
    path("api/tickets", views.tickets_collection, name="tickets"),
    path("api/tickets/batch", views.tickets_batch, name="tickets_batch"),
    path("api/tickets/<int:ticket_id>", views.ticket_detail, name="ticket_detail"),
    path("api/tickets/<int:ticket_id>/comments", views.ticket_comments, name="ticket_comments"),
    path("api/customers", views.customers_collection, name="customers"),
    path("api/customers/<int:customer_id>", views.customer_detail, name="customer_detail"),
    path("api/stats/overview", views.stats_overview, name="stats_overview"),
]
