from django.contrib import admin
from django.urls import include, path
from news import views

urlpatterns = [
    path("admin/", admin.site.urls),
    path("", views.index_view, name="home"),
    path("home/", views.index_view, name="index"),
    path("accounts/login/", views.login_view),
    path("accounts/logout/", views.logout_view),
    path("accounts/", include("django.contrib.auth.urls")),
    path("registration/", views.registration_view, name="registration"),
    path("login/", views.login_view, name="login"),
    path("logout/", views.logout_view, name="logout"),
    path("profile/", views.profile_view, name="profile"),
    path("profile_admin/", views.profile_admin_view, name="profile_admin"),
    path("news/<int:news_id>/", views.news_detail, name="news_detail"),
    path("news/<int:news_id>/save/", views.bookmark, name="bookmark"),
    path("saved/", views.saved_view, name="saved"),
    path("create_post/", views.create_post_view, name="create_post"),
    path("moder_post/", views.moder_post_view, name="moder_post"),
]
for section in ("information", "client", "partnership", "advertisement"):
    urlpatterns.append(
        path(f"binf_{section}/", views.information, {"section": section}, name=f"binf_{section}")
    )
