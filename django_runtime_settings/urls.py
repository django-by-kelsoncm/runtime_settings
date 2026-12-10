from django.urls import path

from . import views

app_name = "django_runtime_settings"

urlpatterns = [
    path("", views.SettingListView.as_view(), name="list"),
    path("history/", views.SettingHistoryView.as_view(), name="history"),
    path("<str:key>/", views.SettingDetailView.as_view(), name="detail"),
    path("<str:key>/history/", views.SettingHistoryView.as_view(), name="key-history"),
    path("<str:key>/reveal/", views.SettingRevealView.as_view(), name="reveal"),
]
