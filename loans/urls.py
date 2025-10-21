from django.urls import path
from . import views

urlpatterns = [
    path("loans/", views.create_loan, name="create_loan"),
    path("loans/<int:pk>/", views.get_loan, name="get_loan"),
    path(
        "loans/<int:pk>/payments/<int:sequence>/reduce/",
        views.reduce_payment_principal,
        name="reduce_payment_principal",
    ),
]