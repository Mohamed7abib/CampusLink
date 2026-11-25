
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
    path("posts/<int:post_id>/edit/", views.edit_post, name="edit_post"),
    path("posts/<int:post_id>/delete/", views.delete_post, name="delete_post"),
    path("discover/", views.discover_clubs, name="discover_clubs"),
    path("feed/", views.community_feed, name="feed"),
    path("<slug:slug>/follow/", views.toggle_follow, name="toggle_follow"),

    # Campaigns
    path("dashboard/campaigns/", views.campaign_list, name="campaign_list"),
    path("dashboard/campaigns/create/", views.campaign_create, name="campaign_create"),
    path("dashboard/campaigns/<int:campaign_id>/edit/", views.campaign_create, name="campaign_edit"),
    path("campaigns/<int:campaign_id>/", views.campaign_detail, name="campaign_detail"),
    path("campaigns/<int:campaign_id>/submit/", views.campaign_submit_for_review, name="campaign_submit"),
    path("campaigns/<int:campaign_id>/review/", views.campaign_review, name="campaign_review"),
    path("campaigns/<int:campaign_id>/publish/", views.campaign_publish, name="campaign_publish"),
    path("campaigns/<int:campaign_id>/schedule/", views.campaign_schedule, name="campaign_schedule"),
    path("campaigns/<int:campaign_id>/archive/", views.campaign_archive, name="campaign_archive"),

    path("<slug:slug>/", views.club_detail, name="club_detail"),
]
