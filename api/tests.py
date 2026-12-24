"""Pruebas de la API (HU-18, TI-18.1): iniciar sesión, renovar el token y 401.

La API todavía no tiene endpoints de consulta (son de HU-19), así que la
protección se prueba con VistaProtegida, que solo existe en este archivo y se
publica cambiando ROOT_URLCONF.
"""

from datetime import timedelta

from django.conf import settings
from django.contrib.auth import get_user_model
from django.test import SimpleTestCase, TestCase, override_settings
from django.urls import include, path, reverse
from rest_framework.response import Response
from rest_framework.views import APIView
from rest_framework_simplejwt.tokens import AccessToken, RefreshToken

from core.models import PerfilUsuario, Rol

CLAVE = "Clave-de-prueba-2026"
TREINTA_MINUTOS = 30 * 60
TREINTA_DIAS = 30 * 24 * 60 * 60


class VistaProtegida(APIView):
    """Endpoint de mentira: usa la autenticación y el permiso por defecto."""

    def get(self, request):
        return Response({"usuario": request.user.get_username()})


urlpatterns = [
    path("api/", include("api.urls")),
    path("api/prueba/", VistaProtegida.as_view(), name="prueba"),
]


def crear_usuario(username="gerente", rol=Rol.GERENTE, **campos):
    usuario = get_user_model().objects.create_user(username=username, password=CLAVE, **campos)
    PerfilUsuario.objects.create(usuario=usuario, rol=rol)
    return usuario


class ConfiguracionApiTests(SimpleTestCase):
    """Sección 7.1: duraciones, rotación, anulación y solo autenticación por token."""

    def test_duracion_de_los_tokens(self):
        self.assertEqual(settings.SIMPLE_JWT["ACCESS_TOKEN_LIFETIME"], timedelta(minutes=30))
        self.assertEqual(settings.SIMPLE_JWT["REFRESH_TOKEN_LIFETIME"], timedelta(days=30))

    def test_rotacion_y_anulacion_activadas(self):
        self.assertTrue(settings.SIMPLE_JWT["ROTATE_REFRESH_TOKENS"])
        self.assertTrue(settings.SIMPLE_JWT["CHECK_REVOKE_TOKEN"])

    def test_solo_autenticacion_por_token(self):
        self.assertEqual(
            list(settings.REST_FRAMEWORK["DEFAULT_AUTHENTICATION_CLASSES"]),
            ["rest_framework_simplejwt.authentication.JWTAuthentication"],
        )
        self.assertEqual(
            list(settings.REST_FRAMEWORK["DEFAULT_PERMISSION_CLASSES"]),
            ["rest_framework.permissions.IsAuthenticated"],
        )


class _BaseApiTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.usuario = crear_usuario()

    def iniciar(self, username="gerente", password=CLAVE):
        return self.client.post(reverse("sesion"), {"username": username, "password": password})

    def renovar(self, refresh):
        return self.client.post(reverse("sesion_renovar"), {"refresh": refresh})

    def consultar(self, access=None):
        cabeceras = {"Authorization": f"Bearer {access}"} if access else {}
        return self.client.get("/api/prueba/", headers=cabeceras)


