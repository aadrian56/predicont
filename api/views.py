"""Vistas de la API (sección 7 del PLAN). La API no calcula: entrega lo que guardó la web."""

from rest_framework_simplejwt.views import TokenObtainPairView, TokenRefreshView

from api.serializers import IniciarSesionSerializer


class IniciarSesion(TokenObtainPairView):
    """POST /api/sesion/: recibe username y password, devuelve access y refresh (HU-18)."""

    serializer_class = IniciarSesionSerializer


class RenovarSesion(TokenRefreshView):
    """POST /api/sesion/renovar/: recibe refresh y devuelve access y refresh nuevos (HU-18)."""
