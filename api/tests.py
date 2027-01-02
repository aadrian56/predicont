"""Pruebas de la API: sesión por token y permiso por empresa (HU-18), consultas (HU-19
y HU-31), contraseña propia en lugar de la temporal (HU-35) y límite de intentos (IT-02).

La protección de HU-18 se prueba con VistaProtegida y VistaDeEmpresa, que solo
existen en este archivo y se publican cambiando ROOT_URLCONF. Los endpoints de
consulta usan los datos de _BaseConsultaTests.
"""

from datetime import timedelta
from decimal import Decimal
from unittest.mock import patch

from django.conf import settings
from django.contrib.auth import get_user_model
from django.core.cache import cache
from django.db import connection
from django.test import SimpleTestCase, TestCase, override_settings
from django.test.utils import CaptureQueriesContext
from django.urls import include, path, reverse
from django.utils.dateparse import parse_datetime
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView
from rest_framework_simplejwt.tokens import AccessToken, RefreshToken

from api.limites import LimiteSesion
from api.permisos import AccesoEmpresa
from calculos.servicios import (
    MONTOS_PERIODO,
    calcular_r2,
    calcular_recta,
    proyectar,
    serie_total,
)
from core.models import (
    Empresa,
    PerfilUsuario,
    Rol,
    TipoPeriodo,
    UsuarioEmpresa,
    VentaHistorica,
)
from core.servicios import (
    agregar_gerente,
    agregar_periodo,
    asignar_empresa,
    crear_categoria,
    crear_empresa,
    crear_producto,
    editar_periodo,
    guardar_descuentos,
    guardar_disponibilidad,
    guardar_participacion_manual,
    guardar_porcentaje_contado,
    guardar_precios,
    guardar_proyeccion,
    marcar_clave_temporal,
    obtener_historial,
    presupuesto_principal,
    texto_r2,
    tiene_clave_temporal,
)

CLAVE = "Clave-de-prueba-2026"
TREINTA_MINUTOS = 30 * 60
TREINTA_DIAS = 30 * 24 * 60 * 60


class VistaProtegida(APIView):
    """Endpoint de mentira: usa la autenticación y el permiso por defecto."""

    def get(self, request):
        return Response({"usuario": request.user.get_username()})


class VistaDeEmpresa(APIView):
    """Endpoint de mentira de una empresa, como los que creará HU-19."""

    permission_classes = [IsAuthenticated, AccesoEmpresa]

    def get(self, request, empresa_id):
        return Response({"empresa": Empresa.objects.get(pk=empresa_id).nombre})


