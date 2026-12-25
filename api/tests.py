"""Pruebas de la API: sesión por token y permiso por empresa (HU-18), y consultas (HU-19).

La protección de HU-18 se prueba con VistaProtegida y VistaDeEmpresa, que solo
existen en este archivo y se publican cambiando ROOT_URLCONF. Los endpoints de
consulta usan los datos de _BaseConsultaTests.
"""

from datetime import timedelta
from decimal import Decimal

from django.conf import settings
from django.contrib.auth import get_user_model
from django.db import connection
from django.test import SimpleTestCase, TestCase, override_settings
from django.test.utils import CaptureQueriesContext
from django.urls import include, path, reverse
from django.utils.dateparse import parse_datetime
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView
from rest_framework_simplejwt.tokens import AccessToken, RefreshToken

from api.permisos import AccesoEmpresa
from calculos.servicios import calcular_recta, proyectar, serie_total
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
    guardar_descuentos,
    guardar_participacion_manual,
    guardar_porcentaje_contado,
    guardar_precios,
    guardar_proyeccion,
    obtener_historial,
    presupuesto_principal,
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

    AVISO = "Cambia tu contraseña en la web antes de usar la app."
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
        recta = calcular_recta(serie_total(obtener_historial(presupuesto)["lineas"]))
        valores = proyectar(recta.a, recta.b, recta.n, horizonte)
        return guardar_proyeccion(presupuesto, recta, valores, None)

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
    """GET /api/empresas/<id>/proyeccion/ (criterios 1 y 2; CP-01 sin R² y CP-03)."""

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
            "r2": None,
            "confiabilidad": None,
            "pendiente_recalculo": None,
            "horizonte": 3,
            "periodos": [
                {"numero": 6, "etiqueta": "Periodo 6", "unidades": 1240},
                {"numero": 7, "etiqueta": "Periodo 7", "unidades": 1320},
                {"numero": 8, "etiqueta": "Periodo 8", "unidades": 1400},
            ],
            "total_unidades": 3960,
        })

    def test_caso_2(self):
        datos = self.pedir("api_proyeccion", self.caso_2).json()
        self.assertEqual(
            [datos[campo] for campo in ("n", "suma_x", "suma_y", "suma_x2", "suma_xy")],
            [6, "21.000000", "1474.000000", "91.000000", "5410.000000"],
        )
        self.assertEqual((datos["a"], datos["b"]), ("195.46666667", "14.34285714"))
        self.assertEqual(datos["ecuacion"], "Y = 195,4667 + 14,3429X")
        self.assertEqual([p["unidades"] for p in datos["periodos"]], [296, 310, 325, 339])
        self.assertEqual((datos["horizonte"], datos["total_unidades"]), (4, 1270))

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

    def test_no_entrega_la_confiabilidad_ni_la_marca_guardadas(self):
        presupuesto = presupuesto_principal(self.caso_1)
        presupuesto.pendiente_recalculo = True
        presupuesto.save()
        presupuesto.proyecciones.update(r2=Decimal("0.990700"), confiabilidad="ALTA")
        datos = self.pedir("api_proyeccion", self.caso_1).json()
        for campo in ("r2", "confiabilidad", "pendiente_recalculo"):
            self.assertIsNone(datos[campo], campo)

    def test_acceso_y_sin_proyeccion(self):
        self.comprobar_acceso("api_proyeccion")
        self.comprobar_sin_proyeccion("api_proyeccion")

    def test_sin_presupuesto_principal_responde_404(self):
        empresa = Empresa.objects.create(nombre="Creada en el admin")
        asignar_empresa(self.usuario, empresa)
        self.assertEqual(self.pedir("api_proyeccion", empresa).status_code, 404)
