from django.urls import path

from . import views

app_name = "communications"

urlpatterns = [
    path("", views.inbox, name="inbox"),
    path("start/<int:user_id>/", views.start_conversation, name="start"),
    path("club/<slug:slug>/", views.contact_club, name="contact_club"),
    path("organization/<slug:slug>/", views.contact_organization, name="contact_organization"),
    path("conversation/<int:conversation_id>/", views.conversation_detail, name="conversation"),
    path("conversation/<int:conversation_id>/send/", views.send_message, name="send"),
    path("conversation/<int:conversation_id>/read/", views.mark_conversation_read, name="mark_read"),
    path("message/<int:message_id>/edit/", views.edit_message, name="edit_message"),
    path("message/<int:message_id>/delete/", views.delete_message, name="delete_message"),
    path("message/<int:message_id>/report/", views.report_message, name="report_message"),
]