class InicioSesionTests(_BaseApiTests):
    """Criterio 1: credenciales válidas devuelven tokens con duración limitada."""

    def test_rutas_de_la_seccion_7(self):
        self.assertEqual(reverse("sesion"), "/api/sesion/")
        self.assertEqual(reverse("sesion_renovar"), "/api/sesion/renovar/")

    def test_credenciales_validas_devuelven_los_dos_tokens(self):
        respuesta = self.iniciar()
        self.assertEqual(respuesta.status_code, 200)
        self.assertEqual(set(respuesta.json()), {"access", "refresh"})

    def test_vigencia_de_los_tokens(self):
        datos = self.iniciar().json()
        acceso = AccessToken(datos["access"])
        renovacion = RefreshToken(datos["refresh"])
        self.assertEqual(acceso["exp"] - acceso["iat"], TREINTA_MINUTOS)
        self.assertEqual(renovacion["exp"] - renovacion["iat"], TREINTA_DIAS)

    def test_cualquier_rol_puede_iniciar_sesion(self):
        crear_usuario("contador", Rol.CONTADOR)
        self.assertEqual(self.iniciar("contador").status_code, 200)

    def test_sin_usuario_o_sin_contrasena_responde_400(self):
        for datos, falta in (({"password": CLAVE}, "username"), ({"username": "gerente"}, "password")):
            with self.subTest(falta=falta):
                respuesta = self.client.post(reverse("sesion"), datos)
                self.assertEqual(respuesta.status_code, 400)
                self.assertIn(falta, respuesta.json())

    def test_contrasena_incorrecta_responde_401_sin_tokens(self):
        respuesta = self.iniciar(password="otra-clave")
        self.assertEqual(respuesta.status_code, 401)
        self.assertIn("detail", respuesta.json())
        self.assertNotIn("access", respuesta.json())

    def test_usuario_desactivado_no_puede_entrar(self):
        crear_usuario("inactivo", is_active=False)
        respuesta = self.iniciar("inactivo")
        self.assertEqual(respuesta.status_code, 401)
        self.assertNotIn("access", respuesta.json())


class RenovacionTests(_BaseApiTests):
    """Criterio 1: la app renueva el token mientras se usa."""

    def test_renovar_entrega_tokens_nuevos(self):
        datos = self.iniciar().json()
        respuesta = self.renovar(datos["refresh"])
        self.assertEqual(respuesta.status_code, 200)
        nuevos = respuesta.json()
        self.assertEqual(set(nuevos), {"access", "refresh"})
        self.assertNotEqual(nuevos["access"], datos["access"])
        self.assertNotEqual(nuevos["refresh"], datos["refresh"])

    def test_renovacion_invalida_responde_401(self):
        self.assertEqual(self.renovar("no-es-un-token").status_code, 401)

    def test_renovacion_vencida_responde_401(self):
        vencido = RefreshToken.for_user(self.usuario)
        vencido.set_exp(lifetime=timedelta(seconds=-1))
        self.assertEqual(self.renovar(str(vencido)).status_code, 401)


@override_settings(ROOT_URLCONF="api.tests")
class TokenProtegidoTests(_BaseApiTests):
    """Criterio 2 y CP-21: sin token o con token vencido, 401."""

    def test_con_token_valido_responde_200(self):
        respuesta = self.consultar(self.iniciar().json()["access"])
        self.assertEqual(respuesta.status_code, 200)
        self.assertEqual(respuesta.json(), {"usuario": "gerente"})

    def test_sin_token_responde_401(self):
        self.assertEqual(self.consultar().status_code, 401)

    def test_token_vencido_responde_401(self):
        vencido = AccessToken.for_user(self.usuario)
        vencido.set_exp(lifetime=timedelta(seconds=-1))
        self.assertEqual(self.consultar(str(vencido)).status_code, 401)

    def test_la_sesion_de_la_web_no_sirve(self):
        self.client.force_login(self.usuario)
        self.assertEqual(self.consultar().status_code, 401)


@override_settings(ROOT_URLCONF="api.tests")
class TokenAnuladoTests(_BaseApiTests):
    """CP-24: usuario desactivado o con la contraseña cambiada."""

    def comprobar_anulado(self, cambiar):
        datos = self.iniciar().json()
        cambiar()
        self.assertEqual(self.consultar(datos["access"]).status_code, 401)
        respuesta = self.renovar(datos["refresh"])
        # La renovación puede responder 200, pero lo que entregue ya no sirve (sección 7.1).
        self.assertIn(respuesta.status_code, (200, 401))
        if respuesta.status_code == 200:
            self.assertEqual(self.consultar(respuesta.json()["access"]).status_code, 401)

    def test_usuario_desactivado(self):
        def desactivar():
            self.usuario.is_active = False
            self.usuario.save()

        self.comprobar_anulado(desactivar)

    def test_contrasena_cambiada(self):
        def cambiar():
            self.usuario.set_password("Otra-clave-de-prueba-2026")
            self.usuario.save()

        self.comprobar_anulado(cambiar)
