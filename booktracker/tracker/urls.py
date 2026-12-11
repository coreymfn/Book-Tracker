from django.contrib.auth import views as auth_views
from django.urls import path

from . import views

urlpatterns = [
    path("", views.home, name="home"),
    path("signup/", views.signup, name="signup"),
    path("login/", auth_views.LoginView.as_view(), name="login"),
    path("logout/", auth_views.LogoutView.as_view(), name="logout"),

    path("library/", views.library, name="library"),
    path("library/customize/", views.library_customize, name="library_customize"),
    path("library/add/", views.entry_add, name="entry_add"),
    path("library/<int:pk>/edit/", views.entry_edit, name="entry_edit"),
    path("library/<int:pk>/delete/", views.entry_delete, name="entry_delete"),
    path("library/<int:pk>/chapter/", views.chapter_up, name="chapter_up"),

    path("groups/", views.groups, name="groups"),
    path("groups/<int:pk>/rename/", views.group_rename, name="group_rename"),
    path("groups/<int:pk>/delete/", views.group_delete, name="group_delete"),

    path("community/", views.community, name="community"),
    path("books/<int:pk>/", views.book_detail, name="book_detail"),
    path("books/<int:pk>/add/", views.entry_join, name="entry_join"),
    path("books/<int:pk>/rate/", views.rate, name="rate"),
    path("books/<int:pk>/review/delete/", views.review_delete, name="review_delete"),
    path("books/<int:pk>/comment/", views.comment_add, name="comment_add"),
    path("comments/<int:pk>/delete/", views.comment_delete, name="comment_delete"),

    path("discussions/new/", views.post_add, name="post_add"),
    path("discussions/<int:pk>/delete/", views.post_delete, name="post_delete"),
    path("discussions/<int:pk>/reply/", views.reply_add, name="reply_add"),
    path("replies/<int:pk>/delete/", views.reply_delete, name="reply_delete"),

    path("profile/edit/", views.profile_edit, name="profile_edit"),
    path("u/<str:username>/", views.profile, name="profile"),
]