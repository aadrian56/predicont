"""Permisos de la API (HU-18)."""

from rest_framework.exceptions import NotFound
from rest_framework.permissions import BasePermission

from core.models import Empresa
from core.servicios import empresas_visibles


class AccesoEmpresa(BasePermission):
    """Acceso a las vistas de una empresa, que reciben su id en la URL como empresa_id.

    404 si la empresa no existe y 403 si existe pero el usuario no puede verla
    (sección 7.1). Se declara después de IsAuthenticated, para que sin token
    responda 401. La asignación se lee en cada petición, no del token.
    """

    message = "No tienes acceso a esta empresa."

    def has_permission(self, request, view):
        empresa_id = view.kwargs["empresa_id"]
        if not Empresa.objects.filter(pk=empresa_id).exists():
            raise NotFound("La empresa no existe.")
        return empresas_visibles(request.user).filter(pk=empresa_id).exists()
