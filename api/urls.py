"""Rutas de la API (sección 7 del PLAN). config/urls.py las publica bajo api/."""

from django.urls import path

from . import views

urlpatterns = [
    # HU-18 (TI-18.1): iniciar sesion y renovar el token.
    path("sesion/", views.IniciarSesion.as_view(), name="sesion"),
    path("sesion/renovar/", views.RenovarSesion.as_view(), name="sesion_renovar"),
]
