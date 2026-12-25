"""Serializadores de la API."""

from rest_framework.exceptions import PermissionDenied
from rest_framework_simplejwt.serializers import TokenObtainPairSerializer

from core.servicios import tiene_clave_temporal

AVISO_CLAVE_TEMPORAL = "Cambia tu contraseña en la web antes de usar la app."


class IniciarSesionSerializer(TokenObtainPairSerializer):
    """El de la librería, pero sin entregar tokens si la contraseña es temporal (HU-18)."""

    def validate(self, attrs):
        # Primero valida usuario y contraseña: si están mal, sigue siendo 401.
        tokens = super().validate(attrs)
        if tiene_clave_temporal(self.user):
            raise PermissionDenied(AVISO_CLAVE_TEMPORAL)
        return tokens
