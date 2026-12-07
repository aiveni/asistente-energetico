"""Publica el acceso y la salida con las vistas de autenticación de Django."""

from django.contrib.auth import views as vistas_acceso
from django.urls import path

urlpatterns = [
    path("login/", vistas_acceso.LoginView.as_view(), name="login"),
    path("logout/", vistas_acceso.LogoutView.as_view(), name="logout"),
]
