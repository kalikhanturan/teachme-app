from django.urls import path

from . import views

urlpatterns = [
    path("", views.home, name="home"),
    path("sources/<int:pk>/", views.source_detail, name="source"),
    path("sources/<int:pk>/lesson/", views.lesson, name="lesson"),
    path("cards/<int:pk>/check/", views.check_card, name="check_card"),
]
