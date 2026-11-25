from django.urls import path

from . import views

app_name = "moderation"

urlpatterns = [
    path("", views.admin_dashboard, name="dashboard"),
    path("users/", views.user_list, name="users"),
    path("users/<int:user_id>/", views.user_detail, name="user_detail"),
    path("users/<int:user_id>/status/", views.change_account_status, name="user_status"),
    path("users/<int:user_id>/suspend/", views.suspend_user, name="suspend"),
    path("users/<int:user_id>/restore/", views.restore_user, name="restore"),
    path("users/<int:user_id>/role/", views.change_user_role, name="role"),
    path("reports/", views.report_list, name="reports"),
    path("reports/<int:report_id>/", views.report_detail, name="report_detail"),
    path("reports/<int:report_id>/decision/", views.report_decision, name="report_decision"),
    path("audit/", views.audit_log, name="audit"),
    path("report/<str:target_type>/<int:object_id>/", views.report_content, name="report_content"),
]
