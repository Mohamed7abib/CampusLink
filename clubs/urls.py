
from django.urls import path
from . import views

app_name = "clubs"

urlpatterns = [
    path("apply/", views.apply_for_club, name="apply_for_club"),
    path("my-applications/", views.my_applications, name="my_applications"),
    path("dashboard/", views.club_dashboard, name="dashboard"),
    path("posts/create/", views.create_post, name="create_post"),
    path("posts/<int:post_id>/like/", views.toggle_post_like, name="toggle_post_like"),
    path("posts/<int:post_id>/comments/", views.add_post_comment, name="add_post_comment"),
    path("discover/", views.discover_clubs, name="discover_clubs"),
    path("feed/", views.community_feed, name="feed"),
    path("<slug:slug>/follow/", views.toggle_follow, name="toggle_follow"),

    path("<slug:slug>/", views.club_detail, name="club_detail"),
]
