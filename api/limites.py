"""Límite de intentos al iniciar sesión y al crear la contraseña (IT-02, TI-02.3)."""

import hashlib
from collections.abc import Mapping

from rest_framework.exceptions import Throttled
from rest_framework.throttling import SimpleRateThrottle


class DemasiadosIntentos(Throttled):
    """El 429 con un motivo para la persona: la app lo muestra tal cual."""

    default_detail = "Demasiados intentos."
    extra_detail_singular = "Vuelve a intentar en {wait} segundo."
    extra_detail_plural = "Vuelve a intentar en {wait} segundos."


def direccion_cliente(request):
    """Dirección real de quien hace la petición.

    En Render todas las visitas parecen venir de 127.0.0.1. Cloudflare, que está
    delante, escribe la dirección real en CF-Connecting-IP y rechaza la petición si el
    cliente envía ese encabezado. X-Forwarded-For no se usa: el cliente puede escribir
    su primer valor. En la PC no hay Cloudflare y vale la dirección de la conexión.
    """
    return request.META.get("HTTP_CF_CONNECTING_IP") or request.META.get("REMOTE_ADDR", "")


def usuario_enviado(request):
    """El usuario como lo lee el inicio de sesión, sin distinguir mayúsculas.

    None si falta o no es texto ni número: no se cuenta, porque el serializador
    responde 400 sin revisar ninguna contraseña.
    """
    datos = request.data
    usuario = datos.get("username") if isinstance(datos, Mapping) else None
    if not isinstance(usuario, (str, int, float)):
        return None
    # El serializador quita los espacios de los extremos: sin esto evitarían el límite.
    return str(usuario).strip().casefold() or None


class LimiteSesion(SimpleRateThrottle):
    """Cinco intentos por minuto para cada usuario y dirección, en cada endpoint.

    El número está en REST_FRAMEWORK (config/settings.py). Se cuenta en la memoria del
    proceso, por eso Gunicorn corre con uno solo.
    """

    scope = "sesion"

    def get_cache_key(self, request, view):
        usuario = usuario_enviado(request)
        if usuario is None:
            return None
        partes = repr((type(view).__name__, direccion_cliente(request), usuario))
        # El resumen da una clave corta aunque el usuario sea muy largo. Hay caracteres
        # que no se pueden codificar: se reemplazan, para que no den un error 500.
        ident = hashlib.sha256(partes.encode("utf-8", "backslashreplace")).hexdigest()
        return self.cache_format % {"scope": self.scope, "ident": ident}


class ConLimiteDeIntentos:
    """Para las vistas que reciben usuario y contraseña. Va antes de la vista base."""

    throttle_classes = [LimiteSesion]

    def throttled(self, request, wait):
        raise DemasiadosIntentos(wait)
