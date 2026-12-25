"""Rutas de la API (sección 7 del PLAN). config/urls.py las publica bajo api/."""

from django.urls import path

from . import views

urlpatterns = [
    # HU-18 (TI-18.1): iniciar sesion y renovar el token.
    path("sesion/", views.IniciarSesion.as_view(), name="sesion"),
    path("sesion/renovar/", views.RenovarSesion.as_view(), name="sesion_renovar"),
    # HU-19 (TI-19.1): empresas, datos y proyeccion.
    path("empresas/", views.ListaEmpresas.as_view(), name="api_empresas"),
    path("empresas/<int:empresa_id>/datos/", views.DatosEmpresa.as_view(), name="api_datos"),
    path("empresas/<int:empresa_id>/proyeccion/", views.ProyeccionEmpresa.as_view(), name="api_proyeccion"),
    # HU-19 (TI-19.2): presupuesto y resumen.
    path("empresas/<int:empresa_id>/presupuesto/", views.PresupuestoEmpresa.as_view(), name="api_presupuesto"),
    path("empresas/<int:empresa_id>/resumen/", views.ResumenEmpresa.as_view(), name="api_resumen"),
]
