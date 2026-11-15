
from django.urls import path
from . import views

app_name = "memberships"

urlpatterns = [
    path("my-memberships/", views.my_memberships, name="my_memberships"),
    path(
        "requests/<int:request_id>/delete/",
        views.delete_membership_request,
        name="delete_membership_request",
    ),
    path(
        "manage/<slug:slug>/requests/",
        views.manage_membership_requests,
        name="manage_membership_requests",
    ),
    path(
        "manage/<slug:slug>/requests/<int:request_id>/",
        views.review_membership_request,
        name="review_membership_request",
    ),
    path("join/<slug:slug>/", views.join_club, name="join_club"),
]
