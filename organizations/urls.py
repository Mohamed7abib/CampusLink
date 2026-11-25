from django.urls import path

from . import views

app_name = "organizations"

urlpatterns = [
    path("", views.discover_opportunities, name="opportunities"),
    path("dashboard/", views.dashboard, name="dashboard"),
    path("opportunities/manage/", views.manage_opportunities, name="manage_opportunities"),
    path("opportunities/create/", views.create_opportunity, name="create_opportunity"),
    path("opportunities/<int:opportunity_id>/", views.opportunity_detail, name="opportunity_detail"),
    path("opportunities/<int:opportunity_id>/edit/", views.edit_opportunity, name="edit_opportunity"),
    path("opportunities/<int:opportunity_id>/publish/", views.publish_opportunity, name="publish_opportunity"),
    path("opportunities/<int:opportunity_id>/close/", views.close_opportunity, name="close_opportunity"),
    path("opportunities/<int:opportunity_id>/delete/", views.delete_opportunity, name="delete_opportunity"),
    path("opportunities/<int:opportunity_id>/apply/", views.apply_for_opportunity, name="apply"),
    path("applications/", views.my_applications, name="my_applications"),
    path("applications/<int:application_id>/", views.application_detail, name="application_detail"),
    path("applications/<int:application_id>/review/", views.review_application, name="review_application"),
    path("applications/<int:application_id>/withdraw/", views.withdraw_application, name="withdraw_application"),
    path("applications/<int:application_id>/document/", views.download_application_document, name="download_document"),
    path("partnerships/", views.partnerships, name="partnerships"),
    path("partnerships/<int:request_id>/", views.partnership_detail, name="partnership_detail"),
    path("partnerships/<int:request_id>/update/", views.update_partnership, name="update_partnership"),
    path("partnerships/<int:request_id>/cancel/", views.cancel_partnership, name="cancel_partnership"),
    path("partnerships/to/<int:organization_id>/", views.create_partnership_request, name="create_partnership"),
    path("<slug:slug>/", views.organization_profile, name="profile"),
]