urlpatterns = [
    path("api/", include("api.urls")),
    path("api/prueba/", VistaProtegida.as_view(), name="prueba"),
    path("api/prueba/empresas/<int:empresa_id>/", VistaDeEmpresa.as_view(), name="prueba_empresa"),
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

    def setUp(self):
        # El límite de intentos se guarda en la memoria, que no se vacía entre pruebas.
        cache.clear()

    def iniciar(self, username="gerente", password=CLAVE):
        return self.client.post(reverse("sesion"), {"username": username, "password": password})

    def renovar(self, refresh):
        return self.client.post(reverse("sesion_renovar"), {"refresh": refresh})

    def crear_clave(self, username="gerente", password=CLAVE, nueva="Mi-propia-clave-2026"):
        """Cambia la temporal (password) por la nueva. Un dato en None no se envía."""
        datos = {"username": username, "password": password, "nueva": nueva}
        return self.client.post(
            reverse("sesion_clave"), {campo: valor for campo, valor in datos.items() if valor is not None}
        )

    def consultar(self, access=None):
        cabeceras = {"Authorization": f"Bearer {access}"} if access else {}
        return self.client.get("/api/prueba/", headers=cabeceras)


class InicioSesionTests(_BaseApiTests):
    """Criterio 1: credenciales válidas devuelven tokens con duración limitada."""

    def test_rutas_de_la_seccion_7(self):
        self.assertEqual(reverse("sesion"), "/api/sesion/")
        self.assertEqual(reverse("sesion_renovar"), "/api/sesion/renovar/")
        self.assertEqual(reverse("sesion_clave"), "/api/sesion/clave/")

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

    def test_los_espacios_de_la_contrasena_cuentan_como_en_la_web(self):
        """F-R1: la API los recortaba y daba 401 con la contraseña correcta."""
        for clave in (f" {CLAVE}", f"{CLAVE} "):
            with self.subTest(clave=clave):
                self.usuario.set_password(clave)
                self.usuario.save()
                web = self.client.post(reverse("login"), {"username": "gerente", "password": clave})
                self.assertEqual(web.status_code, 302)
                self.assertEqual(self.iniciar(password=clave).status_code, 200)
                self.assertEqual(self.iniciar(password=CLAVE).status_code, 401)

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


@override_settings(ROOT_URLCONF="api.tests")
class AccesoEmpresaTests(_BaseApiTests):
    """Criterio 3 y CP-22: cada usuario solo consulta las empresas que puede ver."""

    @classmethod
    def setUpTestData(cls):
        super().setUpTestData()
        cls.propia = Empresa.objects.create(nombre="Empresa propia")
        cls.ajena = Empresa.objects.create(nombre="Empresa ajena")
        cls.asignacion = UsuarioEmpresa.objects.create(usuario=cls.usuario, empresa=cls.propia)

    def pedir(self, empresa_id, username="gerente"):
        access = self.iniciar(username).json()["access"]
        return self.client.get(
            f"/api/prueba/empresas/{empresa_id}/",
            headers={"Authorization": f"Bearer {access}"},
        )

    def test_gerente_y_contador_ven_su_empresa(self):
        contador = crear_usuario("contador", Rol.CONTADOR)
        UsuarioEmpresa.objects.create(usuario=contador, empresa=self.propia)
        for username in ("gerente", "contador"):
            with self.subTest(username=username):
                respuesta = self.pedir(self.propia.pk, username)
                self.assertEqual(respuesta.status_code, 200)
                self.assertEqual(respuesta.json(), {"empresa": "Empresa propia"})

    def test_superadministrador_ve_cualquier_empresa(self):
        crear_usuario("admin", Rol.SUPERADMIN)
        self.assertEqual(self.pedir(self.ajena.pk, "admin").status_code, 200)

    def test_empresa_no_asignada_responde_403(self):
        respuesta = self.pedir(self.ajena.pk)
        self.assertEqual(respuesta.status_code, 403)
        self.assertEqual(respuesta.json(), {"detail": "No tienes acceso a esta empresa."})

    def test_usuario_sin_rol_responde_403(self):
        sin_rol = get_user_model().objects.create_user(username="sinrol", password=CLAVE)
        UsuarioEmpresa.objects.create(usuario=sin_rol, empresa=self.propia)
        self.assertEqual(self.pedir(self.propia.pk, "sinrol").status_code, 403)

    def test_empresa_inexistente_responde_404(self):
        crear_usuario("admin", Rol.SUPERADMIN)
        inexistente = self.ajena.pk + 1000
        for username in ("gerente", "admin"):
            with self.subTest(username=username):
                respuesta = self.pedir(inexistente, username)
                self.assertEqual(respuesta.status_code, 404)
                self.assertEqual(respuesta.json(), {"detail": "La empresa no existe."})

    def test_sin_token_responde_401_exista_o_no_la_empresa(self):
        for empresa_id in (self.propia.pk, self.ajena.pk, self.ajena.pk + 1000):
            with self.subTest(empresa_id=empresa_id):
                respuesta = self.client.get(f"/api/prueba/empresas/{empresa_id}/")
                self.assertEqual(respuesta.status_code, 401)

    def test_quitar_la_asignacion_se_nota_con_el_mismo_token(self):
        access = self.iniciar().json()["access"]
        ruta = f"/api/prueba/empresas/{self.propia.pk}/"
        cabeceras = {"Authorization": f"Bearer {access}"}
        self.assertEqual(self.client.get(ruta, headers=cabeceras).status_code, 200)
        self.asignacion.delete()
        self.assertEqual(self.client.get(ruta, headers=cabeceras).status_code, 403)


class ClaveTemporalTests(_BaseApiTests):
    """CP-26, parte de la app: con contraseña temporal no se entregan tokens."""

    AVISO = "Tu contraseña es temporal: crea la tuya para entrar."
    CLAVE_NUEVA = "Otra-clave-propia-2026"

    def marcar_temporal(self):
        PerfilUsuario.objects.filter(usuario=self.usuario).update(debe_cambiar_clave=True)

    def test_con_clave_temporal_responde_403_sin_tokens(self):
        self.marcar_temporal()
        respuesta = self.iniciar()
        self.assertEqual(respuesta.status_code, 403)
        self.assertEqual(respuesta.json(), {"detail": self.AVISO})

    def test_con_clave_temporal_e_incorrecta_responde_401(self):
        self.marcar_temporal()
        respuesta = self.iniciar(password="otra-clave")
        self.assertEqual(respuesta.status_code, 401)
        self.assertNotEqual(respuesta.json()["detail"], self.AVISO)

    def test_gerente_nuevo_cambia_la_clave_en_la_web_y_entra(self):
        empresa = Empresa.objects.create(nombre="Empresa del gerente nuevo")
        nuevo, creado = agregar_gerente("gerente_nuevo", CLAVE, empresa)
        self.assertTrue(creado)
        self.assertEqual(self.iniciar("gerente_nuevo").status_code, 403)

        self.client.force_login(nuevo)
        respuesta = self.client.post(reverse("cambiar_clave"), {
            "old_password": CLAVE,
            "new_password1": self.CLAVE_NUEVA,
            "new_password2": self.CLAVE_NUEVA,
        })
        self.assertEqual(respuesta.status_code, 302)
        self.client.logout()

        con_nueva = self.iniciar("gerente_nuevo", self.CLAVE_NUEVA)
        self.assertEqual(con_nueva.status_code, 200)
        self.assertEqual(set(con_nueva.json()), {"access", "refresh"})
        self.assertEqual(self.iniciar("gerente_nuevo").status_code, 401)

    def test_gerente_nuevo_crea_la_clave_en_la_app_y_entra(self):
        agregar_gerente("gerente_nuevo", CLAVE, Empresa.objects.create(nombre="Empresa del gerente nuevo"))
        primero = self.iniciar("gerente_nuevo")
        self.assertEqual(primero.status_code, 403)
        self.assertEqual(primero.json(), {"detail": self.AVISO})

        creada = self.crear_clave("gerente_nuevo", nueva=self.CLAVE_NUEVA)
        self.assertEqual(creada.status_code, 200)
        self.assertEqual(set(creada.json()), {"access", "refresh"})
        self.assertEqual(self.iniciar("gerente_nuevo", self.CLAVE_NUEVA).status_code, 200)
        self.assertEqual(self.iniciar("gerente_nuevo").status_code, 401)


class CrearClaveTests(_BaseApiTests):
    """HU-35 (TI-35.1): el usuario cambia la contraseña temporal por la suya y recibe los tokens."""

    NUEVA = "Mi-propia-clave-2026"

    def setUp(self):
        super().setUp()
        marcar_clave_temporal(self.usuario, True)

    def comprobar_rechazo(self, respuesta, codigo):
        """Con un error no hay tokens y la contraseña temporal sigue activa."""
        self.assertEqual(respuesta.status_code, codigo)
        self.assertFalse({"access", "refresh"} & set(respuesta.json()))
        guardado = get_user_model().objects.get(pk=self.usuario.pk)
        self.assertEqual(guardado.password, self.usuario.password)
        self.assertTrue(tiene_clave_temporal(guardado))

    def test_cp_30(self):
        asignar_empresa(self.usuario, Empresa.objects.create(nombre="Empresa del gerente"))
        for nueva, motivo in (
            ("abc12", "La contraseña es demasiado corta. Debe contener por lo menos 8 caracteres."),
            (CLAVE, "La contraseña nueva no puede ser igual a la temporal."),
        ):
            with self.subTest(nueva=nueva):
                respuesta = self.crear_clave(nueva=nueva)
                self.comprobar_rechazo(respuesta, 400)
                self.assertEqual(respuesta.json(), {"nueva": [motivo]})

        valida = self.crear_clave(nueva=self.NUEVA)
        self.assertEqual(valida.status_code, 200)
        tokens = valida.json()
        self.assertEqual(set(tokens), {"access", "refresh"})
        # Los dos sirven: con uno se abre "Mis empresas" y con el otro se renueva la sesión.
        empresas = self.client.get(
            reverse("api_empresas"), headers={"Authorization": f"Bearer {tokens['access']}"}
        )
        self.assertEqual([empresa["nombre"] for empresa in empresas.json()], ["Empresa del gerente"])
        self.assertEqual(self.renovar(tokens["refresh"]).status_code, 200)

        # La temporal ya no sirve, ni para entrar ni para cambiarla otra vez.
        self.assertEqual(self.iniciar().status_code, 401)
        self.assertEqual(self.crear_clave().status_code, 401)
        self.assertEqual(self.iniciar(password=self.NUEVA).status_code, 200)

    def test_dice_todos_los_motivos_a_la_vez(self):
        respuesta = self.crear_clave(nueva="12345")
        self.comprobar_rechazo(respuesta, 400)
        self.assertEqual(respuesta.json(), {"nueva": [
            "La contraseña es demasiado corta. Debe contener por lo menos 8 caracteres.",
            "Esta contraseña es demasiado común.",
            "Esta contraseña es completamente numérica.",
        ]})

    def test_si_falta_un_dato_responde_400_en_ese_campo(self):
        for falta in ("username", "password", "nueva"):
            for vacio in (None, ""):
                with self.subTest(falta=falta, vacio=vacio):
                    respuesta = self.crear_clave(**{falta: vacio})
                    self.comprobar_rechazo(respuesta, 400)
                    self.assertEqual(set(respuesta.json()), {falta})

    def test_sin_la_temporal_correcta_responde_401_y_no_revisa_la_nueva(self):
        """Criterio 4."""
        for datos in ({"password": "otra-clave"}, {"username": "nadie"}):
            with self.subTest(datos=datos):
                respuesta = self.crear_clave(nueva="abc", **datos)
                self.comprobar_rechazo(respuesta, 401)
                self.assertEqual(set(respuesta.json()), {"detail"})
        get_user_model().objects.filter(pk=self.usuario.pk).update(is_active=False)
        self.comprobar_rechazo(self.crear_clave(), 401)

    def test_si_ya_no_es_temporal_responde_403_y_no_la_cambia(self):
        marcar_clave_temporal(self.usuario, False)
        for nueva in (self.NUEVA, "abc"):
            with self.subTest(nueva=nueva):
                respuesta = self.crear_clave(nueva=nueva)
                self.assertEqual(respuesta.status_code, 403)
                self.assertEqual(
                    respuesta.json(), {"detail": "Tu contraseña ya no es temporal: inicia sesión con ella."}
                )
        self.assertEqual(self.iniciar().status_code, 200)

    def test_los_espacios_cuentan_en_la_temporal_y_en_la_nueva(self):
        """F-R1: igual que al iniciar sesión."""
        temporal, nueva = f" {CLAVE} ", f" {self.NUEVA} "
        self.usuario.set_password(temporal)
        self.usuario.save()
        self.assertEqual(self.crear_clave(password=CLAVE, nueva=nueva).status_code, 401)
        self.assertEqual(self.crear_clave(password=temporal, nueva=nueva).status_code, 200)
        self.assertEqual(self.iniciar(password=self.NUEVA).status_code, 401)
        self.assertEqual(self.iniciar(password=nueva).status_code, 200)


# IT-02 (TI-02.3): límite de intentos.


# Un cifrado rápido: aquí se prueban muchos intentos, no cómo se guarda la contraseña.
@override_settings(PASSWORD_HASHERS=["django.contrib.auth.hashers.MD5PasswordHasher"])
class LimiteSesionTests(_BaseApiTests):
    """CP-29: cinco intentos por minuto para cada usuario y dirección, en cada endpoint."""

    RUTAS = ("sesion", "sesion_clave")

    def setUp(self):
        super().setUp()
        # El reloj del límite se mueve a mano: ninguna prueba espera un minuto real.
        parche = patch.object(LimiteSesion, "timer", return_value=1000.0)
        self.reloj = parche.start()
        self.addCleanup(parche.stop)

    def intentar(self, ruta="sesion", username="gerente", password="incorrecta", **cabeceras):
        datos = {"username": username, "password": password, "nueva": "Mi-propia-clave-2026"}
        return self.client.post(
            reverse(ruta), datos, content_type="application/json", headers=cabeceras
        )

    def agotar(self, ruta="sesion", **datos):
        for numero in range(1, 6):
            self.assertEqual(self.intentar(ruta, **datos).status_code, 401, f"intento {numero}")

    def test_cp_29(self):
        for ruta in self.RUTAS:
            with self.subTest(ruta=ruta):
                self.reloj.return_value = 1000.0
                self.agotar(ruta)
                self.reloj.return_value = 1018.0
                sexto = self.intentar(ruta)
                self.assertEqual(sexto.status_code, 429)
                self.assertEqual(
                    sexto.json(), {"detail": "Demasiados intentos. Vuelve a intentar en 42 segundos."}
                )
                self.assertEqual(sexto.headers["Retry-After"], "42")
                # Los rechazados no alargan la espera.
                self.reloj.return_value = 1059.0
                ultimo = self.intentar(ruta)
                self.assertEqual(ultimo.status_code, 429)
                self.assertEqual(
                    ultimo.json(), {"detail": "Demasiados intentos. Vuelve a intentar en 1 segundo."}
                )
                self.reloj.return_value = 1060.0
                self.assertEqual(self.intentar(ruta).status_code, 401)

    def test_con_la_contrasena_correcta_tampoco_entra_hasta_que_pase_el_minuto(self):
        self.agotar()
        respuesta = self.intentar(password=CLAVE)
        self.assertEqual(respuesta.status_code, 429)
        self.assertEqual(set(respuesta.json()), {"detail"})
        self.reloj.return_value = 1060.0
        self.assertEqual(self.intentar(password=CLAVE).status_code, 200)

    def test_los_intentos_correctos_tambien_cuentan(self):
        for _ in range(5):
            self.assertEqual(self.intentar(password=CLAVE).status_code, 200)
        self.assertEqual(self.intentar(password=CLAVE).status_code, 429)

    def test_las_mayusculas_y_los_espacios_no_evitan_el_limite(self):
        for nombre in ("gerente", "GERENTE", "Gerente", " gerente", "gerente  "):
            self.assertEqual(self.intentar(username=nombre).status_code, 401)
        self.assertEqual(self.intentar(username="gerentE ").status_code, 429)

    def test_otro_usuario_otra_direccion_y_el_otro_endpoint_llevan_su_cuenta(self):
        casa = {"CF-Connecting-IP": "203.0.113.5"}
        self.agotar(**casa)
        self.assertEqual(self.intentar(**casa).status_code, 429)
        self.assertEqual(self.intentar(username="otro", **casa).status_code, 401)
        self.assertEqual(self.intentar(**{"CF-Connecting-IP": "203.0.113.6"}).status_code, 401)
        self.assertEqual(self.intentar("sesion_clave", **casa).status_code, 401)

    def test_cambiar_x_forwarded_for_no_evita_el_limite(self):
        """Ese encabezado lo puede escribir el cliente."""
        for conocida in ({}, {"CF-Connecting-IP": "203.0.113.5"}):
            with self.subTest(conocida=conocida):
                codigos = [
                    self.intentar(**conocida, **{"X-Forwarded-For": f"198.51.100.{n}"}).status_code
                    for n in range(6)
                ]
                self.assertEqual(codigos, [401] * 5 + [429])

    def test_sin_el_encabezado_usa_la_direccion_de_la_conexion(self):
        datos = {"username": "gerente", "password": "incorrecta"}
        codigos = [
            self.client.post(reverse("sesion"), datos, REMOTE_ADDR=direccion).status_code
            for direccion in ["192.0.2.1"] * 6 + ["192.0.2.2"]
        ]
        self.assertEqual(codigos, [401] * 5 + [429, 401])

    def test_un_usuario_que_no_sirve_responde_400_en_ese_campo(self):
        """Vacío, que no es texto o con caracteres que la base no acepta: nunca un 500."""
        malos = ("", "   ", None, True, [], ["gerente"], {}, {"a": 1}, "ger\x00ente", "ger\ud800ente")
        for ruta in self.RUTAS:
            for malo in malos:
                with self.subTest(ruta=ruta, malo=malo):
                    respuesta = self.intentar(ruta, username=malo)
                    self.assertEqual(respuesta.status_code, 400)
                    self.assertEqual(set(respuesta.json()), {"username"})

    def test_un_usuario_muy_largo_o_un_numero_responde_401_y_tiene_limite(self):
        for ruta in self.RUTAS:
            for nombre in ("a" * 151, "ñ" * 100_000, 12345, 1.5):
                with self.subTest(ruta=ruta, nombre=str(nombre)[:10]):
                    self.agotar(ruta, username=nombre)
                    self.assertEqual(self.intentar(ruta, username=nombre).status_code, 429)

    def test_un_cuerpo_que_no_es_un_objeto_responde_400(self):
        for ruta in self.RUTAS:
            for cuerpo in ("[]", '["gerente"]', '"gerente"', "5", "null", "{mal", ""):
                with self.subTest(ruta=ruta, cuerpo=cuerpo):
                    respuesta = self.client.post(
                        reverse(ruta), cuerpo, content_type="application/json"
                    )
                    self.assertEqual(respuesta.status_code, 400)

    def test_el_inicio_de_sesion_de_la_web_no_tiene_este_limite(self):
        def entrar(clave):
            return self.client.post(reverse("login"), {"username": "gerente", "password": clave})

        for _ in range(6):
            self.assertEqual(entrar("incorrecta").status_code, 200)
        # Los fallos de la web no gastan los intentos de la API, ni al revés.
        self.agotar()
        self.assertEqual(self.intentar().status_code, 429)
        self.assertEqual(entrar(CLAVE).status_code, 302)


# HU-19 (TI-19.1): empresas, datos y proyección.


class _BaseConsultaTests(TestCase):
    """Datos compartidos por las pruebas de consulta de HU-19 (TI-19.1 y TI-19.2).

    Son los Casos 1 y 2 del PLAN (sección 6), cargados con los servicios de la
    web y recién proyectados. Cada prueba puede cambiarlos: Django los restaura
    al terminar.

    | Atributo | Contenido |
    |---|---|
    | caso_1 | Mensual, Damas / Caballeros / Niños, participación manual, 5 periodos, |
    |        | descuentos en X = 7 y 8, contado 60 %, 3 periodos proyectados |
    | caso_2 | Trimestral, Bebidas (Jugo y Agua) y Snacks, participación calculada, |
    |        | 6 periodos, descuento en X = 8, contado 70 %, 4 periodos proyectados |
    | sin_proyeccion | Empresa recién creada: sin historial ni proyección |
    | ajena | Empresa que el usuario no tiene asignada (para el 403) |
    | claves_1, claves_2 | {nombre de la línea: (categoria_id, producto_id)}, para |
    |        | los servicios que reciben líneas: guardar_precios(presupuesto, {clave: None}) |
    | usuario | Gerente "gerente", con caso_1, caso_2 y sin_proyeccion |

    Métodos: pedir(ruta, empresa, usuario) hace un GET con token,
    comprobar_acceso(ruta) comprueba 401, 403 y 404 de una ruta de empresa, y
    comprobar_sin_proyeccion(ruta), el 404 de una empresa sin proyección.
    """

    @classmethod
    def setUpTestData(cls):
        cls.caso_1, cls.claves_1 = cls.crear_caso(
            "Calzados Andinos", "pares", TipoPeriodo.MENSUAL,
            categorias={"Damas": [], "Caballeros": [], "Niños": []},
            etiquetas=["Enero", "Febrero", "Marzo", "Abril", "Mayo"],
            ventas={
                "Damas": [383, 414, 441, 486, 527],
                "Caballeros": [298, 322, 343, 378, 410],
                "Niños": [169, 184, 196, 216, 233],
            },
            precios={"Damas": "38.00", "Caballeros": "45.00", "Niños": "28.00"},
            participacion={"Damas": "0.45", "Caballeros": "0.35", "Niños": "0.20"},
            descuentos={("Damas", 7): "5", ("Caballeros", 8): "4", ("Niños", 8): "3"},
            contado="60.00",
        )
        cls.caso_2, cls.claves_2 = cls.crear_caso(
            "Distribuidora", "unidades", TipoPeriodo.TRIMESTRAL,
            categorias={"Bebidas": ["Jugo", "Agua"], "Snacks": []},
            etiquetas=["T1", "T2", "T3", "T4", "T5", "T6"],
            ventas={
                "Bebidas / Jugo": [84, 92, 91, 102, 108, 112],
                "Bebidas / Agua": [42, 46, 46, 51, 54, 57],
                "Snacks": [84, 92, 91, 102, 108, 112],
            },
            precios={"Bebidas / Jugo": "1.25", "Bebidas / Agua": "0.80", "Snacks": "2.10"},
            descuentos={("Snacks", 8): "10"},
            contado="70.00",
        )
        cls.sin_proyeccion = crear_empresa("Empresa nueva", "unidades", TipoPeriodo.MENSUAL)
        cls.ajena = crear_empresa("Empresa ajena", "unidades", TipoPeriodo.MENSUAL)

        cls.usuario = crear_usuario()
        for empresa in (cls.caso_1, cls.caso_2, cls.sin_proyeccion):
            asignar_empresa(cls.usuario, empresa)
        cls.proyectar_empresa(cls.caso_1, 3)
        cls.proyectar_empresa(cls.caso_2, 4)

    @staticmethod
    def crear_caso(nombre, unidad, tipo_periodo, categorias, etiquetas, ventas, precios,
                   descuentos, contado, participacion=None):
        """Crea la empresa sin proyectar. Devuelve (empresa, claves de sus líneas)."""
        empresa = crear_empresa(nombre, unidad, tipo_periodo)
        presupuesto = presupuesto_principal(empresa)
        claves = {}
        for nombre_categoria, productos in categorias.items():
            categoria = crear_categoria(empresa, nombre_categoria)
            if not productos:
                claves[nombre_categoria] = (categoria.id, None)
            for nombre_producto in productos:
                producto = crear_producto(categoria, nombre_producto)
                claves[f"{nombre_categoria} / {nombre_producto}"] = (categoria.id, producto.id)

        for posicion, etiqueta in enumerate(etiquetas):
            agregar_periodo(
                presupuesto, etiqueta,
                {claves[linea]: serie[posicion] for linea, serie in ventas.items()},
            )
        guardar_precios(presupuesto, {claves[x]: Decimal(v) for x, v in precios.items()})
        guardar_descuentos(
            presupuesto,
            {(*claves[x], numero): Decimal(v) for (x, numero), v in descuentos.items()},
        )
        if participacion:
            guardar_participacion_manual(
                presupuesto, {claves[x]: Decimal(v) for x, v in participacion.items()}
            )
        guardar_porcentaje_contado(presupuesto, Decimal(contado))
        return empresa, claves

    @staticmethod
    def proyectar_empresa(empresa, horizonte):
        """Proyecta como la web, con el historial actual, y devuelve la proyección guardada."""
        presupuesto = presupuesto_principal(empresa)
        historial = obtener_historial(presupuesto)
        y = serie_total(historial["lineas"])
        recta = calcular_recta(y)
        resultado_r2 = calcular_r2(y, recta.a, recta.b)
        valores = proyectar(recta.a, recta.b, recta.n, horizonte, historial["etiquetas"])
        return guardar_proyeccion(presupuesto, recta, resultado_r2, valores, None)

    def situaciones_r2(self):
        """Pasa el Caso 1 por las tres situaciones del R² y da lo que toca en cada una.

        Con el R² guardado; con una proyección anterior a HU-11, que no lo tiene;
        y con todas las ventas iguales (CP-14).
        """
        yield {"r2": "0.990712", "confiabilidad": "ALTA"}
        presupuesto = presupuesto_principal(self.caso_1)
        presupuesto.proyecciones.update(r2=None, confiabilidad="NO_APLICA")
        yield {"r2": None, "confiabilidad": None}
        VentaHistorica.objects.filter(periodo__presupuesto=presupuesto).update(unidades=100)
        self.proyectar_empresa(self.caso_1, 3)
        yield {"r2": None, "confiabilidad": "NO_APLICA"}

    def pedir(self, ruta, empresa=None, usuario=None):
        """GET con token. empresa: una Empresa, un id, o None si la ruta no lleva empresa."""
        argumentos = [] if empresa is None else [getattr(empresa, "pk", empresa)]
        access = AccessToken.for_user(usuario or self.usuario)
        return self.client.get(
            reverse(ruta, args=argumentos), headers={"Authorization": f"Bearer {access}"}
        )

    def comprobar_acceso(self, ruta):
        sin_token = self.client.get(reverse(ruta, args=[self.caso_1.pk]))
        self.assertEqual(sin_token.status_code, 401)
        self.assertEqual(self.pedir(ruta, self.ajena).status_code, 403)
        inexistente = self.pedir(ruta, self.ajena.pk + 1000)
        self.assertEqual(inexistente.status_code, 404)
        self.assertEqual(inexistente.json(), {"detail": "La empresa no existe."})

    def comprobar_sin_proyeccion(self, ruta):
        respuesta = self.pedir(ruta, self.sin_proyeccion)
        self.assertEqual(respuesta.status_code, 404)
        self.assertEqual(
            respuesta.json(), {"detail": "Esta empresa todavía no tiene una proyección."}
        )


class ListaEmpresasTests(_BaseConsultaTests):
    """GET /api/empresas/ (criterio 1)."""

    def test_empresas_asignadas_por_nombre(self):
        self.assertEqual(reverse("api_empresas"), "/api/empresas/")
        respuesta = self.pedir("api_empresas")
        self.assertEqual(respuesta.status_code, 200)
        self.assertEqual(respuesta.json(), [
            {"id": self.caso_1.pk, "nombre": "Calzados Andinos", "unidad_medida": "pares",
             "moneda": "USD", "tipo_periodo": "MENSUAL", "tiene_proyeccion": True},
            {"id": self.caso_2.pk, "nombre": "Distribuidora", "unidad_medida": "unidades",
             "moneda": "USD", "tipo_periodo": "TRIMESTRAL", "tiene_proyeccion": True},
            {"id": self.sin_proyeccion.pk, "nombre": "Empresa nueva", "unidad_medida": "unidades",
             "moneda": "USD", "tipo_periodo": "MENSUAL", "tiene_proyeccion": False},
        ])

    def test_solo_cuenta_la_proyeccion_vigente_del_presupuesto_principal(self):
        presupuesto_principal(self.caso_1).proyecciones.update(vigente=False)
        presupuesto = presupuesto_principal(self.caso_2)
        presupuesto.nombre = "Alternativo"
        presupuesto.save()
        datos = self.pedir("api_empresas").json()
        self.assertEqual([empresa["tiene_proyeccion"] for empresa in datos], [False] * 3)

    def test_superadministrador_ve_todas_y_usuario_sin_empresas_ninguna(self):
        admin = crear_usuario("admin", Rol.SUPERADMIN)
        self.assertEqual(len(self.pedir("api_empresas", usuario=admin).json()), 4)
        nuevo = crear_usuario("nuevo", Rol.CONTADOR)
        respuesta = self.pedir("api_empresas", usuario=nuevo)
        self.assertEqual((respuesta.status_code, respuesta.json()), (200, []))

    def test_las_consultas_no_crecen_con_las_empresas(self):
        with CaptureQueriesContext(connection) as antes:
            self.pedir("api_empresas")
        for numero in range(3):
            asignar_empresa(
                self.usuario, crear_empresa(f"Otra {numero}", "unidades", TipoPeriodo.MENSUAL)
            )
        with self.assertNumQueries(len(antes)):
            self.assertEqual(len(self.pedir("api_empresas").json()), 6)

    def test_sin_token_responde_401(self):
        self.assertEqual(self.client.get(reverse("api_empresas")).status_code, 401)


class DatosEmpresaTests(_BaseConsultaTests):
    """GET /api/empresas/<id>/datos/ (criterio 1)."""

    def test_caso_1(self):
        self.assertEqual(reverse("api_datos", args=[1]), "/api/empresas/1/datos/")
        respuesta = self.pedir("api_datos", self.caso_1)
        self.assertEqual(respuesta.status_code, 200)
        datos = respuesta.json()
        self.assertEqual(set(datos), {"empresa", "categorias", "historial"})
        self.assertEqual(datos["empresa"], {
            "id": self.caso_1.pk, "nombre": "Calzados Andinos", "unidad_medida": "pares",
            "moneda": "USD", "tipo_periodo": "MENSUAL",
        })
        damas, _ = self.claves_1["Damas"]
        self.assertEqual(
            datos["categorias"][0],
            {"id": damas, "nombre": "Damas", "precio": "38.00", "productos": []},
        )
        self.assertEqual(
            [(categoria["nombre"], categoria["precio"]) for categoria in datos["categorias"]],
            [("Damas", "38.00"), ("Caballeros", "45.00"), ("Niños", "28.00")],
        )
        self.assertEqual(
            [(p["numero"], p["etiqueta"], p["total_unidades"]) for p in datos["historial"]],
            [(1, "Enero", 850), (2, "Febrero", 920), (3, "Marzo", 980), (4, "Abril", 1080),
             (5, "Mayo", 1170)],
        )
        self.assertEqual(
            datos["historial"][0]["lineas"][0],
            {"categoria_id": damas, "producto_id": None, "nombre": "Damas", "unidades": 383},
        )

    def test_caso_2_los_precios_van_en_los_productos(self):
        datos = self.pedir("api_datos", self.caso_2).json()
        bebidas, jugo = self.claves_2["Bebidas / Jugo"]
        _, agua = self.claves_2["Bebidas / Agua"]
        snacks, _ = self.claves_2["Snacks"]
        self.assertEqual(datos["categorias"], [
            {"id": bebidas, "nombre": "Bebidas", "precio": None, "productos": [
                {"id": jugo, "nombre": "Jugo", "precio": "1.25"},
                {"id": agua, "nombre": "Agua", "precio": "0.80"},
            ]},
            {"id": snacks, "nombre": "Snacks", "precio": "2.10", "productos": []},
        ])
        self.assertEqual(datos["historial"][0], {
            "numero": 1, "etiqueta": "T1", "total_unidades": 210,
            "lineas": [
                {"categoria_id": bebidas, "producto_id": jugo, "nombre": "Bebidas / Jugo",
                 "unidades": 84},
                {"categoria_id": bebidas, "producto_id": agua, "nombre": "Bebidas / Agua",
                 "unidades": 42},
                {"categoria_id": snacks, "producto_id": None, "nombre": "Snacks", "unidades": 84},
            ],
        })

    def test_lo_que_falta_va_en_null(self):
        clave = self.claves_1["Niños"]
        guardar_precios(presupuesto_principal(self.caso_1), {clave: None})
        VentaHistorica.objects.filter(categoria_id=clave[0], periodo__numero=1).delete()
        datos = self.pedir("api_datos", self.caso_1).json()
        self.assertIsNone(datos["categorias"][2]["precio"])
        self.assertIsNone(datos["historial"][0]["lineas"][2]["unidades"])
        self.assertEqual(datos["historial"][0]["total_unidades"], 383 + 298)

    def test_empresa_sin_proyeccion_ni_historial(self):
        respuesta = self.pedir("api_datos", self.sin_proyeccion)
        self.assertEqual(respuesta.status_code, 200)
        self.assertEqual(respuesta.json()["categorias"], [])
        self.assertEqual(respuesta.json()["historial"], [])

    def test_empresa_sin_presupuesto_principal(self):
        empresa = Empresa.objects.create(nombre="Creada en el admin")
        crear_categoria(empresa, "General")
        asignar_empresa(self.usuario, empresa)
        respuesta = self.pedir("api_datos", empresa)
        self.assertEqual(respuesta.status_code, 200)
        self.assertIsNone(respuesta.json()["categorias"][0]["precio"])
        self.assertEqual(respuesta.json()["historial"], [])

    def test_acceso(self):
        self.comprobar_acceso("api_datos")


class ProyeccionEmpresaTests(_BaseConsultaTests):
    """GET /api/empresas/<id>/proyeccion/ (criterios 1 y 2; CP-01 a CP-03, CP-14, CP-31 y CP-35)."""

    def test_caso_1(self):
        self.assertEqual(reverse("api_proyeccion", args=[1]), "/api/empresas/1/proyeccion/")
        respuesta = self.pedir("api_proyeccion", self.caso_1)
        self.assertEqual(respuesta.status_code, 200)
        datos = respuesta.json()
        fecha = parse_datetime(datos.pop("fecha_calculo"))
        self.assertEqual(
            fecha, presupuesto_principal(self.caso_1).proyecciones.get(vigente=True).fecha_calculo
        )
        self.assertEqual(datos, {
            "empresa_id": self.caso_1.pk,
            "n": 5,
            "suma_x": "15.000000",
            "suma_y": "5000.000000",
            "suma_x2": "55.000000",
            "suma_xy": "15800.000000",
            "a": "760.00000000",
            "b": "80.00000000",
            "ecuacion": "Y = 760,0000 + 80,0000X",
            "r2": "0.990712",
            "confiabilidad": "ALTA",
            "pendiente_recalculo": False,
            "horizonte": 3,
            "periodos": [
                {"numero": 6, "etiqueta": "Junio", "unidades": 1240},
                {"numero": 7, "etiqueta": "Julio", "unidades": 1320},
                {"numero": 8, "etiqueta": "Agosto", "unidades": 1400},
            ],
            "total_unidades": 3960,
            "tendencia": [
                {"numero": 1, "etiqueta": "Enero", "unidades": 850, "tendencia": 840},
                {"numero": 2, "etiqueta": "Febrero", "unidades": 920, "tendencia": 920},
                {"numero": 3, "etiqueta": "Marzo", "unidades": 980, "tendencia": 1000},
                {"numero": 4, "etiqueta": "Abril", "unidades": 1080, "tendencia": 1080},
                {"numero": 5, "etiqueta": "Mayo", "unidades": 1170, "tendencia": 1160},
            ],
        })

    def test_caso_2(self):
        datos = self.pedir("api_proyeccion", self.caso_2).json()
        self.assertEqual(
            [datos[campo] for campo in ("n", "suma_x", "suma_y", "suma_x2", "suma_xy")],
            [6, "21.000000", "1474.000000", "91.000000", "5410.000000"],
        )
        self.assertEqual((datos["a"], datos["b"]), ("195.46666667", "14.34285714"))
        self.assertEqual(datos["ecuacion"], "Y = 195,4667 + 14,3429X")
        self.assertEqual(
            [(p["etiqueta"], p["unidades"]) for p in datos["periodos"]],
            [("T7", 296), ("T8", 310), ("T9", 325), ("T10", 339)],
        )
        self.assertEqual((datos["horizonte"], datos["total_unidades"]), (4, 1270))
        self.assertEqual((datos["r2"], datos["confiabilidad"]), ("0.958142", "ALTA"))
        self.assertEqual(
            [periodo["tendencia"] for periodo in datos["tendencia"]],
            [210, 224, 238, 253, 267, 282],
        )

    def test_los_trimestres_con_anio_siguen_en_el_anio_siguiente(self):
        """F-A25: después de T4 2025, T1 2026. Las unidades no cambian."""
        periodos = presupuesto_principal(self.caso_2).periodos_historicos
        nombres = ("T3 2024", "T4 2024", "T1 2025", "T2 2025", "T3 2025", "T4 2025")
        for numero, nombre in enumerate(nombres, start=1):
            periodos.filter(numero=numero).update(etiqueta=nombre)
        self.proyectar_empresa(self.caso_2, 4)
        datos = self.pedir("api_proyeccion", self.caso_2).json()
        self.assertEqual(
            [(p["etiqueta"], p["unidades"]) for p in datos["periodos"]],
            [("T1 2026", 296), ("T2 2026", 310), ("T3 2026", 325), ("T4 2026", 339)],
        )

    def test_r2_y_confiabilidad_segun_lo_guardado(self):
        for esperado in self.situaciones_r2():
            with self.subTest(esperado=esperado):
                datos = self.pedir("api_proyeccion", self.caso_1).json()
                self.assertEqual({campo: datos[campo] for campo in esperado}, esperado)

    def test_la_tendencia_lleva_las_ventas_de_hoy_como_datos(self):
        """Editar una venta cambia las unidades, no lo que marca la recta guardada."""
        ventas = VentaHistorica.objects.filter(periodo__numero=1)
        for empresa, marca in ((self.caso_1, 840), (self.caso_2, 210)):
            with self.subTest(empresa=empresa.nombre):
                ventas.filter(periodo__presupuesto__empresa=empresa).update(unidades=5)
                historial = self.pedir("api_datos", empresa).json()["historial"]
                tendencia = self.pedir("api_proyeccion", empresa).json()["tendencia"]
                self.assertEqual(
                    [(p["numero"], p["etiqueta"], p["unidades"]) for p in tendencia],
                    [(p["numero"], p["etiqueta"], p["total_unidades"]) for p in historial],
                )
                self.assertEqual((tendencia[0]["unidades"], tendencia[0]["tendencia"]), (15, marca))

    def test_la_ecuacion_es_la_de_la_web(self):
        contador = crear_usuario("contador", Rol.CONTADOR)
        self.client.force_login(contador)
        for empresa in (self.caso_1, self.caso_2):
            with self.subTest(empresa=empresa.nombre):
                asignar_empresa(contador, empresa)
                pantalla = self.client.get(reverse("proyeccion"), {"empresa": empresa.pk})
                self.assertContains(
                    pantalla, self.pedir("api_proyeccion", empresa).json()["ecuacion"]
                )

    def test_entrega_la_proyeccion_vigente(self):
        self.proyectar_empresa(self.caso_1, 1)
        datos = self.pedir("api_proyeccion", self.caso_1).json()
        self.assertEqual((datos["horizonte"], datos["total_unidades"]), (1, 1240))

    def test_acceso_y_sin_proyeccion(self):
        self.comprobar_acceso("api_proyeccion")
        self.comprobar_sin_proyeccion("api_proyeccion")

    def test_sin_presupuesto_principal_responde_404(self):
        empresa = Empresa.objects.create(nombre="Creada en el admin")
        asignar_empresa(self.usuario, empresa)
        self.assertEqual(self.pedir("api_proyeccion", empresa).status_code, 404)


# HU-19 (TI-19.2): presupuesto y resumen.

UNIDADES_Y_MONTOS = ("unidades", *MONTOS_PERIODO)


def a_numero(texto):
    """Pasa un valor como lo muestra la web ("152 262,00") al de la API ("152262.00")."""
    return str(texto).replace(" ", "").replace(",", ".")


class _BasePresupuestoTests(_BaseConsultaTests):
    """Lo que comparten las pruebas de presupuesto/ y resumen/. Cada clase pone su ruta."""

    ruta = None
    SIN_ACTUALIZAR = (
        "Esta proyección no tiene todos sus montos calculados. Proyecta otra vez para verlos."
    )

    @classmethod
    def setUpTestData(cls):
        super().setUpTestData()
        cls.contador = crear_usuario("contador", Rol.CONTADOR)
        for empresa in (cls.caso_1, cls.caso_2):
            asignar_empresa(cls.contador, empresa)

    def consultar(self, empresa):
        respuesta = self.pedir(self.ruta, empresa)
        self.assertEqual(respuesta.status_code, 200)
        return respuesta.json()

    def ver_pantalla(self, nombre, empresa):
        """Una pantalla de la web, vista por el contador de la empresa."""
        self.client.force_login(self.contador)
        respuesta = self.client.get(reverse(nombre), {"empresa": empresa.pk})
        self.assertEqual(respuesta.status_code, 200)
        return respuesta

    def comprobar_fecha(self, datos, empresa):
        """Saca fecha_calculo de datos y comprueba que es la de la proyección vigente."""
        vigente = presupuesto_principal(empresa).proyecciones.get(vigente=True)
        self.assertEqual(parse_datetime(datos.pop("fecha_calculo")), vigente.fecha_calculo)

    def faltantes(self):
        """Quita datos del Caso 1, uno por uno, y da el mensaje que toca en cada paso.

        Va del último dato que se revisa al primero. Como gana el primero que
        falta, cada mensaje reemplaza al anterior.
        """
        presupuesto = presupuesto_principal(self.caso_1)
        guardar_porcentaje_contado(presupuesto, None)
        yield "Falta registrar el porcentaje de contado."
        vigente = presupuesto.proyecciones.get(vigente=True)
        vigente.detalles.update(**dict.fromkeys(MONTOS_PERIODO))
        yield self.SIN_ACTUALIZAR
        guardar_precios(presupuesto, {self.claves_1["Niños"]: None})
        yield "Falta el precio de Niños."
        crear_categoria(self.caso_1, "Gorras")
        self.proyectar_empresa(self.caso_1, 3)
        yield "Falta el porcentaje manual de «Gorras»."

    def comprobar_sin_disponibilidad(self):
        """HU-28: la disponibilidad se ve solo en la web; la respuesta no cambia."""
        antes = self.consultar(self.caso_1)
        guardar_disponibilidad(presupuesto_principal(self.caso_1), {6: 1300, 7: 1300, 8: 1300})
        self.assertEqual(self.consultar(self.caso_1), antes)
        self.assertNotIn("disponibilidad", str(antes))


class PresupuestoEmpresaTests(_BasePresupuestoTests):
    """GET /api/empresas/<id>/presupuesto/ (criterios 1 y 2; CP-09, CP-11, CP-12 y CP-20)."""

    ruta = "api_presupuesto"
    LINEAS_1 = [[558, 434, 248], [594, 462, 264], [630, 490, 280]]
    SIN_MONTOS_1 = [[1240, *[None] * 5], [1320, *[None] * 5], [1400, *[None] * 5]]

    def test_la_disponibilidad_no_sale(self):
        self.comprobar_sin_disponibilidad()

    def comprobar_periodos(self, datos, unidades, totales):
        """unidades: las de cada línea, por periodo. totales: unidades y montos del periodo."""
        periodos = datos["periodos"]
        self.assertEqual([[x["unidades"] for x in p["lineas"]] for p in periodos], unidades)
        self.assertEqual([[p["total"][c] for c in UNIDADES_Y_MONTOS] for p in periodos], totales)

    def test_caso_1(self):
        self.assertEqual(reverse("api_presupuesto", args=[1]), "/api/empresas/1/presupuesto/")
        datos = self.consultar(self.caso_1)
        self.comprobar_periodos(datos, self.LINEAS_1, [
            [1240, "47678.00", "0.00", "47678.00", "28606.80", "19071.20"],
            [1320, "50754.00", "1128.60", "49625.40", "29775.24", "19850.16"],
            [1400, "53830.00", "1117.20", "52712.80", "31627.68", "21085.12"],
        ])
        self.comprobar_fecha(datos, self.caso_1)
        periodos = datos.pop("periodos")
        self.assertEqual(datos, {
            "empresa_id": self.caso_1.pk,
            "pendiente_recalculo": False,
            "porcentaje_contado": "60.00",
            "lineas_sin_precio": [],
            "mensaje": None,
        })
        # Un periodo completo, campo por campo: X = 7, con descuento en Damas.
        damas, caballeros, ninos = (categoria for categoria, _ in self.claves_1.values())
        self.assertEqual(periodos[1], {
            "numero": 7,
            "etiqueta": "Julio",
            "lineas": [
                {"categoria_id": damas, "categoria": "Damas", "producto_id": None,
                 "producto": None, "participacion": "0.4500", "unidades": 594,
                 "ventas_brutas": "22572.00", "descuento": "1128.60",
                 "ventas_netas": "21443.40"},
                {"categoria_id": caballeros, "categoria": "Caballeros", "producto_id": None,
                 "producto": None, "participacion": "0.3500", "unidades": 462,
                 "ventas_brutas": "20790.00", "descuento": "0.00",
                 "ventas_netas": "20790.00"},
                {"categoria_id": ninos, "categoria": "Niños", "producto_id": None,
                 "producto": None, "participacion": "0.2000", "unidades": 264,
                 "ventas_brutas": "7392.00", "descuento": "0.00",
                 "ventas_netas": "7392.00"},
            ],
            "total": {"unidades": 1320, "ventas_brutas": "50754.00", "descuento": "1128.60",
                      "ventas_netas": "49625.40", "contado": "29775.24",
                      "credito": "19850.16"},
        })

    def test_caso_2_una_fila_por_producto(self):
        datos = self.consultar(self.caso_2)
        self.comprobar_periodos(
            datos,
            [[118, 60, 118], [124, 62, 124], [130, 65, 130], [136, 68, 135]],
            [
                [296, "443.30", "0.00", "443.30", "310.31", "132.99"],
                [310, "465.00", "26.04", "438.96", "307.27", "131.69"],
                [325, "487.50", "0.00", "487.50", "341.25", "146.25"],
                [339, "507.90", "0.00", "507.90", "355.53", "152.37"],
            ],
        )
        bebidas, jugo = self.claves_2["Bebidas / Jugo"]
        _, agua = self.claves_2["Bebidas / Agua"]
        snacks, _ = self.claves_2["Snacks"]
        campos = (
            "categoria_id", "categoria", "producto_id", "producto", "participacion", "descuento",
        )
        # La participación de un producto es dentro de su categoría.
        self.assertEqual(
            [tuple(linea[c] for c in campos) for linea in datos["periodos"][1]["lineas"]],
            [
                (bebidas, "Bebidas", jugo, "Jugo", "0.6655", "0.00"),
                (bebidas, "Bebidas", agua, "Agua", "0.3345", "0.00"),
                (snacks, "Snacks", None, None, "0.3996", "26.04"),
            ],
        )

    # Lo que falta

    def test_sin_un_precio_y_al_registrarlo_otra_vez(self):
        """CP-20: se ven las unidades, ningún monto y qué precio falta."""
        completo = self.consultar(self.caso_1)
        presupuesto = presupuesto_principal(self.caso_1)
        guardar_precios(presupuesto, {self.claves_1["Niños"]: None})
        datos = self.consultar(self.caso_1)
        self.assertEqual(datos["lineas_sin_precio"], ["Niños"])
        self.assertEqual(datos["mensaje"], "Falta el precio de Niños.")
        self.comprobar_periodos(datos, self.LINEAS_1, self.SIN_MONTOS_1)
        montos = {
            linea[campo]
            for periodo in datos["periodos"]
            for linea in periodo["lineas"]
            for campo in ("ventas_brutas", "descuento", "ventas_netas")
        }
        self.assertEqual(montos, {None})
        guardar_precios(presupuesto, {self.claves_1["Niños"]: Decimal("28")})
        self.assertEqual(self.consultar(self.caso_1), completo)

    def test_un_producto_sin_precio_se_nombra_con_su_categoria(self):
        sin_precio = {self.claves_2["Bebidas / Jugo"]: None, self.claves_2["Snacks"]: None}
        guardar_precios(presupuesto_principal(self.caso_2), sin_precio)
        datos = self.consultar(self.caso_2)
        self.assertEqual(datos["lineas_sin_precio"], ["Bebidas / Jugo", "Snacks"])
        self.assertEqual(datos["mensaje"], "Falta el precio de Bebidas / Jugo, Snacks.")

    def test_sin_porcentaje_de_contado(self):
        guardar_porcentaje_contado(presupuesto_principal(self.caso_1), None)
        datos = self.consultar(self.caso_1)
        self.assertIsNone(datos["porcentaje_contado"])
        self.assertEqual(datos["mensaje"], "Falta registrar el porcentaje de contado.")
        self.comprobar_periodos(datos, self.LINEAS_1, [
            [1240, "47678.00", "0.00", "47678.00", None, None],
            [1320, "50754.00", "1128.60", "49625.40", None, None],
            [1400, "53830.00", "1117.20", "52712.80", None, None],
        ])

    def test_cero_por_ciento_de_contado_es_un_dato(self):
        guardar_porcentaje_contado(presupuesto_principal(self.caso_1), Decimal("0"))
        datos = self.consultar(self.caso_1)
        self.assertEqual((datos["porcentaje_contado"], datos["mensaje"]), ("0.00", None))
        total = datos["periodos"][0]["total"]
        self.assertEqual((total["contado"], total["credito"]), ("0.00", "47678.00"))

    def test_sin_reparto(self):
        """Una categoría nueva no cuenta hasta proyectar; después falta su porcentaje.

        Mientras tanto solo cambia la marca pendiente_recalculo (HU-31).
        """
        completo = self.consultar(self.caso_1)
        crear_categoria(self.caso_1, "Gorras")
        self.assertEqual(self.consultar(self.caso_1), {**completo, "pendiente_recalculo": True})
        self.proyectar_empresa(self.caso_1, 3)
        datos = self.consultar(self.caso_1)
        self.assertEqual(datos["lineas_sin_precio"], [])
        self.assertEqual(datos["mensaje"], "Falta el porcentaje manual de «Gorras».")
        self.comprobar_periodos(datos, [[], [], []], self.SIN_MONTOS_1)

    def test_proyeccion_anterior_a_los_montos(self):
        proyeccion = presupuesto_principal(self.caso_1).proyecciones.get(vigente=True)
        proyeccion.detalles.update(**dict.fromkeys(MONTOS_PERIODO))
        datos = self.consultar(self.caso_1)
        self.assertEqual(datos["mensaje"], self.SIN_ACTUALIZAR)
        self.comprobar_periodos(datos, self.LINEAS_1, self.SIN_MONTOS_1)
        # Hacer lo que dice el mensaje los calcula.
        self.proyectar_empresa(self.caso_1, 3)
        self.assertIsNone(self.consultar(self.caso_1)["mensaje"])

    # Criterio 2

    def test_coincide_con_las_pantallas_de_la_web(self):
        for empresa in (self.caso_1, self.caso_2):
            periodos = self.consultar(empresa)["periodos"]
            proyeccion = self.ver_pantalla("proyeccion_unidades", empresa).context

            def comparar(monto):
                """Las filas de la pestaña "Comparar" de "Descuentos", sin su columna del total."""
                datos = {"empresa": empresa.pk, "vista": "comparar", "monto": monto}
                contexto = self.client.get(reverse("descuentos"), datos).context
                return [
                    {**fila, "montos": fila["montos"][:-1]}
                    for grupo in contexto["grupos"] for fila in (grupo["productos"] or [grupo])
                ]

            for campo, filas in (
                ("unidades", proyeccion["distribucion"]),
                ("ventas_brutas", proyeccion["ventas_brutas"]),
                ("descuento", comparar("descuento")),
                ("ventas_netas", comparar("netas")),
            ):
                # La web agrega el subtotal de las categorías con productos; la API no.
                filas = [
                    fila for fila in filas
                    if fila["es_producto"] or not fila["categoria"].productos.exists()
                ]
                with self.subTest(empresa=empresa.nombre, campo=campo):
                    self.assertEqual(
                        [[str(linea[campo]) for linea in lineas]
                         for lineas in zip(*(periodo["lineas"] for periodo in periodos))],
                        [[a_numero(valor) for valor in fila.get("montos") or fila["unidades"]]
                         for fila in filas],
                    )

    def test_las_consultas_no_crecen_con_los_periodos(self):
        with CaptureQueriesContext(connection) as antes:
            self.consultar(self.caso_1)
        self.proyectar_empresa(self.caso_1, 12)
        with self.assertNumQueries(len(antes)):
            self.assertEqual(len(self.consultar(self.caso_1)["periodos"]), 12)

    def test_acceso_y_sin_proyeccion(self):
        self.comprobar_acceso(self.ruta)
        self.comprobar_sin_proyeccion(self.ruta)


class ResumenEmpresaTests(_BasePresupuestoTests):
    """GET /api/empresas/<id>/resumen/ (criterios 1 y 2; CP-11, CP-12 y CP-20)."""

    ruta = "api_resumen"

    def test_la_disponibilidad_no_sale(self):
        self.comprobar_sin_disponibilidad()

    def test_caso_1(self):
        self.assertEqual(reverse("api_resumen", args=[1]), "/api/empresas/1/resumen/")
        datos = self.consultar(self.caso_1)
        self.comprobar_fecha(datos, self.caso_1)
        self.assertEqual(datos, {
            "empresa_id": self.caso_1.pk,
            "ecuacion": "Y = 760,0000 + 80,0000X",
            "r2": "0.990712",
            "confiabilidad": "ALTA",
            "pendiente_recalculo": False,
            "lineas_sin_precio": [],
            "mensaje": None,
            "periodos": [
                {"numero": 6, "etiqueta": "Junio", "unidades": 1240,
                 "ventas_brutas": "47678.00", "descuento": "0.00", "ventas_netas": "47678.00",
                 "contado": "28606.80", "credito": "19071.20"},
                {"numero": 7, "etiqueta": "Julio", "unidades": 1320,
                 "ventas_brutas": "50754.00", "descuento": "1128.60", "ventas_netas": "49625.40",
                 "contado": "29775.24", "credito": "19850.16"},
                {"numero": 8, "etiqueta": "Agosto", "unidades": 1400,
                 "ventas_brutas": "53830.00", "descuento": "1117.20", "ventas_netas": "52712.80",
                 "contado": "31627.68", "credito": "21085.12"},
            ],
            "totales": {
                "unidades": 3960, "ventas_brutas": "152262.00", "descuento": "2245.80",
                "ventas_netas": "150016.20", "contado": "90009.72", "credito": "60006.48",
            },
            "indicadores": {
                "precio_promedio": "38.45", "crecimiento_ventas_netas": "10.56",
                "porcentaje_descuento": "1.47", "categoria_lider": "Damas",
            },
            "cuadre": {"unidades": True, "descuentos": True, "contado_credito": True},
        })

    def test_caso_2(self):
        datos = self.consultar(self.caso_2)
        self.assertEqual(datos["ecuacion"], "Y = 195,4667 + 14,3429X")
        self.assertEqual(datos["totales"], {
            "unidades": 1270, "ventas_brutas": "1903.70", "descuento": "26.04",
            "ventas_netas": "1877.66", "contado": "1314.36", "credito": "563.30",
        })
        self.assertEqual(datos["indicadores"], {
            "precio_promedio": "1.50", "crecimiento_ventas_netas": "14.57",
            "porcentaje_descuento": "1.37", "categoria_lider": "Snacks",
        })
        self.assertEqual(set(datos["cuadre"].values()), {True})

    def test_horizonte_de_un_periodo_no_tiene_crecimiento(self):
        self.proyectar_empresa(self.caso_1, 1)
        datos = self.consultar(self.caso_1)
        self.assertIsNone(datos["mensaje"])
        self.assertEqual(datos["indicadores"], {
            "precio_promedio": "38.45", "crecimiento_ventas_netas": None,
            "porcentaje_descuento": "0.00", "categoria_lider": "Damas",
        })

    def test_un_total_puede_pasar_los_digitos_del_modelo(self):
        """Cada monto guardado llega a 14 dígitos; la suma de los periodos puede tener más."""
        vigente = presupuesto_principal(self.caso_1).proyecciones.get(vigente=True)
        vigente.detalles.update(ventas_brutas=Decimal("999999999999.99"))
        totales = self.consultar(self.caso_1)["totales"]
        self.assertEqual(totales["ventas_brutas"], "2999999999999.97")

    # Lo que falta

    def test_sin_porcentaje_de_contado_se_ve_lo_demas(self):
        guardar_porcentaje_contado(presupuesto_principal(self.caso_1), None)
        datos = self.consultar(self.caso_1)
        self.assertEqual(datos["mensaje"], "Falta registrar el porcentaje de contado.")
        self.assertEqual(datos["totales"], {
            "unidades": 3960, "ventas_brutas": "152262.00", "descuento": "2245.80",
            "ventas_netas": "150016.20", "contado": None, "credito": None,
        })
        self.assertNotIn(None, datos["indicadores"].values())
        self.assertEqual(
            datos["cuadre"], {"unidades": True, "descuentos": True, "contado_credito": None}
        )

    def test_sin_montos_no_hay_indicadores_ni_controles(self):
        """CP-20 y los otros dos casos sin montos: quedan la ecuación y las unidades."""
        pasos = self.faltantes()
        next(pasos)  # Sin el % de contado todavía hay montos: es la prueba anterior.
        for mensaje in pasos:
            with self.subTest(mensaje=mensaje):
                datos = self.consultar(self.caso_1)
                self.assertEqual(datos["mensaje"], mensaje)
                self.assertEqual(datos["ecuacion"], "Y = 760,0000 + 80,0000X")
                self.assertEqual([p["unidades"] for p in datos["periodos"]], [1240, 1320, 1400])
                montos = {p[campo] for p in datos["periodos"] for campo in MONTOS_PERIODO}
                self.assertEqual(montos, {None})
                self.assertEqual(
                    datos["totales"], {"unidades": 3960, **dict.fromkeys(MONTOS_PERIODO)}
                )
                self.assertEqual(set(datos["indicadores"].values()), {None})
                self.assertEqual(set(datos["cuadre"].values()), {None})
                # Los dos endpoints dicen lo mismo.
                presupuesto = self.pedir("api_presupuesto", self.caso_1).json()
                for campo in ("mensaje", "lineas_sin_precio"):
                    self.assertEqual(datos[campo], presupuesto[campo])

    # Criterio 2

    def test_coincide_con_la_pantalla_del_resumen(self):
        for empresa in (self.caso_1, self.caso_2):
            with self.subTest(empresa=empresa.nombre):
                datos = self.consultar(empresa)
                pantalla = self.ver_pantalla("resumen", empresa).context
                self.assertEqual(datos["ecuacion"], pantalla["ecuacion"])
                self.assertEqual(
                    [[str(periodo[campo]) for campo in UNIDADES_Y_MONTOS]
                     for periodo in datos["periodos"]],
                    [[a_numero(valor) for valor in (fila["unidades"], *fila["montos"])]
                     for fila in pantalla["filas"]],
                )
                self.assertEqual(
                    [str(datos["totales"][campo]) for campo in UNIDADES_Y_MONTOS],
                    [a_numero(valor)
                     for valor in (pantalla["total_unidades"], *pantalla["total_montos"])],
                )
                self.assertEqual(
                    [datos["indicadores"][campo] for campo in (
                        "precio_promedio", "crecimiento_ventas_netas", "porcentaje_descuento",
                        "categoria_lider",
                    )],
                    [a_numero(indicador["valor"]).removesuffix("USD").removesuffix("%")
                     for indicador in pantalla["indicadores"]],
                )
                self.assertEqual(
                    [datos["cuadre"][c] for c in ("unidades", "descuentos", "contado_credito")],
                    [control["cumple"] for control in pantalla["controles"]],
                )

    def test_el_mismo_r2_y_nivel_que_las_dos_pantallas(self):
        """"Proyección" lo calcula en el momento; "Resumen" y la API leen el guardado."""
        for empresa in (self.caso_1, self.caso_2):
            datos = self.consultar(empresa)
            esperado = (texto_r2(Decimal(datos["r2"])), datos["confiabilidad"])
            for nombre in ("proyeccion", "resumen"):
                with self.subTest(empresa=empresa.nombre, pantalla=nombre):
                    seccion = self.ver_pantalla(nombre, empresa).context["confiabilidad"]
                    self.assertEqual((seccion["r2"], seccion["nivel"]), esperado)

    def test_r2_y_confiabilidad_son_los_de_proyeccion(self):
        for esperado in self.situaciones_r2():
            for ruta in (self.ruta, "api_proyeccion"):
                with self.subTest(esperado=esperado, ruta=ruta):
                    datos = self.pedir(ruta, self.caso_1).json()
                    self.assertEqual({campo: datos[campo] for campo in esperado}, esperado)

    def test_el_mensaje_es_el_de_la_pantalla(self):
        """La API y la plantilla tienen cada una su texto: si uno cambia, esta prueba falla."""
        for mensaje in self.faltantes():
            with self.subTest(mensaje=mensaje):
                self.assertEqual(self.consultar(self.caso_1)["mensaje"], mensaje)
                pantalla = self.ver_pantalla("resumen", self.caso_1)
                # Frase por frase: la pantalla intercala otra explicación.
                for frase in mensaje.split(". "):
                    self.assertContains(pantalla, frase)

    def test_acceso_y_sin_proyeccion(self):
        self.comprobar_acceso(self.ruta)
        self.comprobar_sin_proyeccion(self.ruta)


# HU-31 (TI-31.1): proyección pendiente de recalcular.


class PendienteRecalculoTests(_BaseConsultaTests):
    """pendiente_recalculo en proyeccion/, presupuesto/ y resumen/ (CP-27)."""

    RUTAS = ("api_proyeccion", "api_presupuesto", "api_resumen")

    def consultar(self):
        """Lo que responde cada ruta para el Caso 1."""
        return {ruta: self.pedir(ruta, self.caso_1).json() for ruta in self.RUTAS}

    def marcas(self):
        return [datos["pendiente_recalculo"] for datos in self.consultar().values()]

    def test_cp_27(self):
        antes = self.consultar()
        self.assertEqual(self.marcas(), [False] * 3)

        mayo = presupuesto_principal(self.caso_1).periodos_historicos.get(numero=5)
        ventas = {"Damas": 540, "Caballeros": 420, "Niños": 240}
        editar_periodo(
            mayo, mayo.etiqueta, {self.claves_1[linea]: v for linea, v in ventas.items()}
        )
        # Lo demás es el último resultado; tendencia lleva las ventas de hoy (HU-11).
        esperado = {ruta: {**datos, "pendiente_recalculo": True} for ruta, datos in antes.items()}
        *otros, ultimo = antes["api_proyeccion"]["tendencia"]
        esperado["api_proyeccion"]["tendencia"] = [*otros, {**ultimo, "unidades": 1200}]
        self.assertEqual(self.consultar(), esperado)

        self.proyectar_empresa(self.caso_1, 3)
        self.assertEqual(self.marcas(), [False] * 3)
        datos = self.consultar()["api_proyeccion"]
        self.assertEqual((datos["a"], datos["b"]), ("748.00000000", "86.00000000"))
        self.assertEqual([p["unidades"] for p in datos["periodos"]], [1264, 1350, 1436])
        self.assertEqual(datos["total_unidades"], 4050)

    def test_una_categoria_nueva_tambien_la_deja_pendiente(self):
        crear_categoria(self.caso_1, "Gorras")
        self.assertEqual(self.marcas(), [True] * 3)


# HU-19 (TI-19.3): página de documentación.


class DocumentacionTests(SimpleTestCase):
    """Criterio 3: los endpoints están documentados en una página navegable."""

    SESION = ["/api/sesion/", "/api/sesion/renovar/", "/api/sesion/clave/"]
    CONSULTA = [
        "/api/empresas/",
        "/api/empresas/{empresa_id}/datos/",
        "/api/empresas/{empresa_id}/proyeccion/",
        "/api/empresas/{empresa_id}/presupuesto/",
        "/api/empresas/{empresa_id}/resumen/",
    ]

    def esquema(self):
        respuesta = self.client.get(reverse("api_esquema"), {"format": "json"})
        self.assertEqual(respuesta.status_code, 200)
        return respuesta.json()

    def test_la_pagina_abre_sin_token_y_lee_el_esquema(self):
        self.assertEqual(reverse("api_docs"), "/api/docs/")
        self.assertEqual(reverse("api_esquema"), "/api/docs/esquema/")
        respuesta = self.client.get("/api/docs/")
        self.assertContains(respuesta, "API de Predicont")
        self.assertContains(respuesta, "/api/docs/esquema/")

    def test_documenta_los_ocho_endpoints_con_su_metodo_y_descripcion(self):
        rutas = self.esquema()["paths"]
        esperado = {ruta: ["post"] for ruta in self.SESION}
        esperado.update({ruta: ["get"] for ruta in self.CONSULTA})
        self.assertEqual({ruta: list(metodos) for ruta, metodos in rutas.items()}, esperado)
        for ruta, metodos in rutas.items():
            for operacion in metodos.values():
                with self.subTest(ruta=ruta):
                    self.assertTrue(operacion["description"])
                    self.assertIn("application/json", operacion["responses"]["200"]["content"])

    def test_los_tres_de_sesion_documentan_los_tokens_que_entregan(self):
        esquema = self.esquema()
        for ruta in self.SESION:
            with self.subTest(ruta=ruta):
                respuesta = esquema["paths"][ruta]["post"]["responses"]["200"]
                componente = respuesta["content"]["application/json"]["schema"]["$ref"].split("/")[-1]
                campos = esquema["components"]["schemas"][componente]["properties"]
                # Los writeOnly solo se envían: la página no los muestra en la respuesta.
                entrega = {nombre for nombre, campo in campos.items() if not campo.get("writeOnly")}
                self.assertEqual(entrega, {"access", "refresh"})

    def test_cambiar_la_contrasena_temporal_muestra_lo_que_recibe_y_no_pide_token(self):
        """HU-35 (TI-35.1)."""
        esquema = self.esquema()
        operacion = esquema["paths"]["/api/sesion/clave/"]["post"]
        componente = operacion["requestBody"]["content"]["application/json"]["schema"]["$ref"].split("/")[-1]
        campos = esquema["components"]["schemas"][componente]["properties"]
        recibe = {nombre for nombre, campo in campos.items() if not campo.get("readOnly")}
        self.assertEqual(recibe, {"username", "password", "nueva"})
        self.assertNotIn("security", operacion)

    def test_los_dos_con_limite_lo_dicen_en_su_descripcion(self):
        """IT-02 (TI-02.3)."""
        rutas = self.esquema()["paths"]
        for ruta in ("/api/sesion/", "/api/sesion/clave/"):
            with self.subTest(ruta=ruta):
                self.assertIn("429", rutas[ruta]["post"]["description"])

    def test_la_descripcion_general_nombra_lo_unico_que_se_puede_cambiar(self):
        descripcion = self.esquema()["info"]["description"]
        self.assertIn("/api/sesion/clave/", descripcion)
        self.assertNotIn("solo de lectura", descripcion)

    def test_pendiente_recalculo_es_true_o_false_y_dice_que_significa(self):
        """HU-31 (TI-31.1)."""
        esquema = self.esquema()
        for nombre in ("Proyeccion", "Presupuesto", "Resumen"):
            with self.subTest(respuesta=nombre):
                campo = esquema["components"]["schemas"][nombre]["properties"]["pendiente_recalculo"]
                self.assertEqual(campo["type"], "boolean")
                self.assertNotIn("nullable", campo)
                ruta = f"/api/empresas/{{empresa_id}}/{nombre.lower()}/"
                self.assertIn("pendiente_recalculo", esquema["paths"][ruta]["get"]["description"])

    def test_las_consultas_indican_que_piden_token(self):
        esquema = self.esquema()
        self.assertEqual(
            esquema["components"]["securitySchemes"]["jwtAuth"],
            {"type": "http", "scheme": "bearer", "bearerFormat": "JWT"},
        )
        for ruta in self.CONSULTA:
            with self.subTest(ruta=ruta):
                self.assertEqual(esquema["paths"][ruta]["get"]["security"], [{"jwtAuth": []}])

    def test_las_consultas_siguen_pidiendo_token(self):
        for ruta in self.CONSULTA:
            with self.subTest(ruta=ruta):
                respuesta = self.client.get(ruta.replace("{empresa_id}", "1"))
                self.assertEqual(respuesta.status_code, 401)
