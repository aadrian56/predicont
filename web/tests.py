"""Pruebas funcionales de la web: plantilla base, menú e inicio de sesión (TI-01.3) y pantalla de la recta (TI-08.3)."""

import re
import sys
from dataclasses import replace
from datetime import datetime, timezone
from decimal import Decimal
from math import atan2, pi
from pathlib import Path
from unittest.mock import patch
from xml.etree import ElementTree

from django.conf import settings
from django.contrib.auth import get_user_model
from django.core.exceptions import ValidationError
from django.core.signals import got_request_exception
from django.db import connection
from django.test import SimpleTestCase, TestCase
from django.test.utils import CaptureQueriesContext
from django.urls import reverse
from django.views.debug import ExceptionReporter
from reportlab.graphics.shapes import Circle, Drawing, Group, Line, Polygon, Rect, String
from reportlab.lib.pagesizes import A4, landscape
from reportlab.platypus import Paragraph, Table
from reportlab.platypus.flowables import Flowable

from core import servicios
from core.models import (
    Categoria,
    DescuentoLinea,
    DetalleProyeccion,
    Disponibilidad,
    Empresa,
    ParticipacionManual,
    PerfilUsuario,
    PeriodoHistorico,
    PrecioLinea,
    Presupuesto,
    Producto,
    Proyeccion,
    Rol,
    TipoPeriodo,
    UsuarioEmpresa,
    VentaHistorica,
)
from core.servicios import (
    MENSAJE_PRIMER_PRODUCTO,
    crear_categoria,
    crear_empresa,
    crear_producto,
)
from web import forms, reporte, views
from web.forms import CategoriaForm, ParticipacionForm, PreciosForm, ProductoForm

CLAVE = 'clave-de-prueba-2026'


def crear_usuario(rol=Rol.SUPERADMIN, username='usuario_prueba'):
    """Usuario de prueba con perfil. Por defecto es SUPERADMIN, que ve todas las empresas,
    para que las pruebas de cada pantalla no tengan que asignarlas (HU-01, TI-01.5)."""
    usuario = get_user_model().objects.create_user(
        username=username, password=CLAVE, first_name='Ana', last_name='Prueba'
    )
    PerfilUsuario.objects.create(usuario=usuario, rol=rol)
    return usuario


# "Proyección": donde empieza la lista por periodo, debajo de los avisos y del gráfico (F-A21).
LISTA = '<h2 id="titulo-periodos">'


def leer_lista(respuesta):
    """La lista por periodo: [(nombre, unidades), ..., ('Total', unidades)], en tabla o en filas cortas."""
    html = respuesta.content.decode().split(LISTA)[1].split('</section>')[0]
    return re.findall(
        r'<(?:th scope="row"|dt)>(.*?)</(?:th|dt)>\s*<(?:td|dd)[^>]*>(.*?)</(?:td|dd)>', html, re.S
    )


class RutasYConfiguracionTests(SimpleTestCase):
    def test_nombres_de_url_acordados(self):
        self.assertEqual(reverse('inicio'), '/')
        self.assertEqual(reverse('login'), '/login/')
        self.assertEqual(reverse('logout'), '/logout/')

    def test_configuracion_de_sesion(self):
        self.assertEqual(settings.LOGIN_URL, 'login')
        self.assertEqual(settings.LOGIN_REDIRECT_URL, 'inicio')
        self.assertEqual(settings.LOGOUT_REDIRECT_URL, 'login')


class InicioDeSesionTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.usuario = crear_usuario()

    def test_inicio_sin_sesion_redirige_al_login(self):
        respuesta = self.client.get(reverse('inicio'))
        self.assertRedirects(respuesta, '/login/?next=/')

    def test_formulario_de_inicio_de_sesion(self):
        respuesta = self.client.get(reverse('login'), {'next': '/'})
        self.assertEqual(respuesta.status_code, 200)
        self.assertTemplateUsed(respuesta, 'web/login.html')
        self.assertTemplateUsed(respuesta, 'web/base.html')
        self.assertContains(respuesta, 'name="username"')
        self.assertContains(respuesta, 'name="password"')
        self.assertContains(respuesta, 'csrfmiddlewaretoken')
        self.assertContains(respuesta, '<input type="hidden" name="next" value="/">', html=True)
        self.assertContains(respuesta, 'Usuario')
        self.assertContains(respuesta, 'data-mostrar-contrasena')
        # Sin sesión la plantilla base no muestra el menú.
        self.assertTemplateNotUsed(respuesta, 'web/_menu.html')

    def test_credenciales_validas_llevan_al_inicio(self):
        respuesta = self.client.post(
            reverse('login'), {'username': 'usuario_prueba', 'password': CLAVE}
        )
        self.assertRedirects(respuesta, reverse('inicio'))
        self.assertEqual(self.client.get(reverse('inicio')).status_code, 200)

    def test_credenciales_validas_respetan_next(self):
        respuesta = self.client.post(
            reverse('login'),
            {'username': 'usuario_prueba', 'password': CLAVE, 'next': reverse('inicio')},
        )
        self.assertRedirects(respuesta, reverse('inicio'))

    def test_credenciales_invalidas_muestran_error(self):
        respuesta = self.client.post(
            reverse('login'), {'username': 'usuario_prueba', 'password': 'incorrecta'}
        )
        self.assertEqual(respuesta.status_code, 200)
        self.assertContains(respuesta, 'Usuario o contraseña incorrectos.')
        self.assertContains(respuesta, 'value="usuario_prueba"')
        self.assertNotIn('_auth_user_id', self.client.session)

    def test_usuario_con_sesion_no_vuelve_al_login(self):
        self.client.force_login(self.usuario)
        respuesta = self.client.get(reverse('login'))
        self.assertRedirects(respuesta, reverse('inicio'))


class CierreDeSesionTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.usuario = crear_usuario()

    def test_cerrar_sesion_por_post(self):
        self.client.force_login(self.usuario)
        respuesta = self.client.post(reverse('logout'))
        self.assertRedirects(respuesta, reverse('login'))
        self.assertNotIn('_auth_user_id', self.client.session)
        self.assertRedirects(self.client.get(reverse('inicio')), '/login/?next=/')

    def test_cerrar_sesion_por_get_no_se_acepta(self):
        self.client.force_login(self.usuario)
        respuesta = self.client.get(reverse('logout'))
        self.assertEqual(respuesta.status_code, 405)
        self.assertIn('_auth_user_id', self.client.session)


class PlantillaBaseYMenuTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.usuario = crear_usuario()

    def setUp(self):
        self.client.force_login(self.usuario)
        self.respuesta = self.client.get(reverse('inicio'))
        self.html = self.respuesta.content.decode()

    def test_inicio_extiende_la_base_e_incluye_el_menu(self):
        self.assertEqual(self.respuesta.status_code, 200)
        self.assertTemplateUsed(self.respuesta, 'web/inicio.html')
        self.assertTemplateUsed(self.respuesta, 'web/base.html')
        self.assertTemplateUsed(self.respuesta, 'web/_menu.html')
        self.assertContains(self.respuesta, '<title>Inicio | Predicont</title>', html=True)

    def test_menu_tiene_las_opciones_del_sprint_1(self):
        for opcion in [
            'Inicio', 'Empresas', 'Categorías y productos',
            'Historial de ventas', 'Precios', 'Proyección',
        ]:
            self.assertContains(self.respuesta, opcion)

    def test_opciones_con_enlace_en_el_menu(self):
        # HU-02 habilito "Empresas", TI-03.2 "Categorías y productos", HU-05 "Precios",
        # TI-08.3 "Proyección", HU-12 "Participacion", TI-04.1 "Historial de ventas",
        # HU-29 "Descuentos", HU-30 "Contado y crédito", HU-28 "Disponibilidad" y HU-15 "Resumen":
        # ya no queda ninguna opcion "Proximamente".
        # HU-01 (TI-01.6) agrega "Cambiar contraseña" para todos (el usuario de prueba es SUPERADMIN,
        # que no ve "Gerentes").
        enlaces = re.findall(r'<a [^>]*class="menu-opcion[^"]*"', self.html)
        self.assertEqual(len(enlaces), 12)
        self.assertIn('href="/"', enlaces[0])
        self.assertIn('href="/empresas/"', enlaces[1])
        self.assertIn('href="/categorias/"', enlaces[2])
        self.assertIn('href="/historial/"', enlaces[3])
        self.assertIn('href="/precios/"', enlaces[4])
        self.assertIn('href="/proyeccion/unidades/"', enlaces[5])  # F-A21: antes abría la recta.
        self.assertIn('href="/participacion/"', enlaces[6])
        self.assertIn('href="/descuentos/"', enlaces[7])
        self.assertIn('href="/contado-credito/"', enlaces[8])
        self.assertIn('href="/disponibilidad/"', enlaces[9])
        self.assertIn('href="/resumen/"', enlaces[10])
        self.assertIn('href="/cambiar-clave/"', enlaces[11])
        self.assertEqual(self.html.count('class="menu-opcion deshabilitada"'), 0)
        self.assertNotIn('href="#"', self.html)

    def test_menu_muestra_usuario_y_cerrar_sesion(self):
        self.assertContains(self.respuesta, 'Ana Prueba')
        self.assertContains(self.respuesta, 'action="/logout/"')
        self.assertContains(self.respuesta, 'Cerrar sesión')

    def test_ninguna_pagina_pide_nada_a_internet(self):
        """F-H3: con red pero sin internet, la letra de Google dejaba la página en blanco."""
        self.client.logout()
        for html in (self.html, self.client.get(reverse('login')).content.decode()):
            self.assertNotRegex(html, r'(?:src|href|action)="(?:https?:)?//')
        carpeta = Path(__file__).resolve().parent / 'static/web/css'
        estilos = (carpeta / 'estilos.css').read_text(encoding='utf-8')
        self.assertNotRegex(estilos, r'@import|https?://')
        letras = re.findall(r'url\("([^"]+)"\)', estilos)
        self.assertEqual(len(letras), 2)
        for letra in letras:
            self.assertEqual((carpeta / letra).read_bytes()[:4], b'wOF2')
            self.assertTrue((carpeta / letra).with_name('OFL.txt').is_file())  # Su licencia.

    def test_usa_la_hoja_de_estilos_y_el_script_generales(self):
        self.assertContains(self.respuesta, 'web/css/estilos.css')
        self.assertContains(self.respuesta, 'web/js/principal.js')


class InicioPantallaTests(TestCase):
    """F-A5 (TI-00.4) y F-A15 (TI-00.6): el panel de Inicio es solo de quien puede abrir sus pantallas."""

    USUARIOS = 'admin:auth_user_changelist'
    # Texto y URL de cada número y de cada acceso rápido, en orden; en los accesos, la plantilla que abre.
    NUMEROS_CONTADOR = [
        ('Empresas', 'empresa_lista'), ('Gerentes', 'gerente_lista'),
        ('Con proyección', 'empresa_lista'), ('Sin proyección', 'empresa_lista'),
    ]
    NUMEROS_SUPERADMIN = [
        ('Empresas', 'empresa_lista'), ('Contadores', USUARIOS), ('Gerentes', USUARIOS),
        ('Con proyección', 'empresa_lista'), ('Sin proyección', 'empresa_lista'),
    ]
    ACCESOS = [
        ('Registrar empresa', 'empresa_crear', 'web/empresas/formulario.html'),
        ('Proyectar ventas', 'proyeccion_unidades', 'web/proyeccion/empresas.html'),
        ('Ver un resumen', 'resumen', 'web/resumen/empresas.html'),
    ]
    ACCESO_CONTADOR = ('Administrar gerentes', 'gerente_lista', 'web/gerentes/lista.html')
    ACCESO_SUPERADMIN = ('Administrar usuarios', USUARIOS, 'admin/change_list.html')

    @classmethod
    def setUpTestData(cls):
        cls.contador = crear_usuario(Rol.CONTADOR, 'contador')
        cls.superadmin = crear_usuario(Rol.SUPERADMIN, 'superadmin')
        cls.gerente = crear_usuario(Rol.GERENTE, 'gerente')
        # Sin perfil: el superusuario cuenta como superadministrador; el otro no tiene rol.
        cls.superusuario = get_user_model().objects.create_superuser(username='superusuario')
        cls.sin_rol = get_user_model().objects.create_user(username='sin_rol')

    def abrir(self, usuario):
        self.client.force_login(usuario)
        respuesta = self.client.get(reverse('inicio'))
        self.assertEqual(respuesta.status_code, 200)
        return respuesta

    def numeros(self, respuesta):
        """(dirección, número, texto) de cada tarjeta del panel, no de toda la página:
        el menú tiene los mismos enlaces, así que la prueba pasaría aunque faltara uno."""
        return re.findall(
            r'<a class="panel-numero[^"]*" href="([^"]+)">\s*<svg class="icono".*?</svg>\s*'
            r'<strong>(\d+)</strong>\s*<span>([^<]+)</span>',
            respuesta.content.decode(), re.S,
        )

    def accesos(self, respuesta):
        """(dirección, texto) de cada acceso rápido."""
        return re.findall(
            r'<a class="atajo" href="([^"]+)">\s*<span class="atajo-icono"><svg class="icono".*?</svg>\s*</span>\s*'
            r'<span><strong>([^<]+)</strong>[^<]+</span>',
            respuesta.content.decode(), re.S,
        )

    def comprobar_sin_panel(self, respuesta):
        for texto in ('Panel de control', 'panel-numero', 'Accesos rápidos', 'ltimas empresas'):
            self.assertNotContains(respuesta, texto)

    def test_contador_y_superadministrador_ven_su_panel(self):
        # Hay dos contadores y un superadministrador con perfil; el otro es un superusuario sin perfil.
        crear_usuario(Rol.CONTADOR, 'otro_contador')
        casos = (
            (self.contador, self.NUMEROS_CONTADOR, self.ACCESO_CONTADOR, ['0'] * 4, 'tus empresas hoy'),
            (self.superadmin, self.NUMEROS_SUPERADMIN, self.ACCESO_SUPERADMIN,
             ['0', '2', '1', '0', '0'], 'todas las empresas hoy'),
            (self.superusuario, self.NUMEROS_SUPERADMIN, self.ACCESO_SUPERADMIN,
             ['0', '2', '1', '0', '0'], 'todas las empresas hoy'),
        )
        for usuario, numeros, acceso, cantidades, saludo in casos:
            with self.subTest(usuario=usuario.username):
                respuesta = self.abrir(usuario)
                self.assertEqual(self.numeros(respuesta), [
                    (reverse(url), cantidad, texto) for (texto, url), cantidad in zip(numeros, cantidades)
                ])
                self.assertEqual(self.accesos(respuesta), [
                    (reverse(url), texto) for texto, url, _ in self.ACCESOS + [acceso]
                ])
                self.assertContains(respuesta, 'Panel de control')
                self.assertContains(respuesta, saludo)
                self.assertNotContains(respuesta, 'Cómo funciona')
                self.assertNotContains(respuesta, 'Consulta desde la app')

    def test_cada_acceso_abre_su_pantalla(self):
        for usuario, acceso in (
            (self.contador, self.ACCESO_CONTADOR), (self.superusuario, self.ACCESO_SUPERADMIN)
        ):
            accesos = self.accesos(self.abrir(usuario))
            self.assertEqual(len(accesos), 4)
            for (direccion, texto), (_, _, plantilla) in zip(accesos, self.ACCESOS + [acceso]):
                with self.subTest(usuario=usuario.username, acceso=texto):
                    respuesta = self.client.get(direccion)
                    self.assertEqual(respuesta.status_code, 200)
                    self.assertTemplateUsed(respuesta, plantilla)

    def test_no_quedan_textos_de_la_plantilla_inicial(self):
        textos = ('Próximamente', 'Plantilla base', 'Por ahora no hay datos', 'que seguirá el sistema', 'período')
        for usuario in (self.contador, self.superadmin, self.gerente, self.sin_rol):
            respuesta = self.abrir(usuario)
            for texto in textos:
                with self.subTest(usuario=usuario.username, texto=texto):
                    self.assertNotContains(respuesta, texto)

    def test_gerente_solo_ve_el_saludo_y_su_aviso(self):
        respuesta = self.abrir(self.gerente)
        self.assertContains(respuesta, 'Hola, Ana')
        self.assertContains(respuesta, 'Consulta desde la app')
        self.comprobar_sin_panel(respuesta)

    def test_usuario_sin_rol_solo_ve_el_saludo(self):
        respuesta = self.abrir(self.sin_rol)
        self.assertContains(respuesta, 'Hola, sin_rol')
        self.assertNotContains(respuesta, 'Consulta desde la app')
        self.comprobar_sin_panel(respuesta)


class SeccionConfiabilidad:
    """Lo que se lee del R² (HU-11) en "Cómo se calculó" y en "Resumen": lo mismo, con otro diseño (F-A21, F-A24)."""

    AVISOS = {
        'baja': 'La confiabilidad es baja. Las ventas se alejan mucho de la recta: '
                'revisa el historial antes de usar esta proyección.',
        'no_aplica': 'El R² no aplica. Todas las ventas son iguales, así que no hay '
                     'variación que medir.',
        'anterior': 'Esta proyección no tiene su confiabilidad calculada. Se guardó con una '
                    'versión anterior del sistema. Proyecta otra vez para verla.',
    }
    # CP-06, CP-14 y ventas que varían con b = 0: ventas, R², nivel y aviso.
    NIVELES = (
        ([100, 115, 110, 130, 135], 'R² = 0,8705', 'Media', None),
        ([200, 230, 210, 250, 240], 'R² = 0,5814', 'Baja', 'baja'),
        ([100, 100, 100, 100, 100], 'No aplica', 'No aplica', 'no_aplica'),
        ([100, 110, 100, 110, 100], 'R² = 0,0000', 'Baja', 'baja'),
    )

    def comprobar_confiabilidad(self, respuesta, r2, nivel, aviso=None):
        """El R² y su nivel (ninguno si nivel es None) y el único aviso de la sección."""
        html = respuesta.content.decode()
        datos = re.findall(r'<span>(?:Coeficiente|Resultado)</span>\s*<strong>(.*?)</strong>', html)
        # En "Resumen" van juntos, en el título de "Respaldo del cálculo".
        for junto in re.findall(r'<span>Confiabilidad(.*?)</span>', html):
            nombre, _, valor = junto.strip(': ').partition(' · ')
            if nombre != 'sin calcular':
                datos += [valor or nombre.capitalize(), nombre.capitalize()]
        self.assertEqual(datos, [r2, nivel] if nivel else [])
        texto = ' '.join(re.sub(r'<[^>]+>', ' ', html).split())
        for nombre, frase in self.AVISOS.items():
            with self.subTest(aviso=nombre):
                self.assertEqual(texto.count(frase), 1 if nombre == aviso else 0)
        self.assertContains(respuesta, 'class="aviso aviso-advertencia"', count=1 if aviso else 0)


class PantallaRectaTests(SeccionConfiabilidad, TestCase):
    """Pantalla del procedimiento de la recta (HU-08, TI-08.3).

    Los datos de los casos del PLAN solo aparecen aquí, en las pruebas (regla 3.3).
    """

    CASO_1 = [850, 920, 980, 1080, 1170]
    JUGO = [84, 92, 91, 102, 108, 112]
    AGUA = [42, 46, 46, 51, 54, 57]
    SNACKS = [84, 92, 91, 102, 108, 112]

    @classmethod
    def setUpTestData(cls):
        cls.usuario = crear_usuario()

    def setUp(self):
        self.client.force_login(self.usuario)

    @staticmethod
    def crear_empresa(nombre, lineas, etiqueta='P'):
        """Crea una empresa con su presupuesto principal y el historial dado.

        lineas es una lista de (categoria, producto o None, unidades por periodo).
        """
        empresa = Empresa.objects.create(nombre=nombre)
        presupuesto = Presupuesto.objects.create(empresa=empresa)
        categorias = {}
        periodos = [
            PeriodoHistorico.objects.create(
                presupuesto=presupuesto, numero=x, etiqueta=f'{etiqueta}{x}'
            )
            for x in range(1, len(lineas[0][2]) + 1)
        ]
        for orden, (nombre_categoria, nombre_producto, unidades) in enumerate(lineas, 1):
            if nombre_categoria not in categorias:
                categorias[nombre_categoria] = Categoria.objects.create(
                    empresa=empresa, nombre=nombre_categoria, orden=orden
                )
            categoria = categorias[nombre_categoria]
            producto = (
                Producto.objects.create(categoria=categoria, nombre=nombre_producto, orden=orden)
                if nombre_producto else None
            )
            for periodo, valor in zip(periodos, unidades):
                VentaHistorica.objects.create(
                    periodo=periodo, categoria=categoria, producto=producto, unidades=valor
                )
        return empresa, presupuesto

    def abrir(self, empresa):
        return self.client.get(reverse('proyeccion'), {'empresa': empresa.id})

    def test_url_acordada(self):
        self.assertEqual(reverse('proyeccion'), '/proyeccion/')

    def test_sin_sesion_redirige_al_login(self):
        self.client.logout()
        respuesta = self.client.get(reverse('proyeccion'))
        self.assertRedirects(respuesta, '/login/?next=/proyeccion/')

    def test_sin_empresa_lleva_a_elegirla(self):
        """F-A21: la empresa se elige en "Proyección"; la recta es su segunda pestaña."""
        self.assertRedirects(self.client.get(reverse('proyeccion')), reverse('proyeccion_unidades'))

    def test_empresa_inexistente_da_404(self):
        respuesta = self.client.get(reverse('proyeccion'), {'empresa': 999999})
        self.assertEqual(respuesta.status_code, 404)

    def test_empresa_no_numerica_da_404(self):
        respuesta = self.client.get(reverse('proyeccion'), {'empresa': 'abc'})
        self.assertEqual(respuesta.status_code, 404)

    def test_empresa_sin_presupuesto_principal(self):
        empresa = Empresa.objects.create(nombre='Sin presupuesto')
        respuesta = self.abrir(empresa)
        self.assertEqual(respuesta.status_code, 200)
        self.assertContains(respuesta, 'no tiene un «Presupuesto principal»')
        self.assertNotContains(respuesta, 'Ecuación')

    def test_caso_1_procedimiento_completo(self):
        # PA-08.1 y CP-01: X = 1 a 5, sumatorias, b = 80 y a = 760.
        empresa, _ = self.crear_empresa('Empresa Caso 1', [('Linea', None, self.CASO_1)], 'Mes ')
        respuesta = self.abrir(empresa)
        self.assertEqual(respuesta.status_code, 200)
        recta = respuesta.context['recta']
        self.assertEqual(
            (recta.n, recta.suma_x, recta.suma_y, recta.suma_x2, recta.suma_xy),
            (5, 15, 5000, 55, 15800),
        )
        self.assertEqual([fila['x'] for fila in respuesta.context['filas']], [1, 2, 3, 4, 5])
        self.assertContains(respuesta, 'Mes 1')
        for texto in ['5 000', '15 800', '1 170', '80,0000', '760,0000',
                      'Y = 760,0000 + 80,0000X',
                      'Cada periodo se venden en promedio 80,0000 unidades más.']:
            self.assertContains(respuesta, texto)
        self.assertNotContains(respuesta, 'Valor de referencia')

    def test_caso_2_suma_todas_las_lineas(self):
        # PA-08.2, PA-08.4 y CP-02: Y es la suma de Jugo, Agua y Snacks.
        empresa, _ = self.crear_empresa('Empresa Caso 2', [
            ('Bebidas', 'Jugo', self.JUGO),
            ('Bebidas', 'Agua', self.AGUA),
            ('Snacks', None, self.SNACKS),
        ], 'T')
        respuesta = self.abrir(empresa)
        self.assertEqual([fila['y'] for fila in respuesta.context['filas']],
                         [210, 230, 228, 255, 270, 281])
        for texto in ['1 474', '5 410', '14,3429', '195,4667', 'Y = 195,4667 + 14,3429X']:
            self.assertContains(respuesta, texto)

    def test_historial_constante(self):
        # CP-14: b = 0 y a = 100.
        empresa, _ = self.crear_empresa('Empresa constante', [('Linea', None, [100] * 5)])
        respuesta = self.abrir(empresa)
        self.assertContains(respuesta, 'Y = 100,0000 + 0,0000X')

    def test_pendiente_negativa_usa_el_signo_menos(self):
        empresa, _ = self.crear_empresa('Empresa baja', [('Linea', None, [500, 400, 300, 200, 100])])
        respuesta = self.abrir(empresa)
        self.assertContains(respuesta, 'Y = 600,0000 − 100,0000X')
        self.assertContains(respuesta, '100,0000 unidades menos.')

    def test_historial_insuficiente_bloquea_e_indica_el_motivo(self):
        # PA-08.3 y CP-04: con 4 periodos no se muestran resultados.
        empresa, _ = self.crear_empresa('Empresa corta', [('Linea', None, [10, 20, 30, 40])])
        respuesta = self.abrir(empresa)
        self.assertEqual(respuesta.status_code, 200)
        self.assertContains(respuesta, 'Se necesitan al menos 5 periodos')
        self.assertIsNone(respuesta.context['recta'])
        self.assertNotContains(respuesta, 'Ecuación')

    def test_valor_de_referencia_aparte(self):
        # PA-08.5: la referencia se muestra aparte y no reemplaza a = 760.
        empresa, presupuesto = self.crear_empresa('Empresa referencia', [('Linea', None, self.CASO_1)])
        presupuesto.a_referencia = Decimal('766')
        presupuesto.save()
        respuesta = self.abrir(empresa)
        self.assertContains(respuesta, 'Valor de referencia')
        self.assertContains(respuesta, '766,0000')
        self.assertContains(respuesta, 'Y = 760,0000 + 80,0000X')
        self.assertEqual(respuesta.context['recta'].a, 760)

    # R² y confiabilidad (HU-11, TI-11.2)

    def test_r2_con_su_procedimiento(self):
        """CP-01 y CP-02: el R², su nivel, la fórmula y las dos sumas."""
        casos = (
            ([('Linea', None, self.CASO_1)], 'R² = 0,9907', '600,0000', '64 600,0000'),
            (
                [
                    ('Bebidas', 'Jugo', self.JUGO),
                    ('Bebidas', 'Agua', self.AGUA),
                    ('Snacks', None, self.SNACKS),
                ],
                'R² = 0,9581', '157,2762', '3 757,3333',
            ),
        )
        for lineas, r2, residuos, total in casos:
            with self.subTest(r2=r2):
                empresa, _ = self.crear_empresa(f'Empresa con {r2}', lineas)
                respuesta = self.abrir(empresa)
                self.comprobar_confiabilidad(respuesta, r2, 'Alta')
                for texto in (
                    'R² = 1 − Σ(Y − Ŷ)² / Σ(Y − Ȳ)²',
                    f'Σ(Y − Ŷ)² = {residuos}',
                    f'Σ(Y − Ȳ)² = {total}',
                    'Alta: 0,90 o más. Media: de 0,70 a menos de 0,90. Baja: menos de 0,70.',
                ):
                    self.assertContains(respuesta, texto)

    def test_niveles_de_confiabilidad_y_sus_avisos(self):
        for numero, (serie, r2, nivel, aviso) in enumerate(self.NIVELES):
            with self.subTest(serie=serie):
                empresa, _ = self.crear_empresa(f'Empresa {numero}', [('Linea', None, serie)])
                self.comprobar_confiabilidad(self.abrir(empresa), r2, nivel, aviso)

    def test_sin_recta_no_hay_r2(self):
        empresa, _ = self.crear_empresa('Empresa corta', [('Linea', None, [10, 20, 30, 40])])
        self.comprobar_confiabilidad(self.abrir(empresa), None, None)


class SinDatosDelExcelTests(SimpleTestCase):
    """DoD 5: ningún dato del Excel de referencia en la plantilla, estilos ni scripts."""

    PROHIBIDOS = re.compile(
        r'Calzados Andinos|Damas|Caballeros|Niños|\b850\b|\b1[ .]?240\b|\b760\b|\b152[ .]?262\b'
    )

    def test_archivos_de_la_web_sin_datos_del_excel(self):
        carpeta_web = Path(__file__).resolve().parent
        archivos = [
            archivo
            for carpeta in ('templates', 'static')
            for archivo in (carpeta_web / carpeta).rglob('*')
            if archivo.is_file() and archivo.suffix not in ('.woff2', '.ttf')  # La letra no es texto.
        ]
        self.assertTrue(archivos)
        archivos.append(carpeta_web / 'reporte.py')
        for archivo in archivos:
            with self.subTest(archivo=archivo.name):
                texto = archivo.read_text(encoding='utf-8')
                self.assertIsNone(self.PROHIBIDOS.search(texto))


class EmpresasTests(TestCase):
    """HU-02 (TI-02.1): registrar, editar y listar empresas."""

    @classmethod
    def setUpTestData(cls):
        cls.usuario = crear_usuario()

    def setUp(self):
        self.client.force_login(self.usuario)

    def datos(self, **cambios):
        datos = {'nombre': 'Ferreteria Sol', 'unidad_medida': 'cajas', 'tipo_periodo': 'TRIMESTRAL'}
        datos.update(cambios)
        return datos

    def test_nombres_de_url_acordados(self):
        self.assertEqual(reverse('empresa_lista'), '/empresas/')
        self.assertEqual(reverse('empresa_crear'), '/empresas/nueva/')
        self.assertEqual(reverse('empresa_editar', args=[7]), '/empresas/7/editar/')

    def test_sin_sesion_redirige_al_inicio_de_sesion(self):
        self.client.logout()
        empresa = crear_empresa('Ferreteria Sol', 'unidades', TipoPeriodo.MENSUAL)
        for url in [
            reverse('empresa_lista'),
            reverse('empresa_crear'),
            reverse('empresa_editar', args=[empresa.pk]),
        ]:
            with self.subTest(url=url):
                self.assertRedirects(self.client.get(url), f'/login/?next={url}')

    def test_lista_vacia_muestra_aviso(self):
        respuesta = self.client.get(reverse('empresa_lista'))
        self.assertEqual(respuesta.status_code, 200)
        self.assertTemplateUsed(respuesta, 'web/base.html')
        self.assertContains(respuesta, 'Todavía no hay empresas registradas.')

    def test_lista_muestra_las_empresas(self):
        crear_empresa('Ferreteria Sol', 'cajas', TipoPeriodo.TRIMESTRAL)
        crear_empresa('Panaderia Luna', 'unidades', TipoPeriodo.SEMANAL)
        respuesta = self.client.get(reverse('empresa_lista'))
        self.assertContains(respuesta, 'Ferreteria Sol')
        self.assertContains(respuesta, 'Panaderia Luna')
        self.assertContains(respuesta, 'Trimestral')
        self.assertContains(respuesta, 'Semanal')
        self.assertContains(respuesta, 'USD')

    def test_formulario_de_registro(self):
        respuesta = self.client.get(reverse('empresa_crear'))
        self.assertEqual(respuesta.status_code, 200)
        self.assertContains(respuesta, 'name="nombre"')
        self.assertContains(respuesta, 'name="unidad_medida"')
        self.assertContains(respuesta, 'name="tipo_periodo"')
        self.assertNotContains(respuesta, 'name="moneda"')
        self.assertContains(respuesta, 'USD')

    def test_registrar_crea_empresa_y_presupuesto_principal(self):
        respuesta = self.client.post(reverse('empresa_crear'), self.datos(), follow=True)
        self.assertRedirects(respuesta, reverse('empresa_lista'))
        self.assertContains(respuesta, 'Empresa registrada.')
        empresa = Empresa.objects.get()
        self.assertEqual(empresa.nombre, 'Ferreteria Sol')
        self.assertEqual(empresa.unidad_medida, 'cajas')
        self.assertEqual(empresa.tipo_periodo, 'TRIMESTRAL')
        self.assertEqual(empresa.moneda, 'USD')
        self.assertEqual(
            list(empresa.presupuestos.values_list('nombre', flat=True)),
            ['Presupuesto principal'],
        )

    def test_registrar_ignora_una_moneda_enviada(self):
        self.client.post(reverse('empresa_crear'), self.datos(moneda='EUR'))
        self.assertEqual(Empresa.objects.get().moneda, 'USD')

    def test_editar_cambia_los_datos(self):
        empresa = crear_empresa('Ferreteria Sol', 'cajas', TipoPeriodo.TRIMESTRAL)
        respuesta = self.client.get(reverse('empresa_editar', args=[empresa.pk]))
        self.assertContains(respuesta, 'value="Ferreteria Sol"')
        respuesta = self.client.post(
            reverse('empresa_editar', args=[empresa.pk]),
            self.datos(nombre='Ferreteria Sol Norte', unidad_medida='unidades', tipo_periodo='ANUAL'),
            follow=True,
        )
        self.assertRedirects(respuesta, reverse('empresa_lista'))
        self.assertContains(respuesta, 'Empresa actualizada.')
        empresa.refresh_from_db()
        self.assertEqual(empresa.nombre, 'Ferreteria Sol Norte')
        self.assertEqual(empresa.unidad_medida, 'unidades')
        self.assertEqual(empresa.tipo_periodo, 'ANUAL')
        self.assertEqual(Presupuesto.objects.filter(empresa=empresa).count(), 1)

    def test_nombre_repetido_muestra_error_sin_crear_nada(self):
        crear_empresa('Ferreteria Sol', 'cajas', TipoPeriodo.TRIMESTRAL)
        respuesta = self.client.post(reverse('empresa_crear'), self.datos())
        self.assertEqual(respuesta.status_code, 200)
        self.assertTrue(respuesta.context['form'].errors['nombre'])
        self.assertContains(respuesta, 'class="error-campo"')
        self.assertEqual(Empresa.objects.count(), 1)
        self.assertEqual(Presupuesto.objects.count(), 1)

    def test_editar_con_nombre_de_otra_empresa_muestra_error(self):
        crear_empresa('Ferreteria Sol', 'cajas', TipoPeriodo.TRIMESTRAL)
        otra = crear_empresa('Panaderia Luna', 'unidades', TipoPeriodo.SEMANAL)
        respuesta = self.client.post(
            reverse('empresa_editar', args=[otra.pk]), self.datos(nombre='Ferreteria Sol')
        )
        self.assertEqual(respuesta.status_code, 200)
        self.assertTrue(respuesta.context['form'].errors['nombre'])
        otra.refresh_from_db()
        self.assertEqual(otra.nombre, 'Panaderia Luna')

    def test_editar_empresa_inexistente_da_404(self):
        respuesta = self.client.get(reverse('empresa_editar', args=[999]))
        self.assertEqual(respuesta.status_code, 404)

    def test_menu_marca_empresas_como_activa(self):
        respuesta = self.client.get(reverse('empresa_lista'))
        self.assertContains(
            respuesta,
            '<a href="/empresas/" class="menu-opcion activa" aria-current="page">',
        )


class EmpresasValidacionTests(TestCase):
    """HU-02 (TI-02.2): nombres repetidos sin distinguir mayusculas y tipo de periodo."""

    MENSAJE_NOMBRE = 'Ya existe una empresa con ese nombre.'
    MENSAJE_PERIODO = 'No se puede cambiar porque la empresa ya tiene historial de ventas o proyecciones.'

    @classmethod
    def setUpTestData(cls):
        cls.usuario = crear_usuario()

    def setUp(self):
        self.client.force_login(self.usuario)
        self.empresa = crear_empresa('Ferreteria Sol', 'cajas', TipoPeriodo.MENSUAL)

    def datos(self, **cambios):
        datos = {'nombre': 'Panaderia Luna', 'unidad_medida': 'unidades', 'tipo_periodo': 'MENSUAL'}
        datos.update(cambios)
        return datos

    def test_registrar_nombre_repetido_con_mayusculas_o_espacios(self):
        for nombre in ['ferreteria sol', 'FERRETERIA SOL', '  Ferreteria Sol  ', ' ferreteria SOL ']:
            with self.subTest(nombre=nombre):
                respuesta = self.client.post(reverse('empresa_crear'), self.datos(nombre=nombre))
                self.assertEqual(respuesta.status_code, 200)
                self.assertEqual(respuesta.context['form'].errors['nombre'], [self.MENSAJE_NOMBRE])
                self.assertContains(respuesta, self.MENSAJE_NOMBRE)
        self.assertEqual(Empresa.objects.count(), 1)
        self.assertEqual(Presupuesto.objects.count(), 1)

    def test_editar_con_nombre_de_otra_empresa_sin_mayusculas(self):
        otra = crear_empresa('Panaderia Luna', 'unidades', TipoPeriodo.MENSUAL)
        respuesta = self.client.post(
            reverse('empresa_editar', args=[otra.pk]), self.datos(nombre='ferreteria sol ')
        )
        self.assertEqual(respuesta.status_code, 200)
        self.assertEqual(respuesta.context['form'].errors['nombre'], [self.MENSAJE_NOMBRE])
        otra.refresh_from_db()
        self.assertEqual(otra.nombre, 'Panaderia Luna')

    def test_editar_su_propio_nombre_con_otras_mayusculas_se_permite(self):
        respuesta = self.client.post(
            reverse('empresa_editar', args=[self.empresa.pk]),
            self.datos(nombre='FERRETERIA SOL'),
        )
        self.assertRedirects(respuesta, reverse('empresa_lista'))
        self.empresa.refresh_from_db()
        self.assertEqual(self.empresa.nombre, 'FERRETERIA SOL')

    def test_sin_datos_se_puede_cambiar_el_tipo_de_periodo(self):
        url = reverse('empresa_editar', args=[self.empresa.pk])
        respuesta = self.client.get(url)
        self.assertFalse(respuesta.context['form'].fields['tipo_periodo'].disabled)
        self.assertNotContains(respuesta, self.MENSAJE_PERIODO)
        self.client.post(url, self.datos(nombre='Ferreteria Sol', tipo_periodo='ANUAL'))
        self.empresa.refresh_from_db()
        self.assertEqual(self.empresa.tipo_periodo, 'ANUAL')

    def test_con_historial_no_se_puede_cambiar_el_tipo_de_periodo(self):
        PeriodoHistorico.objects.create(
            presupuesto=self.empresa.presupuestos.get(), numero=1, etiqueta='Enero'
        )
        url = reverse('empresa_editar', args=[self.empresa.pk])
        respuesta = self.client.get(url)
        self.assertTrue(respuesta.context['form'].fields['tipo_periodo'].disabled)
        self.assertContains(respuesta, self.MENSAJE_PERIODO)
        # Aunque llegue otro valor por POST, se conserva el guardado.
        respuesta = self.client.post(
            url, self.datos(nombre='Ferreteria Sol Norte', tipo_periodo='ANUAL')
        )
        self.assertRedirects(respuesta, reverse('empresa_lista'))
        self.empresa.refresh_from_db()
        self.assertEqual(self.empresa.tipo_periodo, 'MENSUAL')
        self.assertEqual(self.empresa.nombre, 'Ferreteria Sol Norte')


class UnidadMedidaSugeridaTests(TestCase):
    """HU-33 (TI-33.1): sugerencias en "Unidad de medida", que sigue siendo texto libre."""

    @classmethod
    def setUpTestData(cls):
        cls.usuario = crear_usuario()

    def setUp(self):
        self.client.force_login(self.usuario)

    def registrar(self, unidad):
        return self.client.post(reverse('empresa_crear'), {
            'nombre': f'Empresa {len(unidad)}', 'unidad_medida': unidad, 'tipo_periodo': 'MENSUAL',
        })

    def casilla(self, respuesta):
        return re.search(
            r'<input[^>]*name="unidad_medida"[^>]*>', respuesta.content.decode()
        ).group()

    def sugeridas(self, respuesta):
        lista = re.search(
            r'<datalist id="unidades-sugeridas">(.*?)</datalist>', respuesta.content.decode(), re.S
        ).group(1)
        return re.findall(r'<option value="([^"]*)">', lista)

    def test_sugiere_las_unidades_al_registrar_y_al_editar(self):
        empresa = crear_empresa('Ferreteria Sol', 'cajas', TipoPeriodo.MENSUAL)
        for url in (reverse('empresa_crear'), reverse('empresa_editar', args=[empresa.pk])):
            with self.subTest(url=url):
                respuesta = self.client.get(url)
                self.assertIn('list="unidades-sugeridas"', self.casilla(respuesta))
                self.assertIn('autocomplete="off"', self.casilla(respuesta))
                self.assertEqual(self.sugeridas(respuesta), list(forms.UNIDADES_SUGERIDAS))

    def test_el_script_no_copia_las_unidades(self):
        """F-A15: principal.js arma la lista con las opciones del datalist."""
        script = Path(__file__).resolve().parent / 'static/web/js/principal.js'
        texto = script.read_text(encoding='utf-8')
        self.assertIn('input[list]', texto)
        for unidad in forms.UNIDADES_SUGERIDAS:
            with self.subTest(unidad=unidad):
                self.assertNotRegex(texto, rf'[\'"`]{unidad}[\'"`]')

    def test_la_lista_no_repite_y_cabe_en_el_campo(self):
        unidades = forms.UNIDADES_SUGERIDAS
        self.assertEqual(len(unidades), len(set(unidades)))
        maximo = Empresa._meta.get_field('unidad_medida').max_length
        self.assertLessEqual(max(map(len, unidades)), maximo)

    def test_guarda_una_unidad_de_la_lista_y_otra_que_no_esta(self):
        self.assertIn('litros', forms.UNIDADES_SUGERIDAS)
        self.assertNotIn('quintales', forms.UNIDADES_SUGERIDAS)
        for unidad in ('litros', 'quintales'):
            with self.subTest(unidad=unidad):
                self.assertRedirects(self.registrar(unidad), reverse('empresa_lista'))
                self.assertTrue(Empresa.objects.filter(unidad_medida=unidad).exists())

    def test_al_editar_conserva_una_unidad_que_no_esta_en_la_lista(self):
        empresa = crear_empresa('Ferreteria Sol', 'quintales', TipoPeriodo.MENSUAL)
        respuesta = self.client.get(reverse('empresa_editar', args=[empresa.pk]))
        self.assertIn('value="quintales"', self.casilla(respuesta))

    def test_conserva_el_valor_inicial_y_los_limites_del_campo(self):
        self.assertIn(
            'value="unidades"', self.casilla(self.client.get(reverse('empresa_crear')))
        )
        for unidad in ('', 'x' * 51):
            with self.subTest(unidad=unidad):
                respuesta = self.registrar(unidad)
                self.assertEqual(respuesta.status_code, 200)
                self.assertTrue(respuesta.context['form'].errors['unidad_medida'])
        self.assertFalse(Empresa.objects.exists())


class CategoriaProductoFormTests(TestCase):
    """HU-03 (TI-03.1): formularios de categoria y producto."""

    CATEGORIA_REPETIDA = 'Ya existe una categoría con ese nombre en esta empresa.'
    PRODUCTO_REPETIDO = 'Ya existe un producto con ese nombre en esta categoría.'

    def setUp(self):
        self.empresa = crear_empresa('Ferreteria Sol', 'unidades', TipoPeriodo.MENSUAL)
        self.otra_empresa = crear_empresa('Panaderia Luna', 'unidades', TipoPeriodo.MENSUAL)
        self.bebidas = crear_categoria(self.empresa, 'Bebidas')
        self.jugo = crear_producto(self.bebidas, 'Jugo')

    def test_categoria_valida_quita_espacios(self):
        form = CategoriaForm(self.empresa, data={'nombre': '  Snacks  '})
        self.assertTrue(form.is_valid())
        self.assertEqual(form.cleaned_data['nombre'], 'Snacks')

    def test_categoria_repetida_con_mayusculas_o_espacios(self):
        for nombre in ['Bebidas', 'bebidas', 'BEBIDAS', '  bebidas  ']:
            with self.subTest(nombre=nombre):
                form = CategoriaForm(self.empresa, data={'nombre': nombre})
                self.assertFalse(form.is_valid())
                self.assertEqual(form.errors['nombre'], [self.CATEGORIA_REPETIDA])

    def test_mismo_nombre_de_categoria_en_otra_empresa_es_valido(self):
        form = CategoriaForm(self.otra_empresa, data={'nombre': 'bebidas'})
        self.assertTrue(form.is_valid())

    def test_categoria_sin_nombre_no_es_valida(self):
        form = CategoriaForm(self.empresa, data={'nombre': '   '})
        self.assertFalse(form.is_valid())
        self.assertIn('nombre', form.errors)

    def test_producto_valido_y_con_prefijo(self):
        form = ProductoForm(self.bebidas, data={'p1-nombre': ' Agua '}, prefix='p1')
        self.assertTrue(form.is_valid())
        self.assertEqual(form.cleaned_data['nombre'], 'Agua')

    def test_producto_repetido_con_mayusculas_o_espacios(self):
        for nombre in ['Jugo', 'JUGO', ' jugo ']:
            with self.subTest(nombre=nombre):
                form = ProductoForm(self.bebidas, data={'nombre': nombre})
                self.assertFalse(form.is_valid())
                self.assertEqual(form.errors['nombre'], [self.PRODUCTO_REPETIDO])

    def test_mismo_nombre_de_producto_en_otra_categoria_es_valido(self):
        snacks = crear_categoria(self.empresa, 'Snacks')
        form = ProductoForm(snacks, data={'nombre': 'jugo'})
        self.assertTrue(form.is_valid())

    def test_primer_producto_de_categoria_con_datos_muestra_el_motivo(self):
        snacks = crear_categoria(self.empresa, 'Snacks')
        PrecioLinea.objects.create(
            presupuesto=self.empresa.presupuestos.get(), categoria=snacks, precio='3.00'
        )
        form = ProductoForm(snacks, data={'nombre': 'Papas'})
        self.assertFalse(form.is_valid())
        self.assertEqual(
            form.non_field_errors(), [MENSAJE_PRIMER_PRODUCTO.format(categoria='Snacks')]
        )


class PreciosPantallaTests(TestCase):
    """HU-05 (TI-05.1): pantalla de precios por linea."""

    @classmethod
    def setUpTestData(cls):
        cls.usuario = crear_usuario()

    def setUp(self):
        self.client.force_login(self.usuario)
        self.empresa = crear_empresa('Ferreteria Sol', 'unidades', TipoPeriodo.MENSUAL)
        self.presupuesto = self.empresa.presupuestos.get()
        self.bebidas = crear_categoria(self.empresa, 'Bebidas')
        self.jugo = crear_producto(self.bebidas, 'Jugo')
        self.snacks = crear_categoria(self.empresa, 'Snacks')
        self.url = reverse('precio_lista', args=[self.empresa.pk])
        self.campo_jugo = f'precio_{self.bebidas.id}_{self.jugo.id}'
        self.campo_snacks = f'precio_{self.snacks.id}_0'

    def enviar(self, jugo='', snacks=''):
        return self.client.post(self.url, {self.campo_jugo: jugo, self.campo_snacks: snacks})

    def test_nombres_de_url(self):
        self.assertEqual(reverse('precio_empresas'), '/precios/')
        self.assertEqual(self.url, f'/empresas/{self.empresa.pk}/precios/')

    def test_exige_sesion(self):
        self.client.logout()
        for url in (reverse('precio_empresas'), self.url):
            with self.subTest(url=url):
                respuesta = self.client.get(url)
                self.assertRedirects(respuesta, f"{reverse('login')}?next={url}")

    def test_elegir_empresa(self):
        respuesta = self.client.get(reverse('precio_empresas'))
        self.assertContains(respuesta, 'Ferreteria Sol')
        self.assertContains(respuesta, f'href="{self.url}"')

    def test_elegir_empresa_sin_empresas(self):
        Empresa.objects.all().delete()
        respuesta = self.client.get(reverse('precio_empresas'))
        self.assertContains(respuesta, 'Todavía no hay empresas registradas.')
        self.assertContains(respuesta, f'href="{reverse("empresa_crear")}"')

    def test_muestra_las_lineas(self):
        respuesta = self.client.get(self.url)
        self.assertEqual(self.cuadros(respuesta), [
            ('1 Bebidas 1 producto', ['Jugo']), ('2 Snacks Se vende sola', ['Precio promedio']),
        ])
        self.assertContains(respuesta, f'name="{self.campo_jugo}"')
        self.assertNotContains(respuesta, f'name="precio_{self.bebidas.id}_0"')

    def test_guarda_con_coma_y_con_punto(self):
        respuesta = self.client.post(
            self.url, {self.campo_jugo: '2,75', self.campo_snacks: '3.10'}, follow=True
        )
        self.assertRedirects(respuesta, self.url)
        self.assertContains(respuesta, 'Precios guardados.')
        self.assertEqual(
            PrecioLinea.objects.get(producto=self.jugo).precio, Decimal('2.75')
        )
        self.assertEqual(
            PrecioLinea.objects.get(categoria=self.snacks).precio, Decimal('3.10')
        )
        self.assertContains(respuesta, 'value="2,75"')

    def test_rechaza_precios_invalidos(self):
        casos = {
            '0': 'El precio debe ser mayor que 0.',
            '-1': 'El precio debe ser mayor que 0.',
            '2,755': 'El precio admite como máximo 2 decimales.',
            'abc': 'Escribe un número, por ejemplo 2,75.',
        }
        for valor, mensaje in casos.items():
            with self.subTest(valor=valor):
                respuesta = self.enviar(jugo=valor, snacks='1,00')
                self.assertEqual(respuesta.status_code, 200)
                self.assertContains(respuesta, mensaje)
                self.assertEqual(PrecioLinea.objects.count(), 0)

    def test_aviso_de_precios_faltantes(self):
        respuesta = self.client.get(self.url)
        self.assertContains(respuesta, '<strong>Faltan 2 precios.</strong> Hasta completarlos,')
        self.assertEqual(self.faltan(respuesta), [self.campo_jugo, self.campo_snacks])
        self.enviar(jugo='2,75', snacks='3,10')
        respuesta = self.client.get(self.url)
        self.assertNotContains(respuesta, 'Hasta completarlo')
        self.assertEqual(self.faltan(respuesta), [])

    def test_dejar_vacio_borra_el_precio(self):
        self.enviar(jugo='2,75', snacks='3,10')
        self.enviar(jugo='2,75', snacks='')
        self.assertFalse(PrecioLinea.objects.filter(categoria=self.snacks).exists())
        respuesta = self.client.get(self.url)
        self.assertContains(respuesta, '<strong>Falta 1 precio.</strong> Hasta completarlo,')
        self.assertEqual(self.faltan(respuesta), [self.campo_snacks])

    def test_empresa_sin_categorias(self):
        otra = crear_empresa('Panaderia Luna', 'unidades', TipoPeriodo.MENSUAL)
        respuesta = self.client.get(reverse('precio_lista', args=[otra.pk]))
        self.assertContains(respuesta, 'Esta empresa todavía no tiene categorías.')

    def test_empresa_inexistente_da_404(self):
        respuesta = self.client.get(reverse('precio_lista', args=[99999]))
        self.assertEqual(respuesta.status_code, 404)

    def test_menu_marca_precios_como_activa(self):
        respuesta = self.client.get(self.url)
        self.assertContains(
            respuesta,
            '<a href="/precios/" class="menu-opcion activa" aria-current="page">',
            html=False,
        )

    def test_formulario_devuelve_las_claves_de_guardar_precios(self):
        form = PreciosForm(
            [{'categoria': self.snacks, 'producto': None, 'nombre': 'Snacks', 'precio': None}],
            {self.campo_snacks: '1,50'},
        )
        self.assertTrue(form.is_valid(), form.errors)
        self.assertEqual(form.precios(), {(self.snacks.id, None): Decimal('1.50')})

    # F-A19 (TI-00.6)

    def texto(self, html):
        return ' '.join(re.sub(r'<[^>]+>', ' ', html).split())

    def cuadros(self, respuesta):
        """Cada cuadro: el texto de su cabecera y los nombres de sus casillas."""
        return [
            (self.texto(cuadro.partition('<div class="casillas-cuadro">')[0]),
             re.findall(r'<label[^>]*>(.*?)</label>', cuadro))
            for cuadro in re.findall(
                r'<section class="cuadro-categoria"[^>]*>(.*?)</section>', respuesta.content.decode(), re.S
            )
        ]

    def faltan(self, respuesta):
        """Las casillas marcadas con "Falta el precio", por el texto unido a cada una."""
        html = respuesta.content.decode()
        campos = re.findall(r'id="id_(\w+)_helptext">Falta el precio</small>', html)
        for campo in campos:
            self.assertRegex(html, rf'<input[^>]*aria-describedby="id_{campo}_helptext"')
        self.assertEqual(html.count('casilla-vacia'), len(campos))
        return campos

    def tarjeta(self, empresa=None):
        html = self.client.get(reverse('precio_empresas')).content.decode()
        direccion = re.escape(reverse('precio_lista', args=[(empresa or self.empresa).pk]))
        return self.texto(re.search(rf'<a class="tarjeta-elegir" href="{direccion}">(.*?)</a>', html, re.S).group(1))

    def test_elegir_dice_cuantos_precios_faltan(self):
        vacia = crear_empresa('Vacia', 'cajas', TipoPeriodo.MENSUAL)
        self.assertEqual(self.tarjeta(vacia), 'V Vacia Sin categorías Primero registra lo que vende')
        self.assertEqual(self.tarjeta(), 'F Ferreteria Sol 0 de 2 precios Faltan 2')
        self.enviar(jugo='2,75')
        self.assertEqual(self.tarjeta(), 'F Ferreteria Sol 1 de 2 precios Falta 1')
        self.enviar(jugo='2,75', snacks='3')
        self.assertEqual(self.tarjeta(), 'F Ferreteria Sol 2 de 2 precios Precios completos')
        crear_categoria(vacia, 'Una')
        self.assertEqual(self.tarjeta(vacia), 'V Vacia 0 de 1 precio Falta 1')

    def test_elegir_solo_muestra_las_empresas_del_contador(self):
        contador = crear_usuario(Rol.CONTADOR, 'contador')
        crear_empresa('Propia', 'cajas', TipoPeriodo.MENSUAL, usuario=contador)
        self.client.force_login(contador)
        respuesta = self.client.get(reverse('precio_empresas'))
        self.assertContains(respuesta, 'class="tarjeta-elegir"', count=1)
        self.assertNotContains(respuesta, 'Ferreteria Sol')

    def test_mismas_consultas_con_mas_empresas_y_mas_lineas(self):
        def consultas():
            cuantas = []
            for url in (reverse('precio_empresas'), self.url):
                with CaptureQueriesContext(connection) as capturadas:
                    self.assertEqual(self.client.get(url).status_code, 200)
                cuantas.append(len(capturadas))
            return cuantas

        antes = consultas()
        for numero in range(6):
            crear_producto(crear_categoria(self.empresa, f'C{numero}'), 'P')
            crear_categoria(crear_empresa(f'E{numero}', 'cajas', TipoPeriodo.MENSUAL), 'X')
        self.assertEqual(consultas(), antes)

    def test_moneda_y_unidad_de_la_empresa(self):
        Empresa.objects.filter(pk=self.empresa.pk).update(moneda='EUR', unidad_medida='kilogramos')
        respuesta = self.client.get(self.url)
        self.assertContains(respuesta, 'Precio unitario en EUR. Unidad de medida: kilogramos.')
        self.assertContains(respuesta, '<span aria-hidden="true">EUR</span>', count=2)
        self.assertNotContains(respuesta, 'USD')

    def test_se_puede_guardar_incompleto_y_dice_cuantos_hay(self):
        respuesta = self.client.post(self.url, {self.campo_jugo: '2,75', self.campo_snacks: ''}, follow=True)
        self.assertContains(respuesta, 'Precios guardados.')
        self.assertContains(respuesta, '1 de 2 precios')
        self.enviar(jugo='2,75', snacks='3')
        self.assertContains(self.client.get(self.url), '2 de 2 precios')

    def test_la_nota_de_los_montos_sale_solo_con_proyeccion(self):
        nota = 'Al guardar, los montos del presupuesto se calculan otra vez. Las unidades no cambian.'
        self.assertNotContains(self.client.get(self.url), nota)
        Proyeccion.objects.create(
            presupuesto=self.presupuesto, n=5, horizonte=1, vigente=False,
            suma_x=15, suma_y=5, suma_xy=15, suma_x2=55, a=1, b=0,
        )
        self.assertNotContains(self.client.get(self.url), nota)
        Proyeccion.objects.update(vigente=True)
        self.assertContains(self.client.get(self.url), nota)

    def test_con_error_conserva_lo_escrito_y_lleva_a_la_casilla(self):
        self.enviar(jugo='2,75')
        respuesta = self.enviar(jugo='4', snacks='1,234')
        html = respuesta.content.decode()
        [casilla] = re.findall(r'<input[^>]*autofocus[^>]*>', html)
        for texto in (f'name="{self.campo_snacks}"', 'value="1,234"', 'aria-invalid="true"'):
            self.assertIn(texto, casilla)
        self.assertIn('value="4"', html)
        self.assertEqual(self.faltan(respuesta), [])  # Ninguna está vacía: una tiene un error.
        self.assertContains(respuesta, '1 de 2 precios')  # Lo guardado no cambió.

    def test_los_nombres_se_escapan(self):
        Empresa.objects.filter(pk=self.empresa.pk).update(nombre='<b>E</b>', moneda='<b>M</b>')
        Categoria.objects.filter(pk=self.bebidas.pk).update(nombre='<b>C</b>')
        type(self.jugo).objects.filter(pk=self.jugo.pk).update(nombre='<b>P</b>')
        for url in (self.url, reverse('precio_empresas')):
            respuesta = self.client.get(url)
            self.assertContains(respuesta, '&lt;b&gt;E&lt;/b&gt;')
            self.assertNotContains(respuesta, '<b>')


class ParticipacionPantallaTests(TestCase):
    """HU-12 (TI-12.2): pantalla de participacion con su procedimiento y opcion manual."""

    @classmethod
    def setUpTestData(cls):
        cls.usuario = crear_usuario()

    def setUp(self):
        self.client.force_login(self.usuario)

    # Datos de prueba

    def cargar_historial(self, presupuesto, lineas):
        """lineas: lista de (categoria, producto o None, [unidades por periodo])."""
        periodos = {}
        for categoria, producto, unidades in lineas:
            for numero, valor in enumerate(unidades, start=1):
                if numero not in periodos:
                    periodos[numero] = PeriodoHistorico.objects.create(
                        presupuesto=presupuesto, numero=numero, etiqueta=f'P{numero}'
                    )
                VentaHistorica.objects.create(
                    periodo=periodos[numero], categoria=categoria, producto=producto, unidades=valor
                )

    def crear_caso_2(self):
        empresa = crear_empresa('Distribuidora de prueba', 'unidades', TipoPeriodo.TRIMESTRAL)
        self.bebidas = crear_categoria(empresa, 'Bebidas')
        self.jugo = crear_producto(self.bebidas, 'Jugo')
        self.agua = crear_producto(self.bebidas, 'Agua')
        self.snacks = crear_categoria(empresa, 'Snacks')
        self.cargar_historial(empresa.presupuestos.get(), [
            (self.bebidas, self.jugo, [84, 92, 91, 102, 108, 112]),
            (self.bebidas, self.agua, [42, 46, 46, 51, 54, 57]),
            (self.snacks, None, [84, 92, 91, 102, 108, 112]),
        ])
        return empresa

    def crear_caso_1(self):
        empresa = crear_empresa('Tienda de prueba', 'pares', TipoPeriodo.ANUAL)
        self.categorias = [crear_categoria(empresa, nombre) for nombre in ('Damas', 'Caballeros', 'Niños')]
        self.cargar_historial(
            empresa.presupuestos.get(), [(c, None, [10, 12, 14, 16, 18]) for c in self.categorias]
        )
        return empresa

    def url(self, empresa):
        return f"{reverse('participacion')}?empresa={empresa.pk}"

    def url_editar(self, empresa):
        return f'{self.url(empresa)}&editar=1'

    def manual_caso_1(self, empresa, valores):
        datos = {'accion': 'guardar_manual'}
        for categoria, valor in zip(self.categorias, valores):
            datos[f'porcentaje_{categoria.id}_0'] = valor
        return self.client.post(self.url(empresa), datos, follow=True)

    def datos_caso_2(self, bebidas='60', snacks='40', jugo='70', agua='30'):
        return {
            'accion': 'guardar_manual',
            f'porcentaje_{self.bebidas.id}_0': bebidas,
            f'porcentaje_{self.snacks.id}_0': snacks,
            f'porcentaje_{self.bebidas.id}_{self.jugo.id}': jugo,
            f'porcentaje_{self.bebidas.id}_{self.agua.id}': agua,
        }

    # Rutas y acceso

    def test_nombre_de_url(self):
        self.assertEqual(reverse('participacion'), '/participacion/')

    def test_exige_sesion(self):
        self.client.logout()
        respuesta = self.client.get(reverse('participacion'))
        self.assertRedirects(respuesta, f"{reverse('login')}?next=/participacion/")

    def test_empresa_inexistente_o_no_numerica_da_404(self):
        for valor in ('99999', 'abc'):
            with self.subTest(valor=valor):
                respuesta = self.client.get(f"{reverse('participacion')}?empresa={valor}")
                self.assertEqual(respuesta.status_code, 404)

    def test_sin_empresa_lista_las_empresas(self):
        empresa = self.crear_caso_2()
        respuesta = self.client.get(reverse('participacion'))
        self.assertContains(respuesta, 'Distribuidora de prueba')
        self.assertContains(respuesta, f'href="/participacion/?empresa={empresa.pk}"')

    def test_sin_empresas_muestra_aviso(self):
        respuesta = self.client.get(reverse('participacion'))
        self.assertContains(respuesta, 'Todavía no hay empresas registradas.')
        self.assertContains(respuesta, f'href="{reverse("empresa_crear")}"')

    def test_empresa_sin_categorias(self):
        empresa = crear_empresa('Panaderia Luna', 'unidades', TipoPeriodo.MENSUAL)
        respuesta = self.client.get(self.url(empresa))
        self.assertContains(respuesta, 'Esta empresa todavía no tiene categorías.')

    # Modo calculado

    def test_modo_calculado_cp_07_y_procedimiento(self):
        respuesta = self.client.get(self.url(self.crear_caso_2()))
        html = respuesta.content.decode()
        for texto in ('60,04 %', '39,96 %', '66,55 %', '33,45 %', '885 ÷ 1 474', '589 ÷ 1 474',
                      '589 ÷ 885', '296 ÷ 885'):
            with self.subTest(texto=texto):
                self.assertIn(texto, html)
        self.assertEqual(self.en_uso(respuesta), ['Calculados'])
        # Snacks es la ultima categoria y Agua el ultimo producto de Bebidas.
        self.assertEqual(html.count('Recibe 100 % menos la suma de las demás'), 2)

    def test_criterio_1_450_350_200(self):
        empresa = crear_empresa('Comercial de prueba', 'unidades', TipoPeriodo.ANUAL)
        categorias = [crear_categoria(empresa, nombre) for nombre in ('Linea A', 'Linea B', 'Linea C')]
        self.cargar_historial(empresa.presupuestos.get(), [
            (categorias[0], None, [90] * 5),
            (categorias[1], None, [70] * 5),
            (categorias[2], None, [40] * 5),
        ])
        html = self.client.get(self.url(empresa)).content.decode()
        for texto in ('45,00 %', '35,00 %', '20,00 %', '450 ÷ 1 000'):
            with self.subTest(texto=texto):
                self.assertIn(texto, html)

    def test_formulario_parte_de_los_valores_calculados(self):
        respuesta = self.client.get(self.url_editar(self.crear_caso_2()))
        self.assertContains(respuesta, f'name="porcentaje_{self.bebidas.id}_0" value="60,04"')
        self.assertContains(respuesta, f'name="porcentaje_{self.bebidas.id}_{self.agua.id}" value="33,45"')

    # Modo manual

    def test_guardar_manual_caso_1(self):
        empresa = self.crear_caso_1()
        respuesta = self.manual_caso_1(empresa, ['45', '35', '20'])
        self.assertContains(respuesta, 'Participación manual guardada.')
        presupuesto = empresa.presupuestos.get()
        self.assertEqual(presupuesto.modo_participacion, Presupuesto.ModoParticipacion.MANUAL)
        self.assertEqual(
            ParticipacionManual.objects.get(categoria=self.categorias[0]).porcentaje, Decimal('0.4500')
        )
        html = respuesta.content.decode()
        self.assertEqual(self.en_uso(respuesta), ['Manuales'])
        self.assertEqual(len(re.findall(r'<tr class="fila-', html)), 3)

    def test_cp_08_no_suma_100_se_rechaza(self):
        empresa = self.crear_caso_1()
        respuesta = self.manual_caso_1(empresa, ['45', '35', '15'])
        self.assertContains(respuesta, 'deben sumar 100 %')
        self.assertFalse(ParticipacionManual.objects.exists())
        self.assertEqual(
            empresa.presupuestos.get().modo_participacion, Presupuesto.ModoParticipacion.CALCULADA
        )

    def test_productos_que_no_suman_100_se_rechazan(self):
        empresa = self.crear_caso_2()
        respuesta = self.client.post(self.url(empresa), self.datos_caso_2(jugo='70', agua='20'))
        self.assertEqual(respuesta.status_code, 200)
        self.assertContains(respuesta, 'Productos de «Bebidas»')
        self.assertFalse(ParticipacionManual.objects.exists())

    def test_errores_de_campo(self):
        empresa = self.crear_caso_2()
        casos = {
            '120': 'El porcentaje debe estar entre 0 y 100.',
            '45,555': 'El porcentaje admite como máximo 2 decimales.',
            'abc': 'Escribe un número, por ejemplo 45,50.',
            '': 'Escribe el porcentaje.',
        }
        for valor, mensaje in casos.items():
            with self.subTest(valor=valor):
                respuesta = self.client.post(self.url(empresa), self.datos_caso_2(bebidas=valor))
                self.assertEqual(self.errores(respuesta), [mensaje])
                self.assertFalse(ParticipacionManual.objects.exists())

    def test_un_valor_con_dos_fallas_muestra_un_solo_error(self):
        respuesta = self.client.post(
            self.url(self.crear_caso_2()), self.datos_caso_2(bebidas='150,555')
        )
        self.assertEqual(self.errores(respuesta), ['El porcentaje debe estar entre 0 y 100.'])

    # Cambio de modo

    def test_usar_calculada_y_volver_a_la_manual_guardada(self):
        empresa = self.crear_caso_2()
        url = self.url(empresa)
        self.client.post(url, self.datos_caso_2())
        respuesta = self.client.get(url)
        self.assertContains(respuesta, 'value="usar_calculada"')

        respuesta = self.client.post(url, {'accion': 'usar_calculada'}, follow=True)
        self.assertContains(respuesta, 'Ahora usas la participación calculada.')
        self.assertContains(respuesta, '60,04 %')
        self.assertEqual(ParticipacionManual.objects.count(), 4)
        self.assertContains(respuesta, 'value="usar_manual"')

        respuesta = self.client.post(url, {'accion': 'usar_manual'}, follow=True)
        self.assertContains(respuesta, 'Ahora usas la participación manual que ya habías guardado.')
        self.assertContains(respuesta, '60,00 %')
        self.assertEqual(
            empresa.presupuestos.get().modo_participacion, Presupuesto.ModoParticipacion.MANUAL
        )

    def test_sin_manual_guardada_no_ofrece_volver(self):
        respuesta = self.client.get(self.url(self.crear_caso_2()))
        self.assertNotContains(respuesta, 'value="usar_manual"')
        self.assertNotContains(respuesta, 'value="usar_calculada"')

    # Las dos opciones y el formulario (F-A3 y F-A22)

    def errores(self, respuesta):
        """Errores visibles junto a las casillas (no los textos de los atributos data-)."""
        return re.findall(
            r'<small class="error-campo"[^>]*>(.*?)</small>', respuesta.content.decode()
        )

    def opciones(self, respuesta):
        """Las dos opciones: [(nombre, en uso, etiqueta html), ...], en orden."""
        html = respuesta.content.decode().split('class="opciones-modo"')[1].split('</form>')[0]
        return [
            (nombre, 'aria-pressed="true"' in inicio, inicio)
            for inicio, nombre in re.findall(
                r'(<(?:button|a) class="opcion-modo"[^>]*>).*?<strong>(.*?)</strong>', html, re.S
            )
        ]

    def en_uso(self, respuesta):
        return [nombre for nombre, usada, _ in self.opciones(respuesta) if usada]

    AL_GUARDAR = 'Cada cuadro tiene que sumar 100 %. Se usan solo cuando los guardes.'

    def test_calculados_sin_manuales_guardados(self):
        empresa = self.crear_caso_2()
        respuesta = self.client.get(self.url(empresa))
        calculados, manuales = self.opciones(respuesta)
        # La que está en uso no envía nada; "Manuales" abre la edición.
        self.assertEqual(calculados[:2], ('Calculados', True))
        self.assertIn('type="button"', calculados[2])
        self.assertEqual(manuales[:2], ('Manuales', False))
        self.assertIn(f'href="/participacion/?empresa={empresa.pk}&amp;editar=1"', manuales[2])
        self.assertContains(respuesta, 'Salen de tu historial de ventas')
        self.assertContains(respuesta, 'Los escribes tú')
        self.assertNotContains(respuesta, 'value="guardar_manual"')
        self.assertNotContains(respuesta, '>Editar</a>')
        self.assertContains(respuesta, 'Ver cómo se calculó')
        self.assertNotContains(respuesta, '<details open')

    def test_editar_la_primera_vez_no_cambia_nada(self):
        empresa = self.crear_caso_2()
        respuesta = self.client.get(self.url_editar(empresa))
        self.assertContains(respuesta, self.AL_GUARDAR)
        self.assertContains(respuesta, 'value="guardar_manual"')
        self.assertContains(respuesta, f'href="/participacion/?empresa={empresa.pk}">Cancelar</a>')
        self.assertNotContains(respuesta, self.YA_NO_SIRVEN)
        self.assertFalse(ParticipacionManual.objects.exists())
        self.assertEqual(self.modo(empresa), 'CALCULADA')

    def test_manuales_en_uso(self):
        empresa = self.crear_caso_2()
        self.client.post(self.url(empresa), self.datos_caso_2())
        respuesta = self.client.get(self.url(empresa))
        calculados, manuales = self.opciones(respuesta)
        self.assertEqual(calculados[:2], ('Calculados', False))
        self.assertIn('value="usar_calculada"', calculados[2])
        self.assertEqual(manuales[:2], ('Manuales', True))
        self.assertIn('type="button"', manuales[2])
        self.assertNotContains(respuesta, '<details')
        self.assertNotContains(respuesta, 'value="usar_manual"')
        self.assertContains(respuesta, 'value="usar_calculada"', count=1)
        self.assertContains(respuesta, '>Editar</a>', count=1)

        respuesta = self.client.get(self.url_editar(empresa))
        self.assertContains(respuesta, self.AL_GUARDAR)
        self.assertContains(respuesta, f'name="porcentaje_{self.bebidas.id}_0" value="60,00"')

    def test_calculados_con_manuales_guardados(self):
        empresa = self.crear_caso_2()
        self.client.post(self.url(empresa), self.datos_caso_2())
        respuesta = self.client.post(self.url(empresa), {'accion': 'usar_calculada'}, follow=True)
        self.assertEqual(self.en_uso(respuesta), ['Calculados'])
        self.assertIn('value="usar_manual"', self.opciones(respuesta)[1][2])
        # La edición parte de los guardados, no de los calculados (60,04).
        respuesta = self.client.get(self.url_editar(empresa))
        self.assertContains(respuesta, f'name="porcentaje_{self.bebidas.id}_0" value="60,00"')

    def test_con_errores_se_queda_en_la_edicion_con_lo_escrito(self):
        empresa = self.crear_caso_2()
        casos = {'error de campo': ('abc', '40'), 'no suma 100': ('55', '40')}
        for nombre, (bebidas, snacks) in casos.items():
            with self.subTest(caso=nombre):
                respuesta = self.client.post(
                    self.url_editar(empresa), self.datos_caso_2(bebidas=bebidas, snacks=snacks)
                )
                self.assertContains(respuesta, 'value="guardar_manual"')
                self.assertContains(
                    respuesta, f'name="porcentaje_{self.bebidas.id}_0" value="{bebidas}"'
                )
                self.assertEqual(self.modo(empresa), 'CALCULADA')

    def grupos(self, respuesta):
        """Grupos del formulario: [(titulo, [etiquetas], [campos])], en orden."""
        html = respuesta.content.decode()
        self.assertNotIn('<fieldset', html)
        grupos = []
        for grupo in html.split('role="group" aria-labelledby="')[1:]:
            id_titulo = grupo.split('"')[0]
            titulo = re.search(rf'<h\d[^>]* id="{id_titulo}"[^>]*>(.*?)</h\d>', html)[1]
            self.assertEqual(grupo.count('data-suma-total'), 1)
            grupo = grupo.split('data-suma-total')[0]
            etiquetas = re.findall(r'<label[^>]*>(.*?)</label>', grupo)
            campos = re.findall(r'<input[^>]* name="([^"]+)"', grupo)
            grupos.append((titulo, etiquetas, campos))
        return grupos

    AYUDA_CATEGORIAS = 'Parte de las ventas de la empresa'
    AYUDA_PRODUCTOS = 'Cómo se reparte entre sus productos'

    def test_formulario_separa_categorias_y_productos(self):
        respuesta = self.client.get(self.url_editar(self.crear_caso_2()))
        b = self.bebidas.id
        self.assertEqual(self.grupos(respuesta), [
            ('Categorías', ['Bebidas', 'Snacks'],
             [f'porcentaje_{b}_0', f'porcentaje_{self.snacks.id}_0']),
            ('Bebidas', ['Jugo', 'Agua'],
             [f'porcentaje_{b}_{self.jugo.id}', f'porcentaje_{b}_{self.agua.id}']),
        ])
        self.assertContains(respuesta, self.AYUDA_CATEGORIAS, count=1)
        self.assertContains(respuesta, self.AYUDA_PRODUCTOS, count=1)
        self.assertNotContains(respuesta, 'Bebidas / Jugo')

    def test_sin_productos_solo_sale_el_cuadro_de_las_categorias(self):
        respuesta = self.client.get(self.url_editar(self.crear_caso_1()))
        self.assertEqual(len(self.grupos(respuesta)), 1)
        self.assertNotContains(respuesta, self.AYUDA_PRODUCTOS)

    def test_el_error_de_un_producto_queda_junto_a_su_campo(self):
        empresa = self.crear_caso_2()
        respuesta = self.client.post(self.url(empresa), self.datos_caso_2(jugo='abc'))
        html = respuesta.content.decode()
        id_campo = f'id_porcentaje_{self.bebidas.id}_{self.jugo.id}'
        campo = html.split(f'id="{id_campo}"')[1].split('<label')[0]
        self.assertIn(
            f'<small class="error-campo" id="{id_campo}_error">Escribe un número, por ejemplo 45,50.</small>',
            campo,
        )
        self.assertEqual(len(self.errores(respuesta)), 1)

    def test_los_avisos_del_navegador_salen_del_formulario(self):
        """principal.js lee los textos y limites de cada casilla; no los copia."""
        empresa = self.crear_caso_2()
        form = ParticipacionForm(empresa.categorias.prefetch_related('productos'))
        textos = {
            'requerido': 'required', 'invalido': 'invalid',
            'rango': 'max_value', 'decimales': 'max_decimal_places',
        }
        script = (Path(__file__).parent / 'static/web/js/principal.js').read_text(encoding='utf-8')
        for nombre, campo in form.fields.items():
            casilla = str(form[nombre])
            for atributo, codigo in textos.items():
                with self.subTest(campo=nombre, atributo=atributo):
                    mensaje = campo.error_messages[codigo]
                    self.assertIn(f'data-error-{atributo}="{mensaje}"', casilla)
                    self.assertNotIn(mensaje, script)
            self.assertIn(f'data-minimo="{campo.min_value}"', casilla)
            self.assertIn(f'data-maximo="{campo.max_value}"', casilla)
            self.assertIn(f'data-decimales="{campo.decimal_places}"', casilla)

    def test_solo_guardar_lleva_la_revision_del_navegador(self):
        empresa = self.crear_caso_2()
        self.client.post(self.url(empresa), self.datos_caso_2())
        # Las opciones van en otro formulario, sin la revisión de los porcentajes.
        self.assertNotContains(self.client.get(self.url(empresa)), 'data-porcentajes')
        respuesta = self.client.get(self.url_editar(empresa))
        botones = re.findall(r'<button[^>]*name="accion"[^>]*>', respuesta.content.decode())
        con_revision = [b for b in botones if 'data-guardar-porcentajes' in b]
        self.assertEqual(len(botones), 1)
        self.assertEqual(len(con_revision), 1)
        self.assertIn('value="guardar_manual"', con_revision[0])
        self.assertNotIn('disabled', con_revision[0])
        self.assertContains(respuesta, 'data-guardar-porcentajes>Guardar</button>', count=1)
        self.assertContains(respuesta, 'data-pendientes aria-live="polite"', count=1)

    def con_cursor(self, respuesta):
        return re.findall(r'<input[^>]* name="([^"]+)"[^>]* autofocus', respuesta.content.decode())

    def test_el_cursor_va_al_primer_error_que_se_ve(self):
        empresa = self.crear_caso_2()
        b, s = f'porcentaje_{self.bebidas.id}', f'porcentaje_{self.snacks.id}'
        casos = {
            'una casilla': ({'agua': 'abc'}, f'{b}_{self.agua.id}'),
            # Los productos de Bebidas se ven después de todas las categorías.
            'un producto y una categoría': ({'jugo': 'abc', 'snacks': ''}, f'{s}_0'),
            'suma de las categorías': ({'snacks': '30', 'agua': '20'}, f'{b}_0'),
            'suma de los productos': ({'agua': '20'}, f'{b}_{self.jugo.id}'),
        }
        for nombre, (valores, campo) in casos.items():
            with self.subTest(caso=nombre):
                respuesta = self.client.post(self.url_editar(empresa), self.datos_caso_2(**valores))
                self.assertEqual(self.con_cursor(respuesta), [campo])
        self.assertEqual(self.con_cursor(self.client.get(self.url_editar(empresa))), [])

    def test_el_error_de_la_suma_dice_que_cuadro_corregir(self):
        empresa = self.crear_caso_2()
        respuesta = self.client.post(self.url_editar(empresa), self.datos_caso_2(agua='20'))
        self.assertContains(
            respuesta,
            'Productos de «Bebidas»: Los porcentajes deben sumar 100 %; suman 90,00 %.',
            count=1,
        )
        self.assertEqual(self.errores(respuesta), [])

    def test_acepta_punto_decimal(self):
        empresa = self.crear_caso_2()
        self.client.post(self.url(empresa), self.datos_caso_2(bebidas='45.5', snacks='54,5'))
        self.assertEqual(
            ParticipacionManual.objects.get(categoria=self.bebidas, producto=None).porcentaje,
            Decimal('0.4550'),
        )

    def test_sin_proyeccion_vigente_no_dice_que_actualizo_el_reparto(self):
        empresa = self.crear_caso_2()
        for datos in (self.datos_caso_2(), {'accion': 'usar_calculada'}, {'accion': 'usar_manual'}):
            with self.subTest(accion=datos['accion']):
                respuesta = self.client.post(self.url(empresa), datos, follow=True)
                self.assertContains(respuesta, 'Ahora usas la participación')
                self.assertNotContains(respuesta, 'Se actualizó el reparto')

    # Lineas y grupos sin ventas (HU-33, TI-33.2)

    REMANENTE = 'Recibe 100 % menos la suma de las demás'
    AVISO_ERROR = 'No se puede mostrar la participación.'

    def crear_con_ventas(self, lineas):
        """lineas: lista de (categoria, producto o None, [unidades por periodo])."""
        empresa = crear_empresa('Empresa de prueba', 'unidades', TipoPeriodo.MENSUAL)
        categorias = {}
        historial = []
        for nombre, nombre_producto, unidades in lineas:
            if nombre not in categorias:
                categorias[nombre] = crear_categoria(empresa, nombre)
            categoria = categorias[nombre]
            producto = crear_producto(categoria, nombre_producto) if nombre_producto else None
            historial.append((categoria, producto, unidades))
        self.cargar_historial(empresa.presupuestos.get(), historial)
        return empresa

    def procedimiento(self, respuesta):
        """Filas de "Ver cómo se calculó": [[linea, division con su nota, participacion], ...]."""
        tabla = respuesta.content.decode().split('Ver cómo se calculó</summary>')[1].split('</table>')[0]
        filas = []
        for fila in re.findall(r'<tr[^>]*>(.*?)</tr>', tabla.split('<tbody>')[1], re.S):
            nombre, nota = re.search(r'<th scope="row"><span>(.*?)</span>(.*?)</th>', fila, re.S).groups()
            division, porcentaje = re.findall(r'<td[^>]*>(.*?)</td>', fila, re.S)
            nota = re.sub(r'<[^>]+>', '', nota).strip()
            filas.append([nombre, f'{division} {nota}'.strip(), porcentaje])
        return filas

    def tabla(self, respuesta):
        """Filas de "Por categoría y producto", con el encabezado y el total, sin las barras."""
        html = respuesta.content.decode().split('id="titulo-participacion"')[1].split('</table>')[0]
        return [
            [
                re.sub(r'<[^>]+>', '', celda).strip()
                for clase, celda in re.findall(r'<t[hd]([^>]*)>(.*?)</t[hd]>', fila, re.S)
                if 'celda-barra' not in clase
            ]
            for fila in re.findall(r'<tr[^>]*>(.*?)</tr>', html, re.S)
        ]

    def test_cp_16_el_remanente_va_en_la_ultima_linea_con_ventas(self):
        empresa = self.crear_con_ventas([
            ('A', None, [1, 0, 0, 0, 0]),
            ('B', None, [0, 1, 0, 0, 0]),
            ('C', None, [1, 1, 1, 1, 0]),
            ('D', None, [0] * 5),
        ])
        self.assertEqual(self.procedimiento(self.client.get(self.url(empresa))), [
            ['A', '1 ÷ 6', '16,67 %'],
            ['B', '1 ÷ 6', '16,67 %'],
            ['C', f'4 ÷ 6 {self.REMANENTE}', '66,66 %'],
            ['D', '0 ÷ 6', '0,00 %'],
        ])

    def test_cp_17_empresa_sin_ventas(self):
        empresa = self.crear_con_ventas([('A', None, [0] * 5), ('B', None, [0] * 5)])
        respuesta = self.client.get(self.url(empresa))
        self.assertNotContains(respuesta, self.AVISO_ERROR)
        self.assertEqual(self.procedimiento(respuesta), [
            ['A', 'Sin ventas', '0,00 %'],
            ['B', 'Sin ventas', '0,00 %'],
        ])

    def test_productos_sin_ventas_en_una_empresa_que_si_vende(self):
        empresa = self.crear_con_ventas([
            ('A', None, [10] * 5), ('B', 'P1', [0] * 5), ('B', 'P2', [0] * 5),
        ])
        self.assertEqual(self.procedimiento(self.client.get(self.url(empresa))), [
            ['A', f'50 ÷ 50 {self.REMANENTE}', '100,00 %'],
            ['B', '0 ÷ 50', '0,00 %'],
            ['P1', 'Sin ventas', '0,00 %'],
            ['P2', 'Sin ventas', '0,00 %'],
        ])

    def test_el_remanente_de_los_productos_va_en_el_ultimo_con_ventas(self):
        empresa = self.crear_con_ventas([
            ('A', 'P1', [1] * 5), ('A', 'P2', [1] * 5), ('A', 'P3', [1] * 5), ('A', 'P4', [0] * 5),
        ])
        self.assertEqual(self.procedimiento(self.client.get(self.url(empresa)))[1:], [
            ['P1', '5 ÷ 15', '33,33 %'],
            ['P2', '5 ÷ 15', '33,33 %'],
            ['P3', f'5 ÷ 15 {self.REMANENTE}', '33,34 %'],
            ['P4', '0 ÷ 15', '0,00 %'],
        ])

    def test_empresa_sin_historial_queda_en_cero(self):
        empresa = self.crear_con_ventas([
            ('Herramientas', 'Martillo', []), ('Herramientas', 'Alicate', []),
        ])
        respuesta = self.client.get(self.url(empresa))
        self.assertNotContains(respuesta, self.AVISO_ERROR)
        self.assertEqual(self.procedimiento(respuesta), [
            ['Herramientas', 'Sin ventas', '0,00 %'],
            ['Martillo', 'Sin ventas', '0,00 %'],
            ['Alicate', 'Sin ventas', '0,00 %'],
        ])
        self.assertContains(respuesta, 'Todavía no hay ventas registradas.')
        self.assertContains(respuesta, f'href="/empresas/{empresa.pk}/historial/"')
        # El formulario manual empieza vacío (F-A22) y se puede usar.
        respuesta = self.client.get(self.url_editar(empresa))
        self.assertNotContains(respuesta, 'value="0,00"')
        self.assertEqual(len(re.findall(r'name="porcentaje_\d+_\d+"', respuesta.content.decode())), 3)
        self.assertContains(respuesta, 'value="guardar_manual"')

    def test_las_unidades_de_mil_o_mas_llevan_su_espacio(self):
        """F-A10: espacio de miles, y celda-numero para no partir números ni divisiones."""
        empresa = self.crear_con_ventas([
            ('A', None, [1500] * 5), ('B', 'P1', [500] * 5), ('C', 'P2', [0] * 5),
        ])
        respuesta = self.client.get(self.url(empresa))
        self.assertEqual(self.tabla(respuesta), [
            ['Categoría', 'Unidades', 'Participación'],
            ['A', '7 500', '75,00 %'],
            ['B', '2 500', '25,00 %'],
            ['P1', '2 500', '100,00 %'],
            ['C', '0', '0,00 %'],
            ['P2', '0', '0,00 %'],
            ['Total', '10 000', '100,00 %'],
        ])
        tabla = respuesta.content.decode().split('Ver cómo se calculó</summary>')[1].split('</table>')[0]
        self.assertEqual(re.findall(r'class="celda-numero">(.*?)</(?:th|td)>', tabla), [
            'División', 'Participación',
            '7 500 ÷ 10 000', '75,00 %',
            '2 500 ÷ 10 000', '25,00 %',
            '2 500 ÷ 2 500', '100,00 %',
            '0 ÷ 10 000', '0,00 %',
            'Sin ventas', '0,00 %',
        ])
        # El último producto no divide: su categoría no vendió nada.
        self.assertEqual(self.procedimiento(respuesta)[-1], ['P2', 'Sin ventas', '0,00 %'])

    # Errores de lectura

    def test_remanente_negativo_muestra_el_motivo(self):
        """Todas venden, pero por el redondeo la ultima quedaria en negativo."""
        empresa = self.crear_con_ventas(
            [(f'Linea {i}', None, [2000] * 5) for i in range(1, 7)]
            + [('Linea 7', None, [1, 0, 0, 0, 0])]
        )
        respuesta = self.client.get(self.url(empresa))
        self.assertContains(respuesta, self.AVISO_ERROR)
        self.assertContains(respuesta, 'use la participación manual')
        self.assertNotContains(respuesta, 'Ver cómo se calculó')
        self.assertNotContains(respuesta, 'id="titulo-participacion"')
        # Se puede escribir a mano, con las casillas vacías.
        respuesta = self.client.get(self.url_editar(empresa))
        self.assertContains(respuesta, 'value="guardar_manual"')
        self.assertNotRegex(respuesta.content.decode(), r'name="porcentaje_\d+_0" value=')

    # Diseño de F-A22 (TI-00.6)

    YA_NO_SIRVEN = 'Los porcentajes manuales ya no sirven.'

    def modo(self, empresa):
        return empresa.presupuestos.get().modo_participacion

    def test_tarjetas_para_elegir_empresa(self):
        calculada = self.crear_caso_2()
        manual = self.crear_caso_1()
        self.manual_caso_1(manual, ['45', '35', '20'])
        vacia = crear_empresa('Panaderia Luna', 'unidades', TipoPeriodo.MENSUAL)
        html = self.client.get(reverse('participacion')).content.decode()
        estados = {
            empresa.pk: re.search(
                rf'href="/participacion/\?empresa={empresa.pk}">.*?class="insignia[^>]*>(.*?)</span>', html, re.S
            )[1]
            for empresa in (calculada, manual, vacia)
        }
        self.assertEqual(estados, {
            calculada.pk: 'Porcentajes calculados',
            manual.pk: 'Porcentajes manuales',
            vacia.pk: 'Falta registrar el historial',
        })

    def test_las_tarjetas_no_consultan_por_cada_empresa(self):
        self.crear_caso_2()
        with CaptureQueriesContext(connection) as con_una:
            self.client.get(reverse('participacion'))
        for i in range(4):
            crear_empresa(f'Otra {i}', 'unidades', TipoPeriodo.MENSUAL)
        with self.assertNumQueries(len(con_una)):
            self.client.get(reverse('participacion'))

    def test_tabla_en_calculados_y_en_manuales(self):
        empresa = self.crear_caso_2()
        self.assertEqual(self.tabla(self.client.get(self.url(empresa))), [
            ['Categoría', 'Unidades', 'Participación'],
            ['Bebidas', '885', '60,04 %'],
            ['Jugo', '589', '66,55 %'],
            ['Agua', '296', '33,45 %'],
            ['Snacks', '589', '39,96 %'],
            ['Total', '1 474', '100,00 %'],
        ])
        respuesta = self.client.post(self.url(empresa), self.datos_caso_2(), follow=True)
        self.assertEqual(self.tabla(respuesta), [
            ['Categoría', 'Participación'],
            ['Bebidas', '60,00 %'],
            ['Jugo', '70,00 %'],
            ['Agua', '30,00 %'],
            ['Snacks', '40,00 %'],
            ['Total', '100,00 %'],
        ])

    def test_el_ancho_de_la_barra_lleva_punto_decimal(self):
        html = self.client.get(self.url(self.crear_caso_2())).content.decode()
        self.assertEqual(
            re.findall(r'style="width: (.*?)"', html), ['60.04%', '66.55%', '33.45%', '39.96%']
        )

    def test_el_total_sin_ventas_es_cero(self):
        empresa = self.crear_con_ventas([('A', None, [0] * 5), ('B', 'P1', [0] * 5)])
        respuesta = self.client.get(self.url(empresa))
        self.assertEqual(self.tabla(respuesta)[-1], ['Total', '0', '0,00 %'])
        self.assertContains(respuesta, 'Todavía no hay ventas registradas.')
        self.assertNotContains(respuesta, self.REMANENTE)

    def test_una_sola_categoria(self):
        empresa = self.crear_con_ventas([('A', None, [10] * 5)])
        respuesta = self.client.get(self.url(empresa))
        self.assertEqual(self.tabla(respuesta)[1:], [['A', '50', '100,00 %'], ['Total', '50', '100,00 %']])
        self.assertNotContains(respuesta, 'Todavía no hay ventas registradas.')

    def test_muchas_categorias_con_nombres_largos(self):
        nombres = [f'{"Nombre largo " * 6}{i}' for i in range(20)]
        empresa = self.crear_con_ventas([(nombre, None, [1] * 5) for nombre in nombres])
        filas = self.tabla(self.client.get(self.url(empresa)))
        self.assertEqual([fila[0] for fila in filas[1:-1]], nombres)
        self.assertEqual(filas[-1], ['Total', '100', '100,00 %'])

    def test_un_grupo_sin_ventas_empieza_vacio(self):
        """La categoría sí tiene un 0 % calculado; el reparto entre sus productos, no."""
        empresa = self.crear_con_ventas([('A', None, [10] * 5), ('B', 'P1', [0] * 5)])
        html = self.client.get(self.url_editar(empresa)).content.decode()
        self.assertEqual(re.findall(r'name="porcentaje_\d+_0" value="(.*?)"', html), ['100,00', '0,00'])
        self.assertNotRegex(html, r'name="porcentaje_\d+_[1-9]\d*" value=')

    def test_sin_categorias_la_edicion_muestra_el_aviso(self):
        empresa = crear_empresa('Panaderia Luna', 'unidades', TipoPeriodo.MENSUAL)
        respuesta = self.client.get(self.url_editar(empresa))
        self.assertContains(respuesta, 'Esta empresa todavía no tiene categorías.')
        self.assertNotContains(respuesta, 'value="guardar_manual"')

    def test_el_grafico_y_la_tabla_son_los_dos_cuadros_de_su_fila(self):
        """El gráfico (HU-16) va antes de la tabla."""
        html = self.client.get(self.url(self.crear_caso_2())).content.decode()
        fila = html.split('<div class="grafico-y-tabla">')[1].split('<details')[0]
        self.assertEqual(
            re.findall(r'<section[^>]*aria-labelledby="(.*?)"', fila),
            ['titulo-circulo', 'titulo-participacion'],
        )
        self.assertNotIn('HU-16', html)

    def test_usar_manual_sin_guardados_abre_la_edicion(self):
        empresa = self.crear_caso_2()
        respuesta = self.client.post(self.url(empresa), {'accion': 'usar_manual'})
        self.assertRedirects(respuesta, self.url_editar(empresa))
        self.assertEqual(self.modo(empresa), 'CALCULADA')

    def dejar_de_servir(self, cambio):
        """Guarda los manuales del Caso 2 y cambia sus líneas. Devuelve la empresa."""
        empresa = self.crear_caso_2()
        self.client.post(self.url(empresa), self.datos_caso_2())
        {
            'nueva categoria': lambda: crear_categoria(empresa, 'Dulces'),
            'nuevo producto': lambda: crear_producto(self.bebidas, 'Te'),
            'categoria borrada': self.snacks.delete,
            'producto borrado': self.agua.delete,
        }[cambio]()
        return empresa

    MOTIVOS = {
        'nueva categoria': 'Falta el porcentaje de «Dulces».',
        'nuevo producto': 'Falta el porcentaje de «Te».',
        'categoria borrada': 'Los porcentajes deben sumar 100 %; suman 60,00 %.',
        'producto borrado': 'Productos de «Bebidas»: Los porcentajes deben sumar 100 %; suman 70,00 %.',
    }

    def test_manuales_en_uso_que_ya_no_sirven(self):
        for cambio, motivo in self.MOTIVOS.items():
            with self.subTest(cambio=cambio):
                empresa = self.dejar_de_servir(cambio)
                respuesta = self.client.get(self.url(empresa))
                self.assertEqual(self.en_uso(respuesta), ['Manuales'])
                self.assertContains(respuesta, self.YA_NO_SIRVEN)
                self.assertContains(respuesta, motivo)
                self.assertContains(respuesta, '>Corregir porcentajes</a>', count=1)
                self.assertNotContains(respuesta, '>Editar</a>')
                self.assertNotContains(respuesta, 'id="titulo-participacion"')
                empresa.delete()

    def test_usar_manuales_que_ya_no_sirven_abre_la_edicion(self):
        """Sin proyección, cambiar_modo_participacion no lo comprueba: lo hace la pantalla."""
        for cambio, motivo in self.MOTIVOS.items():
            with self.subTest(cambio=cambio):
                empresa = self.dejar_de_servir(cambio)
                self.client.post(self.url(empresa), {'accion': 'usar_calculada'})
                respuesta = self.client.post(self.url(empresa), {'accion': 'usar_manual'}, follow=True)
                self.assertRedirects(respuesta, self.url_editar(empresa))
                self.assertContains(respuesta, motivo)
                self.assertContains(respuesta, f'name="porcentaje_{self.bebidas.id}_0" value="60,00"')
                self.assertNotContains(respuesta, 'Ahora usas la participación manual que ya habías guardado.')
                self.assertEqual(self.modo(empresa), 'CALCULADA')
                empresa.delete()

    def test_la_linea_nueva_sale_vacia_y_se_puede_corregir(self):
        empresa = self.dejar_de_servir('nueva categoria')
        dulces = empresa.categorias.get(nombre='Dulces')
        html = self.client.get(self.url_editar(empresa)).content.decode()
        self.assertIn(f'name="porcentaje_{self.snacks.id}_0" value="40,00"', html)
        self.assertNotIn(f'name="porcentaje_{dulces.id}_0" value=', html)
        datos = {**self.datos_caso_2(snacks='30'), f'porcentaje_{dulces.id}_0': '10'}
        respuesta = self.client.post(self.url_editar(empresa), datos, follow=True)
        self.assertRedirects(respuesta, self.url(empresa))
        self.assertNotContains(respuesta, self.YA_NO_SIRVEN)
        self.assertEqual(self.tabla(respuesta)[-2:], [['Dulces', '10,00 %'], ['Total', '100,00 %']])

    # Menu y formulario

    def test_menu_marca_participacion_como_activa(self):
        respuesta = self.client.get(self.url(self.crear_caso_2()))
        self.assertContains(
            respuesta, '<a href="/participacion/" class="menu-opcion activa" aria-current="page">'
        )

    def test_formulario_convierte_a_fraccion(self):
        empresa = self.crear_caso_2()
        form = ParticipacionForm(
            empresa.categorias.prefetch_related('productos'),
            self.datos_caso_2(bebidas='45,50', snacks='54,50'),
        )
        self.assertTrue(form.is_valid(), form.errors)
        fracciones = form.fracciones()
        self.assertEqual(fracciones[(self.bebidas.id, None)], Decimal('0.4550'))
        self.assertEqual(fracciones[(self.bebidas.id, self.jugo.id)], Decimal('0.7000'))
        self.assertEqual(len(fracciones), 4)


class CategoriasPantallaTests(TestCase):
    """HU-03 (TI-03.2): pantalla de categorías con sus productos."""

    @classmethod
    def setUpTestData(cls):
        cls.usuario = crear_usuario()

    def setUp(self):
        self.client.force_login(self.usuario)
        self.empresa = crear_empresa('Ferreteria Sol', 'unidades', TipoPeriodo.MENSUAL)
        self.presupuesto = self.empresa.presupuestos.get()
        self.url_lista = reverse('categoria_lista', args=[self.empresa.pk])
        self.url_crear = reverse('categoria_crear', args=[self.empresa.pk])

    def url_producto(self, categoria):
        return reverse('producto_crear', args=[categoria.pk])

    def enviar_producto(self, categoria, nombre, **kwargs):
        return self.client.post(
            self.url_producto(categoria), {f'producto-{categoria.pk}-nombre': nombre}, **kwargs
        )

    def test_nombres_de_url(self):
        self.assertEqual(reverse('categoria_empresas'), '/categorias/')
        self.assertEqual(self.url_lista, f'/empresas/{self.empresa.pk}/categorias/')
        self.assertEqual(self.url_crear, f'/empresas/{self.empresa.pk}/categorias/nueva/')
        categoria = crear_categoria(self.empresa, 'Bebidas')
        self.assertEqual(self.url_producto(categoria), f'/categorias/{categoria.pk}/productos/nuevo/')

    def test_exige_sesion(self):
        categoria = crear_categoria(self.empresa, 'Bebidas')
        self.client.logout()
        for url in (reverse('categoria_empresas'), self.url_lista, self.url_crear,
                    self.url_producto(categoria)):
            with self.subTest(url=url):
                respuesta = self.client.get(url)
                self.assertRedirects(respuesta, f"{reverse('login')}?next={url}")

    def test_elegir_empresa(self):
        respuesta = self.client.get(reverse('categoria_empresas'))
        self.assertEqual(respuesta.status_code, 200)
        self.assertTemplateUsed(respuesta, 'web/categorias/empresas.html')
        self.assertTemplateUsed(respuesta, 'web/base.html')
        self.assertContains(respuesta, 'Ferreteria Sol')
        self.assertContains(respuesta, f'href="{self.url_lista}"')

    def test_elegir_empresa_sin_empresas(self):
        Empresa.objects.all().delete()
        respuesta = self.client.get(reverse('categoria_empresas'))
        self.assertContains(respuesta, 'Todavía no hay empresas registradas.')
        self.assertContains(respuesta, f'href="{reverse("empresa_crear")}"')

    def test_lista_categorias_con_y_sin_productos_en_su_orden(self):
        # Criterio 1 (PA-03.1).
        snacks = crear_categoria(self.empresa, 'Snacks')
        bebidas = crear_categoria(self.empresa, 'Bebidas')
        crear_producto(bebidas, 'Jugo')
        crear_producto(bebidas, 'Agua')
        respuesta = self.client.get(self.url_lista)
        self.assertEqual(respuesta.status_code, 200)
        self.assertTemplateUsed(respuesta, 'web/categorias/lista.html')
        self.assertTemplateUsed(respuesta, 'web/base.html')
        html = respuesta.content.decode()
        self.assertLess(html.index('Snacks'), html.index('Bebidas'))
        self.assertLess(html.index('Jugo'), html.index('Agua'))
        self.assertContains(respuesta, 'Se vende sola', count=1)
        self.assertContains(respuesta, f'name="producto-{snacks.pk}-nombre"')
        self.assertContains(respuesta, f'name="producto-{bebidas.pk}-nombre"')
        self.assertContains(respuesta, f'action="{self.url_crear}"')

    def test_empresa_o_categoria_inexistente_da_404(self):
        self.assertEqual(self.client.get(reverse('categoria_lista', args=[999999])).status_code, 404)
        self.assertEqual(
            self.client.post(reverse('categoria_crear', args=[999999]), {'nombre': 'X'}).status_code, 404
        )
        self.assertEqual(
            self.client.post(reverse('producto_crear', args=[999999]), {}).status_code, 404
        )

    def test_crear_categoria(self):
        # Criterios 1 y 2: la nueva queda al final.
        crear_categoria(self.empresa, 'Bebidas')
        respuesta = self.client.post(self.url_crear, {'nombre': '  Snacks  '}, follow=True)
        self.assertRedirects(respuesta, self.url_lista)
        self.assertContains(respuesta, 'Categoría registrada.')
        nueva = self.empresa.categorias.get(nombre='Snacks')
        self.assertEqual(nueva.orden, 2)

    def test_crear_solo_por_post(self):
        categoria = crear_categoria(self.empresa, 'Bebidas')
        self.assertEqual(self.client.get(self.url_crear).status_code, 405)
        self.assertEqual(self.client.get(self.url_producto(categoria)).status_code, 405)

    def test_agregar_productos_en_cualquier_momento(self):
        # Criterio 2 (PA-03.2): a una categoría con productos y a una sin productos ni datos.
        bebidas = crear_categoria(self.empresa, 'Bebidas')
        crear_producto(bebidas, 'Jugo')
        snacks = crear_categoria(self.empresa, 'Snacks')
        respuesta = self.enviar_producto(bebidas, 'Agua', follow=True)
        self.assertRedirects(respuesta, self.url_lista)
        self.assertContains(respuesta, 'Producto registrado.')
        self.assertEqual(bebidas.productos.get(nombre='Agua').orden, 2)
        self.enviar_producto(snacks, 'Papas')
        self.assertTrue(snacks.productos.filter(nombre='Papas').exists())

    def test_primer_producto_con_datos_como_categoria_se_rechaza(self):
        # Criterio 2, D-H5: la categoría ya tiene precio como línea.
        snacks = crear_categoria(self.empresa, 'Snacks')
        PrecioLinea.objects.create(presupuesto=self.presupuesto, categoria=snacks, precio=Decimal('2.50'))
        respuesta = self.enviar_producto(snacks, 'Papas')
        self.assertEqual(respuesta.status_code, 200)
        self.assertContains(respuesta, MENSAJE_PRIMER_PRODUCTO.format(categoria='Snacks'))
        self.assertFalse(snacks.productos.exists())

    def test_categoria_repetida_no_se_guarda(self):
        # Criterio 3 (PA-03.3), con otras mayúsculas y espacios.
        crear_categoria(self.empresa, 'Bebidas')
        respuesta = self.client.post(self.url_crear, {'nombre': '  BEBIDAS '})
        self.assertEqual(respuesta.status_code, 200)
        self.assertContains(respuesta, 'Ya existe una categoría con ese nombre en esta empresa.')
        self.assertEqual(self.empresa.categorias.count(), 1)

    def test_producto_repetido_no_se_guarda_y_el_error_va_en_su_categoria(self):
        bebidas = crear_categoria(self.empresa, 'Bebidas')
        crear_producto(bebidas, 'Jugo')
        snacks = crear_categoria(self.empresa, 'Snacks')
        respuesta = self.enviar_producto(bebidas, ' jugo ')
        self.assertEqual(respuesta.status_code, 200)
        self.assertContains(respuesta, 'Ya existe un producto con ese nombre en esta categoría.', count=1)
        self.assertEqual(bebidas.productos.count(), 1)
        self.assertFalse(snacks.productos.exists())

    def test_mismo_nombre_en_otra_empresa_o_categoria(self):
        bebidas = crear_categoria(self.empresa, 'Bebidas')
        crear_producto(bebidas, 'Jugo')
        snacks = crear_categoria(self.empresa, 'Snacks')
        otra = crear_empresa('Otra Empresa', 'unidades', TipoPeriodo.MENSUAL)
        self.client.post(reverse('categoria_crear', args=[otra.pk]), {'nombre': 'Bebidas'})
        self.enviar_producto(snacks, 'Jugo')
        self.assertTrue(otra.categorias.filter(nombre='Bebidas').exists())
        self.assertTrue(snacks.productos.filter(nombre='Jugo').exists())

    def test_menu_marca_categorias_como_activa(self):
        for url in (reverse('categoria_empresas'), self.url_lista):
            with self.subTest(url=url):
                respuesta = self.client.get(url)
                self.assertContains(
                    respuesta,
                    f'<a href="{reverse("categoria_empresas")}" class="menu-opcion activa" aria-current="page">',
                )

    # F-A19 (TI-00.6): elegir empresa

    def tarjeta(self, empresa):
        """El texto de la tarjeta de una empresa en "Categorías y productos", sin etiquetas."""
        html = self.client.get(reverse('categoria_empresas')).content.decode()
        direccion = re.escape(reverse('categoria_lista', args=[empresa.pk]))
        tarjeta = re.search(rf'<a class="tarjeta-elegir" href="{direccion}">(.*?)</a>', html, re.S).group(1)
        return ' '.join(re.sub(r'<[^>]+>', ' ', tarjeta).split())

    def test_tarjeta_segun_sus_categorias(self):
        self.assertEqual(self.tarjeta(self.empresa), 'F Ferreteria Sol Sin categorías Falta registrar')
        crear_producto(crear_categoria(self.empresa, 'Uno'), 'No se ve')
        self.assertEqual(self.tarjeta(self.empresa), 'F Ferreteria Sol 1 categoría Uno')
        for nombre in ('Dos', 'Tres', 'Cuatro', 'Cinco'):
            crear_categoria(self.empresa, nombre)
        self.assertEqual(
            self.tarjeta(self.empresa), 'F Ferreteria Sol 5 categorías Uno Dos Tres Cuatro Cinco'
        )
        # Desde seis salen las cuatro primeras.
        for nombre in ('Seis', 'Siete', 'Ocho', 'Nueve'):
            crear_categoria(self.empresa, nombre)
        self.assertEqual(
            self.tarjeta(self.empresa), 'F Ferreteria Sol 9 categorías Uno Dos Tres Cuatro y 5 más'
        )

    def test_elegir_solo_muestra_las_empresas_del_contador(self):
        contador = crear_usuario(Rol.CONTADOR, 'contador')
        crear_categoria(self.empresa, 'Secreta')
        propia = crear_empresa('Propia', 'cajas', TipoPeriodo.MENSUAL, usuario=contador)
        self.client.force_login(contador)
        respuesta = self.client.get(reverse('categoria_empresas'))
        self.assertContains(respuesta, 'class="tarjeta-elegir"', count=1)
        self.assertContains(respuesta, propia.nombre)
        self.assertNotContains(respuesta, 'Ferreteria Sol')
        self.assertNotContains(respuesta, 'Secreta')

    def consultas(self, url):
        with CaptureQueriesContext(connection) as capturadas:
            self.assertEqual(self.client.get(url).status_code, 200)
        return len(capturadas)

    def test_mismas_consultas_con_mas_empresas_y_mas_categorias(self):
        crear_producto(crear_categoria(self.empresa, 'Uno'), 'P')
        crear_categoria(self.empresa, 'Dos')
        urls = (reverse('categoria_empresas'), self.url_lista)
        antes = [self.consultas(url) for url in urls]
        for numero in range(6):
            crear_producto(crear_categoria(self.empresa, f'C{numero}'), 'P')
            crear_categoria(self.empresa, f'S{numero}')
            crear_categoria(crear_empresa(f'E{numero}', 'cajas', TipoPeriodo.MENSUAL), 'X')
        self.assertEqual([self.consultas(url) for url in urls], antes)

    # F-A19: las categorías de una empresa

    def cuadros(self, respuesta=None):
        """[(texto del cuadro, tiene el campo para agregar un producto)] de cada categoría."""
        html = (respuesta or self.client.get(self.url_lista)).content.decode()
        return [
            (' '.join(re.sub(r'<[^>]+>', ' ', cuadro).split()), '-nombre"' in cuadro)
            for cuadro in re.findall(r'<article class="tarjeta-categoria">(.*?)</article>', html, re.S)
        ]

    def test_cada_categoria_en_su_cuadro_con_su_numero_y_sus_productos(self):
        bebidas = crear_categoria(self.empresa, 'Bebidas')
        for nombre in ('Jugo', 'Agua'):
            crear_producto(bebidas, nombre)
        crear_producto(crear_categoria(self.empresa, 'Panes'), 'Integral')
        crear_categoria(self.empresa, 'Snacks')
        self.assertEqual(self.cuadros(), [
            ('1 Bebidas 2 productos Jugo Agua Nuevo producto en Bebidas Agregar', True),
            ('2 Panes 1 producto Integral Nuevo producto en Panes Agregar', True),
            ('3 Snacks Se vende sola Nuevo producto en Snacks Agregar', True),
        ])
        respuesta = self.client.get(self.url_lista)
        self.assertContains(respuesta, '3 categorías y 3 productos.')
        # "Nueva categoría" va después de la última.
        html = respuesta.content.decode()
        self.assertGreater(html.index('Nueva categoría'), html.rindex('</article>'))

    def test_cuenta_en_singular_y_sin_productos(self):
        crear_producto(crear_categoria(self.empresa, 'Uno'), 'P')
        self.assertContains(self.client.get(self.url_lista), '1 categoría y 1 producto.')
        Producto.objects.all().delete()
        self.assertContains(self.client.get(self.url_lista), '1 categoría, sin productos.')

    def test_sin_categorias_dice_que_hacer_primero(self):
        respuesta = self.client.get(self.url_lista)
        self.assertContains(respuesta, 'Esta empresa todavía no tiene categorías.')
        self.assertContains(respuesta, f'action="{self.url_crear}"')
        self.assertEqual(self.cuadros(respuesta), [])
        self.assertNotContains(respuesta, 'El número es el orden')

    AVISO = 'Ya tiene ventas, precio o participación a su nombre, por eso no admite productos.'

    def test_la_que_ya_no_admite_productos_lo_dice_de_entrada(self):
        datos = {
            'ventas': lambda c: servicios.agregar_periodo(self.presupuesto, 'P1', {(c.pk, None): 5}),
            'precio': lambda c: PrecioLinea.objects.create(presupuesto=self.presupuesto, categoria=c, precio=2),
            'participacion': lambda c: ParticipacionManual.objects.create(
                presupuesto=self.presupuesto, categoria=c, porcentaje=1),
        }
        for dato, guardar in datos.items():
            with self.subTest(dato=dato):
                Categoria.objects.all().delete()
                categoria = crear_categoria(self.empresa, 'Snacks')
                self.assertTrue(self.cuadros()[0][1])
                guardar(categoria)
                self.assertEqual(self.cuadros(), [(f'1 Snacks Se vende sola {self.AVISO}', False)])
                # Al enviar desde una página vieja se comprueba igual, y se ve el motivo.
                respuesta = self.enviar_producto(categoria, 'Papas')
                self.assertContains(respuesta, MENSAJE_PRIMER_PRODUCTO.format(categoria='Snacks'), count=1)
                self.assertFalse(categoria.productos.exists())

    def test_con_precio_en_un_producto_sigue_admitiendo_otros(self):
        bebidas = crear_categoria(self.empresa, 'Bebidas')
        PrecioLinea.objects.create(
            presupuesto=self.presupuesto, categoria=bebidas, producto=crear_producto(bebidas, 'Jugo'), precio=2
        )
        self.assertTrue(self.cuadros()[0][1])
        self.assertNotContains(self.client.get(self.url_lista), self.AVISO)

    def test_con_error_conserva_lo_escrito_y_lleva_a_esa_casilla(self):
        bebidas = crear_categoria(self.empresa, 'Bebidas')
        crear_categoria(self.empresa, 'Snacks')
        crear_producto(bebidas, 'Jugo')
        for respuesta, campo in (
            (self.enviar_producto(bebidas, 'jugo'), f'name="producto-{bebidas.pk}-nombre"'),
            (self.client.post(self.url_crear, {'nombre': 'bebidas'}), 'name="nombre"'),
        ):
            with self.subTest(campo=campo):
                casillas = re.findall(r'<input type="text"[^>]*>', respuesta.content.decode())
                self.assertEqual([campo in c for c in casillas if ' autofocus' in c], [True])
                casilla = next(c for c in casillas if campo in c)
                self.assertRegex(casilla, r'value="(jugo|bebidas)"')
                self.assertIn('aria-invalid="true"', casilla)
        self.assertNotIn(' autofocus', self.client.get(self.url_lista).content.decode())

    def test_los_nombres_se_escapan(self):
        categoria = crear_categoria(self.empresa, '<b>Uno</b>')
        crear_producto(categoria, '<i>Dos</i>')
        for url in (reverse('categoria_empresas'), self.url_lista):
            respuesta = self.client.get(url)
            self.assertContains(respuesta, '&lt;b&gt;Uno&lt;/b&gt;')
            self.assertNotContains(respuesta, '<b>Uno')
            self.assertNotContains(respuesta, '<i>Dos')


class ProyeccionUnidadesTests(TestCase):
    """HU-09 (TI-09.2): tabla de proyeccion de unidades en pantalla.

    Los datos de los casos del PLAN solo aparecen aqui, en las pruebas (regla 3.3).
    """

    CASO_1 = [850, 920, 980, 1080, 1170]
    JUGO = [84, 92, 91, 102, 108, 112]
    AGUA = [42, 46, 46, 51, 54, 57]
    SNACKS = [84, 92, 91, 102, 108, 112]
    NEGATIVO = [500, 400, 300, 200, 100]

    @classmethod
    def setUpTestData(cls):
        cls.usuario = crear_usuario()

    def setUp(self):
        self.client.force_login(self.usuario)

    def crear(self, nombre, lineas):
        """lineas: lista de (categoria, producto o None, unidades por periodo)."""
        empresa = crear_empresa(nombre, 'unidades', TipoPeriodo.MENSUAL)
        presupuesto = empresa.presupuestos.get()
        categorias, productos = {}, {}
        periodos = [
            PeriodoHistorico.objects.create(presupuesto=presupuesto, numero=x, etiqueta=f'M{x}')
            for x in range(1, len(lineas[0][2]) + 1)
        ]
        for nombre_categoria, nombre_producto, unidades in lineas:
            if nombre_categoria not in categorias:
                categorias[nombre_categoria] = crear_categoria(empresa, nombre_categoria)
            categoria = categorias[nombre_categoria]
            producto = None
            if nombre_producto:
                producto = crear_producto(categoria, nombre_producto)
            for periodo, valor in zip(periodos, unidades):
                VentaHistorica.objects.create(
                    periodo=periodo, categoria=categoria, producto=producto, unidades=valor
                )
        return empresa, presupuesto

    def caso_1(self):
        return self.crear('Empresa impar', [('Linea', None, self.CASO_1)])

    def caso_2(self):
        return self.crear('Empresa par', [
            ('Bebidas', 'Jugo', self.JUGO),
            ('Bebidas', 'Agua', self.AGUA),
            ('Snacks', None, self.SNACKS),
        ])

    def url(self, empresa):
        return f"{reverse('proyeccion_unidades')}?empresa={empresa.pk}"

    def proyectar(self, empresa, horizonte, follow=True):
        return self.client.post(self.url(empresa), {'horizonte': horizonte}, follow=follow)

    def unidades_en_tabla(self, respuesta):
        """Unidades de cada periodo. Solo lee las que llevan su espacio de miles (F-A10)."""
        valores = [valor for _, valor in leer_lista(respuesta)[:-1]]
        for valor in valores:
            self.assertRegex(valor, r'^−?\d{1,3}( \d{3})*$')
        return [int(valor.replace(' ', '').replace('−', '-')) for valor in valores]

    # Rutas y acceso

    def test_url_acordada(self):
        self.assertEqual(reverse('proyeccion_unidades'), '/proyeccion/unidades/')

    def test_sin_sesion_redirige_al_login(self):
        self.client.logout()
        respuesta = self.client.get(reverse('proyeccion_unidades'))
        self.assertRedirects(respuesta, '/login/?next=/proyeccion/unidades/')

    def test_empresa_inexistente_o_no_numerica_da_404(self):
        for valor in ('99999', 'abc'):
            with self.subTest(valor=valor):
                respuesta = self.client.get(f"{reverse('proyeccion_unidades')}?empresa={valor}")
                self.assertEqual(respuesta.status_code, 404)

    def test_formulario_parte_del_horizonte_del_presupuesto(self):
        empresa, presupuesto = self.caso_1()
        respuesta = self.client.get(self.url(empresa))
        self.assertContains(respuesta, 'name="horizonte" value="3"')
        self.assertNotContains(respuesta, '<tbody>')

    # CP-03 (criterios 1 y 2)

    def test_cp_03_caso_1(self):
        empresa, presupuesto = self.caso_1()
        respuesta = self.proyectar(empresa, 3)
        self.assertContains(respuesta, 'Proyección guardada.')
        self.assertEqual(self.unidades_en_tabla(respuesta), [1240, 1320, 1400])
        self.assertEqual(leer_lista(respuesta)[0], ('M6', '1 240'))
        self.assertEqual(leer_lista(respuesta)[-1], ('Total', '3 960'))
        proyeccion = presupuesto.proyecciones.get()
        self.assertTrue(proyeccion.vigente)
        # Por periodo: la fila del total y la de su unica linea (HU-13).
        self.assertEqual(proyeccion.detalles.count(), 6)
        presupuesto.refresh_from_db()
        self.assertEqual(presupuesto.horizonte, 3)

    def test_cp_03_caso_2(self):
        empresa, presupuesto = self.caso_2()
        respuesta = self.proyectar(empresa, 4)
        self.assertEqual(self.unidades_en_tabla(respuesta), [296, 310, 325, 339])
        self.assertEqual(leer_lista(respuesta)[-1], ('Total', '1 270'))
        respuesta = self.proyectar(empresa, 3)
        self.assertEqual(self.unidades_en_tabla(respuesta), [296, 310, 325])

    # Criterio 4

    def test_horizonte_fuera_de_rango_no_proyecta(self):
        empresa, presupuesto = self.caso_1()
        for valor in ('0', '13', 'abc', ''):
            with self.subTest(valor=valor):
                respuesta = self.proyectar(empresa, valor)
                self.assertContains(respuesta, 'Escribe un número entero de 1 a 12.')
                self.assertFalse(presupuesto.proyecciones.exists())

    def test_horizonte_12_y_aviso_de_incertidumbre(self):
        empresa, presupuesto = self.caso_1()
        respuesta = self.proyectar(empresa, 12)
        self.assertEqual(len(self.unidades_en_tabla(respuesta)), 12)
        self.assertContains(respuesta, 'Mientras más lejana es la proyección, mayor es la incertidumbre.')

    # CP-05 (criterio 5)

    def test_cp_05_negativos_no_se_guardan(self):
        empresa, presupuesto = self.crear('Empresa en baja', [('Linea', None, self.NEGATIVO)])
        respuesta = self.proyectar(empresa, 3, follow=False)
        self.assertEqual(respuesta.status_code, 200)
        self.assertEqual(self.unidades_en_tabla(respuesta), [0, -100, -200])
        self.assertContains(respuesta, 'no se guardó')
        # Los periodos X = 7 y X = 8; el 0 de X = 6 es válido y no se nombra.
        self.assertContains(respuesta, 'Salen negativos: M7 y M8. No se reemplazan por 0.', count=1)
        self.assertContains(respuesta, 'Mientras más lejana es la proyección')
        self.assertFalse(presupuesto.proyecciones.exists())

    # Cifras que no entran en la base (F-H4)

    LIMITE = 2147483647
    NO_SE_GUARDO = 'La proyección no se guardó: hay cifras demasiado grandes.'
    SIGUE_LA_ANTERIOR = 'Sigue guardada la proyección anterior.'

    def test_unidades_en_el_limite_se_guardan(self):
        empresa, _ = self.crear('Empresa enorme', [('Linea', None, [self.LIMITE] * 5)])
        respuesta = self.proyectar(empresa, 1)
        self.assertContains(respuesta, 'Proyección guardada.')
        self.assertEqual(self.unidades_en_tabla(respuesta), [self.LIMITE])

    def test_cifras_demasiado_grandes_dan_un_mensaje(self):
        casos = {
            'unidades': ([self.LIMITE - resta for resta in (5, 4, 3, 2, 1)], None, 2),
            'sumatorias': ([self.LIMITE] * 36, None, 1),
            'montos': ([self.LIMITE] * 5, Decimal('1000'), 1),
        }
        for caso, (serie, precio, horizonte) in casos.items():
            with self.subTest(caso=caso):
                empresa, presupuesto = self.crear(f'Empresa {caso}', [('Linea', None, serie)])
                if precio:
                    clave = (empresa.categorias.get().pk, None)
                    servicios.guardar_precios(presupuesto, {clave: precio})
                respuesta = self.proyectar(empresa, horizonte, follow=False)
                self.assertContains(respuesta, self.NO_SE_GUARDO, count=1)
                self.assertContains(
                    respuesta, f'href="{reverse("historial_lista", args=[empresa.pk])}"'
                )
                self.assertContains(
                    respuesta, f'href="{reverse("precio_lista", args=[empresa.pk])}"'
                )
                self.assertNotContains(respuesta, self.SIGUE_LA_ANTERIOR)
                self.assertNotContains(respuesta, 'Proyección guardada.')
                self.assertFalse(presupuesto.proyecciones.exists())

    def test_con_cifras_demasiado_grandes_sigue_la_anterior(self):
        empresa, presupuesto = self.caso_1()
        self.proyectar(empresa, 3)
        anterior = presupuesto.proyecciones.get()
        VentaHistorica.objects.filter(periodo__presupuesto=presupuesto, periodo__numero=5).update(
            unidades=self.LIMITE
        )
        respuesta = self.proyectar(empresa, 3, follow=False)
        self.assertContains(respuesta, self.NO_SE_GUARDO, count=1)
        self.assertContains(respuesta, self.SIGUE_LA_ANTERIOR, count=1)
        self.assertContains(respuesta, 'Tendencia de las ventas')
        self.assertEqual(self.unidades_en_tabla(respuesta), [1240, 1320, 1400])
        self.assertEqual(presupuesto.proyecciones.get(), anterior)
        # Al volver a abrir la pantalla ya no sale el mensaje.
        self.assertNotContains(self.client.get(self.url(empresa)), self.NO_SE_GUARDO)

    # Proyeccion vigente

    def test_get_muestra_la_vigente_y_la_anterior_deja_de_serlo(self):
        empresa, presupuesto = self.caso_1()
        self.proyectar(empresa, 3)
        self.proyectar(empresa, 2)
        respuesta = self.client.get(self.url(empresa))
        self.assertContains(respuesta, 'Tendencia de las ventas')
        self.assertEqual(self.unidades_en_tabla(respuesta), [1240, 1320])
        self.assertEqual(presupuesto.proyecciones.filter(vigente=True).count(), 1)
        self.assertEqual(presupuesto.proyecciones.count(), 2)
        self.assertNotContains(respuesta, 'No aplica')

    # Nombres de los periodos (HU-11, TI-11.3)

    def nombrar(self, presupuesto, *ultimos):
        """Cambia los nombres de los periodos 4 y 5 del historial, sin proyectar."""
        for numero, etiqueta in enumerate(ultimos, start=4):
            presupuesto.periodos_historicos.filter(numero=numero).update(etiqueta=etiqueta)

    def test_la_guardada_conserva_sus_nombres_hasta_proyectar_otra_vez(self):
        empresa, presupuesto = self.caso_1()
        self.proyectar(empresa, 1)
        self.nombrar(presupuesto, 'Noviembre 2026', 'Diciembre 2026')
        self.assertEqual(leer_lista(self.client.get(self.url(empresa)))[0][0], 'M6')
        respuesta = self.proyectar(empresa, 1)
        self.assertEqual(leer_lista(respuesta)[0][0], 'Enero 2027')
        self.assertNotContains(respuesta, '<td>M6</td>')

    def test_un_nombre_de_60_caracteres_se_guarda(self):
        """El primero entra justo en la base; el segundo tendría 61 y queda "Periodo 7"."""
        empresa, presupuesto = self.caso_1()
        texto = 'T' * 59
        self.nombrar(presupuesto, f'{texto}7', f'{texto}8')
        respuesta = self.proyectar(empresa, 2)
        self.assertContains(respuesta, 'Proyección guardada.')
        self.assertEqual([nombre for nombre, _ in leer_lista(respuesta)[:-1]], [f'{texto}9', 'Periodo 7'])

    def test_los_negativos_que_no_se_guardan_tambien_llevan_el_nombre(self):
        empresa, presupuesto = self.crear('Empresa en baja', [('Linea', None, self.NEGATIVO)])
        self.nombrar(presupuesto, 'Abril', 'Mayo')
        respuesta = self.proyectar(empresa, 3, follow=False)
        self.assertContains(respuesta, 'no se guardó')
        self.assertEqual([nombre for nombre, _ in leer_lista(respuesta)[:-1]], ['Junio', 'Julio', 'Agosto'])
        self.assertContains(respuesta, 'Salen negativos: julio y agosto.')

    # Historial invalido

    def test_historial_invalido_no_proyecta(self):
        empresa, presupuesto = self.crear('Empresa corta', [('Linea', None, [10, 20, 30])])
        respuesta = self.proyectar(empresa, 3)
        self.assertContains(respuesta, 'No se puede proyectar.')
        self.assertNotContains(respuesta, 'name="horizonte"')
        self.assertFalse(presupuesto.proyecciones.exists())

    # Menu (F-A1)

    def test_menu_marca_proyeccion_como_activa(self):
        empresa, presupuesto = self.caso_1()
        respuesta = self.client.get(self.url(empresa))
        self.assertContains(
            respuesta, '<a href="/proyeccion/unidades/" class="menu-opcion activa" aria-current="page">'
        )

    # Textos (F-A6)

    def test_sin_numero_de_paso_ni_periodo_con_tilde(self):
        """Inicio numera las etapas: estas pantallas ya no dicen "Paso 1" ni "Paso 2"."""
        empresa, presupuesto = self.caso_1()
        # Cada pantalla con un texto propio, para saber que se abrió la parte que se revisa.
        pantallas = [
            (reverse('proyeccion_unidades'), '5 meses registrados'),
            (f"{reverse('proyeccion')}?empresa={empresa.pk}", 'Historial y sumas'),
            (self.url(empresa), 'name="horizonte"'),
        ]
        for url, propio in pantallas:
            respuesta = self.client.get(url)
            with self.subTest(url=url):
                self.assertContains(respuesta, propio)
            for texto in ('Paso 1', 'Paso 2', 'período', 'Período'):
                with self.subTest(url=url, texto=texto):
                    self.assertNotContains(respuesta, texto)

    # Textos (F-A13)

    def test_solo_un_boton_guarda_y_la_vigente_dice_cuando_se_guardo(self):
        """Los demás botones abren esta pantalla y así lo dicen. La hora es la de Ecuador."""
        empresa, presupuesto = self.caso_1()

        def comprobar_enlace(nombre, texto):
            with self.subTest(pantalla=nombre, texto=texto):
                respuesta = self.client.get(reverse(nombre), {'empresa': empresa.pk})
                self.assertContains(respuesta, f'href="{self.url(empresa)}">{texto}</a>', count=1)

        for nombre in ('descuentos', 'contado_credito', 'resumen'):
            comprobar_enlace(nombre, 'Ir a proyectar')
        with self.subTest('el que guarda'):
            guardar = '<button type="submit" class="boton boton-amarillo">Proyectar y guardar</button>'
            self.assertContains(self.client.get(self.url(empresa)), guardar, count=1)

        self.proyectar(empresa, 3)
        # Las 03:15 del 25 en UTC son las 22:15 del 24 en Ecuador.
        presupuesto.proyecciones.update(
            fecha_calculo=datetime(2026, 12, 25, 3, 15, tzinfo=timezone.utc)
        )
        with self.subTest('fecha de la vigente'):
            self.assertContains(
                self.client.get(self.url(empresa)), '>Guardada el 24/12/2026 a las 22:15</span>', count=1
            )
        # Con precio y sin montos guardados, el resumen también lleva a proyectar otra vez.
        PrecioLinea.objects.create(
            presupuesto=presupuesto, categoria=empresa.categorias.get(), precio=Decimal('10')
        )
        comprobar_enlace('resumen', 'Ir a proyectar otra vez')

        # Una proyección con negativos no se guarda: no hay fecha que mostrar.
        negativa, _ = self.crear('Empresa negativa', [('Linea', None, self.NEGATIVO)])
        respuesta = self.proyectar(negativa, 3)
        self.assertContains(respuesta, '>Proyección calculada, sin guardar</h2>')
        self.assertNotContains(respuesta, 'Guardada el')


class PeriodoHistoricoFormTests(TestCase):
    """HU-04 (TI-04.2): formulario de un periodo del historial.

    Las líneas se arman a mano con el formato de lineas_venta (TI-04.1).
    """

    def setUp(self):
        self.empresa = crear_empresa('Empresa Historial', 'unidades', TipoPeriodo.TRIMESTRAL)
        self.bebidas = crear_categoria(self.empresa, 'Bebidas')
        self.jugo = crear_producto(self.bebidas, 'Jugo')
        self.agua = crear_producto(self.bebidas, 'Agua')
        self.snacks = crear_categoria(self.empresa, 'Snacks')
        self.lineas = [
            {'categoria': self.bebidas, 'producto': self.jugo, 'nombre': 'Bebidas / Jugo'},
            {'categoria': self.bebidas, 'producto': self.agua, 'nombre': 'Bebidas / Agua'},
            {'categoria': self.snacks, 'producto': None, 'nombre': 'Snacks'},
        ]
        self.campo_jugo = f'unidades_{self.bebidas.id}_{self.jugo.id}'
        self.campo_agua = f'unidades_{self.bebidas.id}_{self.agua.id}'
        self.campo_snacks = f'unidades_{self.snacks.id}_0'

    def datos(self, **cambios):
        datos = {'etiqueta': 'T1', self.campo_jugo: '84', self.campo_agua: '42', self.campo_snacks: '84'}
        datos.update(cambios)
        return datos

    def formulario(self, **cambios):
        from web.forms import PeriodoHistoricoForm

        return PeriodoHistoricoForm(self.lineas, data=self.datos(**cambios))

    def test_un_campo_por_linea(self):
        from web.forms import PeriodoHistoricoForm

        form = PeriodoHistoricoForm(self.lineas)
        self.assertEqual(
            list(form.fields), ['etiqueta', self.campo_jugo, self.campo_agua, self.campo_snacks]
        )
        self.assertNotIn(f'unidades_{self.bebidas.id}_0', form.fields)
        self.assertEqual(form.fields[self.campo_jugo].label, 'Bebidas / Jugo')
        self.assertEqual(form.fields['etiqueta'].label, 'Nombre del periodo')
        self.assertEqual(list(form.lineas_campos), [self.campo_jugo, self.campo_agua, self.campo_snacks])

    def test_valido_con_cero_y_devuelve_las_unidades(self):
        # Criterio 4: si una línea no vendió se registra 0.
        form = self.formulario(**{self.campo_agua: '0'})
        self.assertTrue(form.is_valid(), form.errors)
        self.assertEqual(form.unidades(), {
            (self.bebidas.id, self.jugo.id): 84,
            (self.bebidas.id, self.agua.id): 0,
            (self.snacks.id, None): 84,
        })
        self.assertTrue(all(type(valor) is int for valor in form.unidades().values()))

    def test_rechaza_unidades_vacias(self):
        # Criterio 3.
        form = self.formulario(**{self.campo_snacks: ''})
        self.assertFalse(form.is_valid())
        self.assertEqual(form.errors[self.campo_snacks], ['Escribe las unidades; si no vendió, escribe 0.'])

    def test_rechaza_unidades_negativas(self):
        # Criterio 3.
        form = self.formulario(**{self.campo_jugo: '-5'})
        self.assertFalse(form.is_valid())
        self.assertEqual(form.errors[self.campo_jugo], ['Las unidades no pueden ser negativas.'])

    def test_rechaza_unidades_no_enteras(self):
        # F-H1: "1.000" pasaba como 1 y "12.000" como 12.
        for valor in ('12,5', '12.5', 'abc', '1.000', '12.000', '1,000'):
            with self.subTest(valor=valor):
                form = self.formulario(**{self.campo_jugo: valor})
                self.assertFalse(form.is_valid())
                self.assertEqual(
                    form.errors[self.campo_jugo],
                    ['Escribe un número entero, sin puntos ni comas, por ejemplo 120.'],
                )

    def test_acepta_el_espacio_de_los_miles(self):
        form = self.formulario(**{self.campo_jugo: '1 000', self.campo_snacks: '12 000'})
        self.assertTrue(form.is_valid(), form.errors)
        self.assertEqual(form.unidades(), {
            (self.bebidas.id, self.jugo.id): 1000,
            (self.bebidas.id, self.agua.id): 42,
            (self.snacks.id, None): 12000,
        })

    def test_limite_de_unidades(self):
        self.assertTrue(self.formulario(**{self.campo_jugo: '2147483647'}).is_valid())
        form = self.formulario(**{self.campo_jugo: '2147483648'})
        self.assertFalse(form.is_valid())
        self.assertEqual(form.errors[self.campo_jugo], ['El número de unidades es demasiado grande.'])

    def test_etiqueta_obligatoria_y_de_hasta_60(self):
        form = self.formulario(etiqueta='')
        self.assertFalse(form.is_valid())
        self.assertEqual(form.errors['etiqueta'], ['Escribe el nombre del periodo.'])
        self.assertFalse(self.formulario(etiqueta='x' * 61).is_valid())
        self.assertTrue(self.formulario(etiqueta='x' * 60).is_valid())

    def test_no_guarda_nada(self):
        form = self.formulario()
        self.assertTrue(form.is_valid())
        form.unidades()
        self.assertFalse(PeriodoHistorico.objects.exists())
        self.assertFalse(VentaHistorica.objects.exists())


class HistorialPantallaTests(TestCase):
    """HU-04 (TI-04.1): tabla editable del historial de ventas."""

    @classmethod
    def setUpTestData(cls):
        cls.usuario = crear_usuario()

    def setUp(self):
        self.client.force_login(self.usuario)
        self.empresa = crear_empresa('Panaderia Luna', 'unidades', TipoPeriodo.TRIMESTRAL)
        self.presupuesto = self.empresa.presupuestos.get()
        self.categoria = crear_categoria(self.empresa, 'Panes')
        self.producto = crear_producto(self.categoria, 'Integral')
        self.sin_productos = crear_categoria(self.empresa, 'Tortas')
        self.campo_producto = f'unidades_{self.categoria.pk}_{self.producto.pk}'
        self.campo_categoria = f'unidades_{self.sin_productos.pk}_0'
        self.url_lista = reverse('historial_lista', args=[self.empresa.pk])
        self.url_nuevo = reverse('historial_periodo_nuevo', args=[self.empresa.pk])
        self.url_eliminar = reverse('historial_eliminar_ultimo', args=[self.empresa.pk])

    def url_editar(self, numero):
        return reverse('historial_periodo_editar', args=[self.empresa.pk, numero])

    def datos(self, etiqueta='Trimestre 1', producto='12', categoria='7'):
        return {'etiqueta': etiqueta, self.campo_producto: producto, self.campo_categoria: categoria}

    def registrar(self, cuantos):
        from core.servicios import agregar_periodo

        for i in range(1, cuantos + 1):
            agregar_periodo(self.presupuesto, f'P{i}', {
                (self.categoria.pk, self.producto.pk): i, (self.sin_productos.pk, None): i * 2,
            })

    def test_nombres_de_url(self):
        self.assertEqual(reverse('historial_empresas'), '/historial/')
        self.assertEqual(self.url_lista, f'/empresas/{self.empresa.pk}/historial/')
        self.assertEqual(self.url_nuevo, f'/empresas/{self.empresa.pk}/historial/nuevo/')
        self.assertEqual(self.url_editar(3), f'/empresas/{self.empresa.pk}/historial/3/editar/')
        self.assertEqual(self.url_eliminar, f'/empresas/{self.empresa.pk}/historial/eliminar-ultimo/')

    def test_exige_sesion(self):
        self.registrar(1)
        self.client.logout()
        for url in (reverse('historial_empresas'), self.url_lista, self.url_nuevo,
                    self.url_editar(1), self.url_eliminar):
            with self.subTest(url=url):
                respuesta = self.client.get(url)
                self.assertRedirects(respuesta, f"{reverse('login')}?next={url}")

    def test_elegir_empresa(self):
        respuesta = self.client.get(reverse('historial_empresas'))
        self.assertTemplateUsed(respuesta, 'web/historial/empresas.html')
        self.assertTemplateUsed(respuesta, 'web/base.html')
        self.assertContains(respuesta, 'Panaderia Luna')
        self.assertContains(respuesta, f'href="{self.url_lista}"')

    def test_elegir_empresa_sin_empresas(self):
        Empresa.objects.all().delete()
        respuesta = self.client.get(reverse('historial_empresas'))
        self.assertContains(respuesta, 'Todavía no hay empresas registradas.')
        self.assertContains(respuesta, f'href="{reverse("empresa_crear")}"')

    def test_lista_muestra_tipo_de_periodo_periodos_y_aviso(self):
        self.registrar(2)
        respuesta = self.client.get(self.url_lista)
        self.assertTemplateUsed(respuesta, 'web/historial/lista.html')
        self.assertContains(respuesta, 'Lo que vendió cada trimestre, en unidades.')
        self.assertContains(respuesta, 'Panes')
        self.assertContains(respuesta, 'Integral')
        self.assertContains(respuesta, 'Tortas')
        self.assertContains(respuesta, 'P1')
        self.assertContains(respuesta, 'P2')
        self.assertContains(respuesta, 'Faltan 3 periodos para poder calcular la recta')
        self.assertContains(respuesta, f'href="{self.url_editar(2)}"')
        self.assertContains(respuesta, f'href="{self.url_nuevo}"')
        self.assertContains(respuesta, f'action="{self.url_eliminar}"')
        self.assertNotContains(respuesta, 'Ver la recta')

    def test_con_cinco_periodos_no_hay_aviso(self):
        self.registrar(5)
        respuesta = self.client.get(self.url_lista)
        self.assertNotContains(respuesta, 'para poder calcular la recta')
        self.assertNotContains(respuesta, 'Ver la recta')  # F-A19: se abre desde el menú.

    def test_linea_sin_dato_se_ve_con_guion(self):
        self.registrar(1)
        crear_categoria(self.empresa, 'Galletas')
        respuesta = self.client.get(self.url_lista)
        self.assertContains(respuesta, '<td class="celda-numero sin-dato">—</td>', html=True)

    def test_las_unidades_de_mil_o_mas_llevan_su_espacio(self):
        """F-A10: espacio de miles y celda-numero. Un dato vacío sigue saliendo como "—"."""
        self.client.post(self.url_nuevo, self.datos(producto='1270', categoria='12345'))
        crear_categoria(self.empresa, 'Vinos')
        html = self.client.get(self.url_lista).content.decode()
        celdas = re.findall(r'class="celda-numero[^"]*">(.*?)</t[hd]>', html)
        self.assertEqual([self.texto(celda) for celda in celdas], [
            'X', 'Integral', 'Unidades', 'Unidades', 'Total',
            '1', '1 270', '12 345', '—', '13 615',
        ])
        # En las casillas donde se escribe van sin espacio.
        respuesta = self.client.get(self.url_editar(1))
        for valor in ('1270', '12345'):
            self.assertContains(respuesta, f'value="{valor}"')

    def test_formulario_nuevo_muestra_el_numero_y_las_lineas(self):
        self.registrar(2)
        respuesta = self.client.get(self.url_nuevo)
        self.assertTemplateUsed(respuesta, 'web/historial/periodo.html')
        self.assertContains(respuesta, '<h1 class="titulo-pagina">Agregar trimestre</h1>', html=True)
        self.assertContains(respuesta, f'name="{self.campo_producto}"')
        self.assertContains(respuesta, f'name="{self.campo_categoria}"')

    def test_agregar_periodo(self):
        self.registrar(2)
        respuesta = self.client.post(self.url_nuevo, self.datos(), follow=True)
        self.assertRedirects(respuesta, self.url_lista)
        self.assertContains(respuesta, 'Periodo X = 3 registrado.')
        periodo = self.presupuesto.periodos_historicos.get(numero=3)
        self.assertEqual(periodo.etiqueta, 'Trimestre 1')
        self.assertEqual(
            sorted(periodo.ventas.values_list('unidades', flat=True)), [7, 12]
        )

    def test_unidades_vacias_o_negativas_no_se_guardan(self):
        for valor, mensaje in (('', 'Escribe las unidades; si no vendió, escribe 0.'),
                               ('-4', 'Las unidades no pueden ser negativas.')):
            with self.subTest(valor=valor):
                respuesta = self.client.post(self.url_nuevo, self.datos(producto=valor))
                self.assertEqual(respuesta.status_code, 200)
                self.assertContains(respuesta, mensaje)
        self.assertFalse(PeriodoHistorico.objects.exists())

    def test_al_agregar_un_punto_de_miles_da_error_y_no_guarda_nada(self):
        """F-H1: "1.000" se guardaba como 1 y "12.000" como 12, sin avisar."""
        for valor in ('1.000', '12.000'):
            with self.subTest(valor=valor):
                respuesta = self.client.post(self.url_nuevo, self.datos(producto=valor))
                self.assertContains(
                    respuesta, 'Escribe un número entero, sin puntos ni comas, por ejemplo 120.', count=1
                )
                # Lo escrito sigue en la casilla, para corregirlo.
                self.assertContains(respuesta, f'value="{valor}"')
                self.assertFalse(PeriodoHistorico.objects.exists())
                self.assertFalse(VentaHistorica.objects.exists())

    def test_al_editar_un_punto_de_miles_da_error_y_no_cambia_nada(self):
        """F-H1: tampoco se guardan el nombre ni la otra línea, que sí son válidos."""
        self.registrar(2)
        for valor in ('1.000', '12.000'):
            with self.subTest(valor=valor):
                respuesta = self.client.post(self.url_editar(2), self.datos('Otro nombre', '20', valor))
                self.assertContains(
                    respuesta, 'Escribe un número entero, sin puntos ni comas, por ejemplo 120.', count=1
                )
                self.assertContains(respuesta, f'value="{valor}"')
                periodo = self.presupuesto.periodos_historicos.get(numero=2)
                self.assertEqual(periodo.etiqueta, 'P2')
                self.assertEqual(sorted(periodo.ventas.values_list('unidades', flat=True)), [2, 4])

    def test_los_miles_con_espacio_se_guardan_al_agregar_y_al_editar(self):
        # En una casilla de tipo number el navegador no deja escribir el espacio.
        self.assertNotContains(self.client.get(self.url_nuevo), 'type="number"')
        self.client.post(self.url_nuevo, self.datos(producto='1 000', categoria='12 000'))
        periodo = self.presupuesto.periodos_historicos.get(numero=1)
        self.assertEqual(sorted(periodo.ventas.values_list('unidades', flat=True)), [1000, 12000])
        self.client.post(self.url_editar(1), self.datos(producto='2 500', categoria='0'))
        self.assertEqual(sorted(periodo.ventas.values_list('unidades', flat=True)), [0, 2500])

    def test_editar_carga_los_valores_y_guarda_el_cambio(self):
        self.registrar(2)
        respuesta = self.client.get(self.url_editar(2))
        self.assertContains(respuesta, 'value="P2"')
        self.assertContains(respuesta, 'value="4"')
        respuesta = self.client.post(
            self.url_editar(2), self.datos('P2 corregido', '20', '0'), follow=True
        )
        self.assertRedirects(respuesta, self.url_lista)
        self.assertContains(respuesta, 'Periodo X = 2 actualizado.')
        periodo = self.presupuesto.periodos_historicos.get(numero=2)
        self.assertEqual(periodo.etiqueta, 'P2 corregido')
        self.assertEqual(
            periodo.ventas.get(categoria=self.sin_productos).unidades, 0
        )

    def test_periodo_o_empresa_inexistente_da_404(self):
        self.registrar(1)
        self.assertEqual(self.client.get(self.url_editar(9)).status_code, 404)
        for nombre in ('historial_lista', 'historial_periodo_nuevo'):
            with self.subTest(nombre=nombre):
                self.assertEqual(self.client.get(reverse(nombre, args=[99999])).status_code, 404)

    def test_eliminar_el_ultimo_periodo(self):
        self.registrar(3)
        self.assertEqual(self.client.get(self.url_eliminar).status_code, 405)
        respuesta = self.client.post(self.url_eliminar, follow=True)
        self.assertRedirects(respuesta, self.url_lista)
        self.assertContains(respuesta, 'Se eliminó el periodo X = 3.')
        self.assertEqual(
            list(self.presupuesto.periodos_historicos.values_list('numero', flat=True)), [1, 2]
        )

    def test_eliminar_sin_periodos_muestra_el_motivo(self):
        respuesta = self.client.post(self.url_eliminar, follow=True)
        self.assertRedirects(respuesta, self.url_lista)
        self.assertContains(respuesta, 'No hay periodos para eliminar.')

    def test_empresa_sin_categorias_muestra_aviso_y_no_deja_agregar(self):
        otra = crear_empresa('Taller Norte', 'unidades', TipoPeriodo.MENSUAL)
        respuesta = self.client.get(reverse('historial_lista', args=[otra.pk]))
        self.assertContains(respuesta, 'Esta empresa todavía no tiene categorías.')
        self.assertContains(respuesta, f'href="{reverse("categoria_lista", args=[otra.pk])}"')
        url_nuevo = reverse('historial_periodo_nuevo', args=[otra.pk])
        self.assertNotContains(respuesta, f'href="{url_nuevo}"')
        respuesta = self.client.get(url_nuevo)
        self.assertRedirects(respuesta, reverse('historial_lista', args=[otra.pk]))

    def test_menu_activo_en_el_historial(self):
        respuesta = self.client.get(self.url_lista)
        self.assertContains(
            respuesta,
            '<a href="/historial/" class="menu-opcion activa" aria-current="page">',
        )

    # F-A19 (TI-00.6)

    TIPOS = {
        TipoPeriodo.SEMANAL: ('semana', 'semanas', 'registrada', 'la mejor', 'Total de la semana'),
        TipoPeriodo.MENSUAL: ('mes', 'meses', 'registrado', 'el mejor', 'Total del mes'),
        TipoPeriodo.TRIMESTRAL: ('trimestre', 'trimestres', 'registrado', 'el mejor', 'Total del trimestre'),
        TipoPeriodo.ANUAL: ('año', 'años', 'registrado', 'el mejor', 'Total del año'),
    }

    def texto(self, html):
        return ' '.join(re.sub(r'<[^>]+>', ' ', html).split())

    def tarjeta(self, empresa=None):
        html = self.client.get(reverse('historial_empresas')).content.decode()
        direccion = re.escape(reverse('historial_lista', args=[(empresa or self.empresa).pk]))
        return re.search(rf'<a class="tarjeta-elegir" href="{direccion}">(.*?)</a>', html, re.S).group(1)

    def datos_resumen(self):
        html = self.client.get(self.url_lista).content.decode()
        return [self.texto(d) for d in re.findall(r'<div class="dato-resumen">(.*?)</div>', html, re.S)]

    def filas(self):
        """Las celdas de cada fila de la tabla, como texto."""
        cuerpo = self.client.get(self.url_lista).content.decode().partition('<tbody>')[2].partition('</tbody>')[0]
        return [
            [self.texto(celda) for celda in re.findall(r'<t[dh][^>]*>(.*?)</t[dh]>', fila, re.S)]
            for fila in re.findall(r'<tr>(.*?)</tr>', cuerpo, re.S)
        ]

    def test_elegir_segun_el_tipo_de_periodo(self):
        for tipo, (uno, varios, registrado, _, _) in self.TIPOS.items():
            with self.subTest(tipo=tipo):
                self.presupuesto.periodos_historicos.all().delete()
                Empresa.objects.filter(pk=self.empresa.pk).update(tipo_periodo=tipo)
                nombre_tipo = TipoPeriodo(tipo).label
                self.assertEqual(self.texto(self.tarjeta()), f'P Panaderia Luna {nombre_tipo} Falta registrar')
                self.assertNotIn('barra-vendido', self.tarjeta())
                self.registrar(1)
                self.assertEqual(self.texto(self.tarjeta()), f'P Panaderia Luna 1 {uno} {registrado}')
                self.registrar(2)
                self.assertEqual(self.texto(self.tarjeta()), f'P Panaderia Luna 3 {varios} {registrado}s')

    def test_elegir_solo_dibuja_lo_vendido(self):
        self.registrar(5)
        self.client.post(f"{reverse('proyeccion_unidades')}?empresa={self.empresa.pk}", {'horizonte': 3})
        self.assertTrue(Proyeccion.objects.exists())
        tarjeta = self.tarjeta()
        self.assertEqual(re.search(r'class="barra-vendido" d="([^"]*)"', tarjeta).group(1).count('M'), 5)
        self.assertNotIn('barra-proyectado', tarjeta)

    def test_elegir_solo_muestra_las_empresas_del_contador(self):
        contador = crear_usuario(Rol.CONTADOR, 'contador')
        crear_empresa('Propia', 'cajas', TipoPeriodo.MENSUAL, usuario=contador)
        self.client.force_login(contador)
        respuesta = self.client.get(reverse('historial_empresas'))
        self.assertContains(respuesta, 'class="tarjeta-elegir"', count=1)
        self.assertNotContains(respuesta, 'Panaderia Luna')

    def test_mismas_consultas_con_mas_empresas_y_mas_periodos(self):
        def consultas(url):
            with CaptureQueriesContext(connection) as capturadas:
                self.assertEqual(self.client.get(url).status_code, 200)
            return len(capturadas)

        self.registrar(6)
        urls = (reverse('historial_empresas'), self.url_lista, self.url_nuevo)
        antes = [consultas(url) for url in urls]
        self.registrar(30)
        for numero in range(6):
            crear_empresa(f'E{numero}', 'cajas', TipoPeriodo.MENSUAL)
        self.assertEqual([consultas(url) for url in urls], antes)

    def test_palabras_de_la_empresa(self):
        """El tipo de periodo y la unidad de medida, en las tres pantallas."""
        self.registrar(2)  # Totales: 3 y 6.
        for tipo, (uno, varios, registrado, mejor, total) in self.TIPOS.items():
            with self.subTest(tipo=tipo):
                Empresa.objects.filter(pk=self.empresa.pk).update(tipo_periodo=tipo, unidad_medida='kilogramos')
                self.assertEqual(self.datos_resumen(), [
                    f'2 {varios} {registrado}s', '9 total vendido, en kilogramos', f'P2 fue {mejor} {uno}, con 6',
                ])
                lista = self.client.get(self.url_lista)
                for texto in (f'Lo que vendió cada {uno}, en kilogramos.', f'Ventas por {uno}, en kilogramos</h2>',
                              f'Agregar {uno}</a>'):
                    self.assertContains(lista, texto)
                self.assertRegex(lista.content.decode(), rf'<th scope="col">{uno.capitalize()}</th>')
                nuevo = self.client.get(self.url_nuevo)
                for texto in (f'Agregar {uno}</h1>', f'Guardar {uno}</button>', total,
                              'Escribe lo que se vendió, en kilogramos. Si no se vendió, pon 0.'):
                    self.assertContains(nuevo, texto)
                for respuesta in (lista, nuevo):
                    self.assertNotContains(respuesta, 'kilogramos vendid')

    def test_tabla_el_mas_reciente_arriba_con_su_total(self):
        self.registrar(3)
        self.assertEqual(self.filas(), [
            ['3', 'P3', '3', '6', '9', 'Editar Eliminar'],
            ['2', 'P2', '2', '4', '6', 'Editar'],
            ['1', 'P1', '1', '2', '3', 'Editar'],
        ])
        respuesta = self.client.get(self.url_lista)
        self.assertContains(respuesta, f'action="{self.url_eliminar}"', count=1)
        self.assertContains(respuesta, '¿Eliminar el periodo X = 3 (P3) y sus ventas?')

    def test_cada_categoria_va_sobre_sus_productos(self):
        self.registrar(1)
        crear_producto(self.categoria, 'Blanco')
        html = self.client.get(self.url_lista).content.decode()
        self.assertEqual(
            [(columnas, self.texto(nombre))
             for columnas, nombre in re.findall(r'<th scope="colgroup" colspan="(\d+)">(.*?)</th>', html)],
            [('2', 'Panes'), ('1', 'Tortas')],
        )
        self.assertEqual(
            [self.texto(nombre)
             for nombre in re.findall(r'<th scope="col" class="celda-numero[^"]*">(.*?)</th>', html)],
            ['X', 'Integral', 'Blanco', 'Unidades', 'Total'],
        )

    def test_un_dato_vacio_suma_solo_lo_registrado(self):
        """Cuidado 2 de F-A19: los avisos que ya existían siguen saliendo."""
        self.registrar(5)
        self.client.post(f"{reverse('proyeccion_unidades')}?empresa={self.empresa.pk}", {'horizonte': 1})
        crear_categoria(self.empresa, 'Galletas')
        self.assertEqual(self.filas()[0], ['5', 'P5', '5', '10', '—', '15', 'Editar Eliminar'])
        self.assertEqual(self.datos_resumen()[1:], [
            '45 total vendido, en unidades', 'P5 fue el mejor trimestre, con 15',
        ])
        self.assertContains(self.client.get(self.url_lista), 'La proyección está pendiente de recalcular.')
        self.client.post(self.url_eliminar)
        respuesta = self.client.get(self.url_lista)
        self.assertContains(respuesta, 'Falta 1 periodo para poder calcular la recta')
        self.assertContains(respuesta, 'La proyección está pendiente de recalcular.')

    def test_un_periodo_sin_ningun_dato(self):
        self.registrar(2)
        VentaHistorica.objects.filter(periodo__numero=2).delete()
        self.assertEqual(self.filas()[0], ['2', 'P2', '—', '—', '—', 'Editar Eliminar'])
        self.assertContains(self.client.get(self.url_lista), 'P1 3, P2 sin datos"')

    def test_todo_en_cero_no_tiene_mejor_periodo(self):
        self.client.post(self.url_nuevo, self.datos(producto='0', categoria='0'))
        self.assertEqual(self.datos_resumen(), [
            '1 trimestre registrado', '0 total vendido, en unidades', '— todavía no hay un mejor trimestre',
        ])
        self.assertEqual(self.filas()[0][2:5], ['0', '0', '0'])

    def test_un_nombre_cortado_en_la_grafica_se_lee_completo(self):
        """Cuidado 1 de F-A19: en la tabla y en el texto del lector de pantalla."""
        largo = 'Temporada de regreso a clases en la region amazonica 2026'
        self.registrar(1)
        self.client.post(self.url_nuevo, self.datos(largo, '1000', '0'))
        html = self.client.get(self.url_lista).content.decode()
        self.assertIn(f'aria-label="Ventas por trimestre, en unidades: P1 3, {largo} 1 000"', html)
        nombres = re.findall(r'<th scope="row"[^>]*>(.*?)</th>', html)
        self.assertEqual([self.texto(nombre) for nombre in nombres], [largo, 'P1'])
        self.assertIn(f'title="{largo}"', html)

    def test_grafica_en_proporcion(self):
        for valor in ('50', '100', '0'):
            self.client.post(self.url_nuevo, self.datos(producto=valor, categoria='0'))
        html = self.client.get(self.url_lista).content.decode()
        self.assertEqual(re.findall(r'class="grafica-barra" style="height: (\d+)px"', html), ['75', '150', '0'])

    def test_sin_historial_dice_que_hacer_primero(self):
        respuesta = self.client.get(self.url_lista)
        self.assertContains(respuesta, 'Todavía no hay periodos registrados.')
        self.assertContains(respuesta, 'Faltan 5 periodos para poder calcular la recta')
        self.assertContains(respuesta, f'href="{self.url_nuevo}"')
        for texto in ('<table', 'dato-resumen', 'grafica-barra', self.url_eliminar):
            self.assertNotContains(respuesta, texto)

    # Agregar y editar un periodo

    def casilla(self, respuesta, campo):
        return re.search(rf'<input[^>]*name="{campo}"[^>]*>', respuesta.content.decode()).group()

    def ayudas(self, respuesta):
        """El texto de ayuda de cada casilla: {nombre del campo: texto}."""
        return dict(re.findall(
            r'<small class="ayuda-campo" id="id_(\w+)_helptext">(.*?)</small>', respuesta.content.decode()
        ))

    def nombrar(self, *nombres):
        for numero, nombre in enumerate(nombres, start=1):
            PeriodoHistorico.objects.filter(presupuesto=self.presupuesto, numero=numero).update(etiqueta=nombre)

    def test_agregar_sugiere_el_nombre_que_sigue(self):
        self.registrar(2)
        self.nombrar('Mayo', 'Junio')
        respuesta = self.client.get(self.url_nuevo)
        self.assertIn('value="Julio"', self.casilla(respuesta, 'etiqueta'))
        self.assertEqual(self.ayudas(respuesta), {
            'etiqueta': 'Sigue después de junio. Puedes cambiarlo.',
            self.campo_producto: 'En junio: 2', self.campo_categoria: 'En junio: 4',
        })
        self.client.post(self.url_nuevo, self.datos('Rebajas'))  # Se puede cambiar.
        self.assertTrue(PeriodoHistorico.objects.filter(numero=3, etiqueta='Rebajas').exists())
        respuesta = self.client.get(self.url_nuevo)  # Ya no siguen un orden.
        self.assertNotIn('value=', self.casilla(respuesta, 'etiqueta'))
        self.assertEqual(self.ayudas(respuesta)['etiqueta'], 'Por ejemplo, T1.')
        self.assertEqual(self.ayudas(respuesta)[self.campo_producto], 'En Rebajas: 12')

    def test_solo_los_meses_van_en_minuscula(self):
        casos = {
            'Junio': 'junio', 'JUNIO': 'junio', 'Junio 2026': 'junio 2026', 'Jun': 'jun', 'T3': 'T3',
            'Semana 12': 'Semana 12', 'Feria': 'Feria', 'Mayo feliz': 'Mayo feliz', '2026': '2026',
        }
        for nombre, esperado in casos.items():
            with self.subTest(nombre=nombre):
                self.assertEqual(views._en_frase(nombre), esperado)

    def test_el_primer_periodo_no_tiene_anterior(self):
        respuesta = self.client.get(self.url_nuevo)
        self.assertEqual(self.ayudas(respuesta), {'etiqueta': 'Por ejemplo, T1.'})
        self.registrar(1)
        self.assertEqual(self.ayudas(self.client.get(self.url_editar(1))), {})

    def test_un_dato_vacio_del_anterior_no_sale_y_un_cero_si(self):
        self.registrar(2)
        VentaHistorica.objects.filter(periodo__numero=1, categoria=self.categoria).delete()
        VentaHistorica.objects.filter(periodo__numero=1).update(unidades=0)
        self.assertEqual(self.ayudas(self.client.get(self.url_editar(2))), {self.campo_categoria: 'En P1: 0'})

    def test_editar_usa_el_nombre_del_periodo_y_el_anterior(self):
        self.registrar(3)
        self.nombrar('Abril', 'Mayo', 'Junio')
        respuesta = self.client.get(self.url_editar(2))
        for texto in ('<h1 class="titulo-pagina">Editar mayo</h1>', 'Guardar cambios</button>',
                      f'href="{self.url_lista}"'):
            self.assertContains(respuesta, texto)
        self.assertEqual(self.ayudas(respuesta)[self.campo_producto], 'En abril: 1')
        self.assertIn('value="Mayo"', self.casilla(respuesta, 'etiqueta'))

    def test_un_cuadro_por_categoria(self):
        crear_producto(self.categoria, 'Blanco')
        html = self.client.get(self.url_nuevo).content.decode()
        cuadros = [
            (self.texto(re.search(r'<h2.*?</h2>', c, re.S).group()), re.findall(r'<label[^>]*>(.*?)</label>', c))
            for c in re.findall(r'<section class="cuadro-categoria".*?</section>', html, re.S)
        ]
        self.assertEqual(cuadros, [('Panes', ['Integral', 'Blanco']), ('Tortas', ['Unidades vendidas'])])

    def test_sin_javascript_no_se_ven_las_sumas(self):
        html = self.client.get(self.url_nuevo).content.decode()
        self.assertEqual(len(re.findall(r'<span[^>]*data-subtotal hidden>', html)), 2)
        self.assertEqual(len(re.findall(r'<div[^>]*data-total hidden>', html)), 1)

    def test_con_error_conserva_lo_escrito_y_lleva_a_la_primera_casilla(self):
        self.registrar(2)
        for url in (self.url_nuevo, self.url_editar(2)):
            with self.subTest(url=url):
                respuesta = self.client.post(url, self.datos('Otro', '-4', '1.000'))
                casillas = re.findall(r'<input[^>]*autofocus[^>]*>', respuesta.content.decode())
                self.assertEqual(casillas, [self.casilla(respuesta, self.campo_producto)])
                self.assertIn('value="-4"', casillas[0])
                self.assertIn('aria-invalid="true"', casillas[0])
                self.assertIn('value="Otro"', self.casilla(respuesta, 'etiqueta'))
                self.assertEqual(self.ayudas(respuesta)[self.campo_categoria],
                                 'En P2: 4' if url == self.url_nuevo else 'En P1: 2')

    def test_los_nombres_se_escapan(self):
        self.registrar(2)
        self.nombrar('<b>Uno</b>', '<b>Dos</b>')
        Categoria.objects.filter(pk=self.categoria.pk).update(nombre='<b>Ropa</b>')
        for url in (self.url_lista, self.url_nuevo, self.url_editar(2)):
            with self.subTest(url=url):
                respuesta = self.client.get(url)
                self.assertContains(respuesta, '&lt;b&gt;Ropa&lt;/b&gt;')
                self.assertNotContains(respuesta, '<b>')


class DistribucionPantallaTests(TestCase):
    """HU-13 (TI-13.2): reparto por linea en la proyeccion y botones de modo."""

    @classmethod
    def setUpTestData(cls):
        cls.usuario = crear_usuario()

    def setUp(self):
        self.client.force_login(self.usuario)

    def crear(self, lineas):
        """lineas: lista de (categoria, producto o None, unidades por periodo)."""
        self.empresa = crear_empresa('Empresa de prueba', 'unidades', TipoPeriodo.MENSUAL)
        self.presupuesto = self.empresa.presupuestos.get()
        self.categorias = {}
        periodos = [
            PeriodoHistorico.objects.create(presupuesto=self.presupuesto, numero=x, etiqueta=f'M{x}')
            for x in range(1, len(lineas[0][2]) + 1)
        ]
        for nombre, nombre_producto, unidades in lineas:
            if nombre not in self.categorias:
                self.categorias[nombre] = crear_categoria(self.empresa, nombre)
            categoria = self.categorias[nombre]
            producto = crear_producto(categoria, nombre_producto) if nombre_producto else None
            for periodo, valor in zip(periodos, unidades):
                VentaHistorica.objects.create(
                    periodo=periodo, categoria=categoria, producto=producto, unidades=valor
                )

    def caso_2(self):
        self.crear([
            ('Bebidas', 'Jugo', [84, 92, 91, 102, 108, 112]),
            ('Bebidas', 'Agua', [42, 46, 46, 51, 54, 57]),
            ('Snacks', None, [84, 92, 91, 102, 108, 112]),
        ])

    def tres_iguales(self):
        self.crear([(nombre, None, [1] * 5) for nombre in 'ABC'])

    def cinco_iguales(self):
        self.crear([
            (nombre, None, [3 if i == j else 0 for j in range(5)])
            for i, nombre in enumerate('ABCDE')
        ])

    def solo_vende_la_primera(self):
        """3 unidades: la calculada da 3, 0, 0, 0 y 0; la manual al 20 % se rechaza."""
        self.crear([(nombre, None, [3 if nombre == 'A' else 0] * 5) for nombre in 'ABCDE'])

    def tabla_guardada(self):
        """La tabla de distribucion al volver a abrir la proyeccion."""
        return self.tabla(
            self.client.get(f"{reverse('proyeccion_unidades')}?empresa={self.empresa.pk}")
        )

    def proyectar(self, horizonte=3):
        return self.client.post(
            f"{reverse('proyeccion_unidades')}?empresa={self.empresa.pk}",
            {'horizonte': horizonte},
            follow=True,
        )

    def participacion(self, datos):
        return self.client.post(
            f"{reverse('participacion')}?empresa={self.empresa.pk}", datos, follow=True
        )

    def manual(self, *valores):
        datos = {'accion': 'guardar_manual'}
        for categoria, valor in zip(self.categorias.values(), valores):
            datos[f'porcentaje_{categoria.id}_0'] = valor
        return self.participacion(datos)

    def modo(self):
        self.presupuesto.refresh_from_db()
        return self.presupuesto.modo_participacion

    def tabla(self, respuesta):
        """Filas de la tabla de distribucion: [[nombre, valores...], ...]."""
        html = respuesta.content.decode().split('id="por-unidades"')[1].split('</table>')[0]
        filas = []
        for fila in re.findall(r'<tr[^>]*>(.*?)</tr>', html, re.S):
            celdas = re.findall(r'<t[hd][^>]*>(.*?)</t[hd]>', fila, re.S)
            filas.append([re.sub(r'<[^>]+>', '', celda).strip() for celda in celdas])
        return filas

    def test_tabla_del_caso_2_con_subtotal_y_totales(self):
        self.caso_2()
        self.assertEqual(self.tabla(self.proyectar(4)), [
            ['Categoría', 'M7', 'M8', 'M9', 'M10', 'Total'],
            ['Bebidas', '178', '186', '195', '204', '763'],
            ['Jugo', '118', '124', '130', '136', '508'],
            ['Agua', '60', '62', '65', '68', '255'],
            ['Snacks', '118', '124', '130', '135', '507'],
            ['Total', '296', '310', '325', '339', '1 270'],
        ])

    def test_aviso_si_no_hay_reparto(self):
        self.cinco_iguales()
        respuesta = self.proyectar()
        self.assertContains(respuesta, 'Proyección guardada.')
        self.assertContains(respuesta, 'No se pudieron repartir las unidades por línea.')
        self.assertContains(respuesta, 'usa la participación manual')
        self.assertEqual(leer_lista(respuesta)[-1], ('Total', '9'))
        # Sin reparto no hay tablas ni nada que elegir.
        self.assertContains(respuesta, 'Por categoría y producto</h2>', count=1)
        self.assertContains(respuesta, 'Ver la participación</a>', count=1)
        for ajeno in ('<th scope="col">Categoría</th>', 'data-elegir-tabla', 'id="por-brutas"'):
            self.assertNotContains(respuesta, ajeno)
        self.assertEqual(self.modo(), 'CALCULADA')

    def test_cp_17_empresa_sin_ventas_dice_que_no_se_puede_repartir(self):
        self.crear([('A', None, [0] * 5), ('B', None, [0] * 5)])
        respuesta = self.proyectar()
        self.assertContains(respuesta, 'Proyección guardada.')
        self.assertContains(respuesta, 'No se pudieron repartir las unidades por línea.')
        self.assertContains(respuesta, 'La empresa no tiene ventas en el historial')

    def test_proyeccion_negativa_no_muestra_la_distribucion(self):
        self.crear([('Linea', None, [500, 400, 300, 200, 100])])
        respuesta = self.proyectar()
        self.assertContains(respuesta, 'no se guardó')
        self.assertNotContains(respuesta, 'Por categoría y producto')

    def test_los_botones_recalculan(self):
        self.tres_iguales()
        self.manual('100', '0', '0')
        self.proyectar()
        url = f"{reverse('proyeccion_unidades')}?empresa={self.empresa.pk}"
        self.assertEqual(self.tabla(self.client.get(url))[1], ['A', '3', '3', '3', '9'])
        respuesta = self.participacion({'accion': 'usar_calculada'})
        self.assertContains(respuesta, 'Ahora usas la participación calculada.')
        self.assertEqual(self.tabla(self.client.get(url))[1], ['A', '1', '1', '1', '3'])
        self.assertContains(respuesta, 'Se actualizó el reparto.')
        respuesta = self.participacion({'accion': 'usar_manual'})
        self.assertContains(respuesta, 'Se actualizó el reparto.')
        self.assertEqual(self.tabla(self.client.get(url))[1], ['A', '3', '3', '3', '9'])
        respuesta = self.manual('0', '100', '0')
        self.assertContains(respuesta, 'Ahora usas la participación manual.')
        self.assertContains(respuesta, 'Se actualizó el reparto.')

    def test_usar_calculada_que_no_se_puede_repartir(self):
        self.cinco_iguales()
        self.manual('100', '0', '0', '0', '0')
        antes = self.tabla(self.proyectar())
        self.assertEqual(antes[1], ['A', '3', '3', '3', '9'])
        respuesta = self.participacion({'accion': 'usar_calculada'})
        self.assertContains(respuesta, 'quedaría con -1')
        self.assertNotContains(respuesta, 'Ahora usas la participación calculada.')
        self.assertContains(respuesta, 'value="usar_calculada"')
        self.assertEqual(self.modo(), 'MANUAL')
        self.assertEqual(self.tabla_guardada(), antes)

    def test_usar_manual_que_no_se_puede_repartir(self):
        self.solo_vende_la_primera()
        self.manual('20', '20', '20', '20', '20')
        self.participacion({'accion': 'usar_calculada'})
        antes = self.tabla(self.proyectar())
        self.assertEqual(antes[1], ['A', '3', '3', '3', '9'])
        respuesta = self.participacion({'accion': 'usar_manual'})
        self.assertContains(respuesta, 'corrige los porcentajes')
        self.assertContains(respuesta, 'value="guardar_manual"')  # Abre la edición (F-A22).
        self.assertNotContains(respuesta, 'Ahora usas la participación manual que ya habías guardado.')
        self.assertEqual(self.modo(), 'CALCULADA')
        self.assertEqual(self.tabla_guardada(), antes)

    def test_guardar_porcentajes_que_no_se_pueden_repartir(self):
        self.solo_vende_la_primera()
        antes = self.tabla(self.proyectar())
        self.assertEqual(antes[1], ['A', '3', '3', '3', '9'])
        respuesta = self.manual('20', '20', '20', '20', '20')
        self.assertContains(respuesta, 'corrige los porcentajes')
        self.assertContains(respuesta, 'value="guardar_manual"')
        self.assertEqual(self.modo(), 'CALCULADA')
        self.assertFalse(ParticipacionManual.objects.exists())
        self.assertEqual(self.tabla_guardada(), antes)


class VentasBrutasPantallaTests(TestCase):
    """HU-14 (TI-14.2): ventas brutas por línea y periodo en la pantalla de unidades."""

    @classmethod
    def setUpTestData(cls):
        cls.usuario = crear_usuario()

    def setUp(self):
        self.client.force_login(self.usuario)

    def crear(self, lineas):
        """lineas: lista de (categoria, producto o None, unidades por periodo)."""
        self.empresa = crear_empresa('Empresa de prueba', 'unidades', TipoPeriodo.TRIMESTRAL)
        self.presupuesto = self.empresa.presupuestos.get()
        self.claves = {}
        categorias = {}
        periodos = [
            PeriodoHistorico.objects.create(presupuesto=self.presupuesto, numero=x, etiqueta=f'T{x}')
            for x in range(1, len(lineas[0][2]) + 1)
        ]
        for nombre, nombre_producto, unidades in lineas:
            if nombre not in categorias:
                categorias[nombre] = crear_categoria(self.empresa, nombre)
            categoria = categorias[nombre]
            producto = crear_producto(categoria, nombre_producto) if nombre_producto else None
            clave = f'{nombre} / {nombre_producto}' if nombre_producto else nombre
            self.claves[clave] = (categoria.id, producto.id if producto else None)
            for periodo, valor in zip(periodos, unidades):
                VentaHistorica.objects.create(
                    periodo=periodo, categoria=categoria, producto=producto, unidades=valor
                )

    def caso_2(self, precios=True):
        self.crear([
            ('Bebidas', 'Jugo', [84, 92, 91, 102, 108, 112]),
            ('Bebidas', 'Agua', [42, 46, 46, 51, 54, 57]),
            ('Snacks', None, [84, 92, 91, 102, 108, 112]),
        ])
        valores = {'Bebidas / Jugo': '1.25', 'Bebidas / Agua': '0.80', 'Snacks': '2.10'}
        if not precios:
            del valores['Snacks']
        self.precios(valores)

    def precios(self, valores):
        from core.servicios import guardar_precios

        guardar_precios(self.presupuesto, {self.claves[n]: Decimal(v) for n, v in valores.items()})

    def url(self):
        return f"{reverse('proyeccion_unidades')}?empresa={self.empresa.pk}"

    def proyectar(self, horizonte):
        return self.client.post(self.url(), {'horizonte': horizonte}, follow=True)

    def tabla(self, respuesta, inicio='Ventas brutas (USD)'):
        """Filas de la tabla de ventas brutas: [[nombre, valores...], ...]."""
        html = respuesta.content.decode().split(inicio)[1].split('</table>')[0]
        filas = []
        for fila in re.findall(r'<tr[^>]*>(.*?)</tr>', html, re.S):
            celdas = re.findall(r'<t[hd][^>]*>(.*?)</t[hd]>', fila, re.S)
            filas.append([re.sub(r'<[^>]+>', '', celda).strip() for celda in celdas])
        return filas

    def test_tabla_de_ventas_brutas_caso_2(self):
        self.caso_2()
        respuesta = self.proyectar(4)
        self.assertEqual(self.tabla(respuesta), [
            ['Categoría', 'T7', 'T8', 'T9', 'T10', 'Total'],
            ['Bebidas', '195,50', '204,60', '214,50', '224,40', '839,00'],
            ['Jugo', '147,50', '155,00', '162,50', '170,00', '635,00'],
            ['Agua', '48,00', '49,60', '52,00', '54,40', '204,00'],
            ['Snacks', '247,80', '260,40', '273,00', '283,50', '1 064,70'],
            ['Total', '443,30', '465,00', '487,50', '507,90', '1 903,70'],
        ])

    def test_los_numeros_de_las_tablas_llevan_celda_numero(self):
        """F-A9 y F-A10: ese estilo no los parte en su espacio de miles y los alinea a la derecha.

        También lo llevan los títulos de esas columnas, pero no los nombres.
        """
        self.crear([('Linea', None, [850, 920, 980, 1080, 1170])])
        self.precios({'Linea': '2.00'})
        html = self.proyectar(3).content.decode()
        tablas = [t.split('</table>')[0] for t in re.split('<table class="tabla[ "]', html)[1:]]
        # La de comparar no lleva números en sus celdas todavía: solo los valores de a y b.
        tablas = [t for t in tablas if 'Valor de a' not in t]
        titulos = ['T6', 'T7', 'T8', 'Total']
        self.assertEqual(
            [re.findall(r'<t[hd][^>]*class="celda-numero">(.*?)</t[hd]>', t) for t in tablas],
            [
                ['Unidades', '1 240', '1 320', '1 400', '3 960'],
                ['X', 'Ventas reales', 'Recta', 'Proyección', '1', '850', '840', '—',
                 '2', '920', '920', '—', '3', '980', '1 000', '—', '4', '1 080', '1 080', '—',
                 '5', '1 170', '1 160', '—', '6', '—', '1 240', '1 240',
                 '7', '—', '1 320', '1 320', '8', '—', '1 400', '1 400'],
                titulos + ['1 240', '1 320', '1 400', '3 960'] * 2,
                titulos + ['2 480,00', '2 640,00', '2 800,00', '7 920,00'] * 2,
            ],
        )

    def test_falta_un_precio(self):
        self.caso_2(precios=False)
        respuesta = self.proyectar(4)
        self.assertContains(respuesta, 'Ventas brutas (USD)')
        self.assertContains(respuesta, 'Falta el precio de Snacks.')
        self.assertContains(respuesta, f'href="{reverse("precio_lista", args=[self.empresa.pk])}"')
        self.assertNotContains(respuesta, '443,30')
        # Las unidades por línea se siguen viendo.
        self.assertEqual(self.tabla(respuesta, 'id="por-unidades"')[-1][-1], '1 270')
        # El aviso está en lo que se ve al elegir "Ventas brutas", no en "Unidades".
        unidades, _, brutas = respuesta.content.decode().partition('id="por-brutas"')
        self.assertNotIn('Falta el precio de', unidades)
        self.assertIn('Falta el precio de Snacks.', brutas)
        self.assertContains(respuesta, 'data-elegir-tabla', count=1)

    def test_sin_reparto_no_hay_ventas_brutas(self):
        self.crear([
            (nombre, None, [3 if i == j else 0 for j in range(5)])
            for i, nombre in enumerate('ABCDE')
        ])
        self.precios({n: '1.00' for n in 'ABCDE'})
        respuesta = self.proyectar(1)
        self.assertContains(respuesta, 'No se pudieron repartir las unidades por línea.')
        self.assertNotContains(respuesta, 'Ventas brutas (USD)')

    def test_guardar_un_precio_en_la_pantalla_de_precios_cambia_los_montos(self):
        self.caso_2()
        self.proyectar(4)
        datos = {
            f'precio_{c}_{p or 0}': valor
            for (c, p), valor in zip(self.claves.values(), ['1,25', '0,80', '3,00'])
        }
        respuesta = self.client.post(reverse('precio_lista', args=[self.empresa.pk]), datos, follow=True)
        self.assertContains(respuesta, 'Precios guardados.')
        tabla = self.tabla(self.client.get(self.url()))
        self.assertEqual(tabla[4], ['Snacks', '354,00', '372,00', '390,00', '405,00', '1 521,00'])
        self.assertEqual(tabla[-1][-1], '2 360,00')


class ContadoCreditoPantallaTests(TestCase):
    """HU-30 (TI-30.1): porcentaje de contado y tabla por periodo de una empresa sin precios."""

    SIN_PROYECCION = 'Esta empresa todavía no tiene una proyección.'
    SIN_PRECIO = 'Falta el precio de General.'
    SIN_PORCENTAJE = 'Falta registrar el porcentaje de contado.'

    @classmethod
    def setUpTestData(cls):
        cls.usuario = crear_usuario()
        cls.empresa = crear_empresa('Empresa de prueba', 'unidades', TipoPeriodo.MENSUAL)
        cls.presupuesto = cls.empresa.presupuestos.get()
        categoria = crear_categoria(cls.empresa, 'General')
        for numero in range(1, 6):
            periodo = PeriodoHistorico.objects.create(
                presupuesto=cls.presupuesto, numero=numero, etiqueta=f'M{numero}'
            )
            VentaHistorica.objects.create(periodo=periodo, categoria=categoria, unidades=10)

    def setUp(self):
        self.client.force_login(self.usuario)
        self.url = f"{reverse('contado_credito')}?empresa={self.empresa.pk}"

    def guardar(self, valor):
        return self.client.post(self.url, {'porcentaje': valor}, follow=True)

    def guardado(self):
        return Presupuesto.objects.get(pk=self.presupuesto.pk).porcentaje_contado

    def registrar(self, valor):
        Presupuesto.objects.filter(pk=self.presupuesto.pk).update(porcentaje_contado=valor)

    def proyectar(self):
        self.client.post(
            f"{reverse('proyeccion_unidades')}?empresa={self.empresa.pk}", {'horizonte': 3}
        )

    def casilla(self, respuesta):
        return re.search(r'<input[^>]*name="porcentaje"[^>]*>', respuesta.content.decode()).group()

    # Rutas y acceso

    def test_exige_sesion(self):
        self.client.logout()
        respuesta = self.client.get(reverse('contado_credito'))
        self.assertRedirects(respuesta, f"{reverse('login')}?next=/contado-credito/")

    def test_sin_empresa_lista_las_empresas(self):
        respuesta = self.client.get(reverse('contado_credito'))
        self.assertContains(respuesta, 'Empresa de prueba')
        self.assertContains(respuesta, f'href="/contado-credito/?empresa={self.empresa.pk}"')

    def test_sin_empresas_muestra_aviso(self):
        Empresa.objects.all().delete()
        respuesta = self.client.get(reverse('contado_credito'))
        self.assertContains(respuesta, 'Todavía no hay empresas registradas.')

    def test_empresa_inexistente_o_no_numerica_da_404(self):
        for valor in ('99999', 'abc'):
            with self.subTest(valor=valor):
                respuesta = self.client.get(f"{reverse('contado_credito')}?empresa={valor}")
                self.assertEqual(respuesta.status_code, 404)

    def contador_de_otra_empresa(self):
        """Contador con una empresa propia; la de esta clase le es ajena."""
        contador = crear_usuario(Rol.CONTADOR, 'contador')
        propia = crear_empresa('Empresa propia', 'unidades', TipoPeriodo.MENSUAL, usuario=contador)
        self.client.force_login(contador)
        return propia

    def test_contador_ve_solo_sus_empresas_en_la_lista(self):
        self.contador_de_otra_empresa()
        respuesta = self.client.get(reverse('contado_credito'))
        self.assertContains(respuesta, 'Empresa propia')
        self.assertNotContains(respuesta, 'Empresa de prueba')

    def test_contador_no_abre_ni_cambia_una_empresa_ajena_por_la_direccion(self):
        propia = self.contador_de_otra_empresa()
        self.registrar(Decimal('45.50'))
        self.assertEqual(self.client.get(self.url).status_code, 404)
        self.assertEqual(self.client.post(self.url, {'porcentaje': '10'}).status_code, 404)
        self.assertEqual(self.guardado(), Decimal('45.50'))
        respuesta = self.client.get(f"{reverse('contado_credito')}?empresa={propia.pk}")
        self.assertEqual(respuesta.status_code, 200)

    def test_gerente_no_entra_ni_ve_la_opcion_en_el_menu(self):
        gerente = crear_usuario(Rol.GERENTE, 'gerente')
        # Aunque tenga la empresa asignada: el gerente consulta desde la app.
        UsuarioEmpresa.objects.create(usuario=gerente, empresa=self.empresa)
        self.registrar(Decimal('45.50'))
        self.client.force_login(gerente)
        for respuesta in (
            self.client.get(reverse('contado_credito')),
            self.client.get(self.url),
            self.client.post(self.url, {'porcentaje': '10'}),
        ):
            self.assertRedirects(respuesta, reverse('inicio'), fetch_redirect_response=False)
        self.assertEqual(self.guardado(), Decimal('45.50'))
        self.assertNotContains(self.client.get(reverse('inicio')), reverse('contado_credito'))

    def test_menu_marca_la_opcion_como_activa(self):
        respuesta = self.client.get(self.url)
        self.assertContains(
            respuesta, '<a href="/contado-credito/" class="menu-opcion activa" aria-current="page">'
        )

    # Porcentaje

    def test_muestra_el_porcentaje_guardado_con_coma(self):
        self.assertNotIn('value=', self.casilla(self.client.get(self.url)))
        self.registrar(Decimal('45.50'))
        self.assertIn('value="45,50"', self.casilla(self.client.get(self.url)))

    def test_guarda_valores_validos(self):
        for escrito, esperado in (('45,50', '45.50'), ('0', '0'), ('100', '100')):
            with self.subTest(escrito=escrito):
                respuesta = self.guardar(escrito)
                self.assertRedirects(respuesta, self.url)
                self.assertContains(respuesta, 'Porcentaje de contado guardado.')
                self.assertEqual(self.guardado(), Decimal(esperado))
        self.assertIn('value="100"', self.casilla(respuesta))

    def test_vacio_quita_el_porcentaje(self):
        self.registrar(Decimal('45.50'))
        respuesta = self.guardar('')
        self.assertContains(respuesta, 'Porcentaje de contado quitado.')
        self.assertIsNone(self.guardado())

    def test_no_cambia_el_porcentaje_de_otra_empresa(self):
        otra = crear_empresa('Otra empresa', 'unidades', TipoPeriodo.MENSUAL).presupuestos.get()
        self.guardar('45,50')
        otra.refresh_from_db()
        self.assertIsNone(otra.porcentaje_contado)

    def test_valores_no_validos_muestran_el_error_y_conservan_lo_escrito(self):
        self.registrar(Decimal('45.50'))
        for escrito, mensaje in (
            ('-1', 'El porcentaje debe estar entre 0 y 100.'),
            ('100,01', 'El porcentaje debe estar entre 0 y 100.'),
            ('33,333', 'El porcentaje admite como máximo 2 decimales.'),
            ('abc', 'Escribe un número, por ejemplo 45,50.'),
        ):
            with self.subTest(escrito=escrito):
                respuesta = self.guardar(escrito)
                self.assertEqual(respuesta.status_code, 200)
                self.assertContains(
                    respuesta,
                    f'<small class="error-campo" id="id_porcentaje_error">{mensaje}</small>',
                )
                self.assertIn(f'value="{escrito}"', self.casilla(respuesta))
                self.assertEqual(self.guardado(), Decimal('45.50'))

    def test_la_casilla_lleva_los_avisos_del_navegador_sin_el_de_obligatorio(self):
        respuesta = self.client.get(self.url)
        casilla = self.casilla(respuesta)
        for atributo in ('error-invalido', 'error-rango', 'error-decimales'):
            self.assertIn(f'data-{atributo}="', casilla)
        self.assertIn('data-minimo="0"', casilla)
        self.assertIn('data-maximo="100"', casilla)
        self.assertIn('data-decimales="2"', casilla)
        self.assertNotIn('data-error-requerido', casilla)
        self.assertNotIn(' required', casilla)
        self.assertContains(respuesta, 'data-guardar-porcentajes', count=1)

    # Avisos y tabla

    def comprobar_avisos(self, respuesta, *esperados):
        for texto in (self.SIN_PROYECCION, self.SIN_PRECIO, self.SIN_PORCENTAJE):
            with self.subTest(texto=texto):
                self.assertContains(respuesta, texto, count=1 if texto in esperados else 0)
        self.assertContains(respuesta, 'class="aviso aviso-info"', count=1)

    def test_sin_proyeccion_avisa_con_enlace_y_sin_tabla(self):
        respuesta = self.client.get(self.url)
        self.comprobar_avisos(respuesta, self.SIN_PROYECCION, self.SIN_PORCENTAJE)
        self.assertContains(respuesta, f'href="/proyeccion/unidades/?empresa={self.empresa.pk}"')
        self.assertNotContains(respuesta, '<table')
        self.registrar(Decimal('0'))
        self.comprobar_avisos(self.client.get(self.url), self.SIN_PROYECCION)

    def test_con_proyeccion_muestra_los_periodos_sin_montos(self):
        self.proyectar()
        respuesta = self.client.get(self.url)
        self.comprobar_avisos(respuesta, self.SIN_PRECIO, self.SIN_PORCENTAJE)
        for titulo in ('Mes', 'Ventas netas', 'Contado', 'Crédito'):
            self.assertRegex(respuesta.content.decode(), rf'<th scope="col"[^>]*>{titulo}</th>')
        for numero in (6, 7, 8):
            self.assertContains(respuesta, f'<th scope="row">M{numero}</th>')
        # Tres montos en cada uno de los 3 periodos y en el total: vacíos, no en 0.
        self.assertContains(respuesta, '<td class="celda-numero">—</td>', count=12)

    def test_con_proyeccion_y_porcentaje_solo_falta_el_precio(self):
        self.proyectar()
        # Un 0 % escrito por el usuario es un dato, no un dato que falta.
        self.comprobar_avisos(self.guardar('0'), self.SIN_PRECIO)


class ContadoCreditoMontosTests(TestCase):
    """HU-30 (TI-30.1, parte 2): los montos en la pantalla, de principio a fin (CP-12, CP-19)."""

    SIN_PROYECCION = 'Esta empresa todavía no tiene una proyección.'
    SIN_REPARTO = 'No se pudieron repartir las unidades por línea.'
    SIN_PRECIO = 'Falta el precio de'
    SIN_ACTUALIZAR = 'Esta proyección se guardó antes de calcular el contado y el crédito.'
    SIN_PORCENTAJE = 'Falta registrar el porcentaje de contado.'
    ENCABEZADO = ['Mes', 'Ventas netas', 'Contado', 'Crédito']

    @classmethod
    def setUpTestData(cls):
        cls.usuario = crear_usuario()

    def setUp(self):
        self.client.force_login(self.usuario)

    def crear(self, lineas):
        """lineas: {"Categoria" o "Categoria / Producto": [unidades por periodo]}."""
        self.empresa = crear_empresa('Empresa de prueba', 'unidades', TipoPeriodo.MENSUAL)
        self.presupuesto = self.empresa.presupuestos.get()
        self.claves, categorias, periodos = {}, {}, {}
        for linea, serie in lineas.items():
            nombre, _, nombre_producto = linea.partition(' / ')
            if nombre not in categorias:
                categorias[nombre] = crear_categoria(self.empresa, nombre)
            categoria = categorias[nombre]
            producto = crear_producto(categoria, nombre_producto) if nombre_producto else None
            self.claves[linea] = (categoria.id, producto.id if producto else 0)
            for numero, unidades in enumerate(serie, start=1):
                if numero not in periodos:
                    periodos[numero] = PeriodoHistorico.objects.create(
                        presupuesto=self.presupuesto, numero=numero, etiqueta=f'M{numero}'
                    )
                VentaHistorica.objects.create(
                    periodo=periodos[numero], categoria=categoria, producto=producto, unidades=unidades
                )

    # Cada dato se guarda desde su pantalla, como lo hace el contador.

    def enviar(self, url, datos, mensaje):
        respuesta = self.client.post(url, datos, follow=True)
        self.assertContains(respuesta, mensaje)
        return respuesta

    def url_de(self, nombre):
        return f'{reverse(nombre)}?empresa={self.empresa.pk}'

    def campos(self, prefijo, valores, sufijo=''):
        return {
            f'{prefijo}_{self.claves[n][0]}_{self.claves[n][1]}{sufijo}': v for n, v in valores.items()
        }

    def guardar_precios(self, valores):
        url = reverse('precio_lista', args=[self.empresa.pk])
        self.enviar(url, self.campos('precio', valores), 'Precios guardados.')

    def guardar_descuentos(self, valores):
        datos = {}
        for (nombre, numero), valor in valores.items():
            datos.update(self.campos('descuento', {nombre: valor}, f'_{numero}'))
        self.enviar(self.url_de('descuentos'), datos, 'Descuentos guardados.')

    def guardar_participacion(self, valores):
        datos = {'accion': 'guardar_manual', **self.campos('porcentaje', valores)}
        self.enviar(self.url_de('participacion'), datos, 'Participación manual guardada.')

    def guardar_porcentaje(self, valor):
        mensaje = 'Porcentaje de contado guardado.' if valor else 'Porcentaje de contado quitado.'
        return self.enviar(self.url_de('contado_credito'), {'porcentaje': valor}, mensaje)

    def proyectar(self, horizonte=3):
        self.enviar(
            self.url_de('proyeccion_unidades'), {'horizonte': horizonte}, 'Proyección guardada.'
        )

    def ver(self):
        return self.client.get(self.url_de('contado_credito'))

    def caso_1(self, porcentaje='60'):
        self.crear({
            'Damas': [383, 414, 441, 486, 527],
            'Caballeros': [298, 322, 343, 378, 410],
            'Niños': [169, 184, 196, 216, 233],
        })
        self.guardar_participacion({'Damas': '45', 'Caballeros': '35', 'Niños': '20'})
        self.guardar_precios({'Damas': '38', 'Caballeros': '45', 'Niños': '28'})
        self.proyectar()
        self.guardar_descuentos({('Damas', 7): '5', ('Caballeros', 8): '4', ('Niños', 8): '3'})
        if porcentaje is not None:
            self.guardar_porcentaje(porcentaje)

    def tabla(self, respuesta):
        html = respuesta.content.decode().split('id="titulo-periodos"')[1]
        filas = re.findall(r'<tr[^>]*>(.*?)</tr>', html.split('</table>')[0], re.S)
        return [
            [celda.strip() for celda in re.findall(r'<t[hd][^>]*>(.*?)</t[hd]>', fila, re.S)]
            for fila in filas
        ]

    def comprobar_aviso(self, respuesta, *esperados):
        """Un solo aviso, con los textos esperados y ninguno de los demás."""
        for texto in (
            self.SIN_PROYECCION, self.SIN_REPARTO, self.SIN_PRECIO,
            self.SIN_ACTUALIZAR, self.SIN_PORCENTAJE,
        ):
            with self.subTest(texto=texto):
                self.assertContains(respuesta, texto, count=1 if texto in esperados else 0)
        self.assertContains(respuesta, 'class="aviso aviso-info"', count=1 if esperados else 0)

    # Montos

    def test_caso_1_cp_12(self):
        self.caso_1()
        respuesta = self.ver()
        self.assertEqual(self.tabla(respuesta), [
            self.ENCABEZADO,
            ['M6', '47 678,00', '28 606,80', '19 071,20'],
            ['M7', '49 625,40', '29 775,24', '19 850,16'],
            ['M8', '52 712,80', '31 627,68', '21 085,12'],
            ['Total', '150 016,20', '90 009,72', '60 006,48'],
        ])
        self.comprobar_aviso(respuesta)

    def test_caso_2_cp_12(self):
        self.crear({
            'Bebidas / Jugo': [84, 92, 91, 102, 108, 112],
            'Bebidas / Agua': [42, 46, 46, 51, 54, 57],
            'Snacks': [84, 92, 91, 102, 108, 112],
        })
        self.guardar_precios({'Bebidas / Jugo': '1,25', 'Bebidas / Agua': '0,80', 'Snacks': '2,10'})
        self.guardar_porcentaje('70')
        self.proyectar(4)
        self.guardar_descuentos({('Snacks', 8): '10'})
        self.assertEqual(self.tabla(self.ver()), [
            self.ENCABEZADO,
            ['M7', '443,30', '310,31', '132,99'],
            ['M8', '438,96', '307,27', '131,69'],
            ['M9', '487,50', '341,25', '146,25'],
            ['M10', '507,90', '355,53', '152,37'],
            ['Total', '1 877,66', '1 314,36', '563,30'],
        ])

    def test_cambiar_un_precio_cp_19(self):
        self.caso_1()
        self.guardar_precios({'Damas': '40', 'Caballeros': '45', 'Niños': '28'})
        self.assertEqual(
            self.tabla(self.ver())[-1], ['Total', '153 520,80', '92 112,48', '61 408,32']
        )

    def test_cambiar_un_descuento(self):
        self.caso_1()
        self.guardar_descuentos({('Damas', 7): '0', ('Caballeros', 8): '4', ('Niños', 8): '3'})
        self.assertEqual(
            self.tabla(self.ver())[-1], ['Total', '151 144,80', '90 686,88', '60 457,92']
        )

    def test_cambiar_la_participacion(self):
        self.caso_1()
        self.guardar_participacion({'Damas': '50', 'Caballeros': '30', 'Niños': '20'})
        self.assertEqual(
            self.tabla(self.ver())[-1], ['Total', '148 630,80', '89 178,48', '59 452,32']
        )

    def test_cambiar_el_porcentaje_incluye_cero_y_cien(self):
        self.caso_1()
        for escrito, contado, credito in (
            ('50', '75 008,10', '75 008,10'),
            ('0', '0,00', '150 016,20'),
            ('100', '150 016,20', '0,00'),
        ):
            with self.subTest(escrito=escrito):
                respuesta = self.guardar_porcentaje(escrito)
                self.assertEqual(
                    self.tabla(respuesta)[-1], ['Total', '150 016,20', contado, credito]
                )
                self.comprobar_aviso(respuesta)

    # Lo que falta

    def test_sin_porcentaje_se_ven_las_ventas_netas(self):
        self.caso_1(porcentaje=None)
        respuesta = self.ver()
        self.assertEqual(self.tabla(respuesta)[1], ['M6', '47 678,00', '—', '—'])
        self.assertEqual(self.tabla(respuesta)[-1], ['Total', '150 016,20', '—', '—'])
        self.comprobar_aviso(respuesta, self.SIN_PORCENTAJE)
        # Quitar un porcentaje ya guardado deja la pantalla igual.
        self.guardar_porcentaje('60')
        respuesta = self.guardar_porcentaje('')
        self.assertEqual(self.tabla(respuesta)[-1], ['Total', '150 016,20', '—', '—'])
        self.comprobar_aviso(respuesta, self.SIN_PORCENTAJE)

    def test_sin_un_precio(self):
        self.caso_1()
        self.guardar_precios({'Damas': '38', 'Caballeros': '45', 'Niños': ''})
        respuesta = self.ver()
        self.assertEqual(self.tabla(respuesta)[-1], ['Total', '—', '—', '—'])
        self.comprobar_aviso(respuesta, self.SIN_PRECIO)
        self.assertContains(respuesta, 'Falta el precio de Niños.')
        self.assertContains(respuesta, f'href="{reverse("precio_lista", args=[self.empresa.pk])}"')

    def test_sin_reparto(self):
        self.crear({n: [3 if i == j else 0 for j in range(5)] for i, n in enumerate('ABCDE')})
        self.guardar_precios({n: '1' for n in 'ABCDE'})
        self.guardar_porcentaje('60')
        self.proyectar(1)
        respuesta = self.ver()
        self.assertEqual(self.tabla(respuesta)[-1], ['Total', '—', '—', '—'])
        self.comprobar_aviso(respuesta, self.SIN_REPARTO)
        self.assertContains(respuesta, 'boton-pequeno" href="' + self.url_de('participacion'))

    def test_proyeccion_guardada_antes_de_este_cambio(self):
        self.caso_1()
        detalles = DetalleProyeccion.objects.filter(proyeccion__presupuesto=self.presupuesto)
        # Guardada después de HU-29: tiene ventas netas, pero no contado ni crédito.
        detalles.update(contado=None, credito=None)
        respuesta = self.ver()
        self.assertEqual(self.tabla(respuesta)[-1], ['Total', '150 016,20', '—', '—'])
        self.comprobar_aviso(respuesta, self.SIN_ACTUALIZAR)
        self.assertContains(respuesta, 'Guarda el porcentaje o proyecta otra vez para verlos.')
        # Guardada antes de HU-14: no tiene ningún monto.
        detalles.update(ventas_brutas=None, descuento=None, ventas_netas=None)
        respuesta = self.ver()
        self.assertEqual(self.tabla(respuesta)[-1], ['Total', '—', '—', '—'])
        self.comprobar_aviso(respuesta, self.SIN_ACTUALIZAR)
        # Hacer lo que dice el aviso los calcula.
        respuesta = self.guardar_porcentaje('60')
        self.assertEqual(
            self.tabla(respuesta)[-1], ['Total', '150 016,20', '90 009,72', '60 006,48']
        )
        self.comprobar_aviso(respuesta)


class AccesoPorEmpresaTests(TestCase):
    """HU-01 (TI-01.5): cada usuario ve solo sus empresas, también escribiendo la dirección a mano."""

    @classmethod
    def setUpTestData(cls):
        from core.servicios import agregar_periodo

        cls.contador = crear_usuario(Rol.CONTADOR, 'contador')
        cls.gerente = crear_usuario(Rol.GERENTE, 'gerente')
        cls.superadmin = crear_usuario(Rol.SUPERADMIN, 'superadmin')
        cls.sin_rol = get_user_model().objects.create_user(username='sin_rol', password=CLAVE)
        cls.propia = crear_empresa('Ferreteria Sol', 'unidades', TipoPeriodo.MENSUAL, usuario=cls.contador)
        cls.ajena = crear_empresa('Panaderia Luna', 'unidades', TipoPeriodo.MENSUAL)
        UsuarioEmpresa.objects.create(usuario=cls.gerente, empresa=cls.propia)
        cls.categorias = {}
        for empresa in (cls.propia, cls.ajena):
            categoria = crear_categoria(empresa, 'General')
            cls.categorias[empresa.pk] = categoria
            agregar_periodo(empresa.presupuestos.get(), 'P1', {(categoria.id, None): 10})

    def direcciones(self, empresa):
        """Direcciones que muestran o cambian los datos de una empresa."""
        pk = empresa.pk
        categoria = self.categorias[pk]
        return [
            ('get', reverse('empresa_editar', args=[pk])),
            ('post', reverse('empresa_editar', args=[pk])),
            ('get', reverse('categoria_lista', args=[pk])),
            ('post', reverse('categoria_crear', args=[pk])),
            ('post', reverse('producto_crear', args=[categoria.pk])),
            ('get', reverse('historial_lista', args=[pk])),
            ('get', reverse('historial_periodo_nuevo', args=[pk])),
            ('post', reverse('historial_periodo_nuevo', args=[pk])),
            ('get', reverse('historial_periodo_editar', args=[pk, 1])),
            ('post', reverse('historial_periodo_editar', args=[pk, 1])),
            ('post', reverse('historial_eliminar_ultimo', args=[pk])),
            ('get', reverse('precio_lista', args=[pk])),
            ('post', reverse('precio_lista', args=[pk])),
            ('get', f"{reverse('proyeccion')}?empresa={pk}"),
            ('get', f"{reverse('proyeccion_unidades')}?empresa={pk}"),
            ('post', f"{reverse('proyeccion_unidades')}?empresa={pk}"),
            ('get', f"{reverse('participacion')}?empresa={pk}"),
            ('post', f"{reverse('participacion')}?empresa={pk}"),
        ]

    LISTAS = [
        'empresa_lista', 'categoria_empresas', 'historial_empresas',
        'precio_empresas', 'proyeccion_unidades', 'participacion',
    ]

    def test_contador_recibe_404_con_la_empresa_de_otro(self):
        self.client.force_login(self.contador)
        for metodo, url in self.direcciones(self.ajena):
            with self.subTest(metodo=metodo, url=url):
                respuesta = getattr(self.client, metodo)(url, {'nombre': 'Nueva'} if metodo == 'post' else None)
                self.assertEqual(respuesta.status_code, 404)
        self.assertEqual(self.ajena.categorias.count(), 1)
        self.assertEqual(self.ajena.presupuestos.get().periodos_historicos.count(), 1)

    def test_contador_abre_su_empresa(self):
        self.client.force_login(self.contador)
        for metodo, url in self.direcciones(self.propia):
            if metodo == 'get':
                with self.subTest(url=url):
                    self.assertEqual(self.client.get(url).status_code, 200)

    def test_contador_ve_solo_sus_empresas_en_las_listas(self):
        self.client.force_login(self.contador)
        for nombre in self.LISTAS:
            with self.subTest(lista=nombre):
                respuesta = self.client.get(reverse(nombre))
                self.assertContains(respuesta, 'Ferreteria Sol')
                self.assertNotContains(respuesta, 'Panaderia Luna')

    def test_superadmin_ve_todas(self):
        self.client.force_login(self.superadmin)
        for nombre in self.LISTAS:
            with self.subTest(lista=nombre):
                respuesta = self.client.get(reverse(nombre))
                self.assertContains(respuesta, 'Ferreteria Sol')
                self.assertContains(respuesta, 'Panaderia Luna')
        for metodo, url in self.direcciones(self.ajena):
            if metodo == 'get':
                with self.subTest(url=url):
                    self.assertEqual(self.client.get(url).status_code, 200)

    def test_gerente_y_usuario_sin_rol_van_al_inicio(self):
        for usuario in (self.gerente, self.sin_rol):
            self.client.force_login(usuario)
            direcciones = self.direcciones(self.propia) + [
                ('get', reverse(nombre)) for nombre in self.LISTAS + ['empresa_crear']
            ]
            for metodo, url in direcciones:
                with self.subTest(usuario=usuario.username, metodo=metodo, url=url):
                    respuesta = getattr(self.client, metodo)(url)
                    self.assertRedirects(respuesta, reverse('inicio'), fetch_redirect_response=False)
        self.assertEqual(self.propia.categorias.count(), 1)

    def test_gerente_no_ve_las_opciones_de_empresas_en_el_menu(self):
        self.client.force_login(self.gerente)
        respuesta = self.client.get(reverse('inicio'))
        self.assertEqual(respuesta.status_code, 200)
        self.assertNotContains(respuesta, reverse('empresa_lista'))
        self.assertNotContains(respuesta, reverse('historial_empresas'))
        self.assertContains(respuesta, 'Gerente')
        self.assertContains(respuesta, 'desde la app')

    def test_contador_ve_las_opciones_y_su_rol(self):
        self.client.force_login(self.contador)
        respuesta = self.client.get(reverse('inicio'))
        self.assertContains(respuesta, reverse('empresa_lista'))
        self.assertContains(respuesta, 'Contador')
        self.assertNotContains(respuesta, 'desde la app')

    def test_la_empresa_que_crea_el_contador_se_le_asigna(self):
        self.client.force_login(self.contador)
        respuesta = self.client.post(reverse('empresa_crear'), {
            'nombre': 'Taller Norte', 'unidad_medida': 'unidades', 'tipo_periodo': 'MENSUAL',
        })
        self.assertRedirects(respuesta, reverse('empresa_lista'))
        self.assertTrue(UsuarioEmpresa.objects.filter(
            usuario=self.contador, empresa__nombre='Taller Norte').exists())
        self.assertContains(self.client.get(reverse('empresa_lista')), 'Taller Norte')


class DescuentosPantallaTests(TestCase):
    """HU-29 (TI-29.2): pantalla de descuentos por línea y periodo, y ventas netas."""

    SIN_PROYECCION = 'Primero proyecta las unidades'
    ERROR_RANGO = 'El porcentaje debe estar entre 0 y 100.'

    @classmethod
    def setUpTestData(cls):
        cls.usuario = crear_usuario()

    def setUp(self):
        self.client.force_login(self.usuario)

    def caso_1(self, precios=True):
        """Caso 1 de la sección 6.1, con participación manual 45 / 35 / 20."""
        from core.servicios import guardar_participacion_manual, guardar_precios

        self.empresa = crear_empresa('Empresa de prueba', 'pares', TipoPeriodo.MENSUAL)
        self.presupuesto = self.empresa.presupuestos.get()
        self.claves = {}
        historial = {
            'Damas': [383, 414, 441, 486, 527],
            'Caballeros': [298, 322, 343, 378, 410],
            'Niños': [169, 184, 196, 216, 233],
        }
        periodos = [
            PeriodoHistorico.objects.create(presupuesto=self.presupuesto, numero=x, etiqueta=f'M{x}')
            for x in range(1, 6)
        ]
        for nombre, unidades in historial.items():
            categoria = crear_categoria(self.empresa, nombre)
            self.claves[nombre] = (categoria.id, None)
            for periodo, valor in zip(periodos, unidades):
                VentaHistorica.objects.create(periodo=periodo, categoria=categoria, unidades=valor)
        guardar_participacion_manual(self.presupuesto, {
            self.claves['Damas']: Decimal('0.45'),
            self.claves['Caballeros']: Decimal('0.35'),
            self.claves['Niños']: Decimal('0.20'),
        })
        valores = {'Damas': '38', 'Caballeros': '45', 'Niños': '28'}
        if not precios:
            del valores['Niños']
        guardar_precios(self.presupuesto, {self.claves[n]: Decimal(v) for n, v in valores.items()})

    def proyectar(self):
        self.client.post(
            f"{reverse('proyeccion_unidades')}?empresa={self.empresa.pk}", {'horizonte': 3}
        )

    def url(self):
        return f"{reverse('descuentos')}?empresa={self.empresa.pk}"

    def campo(self, nombre, numero):
        categoria_id, producto_id = self.claves[nombre]
        return f'descuento_{categoria_id}_{producto_id or 0}_{numero}'

    def guardar(self, valores):
        datos = {self.campo(nombre, numero): valor for (nombre, numero), valor in valores.items()}
        return self.client.post(self.url(), datos, follow=True)

    # Rutas y estados

    def test_sin_empresa_muestra_la_lista(self):
        self.caso_1()
        respuesta = self.client.get(reverse('descuentos'))
        self.assertEqual(respuesta.status_code, 200)
        self.assertContains(respuesta, f"{reverse('descuentos')}?empresa={self.empresa.pk}")

    def test_sin_proyeccion_muestra_el_aviso_y_no_el_formulario(self):
        self.caso_1()
        respuesta = self.client.get(self.url())
        self.assertContains(respuesta, self.SIN_PROYECCION)
        self.assertNotContains(respuesta, 'name="descuento_')

    def test_menu_marca_descuentos(self):
        self.caso_1()
        respuesta = self.client.get(self.url())
        self.assertRegex(
            respuesta.content.decode(), r'<a href="/descuentos/" class="menu-opcion activa"'
        )

    # Formulario y montos

    def test_casillas_por_linea_y_periodo_con_cero_por_defecto(self):
        self.caso_1()
        self.proyectar()
        html = self.client.get(self.url()).content.decode()
        for nombre in ('Damas', 'Caballeros', 'Niños'):
            for numero in (6, 7, 8):
                self.assertIn(f'name="{self.campo(nombre, numero)}"', html)
        self.assertIn('47 678,00', html)
        self.assertIn('152 262,00', html)

    def test_guardar_un_descuento_muestra_el_monto(self):
        self.caso_1()
        self.proyectar()
        respuesta = self.guardar({('Damas', 7): '5'})
        self.assertContains(respuesta, 'Descuentos guardados.')
        self.assertContains(respuesta, '1 128,60')
        self.assertContains(respuesta, '49 625,40')

    def test_descuentos_del_caso_1_cp_11(self):
        self.caso_1()
        self.proyectar()
        respuesta = self.guardar({('Damas', 7): '5', ('Caballeros', 8): '4', ('Niños', 8): '3,00'})
        self.assertContains(respuesta, '1 117,20')
        self.assertContains(respuesta, '2 245,80')
        self.assertContains(respuesta, '150 016,20')

    def test_fuera_de_rango_no_guarda(self):
        from core.models import DescuentoLinea

        self.caso_1()
        self.proyectar()
        for valor in ('101', '-1'):
            with self.subTest(valor=valor):
                respuesta = self.guardar({('Damas', 7): valor})
                self.assertContains(respuesta, self.ERROR_RANGO)
        self.assertFalse(DescuentoLinea.objects.exists())

    def test_falta_un_precio(self):
        self.caso_1(precios=False)
        self.proyectar()
        respuesta = self.client.get(self.url())
        self.assertContains(respuesta, 'Falta el precio de Niños.')
        self.assertContains(respuesta, reverse('precio_lista', args=[self.empresa.pk]))
        self.assertNotContains(respuesta, '47 678,00')


class GerentesYClaveTemporalTests(TestCase):
    """HU-01 (TI-01.6): gerentes del contador (CP-25), contraseña temporal (CP-26, parte web) y D-H7."""

    NUEVA = 'Nueva-clave-segura-2026'
    TEMPORAL = 'Temporal-segura-2026'

    @classmethod
    def setUpTestData(cls):
        cls.contador_a = crear_usuario(Rol.CONTADOR, 'contador_a')
        cls.contador_b = crear_usuario(Rol.CONTADOR, 'contador_b')
        cls.empresa_a = crear_empresa('Ferreteria Sol', 'unidades', TipoPeriodo.MENSUAL, usuario=cls.contador_a)
        cls.empresa_b = crear_empresa('Panaderia Luna', 'unidades', TipoPeriodo.MENSUAL, usuario=cls.contador_b)

    def agregar(self, contador, empresa, nombre='pedro', clave=None, **extra):
        self.client.force_login(contador)
        clave = self.TEMPORAL if clave is None else clave
        return self.client.post(reverse('gerente_crear'), {
            'usuario': nombre, 'empresas': [empresa.pk], 'clave': clave, **extra,
        })

    def gerente(self, nombre='pedro'):
        return get_user_model().objects.get(username__iexact=nombre)

    def test_cp26_contrasena_temporal(self):
        respuesta = self.agregar(self.contador_a, self.empresa_a)
        self.assertRedirects(respuesta, reverse('gerente_lista'))
        gerente = self.gerente()
        self.assertTrue(gerente.perfil.debe_cambiar_clave)
        self.assertNotIn(self.TEMPORAL, gerente.password)

        self.client.logout()
        self.assertTrue(self.client.login(username='pedro', password=self.TEMPORAL))
        for url in (reverse('inicio'), reverse('empresa_lista'), reverse('gerente_lista')):
            with self.subTest(url=url):
                self.assertRedirects(self.client.get(url), reverse('cambiar_clave'))
        self.assertEqual(self.client.get(reverse('cambiar_clave')).status_code, 200)

        respuesta = self.client.post(reverse('cambiar_clave'), {
            'old_password': self.TEMPORAL, 'new_password1': self.NUEVA, 'new_password2': self.NUEVA,
        })
        self.assertRedirects(respuesta, reverse('inicio'))
        gerente.refresh_from_db()
        self.assertFalse(gerente.perfil.debe_cambiar_clave)
        self.assertEqual(self.client.get(reverse('inicio')).status_code, 200)

        self.client.logout()
        self.assertFalse(self.client.login(username='pedro', password=self.TEMPORAL))
        self.assertTrue(self.client.login(username='pedro', password=self.NUEVA))

    def cambiar_clave(self, actual, nueva):
        return self.client.post(reverse('cambiar_clave'), {
            'old_password': actual, 'new_password1': nueva, 'new_password2': nueva,
        })

    def test_no_se_puede_repetir_la_contrasena_temporal(self):
        """HU-35 (TI-35.1): la conoce quien creó la cuenta."""
        self.agregar(self.contador_a, self.empresa_a)
        antes = self.gerente()
        self.client.force_login(antes)
        respuesta = self.cambiar_clave(self.TEMPORAL, self.TEMPORAL)
        self.assertContains(respuesta, 'La contraseña nueva no puede ser igual a la temporal.', count=1)
        despues = self.gerente()
        self.assertEqual(despues.password, antes.password)
        self.assertTrue(despues.perfil.debe_cambiar_clave)

    def test_las_demas_reglas_de_la_contrasena_siguen_igual(self):
        self.agregar(self.contador_a, self.empresa_a)
        self.client.force_login(self.gerente())
        corta = self.cambiar_clave(self.TEMPORAL, '12345')
        for motivo in ('La contraseña es demasiado corta. Debe contener por lo menos 8 caracteres.',
                       'Esta contraseña es demasiado común.', 'Esta contraseña es completamente numérica.'):
            with self.subTest(motivo=motivo):
                self.assertContains(corta, f'<small class="error-campo">{motivo}</small>', count=1, html=True)
        self.assertContains(self.cambiar_clave('otra-clave', self.NUEVA), 'Su contraseña antigua es incorrecta.')
        self.assertTrue(self.gerente().perfil.debe_cambiar_clave)

    def test_una_contrasena_propia_si_se_puede_repetir(self):
        self.client.force_login(self.contador_a)
        self.assertRedirects(self.cambiar_clave(CLAVE, CLAVE), reverse('inicio'))

    def test_cp25_gerente_con_empresas_de_dos_contadores(self):
        self.agregar(self.contador_a, self.empresa_a, 'Pedro')
        respuesta = self.agregar(self.contador_b, self.empresa_b, 'pedro', clave='', confirmar='Pedro')
        self.assertRedirects(respuesta, reverse('gerente_lista'))
        gerente = self.gerente()
        self.assertEqual(get_user_model().objects.filter(username__iexact='pedro').count(), 1)
        self.assertEqual(
            set(UsuarioEmpresa.objects.filter(usuario=gerente).values_list('empresa', flat=True)),
            {self.empresa_a.pk, self.empresa_b.pk},
        )

        # Cada contador ve en su lista solo su empresa.
        lista_b = self.client.get(reverse('gerente_lista'))  # la sesión es de contador_b
        self.assertContains(lista_b, 'Pedro')
        self.assertContains(lista_b, 'Panaderia Luna')
        self.assertNotContains(lista_b, 'Ferreteria Sol')

        # "Editar empresas" tampoco menciona la de A, y B no puede cambiarla.
        editar = reverse('gerente_editar', args=[gerente.pk])
        self.assertNotContains(self.client.get(editar), 'Ferreteria Sol')
        respuesta = self.client.post(editar, {'empresas': [self.empresa_a.pk]})
        self.assertContains(respuesta, servicios.MENSAJE_EMPRESA_AJENA)
        self.assertNotContains(respuesta, 'Ferreteria Sol')
        self.assertEqual(UsuarioEmpresa.objects.filter(usuario=gerente).count(), 2)

        # Contador B quita la suya; la de A sigue.
        self.assertRedirects(
            self.client.post(editar, {'confirmar_sin_empresas': '1'}), reverse('gerente_lista')
        )
        self.assertEqual(
            list(UsuarioEmpresa.objects.filter(usuario=gerente).values_list('empresa', flat=True)),
            [self.empresa_a.pk],
        )

    def test_gerente_existente_no_cambia_su_contrasena(self):
        self.agregar(self.contador_a, self.empresa_a)
        clave_antes = self.gerente().password
        for extra in ({}, {'confirmar': 'pedro'}):
            with self.subTest(extra=extra):
                self.agregar(self.contador_b, self.empresa_b, 'PEDRO', clave='Otra-clave-segura-2026', **extra)
                self.assertEqual(self.gerente().password, clave_antes)
        self.assertTrue(UsuarioEmpresa.objects.filter(usuario=self.gerente(), empresa=self.empresa_b).exists())

    def test_dh7_usuario_que_no_es_gerente_activo(self):
        inactivo = crear_usuario(Rol.GERENTE, 'inactivo')
        inactivo.is_active = False
        inactivo.save()
        for nombre in ('contador_a', 'Inactivo'):
            with self.subTest(nombre=nombre):
                respuesta = self.agregar(self.contador_b, self.empresa_b, nombre, clave='')
                self.assertEqual(respuesta.status_code, 200)
                self.assertContains(respuesta, 'no es un gerente activo')
        self.assertFalse(UsuarioEmpresa.objects.filter(empresa=self.empresa_b).exclude(
            usuario=self.contador_b).exists())
        inactivo.refresh_from_db()
        self.assertFalse(inactivo.is_active)
        self.assertEqual(self.contador_a.perfil.rol, Rol.CONTADOR)

    def test_gerente_nuevo_necesita_contrasena_valida(self):
        respuesta = self.agregar(self.contador_a, self.empresa_a, 'nuevo', clave='')
        self.assertEqual(respuesta.status_code, 200)
        self.assertContains(respuesta, 'Escribe una contraseña')
        respuesta = self.agregar(self.contador_a, self.empresa_a, 'nuevo', clave='123')
        self.assertEqual(respuesta.status_code, 200)
        self.assertFalse(get_user_model().objects.filter(username='nuevo').exists())

    def test_solo_se_elige_entre_las_empresas_propias(self):
        respuesta = self.agregar(self.contador_a, self.empresa_b)
        self.assertEqual(respuesta.status_code, 200)
        self.assertFalse(get_user_model().objects.filter(username='pedro').exists())
        formulario = self.client.get(reverse('gerente_crear'))
        self.assertContains(formulario, 'Ferreteria Sol')
        self.assertNotContains(formulario, 'Panaderia Luna')

    def test_editar_a_un_usuario_que_no_es_gerente_da_404(self):
        self.client.force_login(self.contador_a)
        url = reverse('gerente_editar', args=[self.contador_a.pk])
        self.assertEqual(self.client.get(url).status_code, 404)
        self.assertEqual(self.client.post(url, {'confirmar_sin_empresas': '1'}).status_code, 404)
        self.assertTrue(UsuarioEmpresa.objects.filter(usuario=self.contador_a, empresa=self.empresa_a).exists())

    def test_gerente_no_abre_las_pantallas_de_gerentes(self):
        self.agregar(self.contador_a, self.empresa_a)
        gerente = self.gerente()
        gerente.perfil.debe_cambiar_clave = False
        gerente.perfil.save()
        self.client.force_login(gerente)
        for url in (reverse('gerente_lista'), reverse('gerente_crear'),
                    reverse('gerente_editar', args=[gerente.pk])):
            with self.subTest(url=url):
                self.assertRedirects(self.client.get(url), reverse('inicio'))
                self.assertRedirects(self.client.post(url), reverse('inicio'))
        inicio = self.client.get(reverse('inicio'))
        self.assertNotContains(inicio, reverse('gerente_lista'))
        self.assertContains(inicio, reverse('cambiar_clave'))

    def test_menu_gerentes_solo_para_el_contador(self):
        self.client.force_login(self.contador_a)
        inicio = self.client.get(reverse('inicio'))
        self.assertContains(inicio, reverse('gerente_lista'))
        self.assertContains(inicio, reverse('cambiar_clave'))
        self.client.force_login(crear_usuario(Rol.SUPERADMIN, 'jefe'))
        self.assertNotContains(self.client.get(reverse('inicio')), reverse('gerente_lista'))



class EmpresasDelGerenteTests(TestCase):
    """F-A16 (TI-00.6): las pantallas "Gerentes", "Editar empresas" y "Crear gerente"."""

    TEMPORAL = 'Temporal-segura-2026'
    AVISO_SIN_EMPRESAS = 'Sin ninguna empresa, no verá nada en la app'

    @classmethod
    def setUpTestData(cls):
        cls.contador = crear_usuario(Rol.CONTADOR, 'contador')
        cls.otro = crear_usuario(Rol.CONTADOR, 'otro')
        cls.uno, cls.dos, cls.tres = (
            crear_empresa(nombre, 'unidades', TipoPeriodo.MENSUAL, usuario=cls.contador)
            for nombre in ('Empresa Uno', 'Empresa Dos', 'Empresa Tres')
        )
        cls.ajena = crear_empresa('Panaderia Luna', 'unidades', TipoPeriodo.MENSUAL, usuario=cls.otro)
        cls.gerente = crear_usuario(Rol.GERENTE, 'pedro')
        for empresa in (cls.uno, cls.ajena):
            servicios.asignar_empresa(cls.gerente, empresa)
        cls.editar = reverse('gerente_editar', args=[cls.gerente.pk])

    def setUp(self):
        self.client.force_login(self.contador)

    def asignadas(self, usuario=None):
        return set(
            UsuarioEmpresa.objects.filter(usuario=usuario or self.gerente).values_list('empresa__nombre', flat=True)
        )

    def casillas(self, respuesta):
        """{empresa: (marcada, bloqueada)} de las casillas de la página."""
        filas = re.findall(
            r'<label[^>]*class="opcion"[^>]*>\s*<input([^>]*)>\s*<span[^>]*>([^<]+)</span>', respuesta.content.decode()
        )
        for atributos, _ in filas:
            self.assertIn('type="checkbox"', atributos)
            self.assertIn('name="empresas"', atributos)
        return {nombre: (' checked' in atributos, ' disabled' in atributos) for atributos, nombre in filas}

    def clave_mostrada(self, respuesta):
        """Lo que trae el campo "Contraseña temporal"; None si la página no lo tiene."""
        campo = re.search(r'<input[^>]*name="clave"[^>]*>', respuesta.content.decode())
        if campo is None:
            return None
        valor = re.search(r' value="([^"]*)"', campo.group())
        return valor.group(1) if valor else ''

    def marcadas(self, respuesta):
        return {nombre for nombre, (marcada, _) in self.casillas(respuesta).items() if marcada}

    def crear(self, empresas, nombre='nuevo', clave=None, **extra):
        clave = self.TEMPORAL if clave is None else clave
        return self.client.post(reverse('gerente_crear'), {
            'usuario': nombre, 'clave': clave,
            'empresas': [empresa.pk for empresa in empresas], **extra,
        })

    def comprobar_aviso(self, respuesta, visible):
        """El aviso de quedarse sin empresas está siempre, para el script; sin él, oculto y sin confirmar."""
        contenido = respuesta.content.decode()
        aviso = re.search(r'<div[^>]*data-aviso-sin-empresas[^>]*>', contenido).group()
        campo = re.search(r'<input[^>]*name="confirmar_sin_empresas"[^>]*>', contenido).group()
        self.assertEqual(' hidden' in aviso, not visible)
        self.assertEqual(' disabled' in campo, not visible)

    # Lista

    def test_lista(self):
        lista = self.client.get(reverse('gerente_lista'))
        self.assertContains(lista, 'pedro')
        self.assertContains(lista, 'Ana Prueba')
        self.assertContains(lista, 'Ve 1 de tus 3 empresas')
        self.assertContains(lista, 'Empresa Uno')
        for texto in ('Empresa Dos', 'Panaderia Luna', 'Quitar acceso', 'Agregar gerente', 'Desactivado'):
            self.assertNotContains(lista, texto)
        self.assertContains(lista, f'href="{self.editar}"', count=1)
        self.assertContains(lista, f'href="{reverse("gerente_crear")}"', count=1)

    def test_lista_con_un_desactivado_y_una_sola_empresa(self):
        self.gerente.is_active = False
        self.gerente.save()
        self.client.force_login(self.otro)
        lista = self.client.get(reverse('gerente_lista'))
        self.assertContains(lista, 'Desactivado')
        self.assertContains(lista, 'Ve tu única empresa')

    def test_lista_del_superadministrador_no_dice_tus(self):
        self.client.force_login(crear_usuario(Rol.SUPERADMIN, 'jefe'))
        self.assertContains(self.client.get(reverse('gerente_lista')), 'Ve 2 de las 4 empresas')

    def test_sin_gerentes(self):
        UsuarioEmpresa.objects.filter(usuario=self.gerente).delete()
        self.assertContains(self.client.get(reverse('gerente_lista')), 'Todavía no hay gerentes en tus empresas.')

    def test_sin_empresas_se_pide_registrar_una(self):
        self.client.force_login(crear_usuario(Rol.CONTADOR, 'recien_llegado'))
        for nombre in ('gerente_lista', 'gerente_crear'):
            with self.subTest(pantalla=nombre):
                respuesta = self.client.get(reverse(nombre))
                self.assertContains(respuesta, 'Primero registra una empresa.')
                self.assertContains(respuesta, reverse('empresa_crear'))
                self.assertNotContains(respuesta, 'name="usuario"')

    def test_muchas_empresas_y_nombres_largos(self):
        largo = 'N' * 150
        for nombre in [largo] + [f'Sucursal {numero:02}' for numero in range(45)]:
            servicios.asignar_empresa(
                self.gerente, crear_empresa(nombre, 'unidades', TipoPeriodo.MENSUAL, usuario=self.contador)
            )
        with CaptureQueriesContext(connection) as consultas:
            lista = self.client.get(reverse('gerente_lista'))
        self.assertLess(len(consultas), 12)
        self.assertContains(lista, 'Ve 47 de tus 49 empresas')
        self.assertContains(lista, largo)
        casillas = self.casillas(self.client.get(self.editar))
        self.assertEqual(len(casillas), 49)
        self.assertIn(largo, casillas)

    # Editar empresas

    def test_editar_marca_las_que_ya_ve(self):
        pantalla = self.client.get(self.editar)
        self.assertContains(pantalla, 'Empresas de pedro')
        self.assertRegex(pantalla.content.decode(), r'<a[^>]*href="/gerentes/"[^>]*aria-current="page"')
        self.assertEqual(self.casillas(pantalla), {
            'Empresa Dos': (False, False), 'Empresa Tres': (False, False), 'Empresa Uno': (True, False),
        })
        self.comprobar_aviso(pantalla, visible=False)

    def test_editar_agrega_y_quita_en_un_guardado(self):
        respuesta = self.client.post(self.editar, {'empresas': [self.dos.pk, self.tres.pk]}, follow=True)
        self.assertRedirects(respuesta, reverse('gerente_lista'))
        self.assertContains(respuesta, 'Se guardaron las empresas de pedro.')
        self.assertEqual(self.asignadas(), {'Empresa Dos', 'Empresa Tres', 'Panaderia Luna'})

    def test_editar_con_una_empresa_ajena_o_que_no_existe_no_guarda_nada(self):
        for malo in (self.ajena.pk, 999999, 'x'):
            with self.subTest(valor=malo):
                respuesta = self.client.post(self.editar, {'empresas': [self.dos.pk, malo]})
                self.assertContains(respuesta, servicios.MENSAJE_EMPRESA_AJENA, count=1)
                self.assertNotContains(respuesta, 'Panaderia Luna')
                self.assertEqual(self.asignadas(), {'Empresa Uno', 'Panaderia Luna'})

    def test_gerente_ajeno_da_404(self):
        ajeno = crear_usuario(Rol.GERENTE, 'ajeno')
        servicios.asignar_empresa(ajeno, self.ajena)
        for usuario in (ajeno, crear_usuario(Rol.GERENTE, 'sin_empresas')):
            with self.subTest(usuario=usuario.username):
                antes = self.asignadas(usuario)
                url = reverse('gerente_editar', args=[usuario.pk])
                self.assertEqual(self.client.get(url).status_code, 404)
                self.assertEqual(self.client.post(url, {'empresas': [self.uno.pk]}).status_code, 404)
                self.assertEqual(self.asignadas(usuario), antes)

    def test_desmarcar_todas_avisa_y_despues_guarda(self):
        respuesta = self.client.post(self.editar, {})
        self.assertContains(respuesta, self.AVISO_SIN_EMPRESAS)
        self.comprobar_aviso(respuesta, visible=True)
        self.assertEqual(self.marcadas(respuesta), set())
        self.assertEqual(self.asignadas(), {'Empresa Uno', 'Panaderia Luna'})

        respuesta = self.client.post(self.editar, {'confirmar_sin_empresas': '1'}, follow=True)
        self.assertRedirects(respuesta, reverse('gerente_lista'))
        self.assertEqual(self.asignadas(), {'Panaderia Luna'})
        self.assertNotContains(self.client.get(reverse('gerente_lista')), 'pedro')
        self.assertTrue(get_user_model().objects.get(username='pedro').is_active)
        self.assertEqual(self.client.get(self.editar).status_code, 404)

    def test_desactivado_solo_puede_perder_empresas(self):
        servicios.asignar_empresa(self.gerente, self.dos)
        self.gerente.is_active = False
        self.gerente.save()
        pantalla = self.client.get(self.editar)
        self.assertContains(pantalla, 'está desactivado')
        self.assertEqual(self.casillas(pantalla), {
            'Empresa Dos': (True, False), 'Empresa Tres': (False, True), 'Empresa Uno': (True, False),
        })
        respuesta = self.client.post(self.editar, {'empresas': [self.uno.pk, self.tres.pk]})
        self.assertContains(respuesta, servicios.MENSAJE_GERENTE_DESACTIVADO)
        self.assertEqual(self.asignadas(), {'Empresa Uno', 'Empresa Dos', 'Panaderia Luna'})
        self.assertRedirects(
            self.client.post(self.editar, {'empresas': [self.uno.pk]}), reverse('gerente_lista')
        )
        self.assertEqual(self.asignadas(), {'Empresa Uno', 'Panaderia Luna'})

    # Crear gerente

    def test_crear_con_varias_empresas(self):
        respuesta = self.crear([self.uno, self.tres])
        self.assertRedirects(respuesta, reverse('gerente_lista'), fetch_redirect_response=False)
        self.assertContains(self.client.get(reverse('gerente_lista')), 'Gerente creado.')
        nuevo = get_user_model().objects.get(username='nuevo')
        self.assertEqual(self.asignadas(nuevo), {'Empresa Uno', 'Empresa Tres'})
        self.assertTrue(nuevo.perfil.debe_cambiar_clave)

    def test_crear_exige_una_empresa_propia(self):
        for empresas, mensaje in (
            ([], servicios.MENSAJE_FALTA_EMPRESA), ([self.uno, self.ajena], servicios.MENSAJE_EMPRESA_AJENA)
        ):
            with self.subTest(empresas=empresas):
                respuesta = self.crear(empresas)
                self.assertContains(respuesta, mensaje, count=1)
                self.assertNotContains(respuesta, 'Panaderia Luna')
                self.assertEqual(self.clave_mostrada(respuesta), self.TEMPORAL)
                self.assertFalse(get_user_model().objects.filter(username='nuevo').exists())

    def test_existente_avisa_sin_pedir_contrasenas_y_conserva_lo_marcado(self):
        for clave in (self.TEMPORAL, ''):
            with self.subTest(clave=clave):
                aviso = self.crear([self.dos, self.tres], nombre='PEDRO', clave=clave)
                self.assertContains(aviso, 'pedro ya existe y es gerente.')
                self.assertContains(aviso, 'Darle acceso a las empresas marcadas')
                self.assertIsNone(self.clave_mostrada(aviso))
                self.assertNotContains(aviso, 'Contraseña temporal')
                self.assertNotContains(aviso, 'error-campo')
                self.assertNotContains(aviso, self.TEMPORAL)
                self.assertNotContains(aviso, 'Panaderia Luna')
                self.assertEqual(self.marcadas(aviso), {'Empresa Dos', 'Empresa Tres'})
                self.assertEqual(self.asignadas(), {'Empresa Uno', 'Panaderia Luna'})

        # El botón del aviso envía solo el usuario y las empresas: basta para guardar.
        confirmar = re.search(r'name="confirmar" value="([^"]+)"', aviso.content.decode()).group(1)
        respuesta = self.client.post(reverse('gerente_crear'), {
            'usuario': 'PEDRO', 'empresas': [self.dos.pk, self.tres.pk], 'confirmar': confirmar,
        }, follow=True)
        self.assertRedirects(respuesta, reverse('gerente_lista'))
        self.assertContains(respuesta, 'Se guardaron las empresas de pedro.')
        self.assertEqual(self.asignadas(), {'Empresa Uno', 'Empresa Dos', 'Empresa Tres', 'Panaderia Luna'})
        self.assertEqual(get_user_model().objects.filter(username__iexact='pedro').count(), 1)

    def test_confirmar_sin_empresas_marcadas_tampoco_pide_contrasenas(self):
        respuesta = self.crear([], nombre='pedro', clave='', confirmar='pedro')
        self.assertContains(respuesta, servicios.MENSAJE_FALTA_EMPRESA, count=1)
        self.assertContains(respuesta, 'Darle acceso a las empresas marcadas')
        self.assertIsNone(self.clave_mostrada(respuesta))

    def test_la_confirmacion_vale_solo_para_el_usuario_avisado(self):
        lucia = crear_usuario(Rol.GERENTE, 'lucia')
        respuesta = self.crear([self.dos], nombre='lucia', clave='', confirmar='pedro')
        self.assertContains(respuesta, 'lucia ya existe y es gerente.')
        self.assertEqual(self.asignadas(lucia), set())
        # Con un nombre que no existe vuelve a ser un gerente nuevo. El aviso no traía la
        # contraseña, así que se sugiere una y no se crea nada hasta que el contador la vea.
        datos = {'usuario': 'nuevo', 'empresas': [self.dos.pk], 'confirmar': 'pedro'}
        respuesta = self.client.post(reverse('gerente_crear'), datos)
        self.assertContains(respuesta, forms.MENSAJE_CLAVE_SUGERIDA)
        self.assertFalse(get_user_model().objects.filter(username='nuevo').exists())
        clave = self.clave_mostrada(respuesta)
        self.assertEqual(len(clave), 12)
        self.client.post(reverse('gerente_crear'), {**datos, 'clave': clave})
        self.assertTrue(get_user_model().objects.get(username='nuevo').check_password(clave))

    # Contraseña temporal sugerida

    def test_sugiere_una_contrasena_visible_distinta_cada_vez(self):
        pantalla = self.client.get(reverse('gerente_crear'))
        clave = self.clave_mostrada(pantalla)
        self.assertRegex(clave, '^[A-Za-z0-9]{12}$')
        self.assertNotEqual(clave, self.clave_mostrada(self.client.get(reverse('gerente_crear'))))
        self.assertContains(
            pantalla,
            'Cópiala y dásela al gerente: después de crearlo no se vuelve a mostrar. '
            'La cambiará la primera vez que entre.',
        )
        self.assertNotContains(pantalla, 'Repite la contraseña')
        self.assertNotContains(pantalla, 'type="password"')
        # El botón lo muestra el script: sin JavaScript no sale.
        self.assertRegex(pantalla.content.decode(), r'<button type="button"[^>]*data-copiar="id_clave"[^>]* hidden>')

    def test_la_sugerida_sirve_y_no_se_vuelve_a_mostrar(self):
        clave = self.clave_mostrada(self.client.get(reverse('gerente_crear')))
        respuesta = self.crear([self.uno], clave=clave)
        self.assertNotIn(clave, respuesta.url)
        self.assertNotIn(clave, str(dict(self.client.session)))
        lista = self.client.get(respuesta.url)
        self.assertContains(lista, 'Gerente creado.')
        self.assertNotContains(lista, clave)
        nuevo = get_user_model().objects.get(username='nuevo')
        self.assertTrue(nuevo.check_password(clave))
        self.assertNotIn(clave, nuevo.password)
        self.assertTrue(nuevo.perfil.debe_cambiar_clave)

    def test_un_error_conserva_la_misma_contrasena(self):
        for nombre, empresas in (('', [self.uno]), ('con espacio', [self.uno]), ('nuevo', []), ('otro', [self.uno])):
            with self.subTest(nombre=nombre, empresas=empresas):
                respuesta = self.crear(empresas, nombre=nombre)
                self.assertEqual(respuesta.status_code, 200)
                self.assertEqual(self.clave_mostrada(respuesta), self.TEMPORAL)

    def test_la_que_escribe_el_contador_tambien_se_valida(self):
        for clave, motivo in (('12345678', 'completamente numérica'), ('Ab3', 'demasiado corta'),
                              ('', servicios.MENSAJE_FALTA_CLAVE)):
            with self.subTest(clave=clave):
                respuesta = self.crear([self.uno], clave=clave)
                self.assertContains(respuesta, motivo)
                self.assertEqual(self.clave_mostrada(respuesta), clave)
                self.assertFalse(get_user_model().objects.filter(username='nuevo').exists())

    def test_la_pagina_no_queda_en_la_cache(self):
        for respuesta in (self.client.get(reverse('gerente_crear')), self.crear([]), self.crear([self.uno])):
            with self.subTest(estado=respuesta.status_code):
                self.assertIn('no-store', respuesta['Cache-Control'])

    def test_la_contrasena_no_sale_en_el_informe_de_un_error(self):
        """El informe que Django arma con un error 500 trae lo enviado y las variables."""
        informes = []

        def guardar(sender, request, **kwargs):
            informe = ExceptionReporter(request, *sys.exc_info())
            informes.extend([informe.get_traceback_text(), informe.get_traceback_html()])

        got_request_exception.connect(guardar)
        self.addCleanup(got_request_exception.disconnect, guardar)
        self.client.raise_request_exception = False
        with patch('core.servicios.asignar_empresa', side_effect=RuntimeError('falla simulada')):
            with self.assertLogs('django.request', 'ERROR') as registro:
                self.assertEqual(self.crear([self.uno]).status_code, 500)
        self.assertEqual(len(informes), 2)
        for texto in informes + registro.output:
            self.assertIn('nuevo' if texto in registro.output else 'falla simulada', texto)
            self.assertNotIn(self.TEMPORAL, texto)


class DatosPresupuesto:
    """Empresas completas para las pantallas que leen la proyección guardada (HU-15 y HU-28)."""

    @classmethod
    def setUpTestData(cls):
        cls.usuario = crear_usuario()

    def setUp(self):
        self.client.force_login(self.usuario)

    # Datos: se guardan con los servicios que usan las pantallas de cada historia.

    def crear(self, lineas):
        """lineas: {"Categoria" o "Categoria / Producto": [unidades por periodo]}."""
        self.empresa = crear_empresa('Empresa de prueba', 'unidades', TipoPeriodo.MENSUAL)
        self.presupuesto = self.empresa.presupuestos.get()
        self.claves, categorias = {}, {}
        for linea in lineas:
            nombre, _, nombre_producto = linea.partition(' / ')
            if nombre not in categorias:
                categorias[nombre] = crear_categoria(self.empresa, nombre)
            producto = crear_producto(categorias[nombre], nombre_producto) if nombre_producto else None
            self.claves[linea] = (categorias[nombre].id, producto.id if producto else None)
        for numero, unidades in enumerate(zip(*lineas.values()), start=1):
            servicios.agregar_periodo(
                self.presupuesto, f'M{numero}', dict(zip(self.claves.values(), unidades))
            )

    def precios(self, valores):
        servicios.guardar_precios(
            self.presupuesto,
            {self.claves[n]: (None if v is None else Decimal(v)) for n, v in valores.items()},
        )

    def descuentos(self, valores):
        servicios.guardar_descuentos(
            self.presupuesto,
            {(*self.claves[n], numero): Decimal(v) for (n, numero), v in valores.items()},
        )

    def contado(self, valor):
        servicios.guardar_porcentaje_contado(
            self.presupuesto, None if valor is None else Decimal(valor)
        )

    def disponibilidad(self, valores):
        servicios.guardar_disponibilidad(self.presupuesto, valores)

    def proyectar(self, horizonte=3):
        respuesta = self.client.post(
            self.url_de('proyeccion_unidades'), {'horizonte': horizonte}, follow=True
        )
        self.assertContains(respuesta, 'Proyección guardada.')

    def caso_1(self, horizonte=3):
        self.crear({
            'Damas': [383, 414, 441, 486, 527],
            'Caballeros': [298, 322, 343, 378, 410],
            'Niños': [169, 184, 196, 216, 233],
        })
        servicios.guardar_participacion_manual(
            self.presupuesto,
            dict(zip(self.claves.values(), map(Decimal, ('0.45', '0.35', '0.20')))),
        )
        self.precios({'Damas': '38', 'Caballeros': '45', 'Niños': '28'})
        self.descuentos({('Damas', 7): '5', ('Caballeros', 8): '4', ('Niños', 8): '3'})
        self.contado('60')
        self.proyectar(horizonte)

    def caso_2(self):
        self.crear({
            'Bebidas / Jugo': [84, 92, 91, 102, 108, 112],
            'Bebidas / Agua': [42, 46, 46, 51, 54, 57],
            'Snacks': [84, 92, 91, 102, 108, 112],
        })
        self.precios({'Bebidas / Jugo': '1.25', 'Bebidas / Agua': '0.80', 'Snacks': '2.10'})
        self.descuentos({('Snacks', 8): '10'})
        self.contado('70')
        self.proyectar(4)

    # Lectura de la pantalla

    def url_de(self, nombre):
        return f'{reverse(nombre)}?empresa={self.empresa.pk}'

    def tabla(self, respuesta, titulo='id="titulo-tabla"'):
        html = respuesta.content.decode().split(titulo)[1].split('</table>')[0]
        return [
            [
                re.sub(r'<[^>]+>', '', celda).strip()
                for celda in re.findall(r'<t[hd][^>]*>(.*?)</t[hd]>', fila, re.S)
            ]
            for fila in re.findall(r'<tr[^>]*>(.*?)</tr>', html, re.S)
        ]


class GraficoParticipacionTests(DatosPresupuesto, TestCase):
    """HU-16 (TI-16.1): el gráfico circular de "Participación"."""

    # Lectura de la pantalla

    def ver(self, categoria=None):
        """Abre "Participación"; categoria es el nombre de la que se abre en el gráfico."""
        direccion = self.url_de('participacion')
        if categoria is not None:
            direccion += f'&categoria={self.empresa.categorias.get(nombre=categoria).pk}'
        return self.leer(direccion)

    def leer(self, direccion):
        respuesta = self.client.get(direccion)
        self.assertEqual(respuesta.status_code, 200)
        self.html = respuesta.content.decode()
        inicio = self.html.index('<section class="cuadro-periodos circulo-cuadro"')
        # Leerlo como XML comprueba que está bien escrito.
        return ElementTree.fromstring(
            self.html[inicio:self.html.index('</section>', inicio) + len('</section>')]
        )

    def lista(self, cuadro):
        """[(nombre, porcentaje)] de la lista."""
        return [
            (fila.find('*[@class="circulo-nombre"]').text,
             fila.find('*[@class="circulo-porcentaje"]').text)
            for fila in cuadro.iter('li')
        ]

    def dibujadas(self, cuadro):
        """Lo que dice cada parte del círculo al acercar el cursor."""
        return [titulo.text for titulo in cuadro.iter('title')]

    def enlaces(self, cuadro):
        return {a.text: a.get('href') for a in cuadro.iter('a') if a.get('class') == 'circulo-nombre'}

    def tabla_participacion(self):
        """[(nombre, porcentaje, si es producto)] de la tabla de al lado, sin el total."""
        cuerpo = self.html.split('tabla-participacion">')[1].split('<tbody>')[1].split('</tbody>')[0]
        return [
            (re.search(r'<th scope="row"><span>(.*?)</span>', fila).group(1),
             re.findall(r'<td class="celda-numero">(.*?)</td>', fila)[-1],
             'fila-producto' in fila)
            for fila in cuerpo.split('</tr>')[:-1]
        ]

    def comprobar_igual_a_la_tabla(self):
        """Las categorías, y los productos de cada una, dicen lo mismo que la tabla."""
        lista = self.lista(self.ver())
        grupos = {}
        for nombre, porcentaje, es_producto in self.tabla_participacion():
            if not es_producto:
                grupos[nombre] = (porcentaje, [])
            else:
                grupos[nombre_categoria][1].append((nombre, porcentaje))
                continue
            nombre_categoria = nombre
        self.assertEqual(lista, [(nombre, porcentaje) for nombre, (porcentaje, _) in grupos.items()])
        for nombre, (_, productos) in grupos.items():
            if productos:
                self.assertEqual(self.lista(self.ver(nombre)), productos)

    def angulos(self, cuadro):
        """[(desde, hasta)] de cada porción, como fracción de la vuelta."""
        def fraccion(x, y):
            return atan2(float(x), -float(y)) / (2 * pi) % 1

        porciones = []
        for trazo in cuadro.iter('path'):
            x1, y1, grande, x2, y2 = re.fullmatch(
                r'M0 0L(\S+) (\S+)A100 100 0 ([01]) 1 (\S+) (\S+)Z', trazo.get('d')
            ).groups()
            desde, hasta = fraccion(x1, y1), fraccion(x2, y2)
            hasta = hasta if hasta > desde else hasta + 1
            self.assertEqual(grande, '1' if hasta - desde > 0.5 else '0')
            porciones.append((desde, hasta))
        return porciones

    # Valores (CP-07 y Caso 1)

    def test_caso_2(self):
        """CP-07."""
        self.caso_2()
        cuadro = self.ver()
        esperado = [('Bebidas', '60,04 %'), ('Snacks', '39,96 %')]
        self.assertEqual(self.lista(cuadro), esperado)
        self.assertEqual(self.dibujadas(cuadro), [f'{n}: {p}' for n, p in esperado])
        self.assertEqual(cuadro.find('h2').text, 'Participación por categoría')
        cuadro = self.ver('Bebidas')
        esperado = [('Jugo', '66,55 %'), ('Agua', '33,45 %')]
        self.assertEqual(self.lista(cuadro), esperado)
        self.assertEqual(self.dibujadas(cuadro), [f'{n}: {p}' for n, p in esperado])
        self.assertEqual(cuadro.find('h2').text, 'Productos de Bebidas')

    def test_caso_1_con_manuales(self):
        self.caso_1()
        cuadro = self.ver()
        self.assertEqual(
            self.lista(cuadro), [('Damas', '45,00 %'), ('Caballeros', '35,00 %'), ('Niños', '20,00 %')]
        )
        self.assertEqual(self.enlaces(cuadro), {})

    def test_dice_lo_mismo_que_la_tabla(self):
        self.caso_2()
        self.comprobar_igual_a_la_tabla()
        manuales = {
            (categoria, producto): Decimal(valor) for (categoria, producto), valor in {
                (self.claves['Bebidas / Jugo'][0], None): '0.7',
                self.claves['Snacks']: '0.3',
                self.claves['Bebidas / Jugo']: '0.1234',
                self.claves['Bebidas / Agua']: '0.8766',
            }.items()
        }
        servicios.guardar_participacion_manual(self.presupuesto, manuales)
        self.comprobar_igual_a_la_tabla()
        self.assertEqual(self.lista(self.ver('Bebidas')), [('Jugo', '12,34 %'), ('Agua', '87,66 %')])
        self.client.post(self.url_de('participacion'), {'accion': 'usar_calculada'})
        self.comprobar_igual_a_la_tabla()
        self.assertEqual(self.lista(self.ver()), [('Bebidas', '60,04 %'), ('Snacks', '39,96 %')])

    # Dibujo

    def test_cada_parte_mide_su_porcentaje(self):
        self.caso_1()
        porciones = self.angulos(self.ver())
        for (desde, hasta), (inicio, fin) in zip(porciones, ((0, .45), (.45, .8), (.8, 1)), strict=True):
            self.assertAlmostEqual(desde, inicio, places=4)
            self.assertAlmostEqual(hasta, fin, places=4)

    def test_muchas_lineas(self):
        """Completan el círculo, repiten los colores desde la once y solo las grandes llevan texto."""
        self.crear({'Grande': [100], **{f'Línea {n}': [n] for n in range(1, 12)}})
        cuadro = self.ver()
        porciones = self.angulos(cuadro)
        self.assertEqual(len(porciones), 12)
        for (_, hasta), (desde, _) in zip(porciones, porciones[1:]):
            self.assertAlmostEqual(hasta, desde, places=4)
        self.assertAlmostEqual(porciones[-1][1], 1, places=4)
        colores = [grupo.get('class') for grupo in cuadro.iter('g')]
        self.assertEqual(colores, [f'circulo-color-{n}' for n in (*range(1, 11), 1, 2)])
        muestras = [fila.find('span').get('class').split()[1] for fila in cuadro.iter('li')]
        self.assertEqual(muestras, colores)
        self.assertEqual([texto.text for texto in cuadro.iter('text')], [self.lista(cuadro)[0][1]])

    def test_todos_los_colores_estan_en_los_estilos(self):
        estilos = (Path(__file__).resolve().parent / 'static/web/css/estilos.css').read_text('utf-8')
        numeros = [int(n) for n in re.findall(r'^\.circulo-color-(\d+) ', estilos, re.M)]
        self.assertEqual(numeros, list(range(1, views.COLORES_CIRCULO + 1)))

    def test_una_sola_linea_es_un_circulo_completo(self):
        self.crear({'A': [10], 'B': [0]})
        cuadro = self.ver()
        self.assertEqual(self.angulos(cuadro), [])
        self.assertEqual(len(list(cuadro.iter('circle'))), 1)
        self.assertEqual(self.dibujadas(cuadro), ['A: 100,00 %'])

    # Líneas en 0 %

    def test_linea_sin_ventas(self):
        """CP-15 y CP-16: sale en la lista y no en el dibujo."""
        for ventas, porcentajes in (
            ((100, 100, 0), ['50,00 %', '50,00 %', '0,00 %']),
            ((1, 1, 4, 0), ['16,67 %', '16,67 %', '66,66 %', '0,00 %']),
        ):
            with self.subTest(ventas=ventas):
                self.crear({nombre: [cantidad] for nombre, cantidad in zip('ABCD', ventas)})
                cuadro = self.ver()
                lista = self.lista(cuadro)
                self.assertEqual([porcentaje for _, porcentaje in lista], porcentajes)
                self.assertEqual(self.dibujadas(cuadro), [f'{n}: {p}' for n, p in lista[:-1]])
                self.empresa.delete()

    def test_todo_en_cero(self):
        """CP-17: la lista sin círculo, y una frase; también al abrir una categoría sin ventas."""
        frase = 'Todo está en 0 %: todavía no hay ventas que dibujar.'
        self.crear({'A': [0], 'B / P1': [0], 'B / P2': [0]})
        for categoria, nombres in ((None, 'A B'), ('B', 'P1 P2')):
            with self.subTest(categoria=categoria):
                cuadro = self.ver(categoria)
                self.assertEqual(self.lista(cuadro), [(n, '0,00 %') for n in nombres.split()])
                self.assertIsNone(cuadro.find('svg'))
                self.assertIn(frase, [parrafo.text for parrafo in cuadro.iter('p')])

    # Abrir una categoría

    def test_abrir_y_volver(self):
        self.caso_2()
        cuadro = self.ver()
        bebidas = self.empresa.categorias.get(nombre='Bebidas')
        url = self.url_de('participacion')
        self.assertEqual(self.enlaces(cuadro), {'Bebidas': f'{url}&categoria={bebidas.pk}#grafico'})
        self.assertEqual(cuadro.get('id'), 'grafico')
        cuadro = self.leer(self.enlaces(cuadro)['Bebidas'])
        self.assertEqual([nombre for nombre, _ in self.lista(cuadro)], ['Jugo', 'Agua'])
        (volver,) = cuadro.iter('a')
        self.assertEqual((volver.text, volver.get('href')), ('Ver todas las categorías', f'{url}#grafico'))

    def test_una_categoria_que_no_se_puede_abrir(self):
        """Sin productos, de otra empresa, que no existe o mal escrita: se ven todas."""
        self.crear({'Ajena / P1': [5]})
        ajena = self.empresa.categorias.get().pk
        Empresa.objects.update(nombre='Otra empresa')
        self.caso_2()
        snacks = self.empresa.categorias.get(nombre='Snacks').pk
        for categoria in (snacks, ajena, 999999, 'abc', '', '²', '9' * 5000):
            with self.subTest(categoria=str(categoria)[:10]):
                cuadro = self.leer(f"{self.url_de('participacion')}&categoria={categoria}")
                self.assertEqual([nombre for nombre, _ in self.lista(cuadro)], ['Bebidas', 'Snacks'])

    # Cuándo no sale, y lo demás

    def test_sin_tabla_no_hay_grafico(self):
        self.caso_2()
        url = self.url_de('participacion')
        self.assertNotContains(self.client.get(f'{url}&editar=1'), 'id="grafico"')
        servicios.guardar_participacion_manual(self.presupuesto, {
            (self.claves['Bebidas / Jugo'][0], None): Decimal('0.6'), self.claves['Snacks']: Decimal('0.4'),
            self.claves['Bebidas / Jugo']: Decimal('0.7'), self.claves['Bebidas / Agua']: Decimal('0.3'),
        })
        crear_categoria(self.empresa, 'Nueva')
        self.assertNotContains(self.client.get(url), 'id="grafico"')
        self.empresa = crear_empresa('Sin categorías', 'unidades', TipoPeriodo.MENSUAL)
        self.assertNotContains(self.client.get(self.url_de('participacion')), 'id="grafico"')

    def test_nombres_con_signos(self):
        self.crear({'<b>Té & café</b> / <i>Verde</i>': [10]})
        cuadro = self.ver()
        self.assertEqual(self.lista(cuadro), [('<b>Té & café</b>', '100,00 %')])
        self.assertEqual(self.dibujadas(cuadro), ['<b>Té & café</b>: 100,00 %'])
        cuadro = self.ver('<b>Té & café</b>')
        self.assertEqual(cuadro.find('h2').text, 'Productos de <b>Té & café</b>')
        self.assertEqual(self.lista(cuadro), [('<i>Verde</i>', '100,00 %')])

    def test_no_agrega_consultas(self):
        self.caso_2()
        vacio = {'abierta': None, 'filas': [], 'partes': [], 'se_puede_abrir': False}
        with CaptureQueriesContext(connection) as con_grafico:
            self.ver()
        with patch('web.views._datos_circulo', return_value=vacio):
            with CaptureQueriesContext(connection) as sin_grafico:
                self.ver()
        self.assertEqual(len(con_grafico), len(sin_grafico))


class DescuentosDisenoTests(DatosPresupuesto, TestCase):
    """F-A23, parte 1: elegir empresa, las casillas, "Así quedan tus ventas" y los avisos."""

    PENDIENTE = 'La proyección está pendiente de recalcular.'
    NO_ENTRA = 'su descuento se guarda, pero no entra en los montos hasta entonces.'

    def ver(self):
        return self.client.get(self.url_de('descuentos'))

    def campo(self, nombre, numero):
        categoria_id, producto_id = self.claves[nombre]
        return f'descuento_{categoria_id}_{producto_id or 0}_{numero}'

    def enviar(self, valores):
        datos = {self.campo(nombre, numero): valor for (nombre, numero), valor in valores.items()}
        return self.client.post(self.url_de('descuentos'), datos, follow=True)

    def casilla(self, respuesta, nombre, numero):
        """La casilla con lo que la rodea: su clase, su valor y su error."""
        html = respuesta.content.decode()
        campo = self.campo(nombre, numero)
        return next(celda for celda in re.findall(r'<td>.*?</td>', html, re.S) if f'name="{campo}"' in celda)

    def guardados(self):
        return servicios.obtener_descuentos(self.presupuesto)

    def renombrar(self, nombre):
        self.empresa.nombre = nombre
        self.empresa.save()

    # Elegir empresa

    def estados(self):
        html = self.client.get(reverse('descuentos')).content.decode()
        return {
            int(pk): re.search(r'class="insignia[^"]*">(.*?)</span>', tarjeta)[1]
            for pk, tarjeta in re.findall(
                r'<a class="tarjeta-elegir" href="/descuentos/\?empresa=(\d+)">(.*?)</a>', html, re.S
            )
        }

    def test_las_tarjetas_dicen_si_hay_descuentos_o_falta_proyectar(self):
        esperados = {}
        self.caso_1()
        esperados[self.empresa.pk] = 'Con descuentos'
        self.renombrar('Primera')
        self.caso_1()
        self.descuentos({('Damas', 7): '0', ('Caballeros', 8): '0', ('Niños', 8): '0'})
        esperados[self.empresa.pk] = 'Sin descuentos'
        self.renombrar('Segunda')
        # Con descuentos guardados, pero sin proyección.
        self.crear({'A': [10] * 5})
        self.descuentos({('A', 6): '5'})
        esperados[self.empresa.pk] = 'Falta proyectar'
        self.assertEqual(self.estados(), esperados)

    def test_la_tarjeta_no_cuenta_los_descuentos_que_la_proyeccion_no_usa(self):
        self.caso_2()  # Snacks, 10 % en el periodo 8 de 7 a 10.
        self.assertEqual(self.estados(), {self.empresa.pk: 'Con descuentos'})
        self.proyectar(1)
        self.assertEqual(self.guardados(), {(*self.claves['Snacks'], 8): Decimal('10')})
        self.assertEqual(self.estados(), {self.empresa.pk: 'Sin descuentos'})
        # Una categoría agregada después de proyectar tampoco cuenta.
        nueva = crear_categoria(self.empresa, 'Nueva')
        servicios.guardar_descuentos(self.presupuesto, {(nueva.pk, None, 7): Decimal('5')})
        self.assertEqual(self.estados(), {self.empresa.pk: 'Sin descuentos'})

    def test_las_tarjetas_no_consultan_por_cada_empresa(self):
        self.caso_1()
        with CaptureQueriesContext(connection) as con_una:
            self.client.get(reverse('descuentos'))
        consultas = len(con_una)
        for i in range(3):
            self.renombrar(f'Otra {i}')
            self.caso_1()
        with self.assertNumQueries(consultas):
            self.client.get(reverse('descuentos'))

    # Casillas

    def test_las_casillas_van_agrupadas_por_categoria(self):
        self.caso_2()
        html = self.ver().content.decode()
        self.assertEqual(
            re.findall(r'<th scope="(rowgroup|row)"><span>(.*?)</span>', html),
            [('rowgroup', 'Bebidas'), ('row', 'Jugo'), ('row', 'Agua'), ('row', 'Snacks')],
        )
        self.assertEqual(html.count('data-guardado='), 12)

    def test_el_cero_se_ve_vacio_y_el_descuento_como_se_escribe(self):
        self.caso_1()
        self.descuentos({('Damas', 7): '5', ('Damas', 8): '45.50', ('Niños', 6): '100'})
        respuesta = self.ver()
        for nombre, numero, valor in (('Damas', 7, '5'), ('Damas', 8, '45,50'), ('Niños', 6, '100')):
            with self.subTest(valor=valor):
                casilla = self.casilla(respuesta, nombre, numero)
                self.assertIn(f' value="{valor}"', casilla)
                self.assertIn(f'data-guardado="{valor}"', casilla)
                self.assertIn('con-descuento', casilla)
        vacia = self.casilla(respuesta, 'Damas', 6)
        self.assertNotIn(' value=', vacia)
        self.assertIn('placeholder="0"', vacia)
        self.assertIn('data-guardado=""', vacia)
        self.assertNotIn('con-descuento', vacia)

    def test_vacio_y_cero_quitan_el_descuento(self):
        for valor in ('', '0', '0,00'):
            with self.subTest(valor=valor):
                self.caso_1()
                self.enviar({('Damas', 7): valor, ('Caballeros', 8): '4', ('Niños', 8): '3'})
                self.assertNotIn((*self.claves['Damas'], 7), self.guardados())
                self.assertEqual(len(self.guardados()), 2)
                self.renombrar(f'Con {valor!r}')

    def test_los_errores_salen_junto_a_su_casilla_sin_perder_lo_escrito(self):
        rango = 'El porcentaje debe estar entre 0 y 100.'
        casos = {
            '100,01': rango, '-1': rango, '3,125': 'El porcentaje admite como máximo 2 decimales.',
            'abc': 'Escribe un número, por ejemplo 45,50.',
        }
        self.caso_1()
        antes = self.guardados()
        for escrito, mensaje in casos.items():
            with self.subTest(escrito=escrito):
                respuesta = self.enviar({('Damas', 6): '12', ('Caballeros', 7): escrito})
                casilla = self.casilla(respuesta, 'Caballeros', 7)
                self.assertIn(f' value="{escrito}"', casilla)
                self.assertIn(f'_error">{mensaje}</small>', casilla)
                self.assertIn(' autofocus', casilla)
                self.assertIn(' value="12"', self.casilla(respuesta, 'Damas', 6))
                # Lo guardado sigue a la vista de principal.js, para avisar de los cambios.
                self.assertIn('data-guardado="5"', self.casilla(respuesta, 'Damas', 7))
                self.assertEqual(respuesta.content.decode().count(' autofocus'), 1)
                self.assertEqual(self.guardados(), antes)

    def test_solo_se_guarda_lo_que_cambio(self):
        """guardar_descuentos consulta la base por cada casilla."""
        self.caso_1()
        with patch('web.views.guardar_descuentos', wraps=servicios.guardar_descuentos) as guardar:
            self.enviar({
                ('Damas', 6): '0', ('Damas', 7): '5,00', ('Damas', 8): '2',
                ('Caballeros', 8): '', ('Niños', 8): '3',
            })
        self.assertEqual(guardar.call_args.args[1], {
            (*self.claves['Damas'], 8): Decimal('2'), (*self.claves['Caballeros'], 8): None,
        })

    def test_guardar_sin_cambios_calcula_una_proyeccion_antigua(self):
        self.caso_1()
        self.presupuesto.proyecciones.get(vigente=True).detalles.update(descuento=None, ventas_netas=None)
        respuesta = self.ver()
        self.assertContains(respuesta, 'Guarda los descuentos o proyecta otra vez para verlas.')
        self.assertNotContains(respuesta, '150 016,20')
        respuesta = self.enviar({('Damas', 7): '5', ('Caballeros', 8): '4', ('Niños', 8): '3'})
        self.assertContains(respuesta, 'Descuentos guardados.')
        self.assertContains(respuesta, '150 016,20')

    def test_84_productos_y_12_periodos_se_pueden_guardar(self):
        """Son 1008 casillas: Django acepta 1000 por defecto y respondía 400."""
        self.crear({f'A / {i}': [10] * 5 for i in range(84)})
        self.precios({nombre: '1' for nombre in self.claves})
        self.proyectar(12)
        valores = {(nombre, numero): '' for nombre in self.claves for numero in range(6, 18)}
        valores['A / 83', 17] = '5'
        respuesta = self.enviar(valores)
        self.assertEqual(respuesta.status_code, 200)
        self.assertContains(respuesta, 'Descuentos guardados.')
        self.assertEqual(self.guardados(), {(*self.claves['A / 83'], 17): Decimal('5')})

    # Así quedan tus ventas

    def test_ventas_por_periodo_con_su_total(self):
        self.caso_1()
        self.assertEqual(self.tabla(self.ver(), 'Se actualiza cuando guardas.'), [
            ['Mes', 'Ventas brutas', 'Descuento', 'Ventas netas'],
            ['M6', '47 678,00', '0,00', '47 678,00'],
            ['M7', '50 754,00', '1 128,60', '49 625,40'],
            ['M8', '53 830,00', '1 117,20', '52 712,80'],
            ['Total', '152 262,00', '2 245,80', '150 016,20'],
        ])

    def test_un_solo_periodo_no_repite_el_total(self):
        self.caso_1(horizonte=1)
        respuesta = self.ver()
        self.assertEqual(self.tabla(respuesta, 'Se actualiza cuando guardas.')[1:], [
            ['M6', '47 678,00', '0,00', '47 678,00'],
        ])
        self.assertContains(respuesta, 'en el mes que proyectaste')

    def test_las_palabras_siguen_el_tipo_de_periodo(self):
        self.caso_1()
        casos = {
            TipoPeriodo.SEMANAL: ('Semana', 'en las semanas que'),
            TipoPeriodo.TRIMESTRAL: ('Trimestre', 'en los trimestres que'),
            TipoPeriodo.ANUAL: ('Año', 'en los años que'),
        }
        for tipo, (titulo, frase) in casos.items():
            with self.subTest(tipo=tipo):
                self.empresa.tipo_periodo = tipo
                self.empresa.moneda = 'EUR'
                self.empresa.save()
                respuesta = self.ver()
                self.assertContains(respuesta, f'<th scope="col">{titulo}</th>')
                self.assertContains(respuesta, frase)
                self.assertContains(respuesta, 'En EUR. Se actualiza')
                self.assertNotContains(respuesta, 'USD')

    def test_solo_los_meses_se_acortan(self):
        self.caso_1()
        vigente = self.presupuesto.proyecciones.get(vigente=True)
        for numero, nombre in ((6, 'Septiembre'), (7, 'Periodo 7')):
            vigente.detalles.filter(numero_periodo=numero).update(etiqueta=nombre)
        respuesta = self.ver()
        self.assertContains(
            respuesta, '<span class="mes-largo">Septiembre</span><span class="mes-corto">Sep</span>', count=1
        )
        self.assertNotContains(respuesta, 'mes-corto">Per')

    # Avisos

    def test_sin_montos_las_casillas_se_guardan(self):
        self.caso_1()
        self.precios({'Niños': None})
        respuesta = self.enviar({('Damas', 6): '7'})
        self.assertContains(respuesta, 'Descuentos guardados.')
        self.assertContains(respuesta, 'Falta el precio de Niños.')
        self.assertNotContains(respuesta, '<th scope="col" class="celda-numero">Ventas netas</th>')
        self.assertEqual(self.guardados(), {(*self.claves['Damas'], 6): Decimal('7')})

    def test_sin_reparto_dice_el_motivo_y_no_que_se_agregaron_lineas(self):
        self.caso_1()
        self.presupuesto.proyecciones.get(vigente=True).detalles.filter(categoria__isnull=False).delete()
        respuesta = self.ver()
        self.assertContains(respuesta, 'No se pudieron repartir las unidades por línea.')
        self.assertContains(respuesta, 'data-guardado=', count=9)
        self.assertNotContains(respuesta, self.NO_ENTRA)

    def test_aviso_de_recalculo(self):
        self.caso_1()
        self.assertNotContains(self.ver(), self.PENDIENTE)
        servicios.agregar_periodo(self.presupuesto, 'M6', {clave: 1 for clave in self.claves.values()})
        respuesta = self.ver()
        self.assertContains(respuesta, self.PENDIENTE, count=1)
        self.assertNotContains(respuesta, self.NO_ENTRA)

    def test_un_producto_agregado_despues_se_guarda_y_no_entra_en_los_montos(self):
        self.caso_2()
        producto = crear_producto(Categoria.objects.get(pk=self.claves['Bebidas / Jugo'][0]), 'Té')
        self.claves['Bebidas / Té'] = (producto.categoria_id, producto.pk)
        respuesta = self.ver()
        self.assertContains(respuesta, self.PENDIENTE, count=1)
        self.assertContains(respuesta, f'Bebidas / Té: {self.NO_ENTRA}', count=1)
        antes = self.tabla(respuesta, 'Se actualiza cuando guardas.')
        respuesta = self.enviar({('Bebidas / Té', 7): '50', ('Snacks', 8): '10'})
        self.assertIn(' value="50"', self.casilla(respuesta, 'Bebidas / Té', 7))
        self.assertEqual(self.tabla(respuesta, 'Se actualiza cuando guardas.'), antes)

    def primer_producto(self, categoria):
        """Le agrega a la categoría su primer producto, con el servicio (D-H5)."""
        producto = crear_producto(categoria, 'Uno')
        self.claves['Nueva / Uno'] = (categoria.pk, producto.pk)
        respuesta = self.ver()
        self.assertContains(respuesta, f'Nueva / Uno: {self.NO_ENTRA}', count=1)
        casilla = self.casilla(respuesta, 'Nueva / Uno', 7)
        self.assertNotIn(' value=', casilla)
        self.assertNotContains(respuesta, f'name="descuento_{categoria.pk}_0_7"')
        # El de la categoría sigue guardado: no pasa al producto.
        self.assertEqual(self.guardados()[categoria.pk, None, 7], Decimal('5'))

    def test_una_categoria_agregada_despues_con_descuento_recibe_su_primer_producto(self):
        self.caso_2()
        nueva = crear_categoria(self.empresa, 'Nueva')
        self.claves['Nueva'] = (nueva.pk, None)
        self.enviar({('Nueva', 7): '5', ('Snacks', 8): '10'})
        self.primer_producto(nueva)

    def test_una_categoria_sin_datos_ya_proyectada_tambien_admite_su_primer_producto(self):
        """Sin ventas, precio ni porcentaje manual, D-H5 no la rechaza aunque esté en la proyección."""
        self.caso_2()
        nueva = crear_categoria(self.empresa, 'Nueva')
        self.claves['Nueva'] = (nueva.pk, None)
        self.proyectar(4)
        self.assertNotContains(self.ver(), self.PENDIENTE)
        self.enviar({('Nueva', 7): '5'})
        self.primer_producto(nueva)

    def test_una_categoria_con_ventas_no_admite_su_primer_producto(self):
        self.caso_1()
        with self.assertRaises(ValidationError):
            crear_producto(Categoria.objects.get(pk=self.claves['Damas'][0]), 'Uno')

    # Cambios sin guardar: los hace principal.js; aquí, lo que necesita para trabajar

    def test_los_avisos_de_cambios_salen_ocultos(self):
        self.caso_1()
        respuesta = self.ver()
        self.assertContains(respuesta, 'data-cambios="vacio-es-cero"', count=1)
        self.assertContains(respuesta, 'data-sin-guardar hidden>Tienes cambios sin guardar.', count=2)
        self.assertContains(respuesta, 'Estos montos todavía no los incluyen.', count=1)
        self.assertContains(respuesta, 'data-guardar-porcentajes>Guardar</button>', count=1)


class DescuentosPestanasTests(DatosPresupuesto, TestCase):
    """F-A23, parte 2: las pestañas "Detalle por (periodo)" y "Comparar (periodos)"."""

    VENTAS = 'id="titulo-ventas"'
    DETALLE = 'id="titulo-detalle"'
    COMPARAR = 'id="titulo-comparar"'

    def ver(self, extra=''):
        respuesta = self.client.get(self.url_de('descuentos') + extra)
        self.assertEqual(respuesta.status_code, 200)
        return respuesta

    def pestanas(self, respuesta):
        """[(nombre, si está abierta)]; [] si no salen."""
        nav = re.search(r'<nav class="pestanas [^>]*>(.*?)</nav>', respuesta.content.decode(), re.S)
        return [
            (nombre, 'aria-current="page"' in atributos)
            for atributos, nombre in re.findall(r'<a ([^>]*)>(.*?)</a>', nav[1])
        ] if nav else []

    def botones(self, respuesta):
        """[(nombre largo, dirección, si es el elegido)]; [] si no salen."""
        nav = re.search(r'<nav class="botones-vista"[^>]*>(.*?)</nav>', respuesta.content.decode(), re.S)
        return [
            (
                re.sub(r'<span class="mes-corto">.*?</span>|<[^>]+>', '', nombre),
                url.replace('&amp;', '&'), 'aria-current="true"' in resto,
            )
            for url, resto, nombre in re.findall(r'<a href="([^"]*)"([^>]*)>(.*?)</a>', nav[1])
        ] if nav else []

    def titulo(self, respuesta):
        return re.search(r'<h2 id="titulo-[a-z]+">(.*?)</h2>', respuesta.content.decode())[1]

    def comprobar_primera(self, respuesta):
        self.assertContains(respuesta, 'id="titulo-casillas"', count=1)
        self.assertNotContains(respuesta, self.DETALLE)
        self.assertNotContains(respuesta, self.COMPARAR)

    def numero(self, texto):
        return Decimal(texto.replace(' ', '').replace(',', '.'))

    def llamar_periodos(self, *nombres):
        detalles = self.presupuesto.proyecciones.get(vigente=True).detalles
        for numero, nombre in enumerate(nombres, start=6):
            detalles.filter(numero_periodo=numero).update(etiqueta=nombre)

    # Pestañas

    def test_la_primera_pestana_ya_no_lleva_las_tablas_por_linea(self):
        self.caso_1()
        respuesta = self.ver()
        self.comprobar_primera(respuesta)
        self.assertEqual(
            self.pestanas(respuesta),
            [('Descuentos', True), ('Detalle por mes', False), ('Comparar meses', False)],
        )
        self.assertNotContains(respuesta, 'por línea (')
        self.assertContains(respuesta, '<table', count=2)

    def test_cada_pestana_abre_solo_lo_suyo(self):
        self.caso_1()
        for vista, abierta, suyo, ajeno in (
            ('detalle', 1, self.DETALLE, self.COMPARAR), ('comparar', 2, self.COMPARAR, self.DETALLE),
        ):
            with self.subTest(vista=vista):
                respuesta = self.ver(f'&vista={vista}')
                self.assertEqual([activa for _, activa in self.pestanas(respuesta)].index(True), abierta)
                self.assertContains(respuesta, suyo, count=1)
                self.assertNotContains(respuesta, ajeno)
                self.assertNotContains(respuesta, '<form method="post" action="/descuentos/')
                self.assertContains(respuesta, '<table', count=1)

    def test_un_valor_desconocido_abre_lo_normal(self):
        self.caso_1()
        for extra in ('&vista=', '&vista=otra', '&periodo=7', '&monto=netas'):
            with self.subTest(extra=extra):
                self.comprobar_primera(self.ver(extra))
        for periodo in ('99', '5', 'abc', '-7', '', '٧', '7.0'):
            with self.subTest(periodo=periodo):
                self.assertEqual(
                    self.titulo(self.ver(f'&vista=detalle&periodo={periodo}')), 'Productos, los 3 meses juntos'
                )
        for monto in ('', 'otro', 'ventas_netas'):
            with self.subTest(monto=monto):
                self.assertEqual(self.titulo(self.ver(f'&vista=comparar&monto={monto}')), 'Descuento de cada mes')

    def test_sin_montos_solo_existe_la_primera(self):
        self.caso_1()
        detalles = self.presupuesto.proyecciones.get(vigente=True).detalles

        def comprobar(motivo):
            for extra in ('', '&vista=detalle', '&vista=detalle&periodo=7', '&vista=comparar'):
                with self.subTest(motivo=motivo, extra=extra):
                    respuesta = self.ver(extra)
                    self.comprobar_primera(respuesta)
                    self.assertEqual(self.pestanas(respuesta), [])
                    self.assertContains(respuesta, motivo)

        detalles.update(descuento=None, ventas_netas=None)
        comprobar('Esta proyección se guardó antes de calcular las ventas netas.')
        self.precios({'Niños': None})
        comprobar('Falta el precio de Niños.')
        self.precios({'Niños': '28'})
        detalles.filter(categoria__isnull=False).delete()
        comprobar('No se pudieron repartir las unidades por línea.')

    def test_sin_proyeccion_no_hay_pestanas(self):
        self.crear({'A': [10] * 5})
        for extra in ('', '&vista=detalle', '&vista=comparar'):
            with self.subTest(extra=extra):
                respuesta = self.ver(extra)
                self.assertContains(respuesta, 'Primero proyecta las unidades')
                self.assertEqual(self.pestanas(respuesta), [])

    def test_con_errores_al_guardar_se_queda_en_la_primera(self):
        self.caso_1()
        campo = f"descuento_{self.claves['Damas'][0]}_0_7"
        respuesta = self.client.post(self.url_de('descuentos') + '&vista=detalle', {campo: '120'})
        self.comprobar_primera(respuesta)
        self.assertContains(respuesta, 'El porcentaje debe estar entre 0 y 100.')
        self.assertEqual(self.pestanas(respuesta)[0], ('Descuentos', True))

    def test_el_aviso_de_recalculo_sale_en_las_tres(self):
        self.caso_1()
        servicios.agregar_periodo(self.presupuesto, 'M6', {clave: 1 for clave in self.claves.values()})
        for extra in ('', '&vista=detalle', '&vista=comparar'):
            with self.subTest(extra=extra):
                self.assertContains(self.ver(extra), 'La proyección está pendiente de recalcular.', count=1)

    def test_empresa_de_otro_contador_da_404(self):
        self.caso_1()
        self.client.force_login(crear_usuario(Rol.CONTADOR, 'ajeno'))
        for vista in ('detalle', 'comparar'):
            with self.subTest(vista=vista):
                url = f"{self.url_de('descuentos')}&vista={vista}"
                self.assertEqual(self.client.get(url).status_code, 404)

    # Detalle

    def test_detalle_de_todos_los_periodos_y_de_uno(self):
        self.caso_2()  # Snacks, 10 % en el periodo 8 de 7 a 10.
        titulos = ['Producto', 'Ventas brutas', 'Descuento', 'Ventas netas']
        self.assertEqual(self.tabla(self.ver('&vista=detalle'), self.DETALLE), [
            titulos,
            ['Bebidas', '', '', ''],
            ['Jugo', '635,00', '0,00', '635,00'],
            ['Agua', '204,00', '0,00', '204,00'],
            ['Total Bebidas', '839,00', '0,00', '839,00'],
            ['Snacks', '1 064,70', '26,04', '1 038,66'],
            ['Total', '1 903,70', '26,04', '1 877,66'],
        ])
        self.assertEqual(self.tabla(self.ver('&vista=detalle&periodo=8'), self.DETALLE), [
            titulos,
            ['Bebidas', '', '', ''],
            ['Jugo', '155,00', '0,00', '155,00'],
            ['Agua', '49,60', '0,00', '49,60'],
            ['Total Bebidas', '204,60', '0,00', '204,60'],
            ['Snacks', '260,40', '26,04', '234,36'],
            ['Total', '465,00', '26,04', '438,96'],
        ])

    def test_botones_del_detalle(self):
        self.caso_1()
        self.llamar_periodos('Agosto', 'Septiembre 2026', 'Periodo 8')
        url = self.url_de('descuentos') + '&vista=detalle'
        esperados = [
            ('Los 3 meses', url), ('Agosto', f'{url}&periodo=6'),
            ('Septiembre 2026', f'{url}&periodo=7'), ('Periodo 8', f'{url}&periodo=8'),
        ]
        titulos = ['Productos, los 3 meses juntos', 'Productos en agosto',
                   'Productos en septiembre 2026', 'Productos en Periodo 8']
        for i, titulo in enumerate(titulos):
            with self.subTest(titulo=titulo):
                respuesta = self.client.get(esperados[i][1])
                self.assertEqual(self.titulo(respuesta), titulo)
                self.assertEqual(
                    self.botones(respuesta), [(*boton, i == j) for j, boton in enumerate(esperados)]
                )

    # Comparar

    def test_comparar_los_tres_montos(self):
        self.caso_1()
        esperado = {
            'brutas': ('Ventas brutas', ['47 678,00', '50 754,00', '53 830,00', '152 262,00']),
            'descuento': ('Descuento', ['0,00', '1 128,60', '1 117,20', '2 245,80']),
            'netas': ('Ventas netas', ['47 678,00', '49 625,40', '52 712,80', '150 016,20']),
        }
        for clave, (nombre, totales) in esperado.items():
            with self.subTest(monto=clave):
                respuesta = self.ver(f'&vista=comparar&monto={clave}')
                tabla = self.tabla(respuesta, self.COMPARAR)
                self.assertEqual(tabla[0], ['Producto', 'M6', 'M7', 'M8', 'Total'])
                self.assertEqual(tabla[-1], ['Total', *totales])
                self.assertEqual(self.titulo(respuesta), f'{nombre} de cada mes')
                self.assertEqual([b[0] for b in self.botones(respuesta) if b[2]], [nombre])
        self.assertEqual(self.tabla(self.ver('&vista=comparar'), self.COMPARAR)[1:4], [
            ['Damas', '0,00', '1 128,60', '0,00', '1 128,60'],
            ['Caballeros', '0,00', '0,00', '882,00', '882,00'],
            ['Niños', '0,00', '0,00', '235,20', '235,20'],
        ])

    def test_en_comparar_los_meses_se_acortan_donde_falta_espacio(self):
        self.caso_1(horizonte=5)
        self.llamar_periodos('Septiembre', 'Periodo 7')
        respuesta = self.ver('&vista=comparar')
        self.assertContains(
            respuesta, '<span class="mes-largo">Septiembre</span><span class="mes-corto">Sep</span>', count=1
        )
        self.assertNotContains(respuesta, 'mes-corto">Per')
        self.assertContains(respuesta, 'varios-periodos', count=1)

    # Los totales coinciden

    def test_los_totales_coinciden_en_las_tres_pestanas(self):
        """Con 1, 3 y 12 periodos: por periodo, por categoría y el general, contra lo guardado."""
        lineas = {
            'Bebidas / Jugo': [84, 92, 91, 102, 108], 'Bebidas / Agua': [42, 46, 46, 51, 54],
            'Snacks': [84, 92, 91, 102, 108], 'Dulces / Uno': [7, 9, 8, 11, 13],
        }
        self.crear(lineas)
        self.precios(dict(zip(lineas, ('1.27', '0.83', '2.19', '3.33'))))
        campos = {'brutas': 'ventas_brutas', 'descuento': 'descuento', 'netas': 'ventas_netas'}
        for horizonte in (1, 3, 12):
            self.proyectar(horizonte)
            numeros = range(6, 6 + horizonte)
            self.descuentos({
                (nombre, n): f'{(i * 7 + n) % 40}.33' for i, nombre in enumerate(lineas) for n in numeros
            })
            detalles = self.presupuesto.proyecciones.get(vigente=True).detalles
            guardado = {
                nombre: [
                    [sum(detalles.filter(numero_periodo=n, categoria__nombre=nombre).values_list(c, flat=True))
                     for n in numeros] for c in campos.values()
                ] for nombre in ('Bebidas', 'Snacks', 'Dulces')
            }
            guardado['Total'] = [
                [detalles.get(numero_periodo=n, categoria=None).__dict__[c] for n in numeros]
                for c in campos.values()
            ]

            def leer(tabla):
                """{categoría o Total: sus montos}, sin los títulos ni los productos."""
                filas = {fila[0].removeprefix('Total ') if fila[0] != 'Total' else 'Total': fila[1:]
                         for fila in tabla[1:] if fila[1]}
                return {nombre: [self.numero(m) for m in filas[nombre]] for nombre in guardado}

            with self.subTest(horizonte=horizonte):
                ventas = [[self.numero(m) for m in f[1:]] for f in self.tabla(self.ver(), self.VENTAS)[1:]]
                por_campo = guardado['Total']
                self.assertEqual(ventas[:horizonte], [list(fila) for fila in zip(*por_campo)])
                self.assertEqual(ventas[-1], [sum(valores) for valores in por_campo])

                detalle = leer(self.tabla(self.ver('&vista=detalle'), self.DETALLE))
                for nombre, valores in guardado.items():
                    self.assertEqual(detalle[nombre], [sum(v) for v in valores])
                for i, n in enumerate(numeros):
                    uno = leer(self.tabla(self.ver(f'&vista=detalle&periodo={n}'), self.DETALLE))
                    for nombre, valores in guardado.items():
                        self.assertEqual(uno[nombre], [v[i] for v in valores])
                for j, clave in enumerate(campos):
                    respuesta = self.ver(f'&vista=comparar&monto={clave}')
                    if horizonte == 1:
                        self.comprobar_primera(respuesta)
                        continue
                    comparar = leer(self.tabla(respuesta, self.COMPARAR))
                    for nombre, valores in guardado.items():
                        self.assertEqual(comparar[nombre], [*valores[j], sum(valores[j])])
                # Los totales son la suma de sus categorías.
                self.assertEqual(
                    detalle['Total'],
                    [sum(v) for v in zip(*(detalle[n] for n in ('Bebidas', 'Snacks', 'Dulces')))],
                )

    # Un solo periodo y palabras del periodo

    def test_un_solo_periodo(self):
        self.caso_1(horizonte=1)
        for extra in ('&vista=detalle', '&vista=detalle&periodo=6', '&vista=detalle&periodo=99'):
            with self.subTest(extra=extra):
                respuesta = self.ver(extra)
                self.assertEqual(
                    self.pestanas(respuesta), [('Descuentos', False), ('Detalle por producto', True)]
                )
                self.assertEqual(self.botones(respuesta), [])
                self.assertEqual(self.titulo(respuesta), 'Productos en M6')
        self.comprobar_primera(self.ver('&vista=comparar'))

    def test_las_palabras_siguen_el_tipo_de_periodo(self):
        self.caso_1()
        self.empresa.moneda = 'EUR'
        casos = {
            TipoPeriodo.SEMANAL: ('semana', 'semanas', 'las', 'juntas'),
            TipoPeriodo.TRIMESTRAL: ('trimestre', 'trimestres', 'los', 'juntos'),
            TipoPeriodo.ANUAL: ('año', 'años', 'los', 'juntos'),
        }
        for tipo, (uno, varios, articulo, juntos) in casos.items():
            with self.subTest(tipo=tipo):
                self.empresa.tipo_periodo = tipo
                self.empresa.save()
                detalle, comparar = self.ver('&vista=detalle'), self.ver('&vista=comparar')
                self.assertEqual(
                    [nombre for nombre, _ in self.pestanas(detalle)],
                    ['Descuentos', f'Detalle por {uno}', f'Comparar {varios}'],
                )
                self.assertEqual(self.botones(detalle)[0][0], f'{articulo.capitalize()} 3 {varios}')
                self.assertEqual(self.titulo(detalle), f'Productos, {articulo} 3 {varios} {juntos}')
                self.assertContains(detalle, f'aria-label="Elegir {uno}"')
                self.assertContains(detalle, 'En EUR. Ventas brutas − descuento = ventas netas.')
                self.assertEqual(self.titulo(comparar), f'Descuento de cada {uno}')
                self.assertContains(comparar, f'En EUR, {articulo} 3 {varios} lado a lado.')
                for respuesta in (detalle, comparar):
                    self.assertNotContains(respuesta, 'USD')
                    self.assertNotRegex(respuesta.content.decode(), r'\bmes(es)?\b(?!-)')

    def test_los_botones_llevan_el_mes_corto_para_las_pantallas_angostas(self):
        self.caso_1(horizonte=5)
        self.llamar_periodos('Septiembre 2026', 'Periodo 7')
        respuesta = self.ver('&vista=detalle')
        nav = re.search(r'<nav class="botones-vista varios-periodos".*?</nav>', respuesta.content.decode(), re.S)[0]
        self.assertIn('<span class="mes-largo">Septiembre 2026</span><span class="mes-corto">Sep 2026</span></a>', nav)
        self.assertIn('>Periodo 7</a>', nav)
        self.assertEqual(nav.count('mes-corto'), 1)

    def test_los_nombres_se_escapan(self):
        self.crear({'<b>A</b> / <i>B</i>': [10] * 5})
        self.precios({'<b>A</b> / <i>B</i>': '1'})
        self.proyectar(3)
        for vista in ('detalle', 'comparar'):
            with self.subTest(vista=vista):
                respuesta = self.ver(f'&vista={vista}')
                self.assertNotContains(respuesta, '<b>A</b>')
                self.assertContains(respuesta, 'Total &lt;b&gt;A&lt;/b&gt;')


class ContadoDisenoTests(DatosPresupuesto, TestCase):
    """F-A23, parte 3: elegir empresa, la casilla, la barra, la tabla y los avisos de "Contado y crédito"."""

    def ver(self):
        respuesta = self.client.get(self.url_de('contado_credito'))
        self.assertEqual(respuesta.status_code, 200)
        return respuesta

    def enviar(self, valor):
        return self.client.post(self.url_de('contado_credito'), {'porcentaje': valor}, follow=True)

    def casilla(self, respuesta):
        return re.search(r'<input[^>]*name="porcentaje"[^>]*>', respuesta.content.decode())[0]

    def reparto(self, respuesta):
        """El cuadro de la barra: (ancho o None, si lleva la raya del crédito, los textos)."""
        html = respuesta.content.decode().split('id="titulo-reparto"')[1].split('</section>')[0]
        if 'class="barra-contado"' not in html:
            return None
        ancho = re.search(r'style="width: ([^"]*)%"', html)
        return (
            ancho and ancho[1], 'class="con-credito"' in html,
            re.findall(r'<d[td]>(.*?)</d[td]>', html),
        )

    def renombrar(self, nombre):
        self.empresa.nombre = nombre
        self.empresa.save()

    # Elegir empresa

    def estados(self):
        html = self.client.get(reverse('contado_credito')).content.decode()
        return {
            int(pk): re.search(r'class="insignia[^"]*">(.*?)</span>', tarjeta)[1]
            for pk, tarjeta in re.findall(
                r'<a class="tarjeta-elegir" href="/contado-credito/\?empresa=(\d+)">(.*?)</a>', html, re.S
            )
        }

    def test_las_tarjetas_dicen_el_porcentaje_o_lo_que_falta(self):
        esperados = {}
        for porcentaje, texto in (
            ('60', '60 % al contado'), ('45.50', '45,50 % al contado'),
            ('0', '0 % al contado'), (None, 'Falta el porcentaje'),
        ):
            self.caso_1()
            self.contado(porcentaje)
            self.renombrar(f'Con {porcentaje}')
            esperados[self.empresa.pk] = texto
        # Sin proyección, eso va primero: con porcentaje y sin él.
        for porcentaje in ('60', None):
            self.crear({'A': [10] * 5})
            self.contado(porcentaje)
            self.renombrar(f'Sin proyectar {porcentaje}')
            esperados[self.empresa.pk] = 'Falta proyectar'
        self.assertEqual(self.estados(), esperados)

    def test_las_tarjetas_no_consultan_por_cada_empresa(self):
        self.caso_1()
        with CaptureQueriesContext(connection) as con_una:
            self.client.get(reverse('contado_credito'))
        consultas = len(con_una)
        for i in range(3):
            self.renombrar(f'Otra {i}')
            self.caso_1()
        with self.assertNumQueries(consultas):
            self.client.get(reverse('contado_credito'))

    # Casilla y cambios sin guardar

    def test_la_casilla_se_ve_como_se_escribe_y_el_cero_no_es_vacio(self):
        self.caso_1()
        for guardado, valor in (('60', '60'), ('45.50', '45,50'), ('0', '0'), ('100', '100')):
            with self.subTest(guardado=guardado):
                self.contado(guardado)
                casilla = self.casilla(self.ver())
                self.assertIn(f' value="{valor}"', casilla)
                self.assertIn(f' data-guardado="{valor}"', casilla)
        self.contado(None)
        casilla = self.casilla(self.ver())
        self.assertNotIn(' value=', casilla)
        self.assertIn(' data-guardado=""', casilla)
        self.assertNotIn('placeholder', casilla)

    def test_los_avisos_de_cambios_salen_ocultos(self):
        self.caso_1()
        respuesta = self.ver()
        # Con "vacio-es-cero", como en "Descuentos", pasar de vacío a 0 no sería un cambio.
        self.assertContains(respuesta, 'data-cambios="vacio-no-es-cero"', count=1)
        self.assertContains(respuesta, 'data-sin-guardar hidden>Tienes cambios sin guardar.', count=2)
        self.assertContains(respuesta, 'data-guardar-porcentajes>Guardar</button>', count=1)

    def test_un_error_conserva_lo_escrito_y_lleva_el_cursor(self):
        self.caso_1()
        respuesta = self.enviar('120')
        casilla = self.casilla(respuesta)
        self.assertIn(' value="120"', casilla)
        self.assertIn(' data-guardado="60"', casilla)
        self.assertIn(' autofocus', casilla)
        # Los montos siguen siendo los guardados.
        self.assertEqual(self.reparto(respuesta)[0], '60.00')

    # Barra

    def test_la_barra_y_sus_montos(self):
        self.caso_1()
        for porcentaje, ancho, raya, textos in (
            ('60', '60.00', True, ['Contado · 60 %', '90 009,72 USD', 'Crédito · 40 %', '60 006,48 USD']),
            ('45.50', '45.50', True, ['Contado · 45,50 %', '68 257,37 USD', 'Crédito · 54,50 %', '81 758,83 USD']),
            ('0', None, False, ['Contado · 0 %', '0,00 USD', 'Crédito · 100 %', '150 016,20 USD']),
            ('100', '100.00', False, ['Contado · 100 %', '150 016,20 USD', 'Crédito · 0 %', '0,00 USD']),
        ):
            with self.subTest(porcentaje=porcentaje):
                self.contado(porcentaje)
                respuesta = self.ver()
                self.assertEqual(self.reparto(respuesta), (ancho, raya, textos))
                self.assertContains(respuesta, '150 016,20 USD en total, ya restados los descuentos')
                self.assertEqual(
                    self.tabla(respuesta, 'id="titulo-periodos"')[-1],
                    ['Total', '150 016,20', textos[1][:-4], textos[3][:-4]],
                )

    def test_sin_todos_los_datos_no_hay_barra(self):
        self.caso_1()
        self.contado(None)
        respuesta = self.ver()
        self.assertIsNone(self.reparto(respuesta))
        self.assertContains(respuesta, 'Sin él no se separan las ventas al contado y a crédito.', count=1)
        self.assertContains(respuesta, '150 016,20 USD en total')
        self.contado('60')
        self.precios({'Niños': None})
        respuesta = self.ver()
        self.assertIsNone(self.reparto(respuesta))
        self.assertContains(respuesta, 'Falta el precio de Niños.')
        self.assertNotContains(respuesta, 'en total, ya restados')

    # Avisos, periodos y palabras

    def test_aviso_de_recalculo(self):
        self.caso_1()
        pendiente = 'La proyección está pendiente de recalcular.'
        self.assertNotContains(self.ver(), pendiente)
        servicios.agregar_periodo(self.presupuesto, 'M6', {clave: 1 for clave in self.claves.values()})
        self.assertContains(self.ver(), pendiente, count=1)

    def test_los_totales_con_1_3_y_12_periodos(self):
        self.caso_1()
        self.contado('33.33')
        for horizonte in (1, 3, 12):
            with self.subTest(horizonte=horizonte):
                self.proyectar(horizonte)
                totales = self.presupuesto.proyecciones.get(vigente=True).detalles.filter(categoria=None)
                filas = self.tabla(self.ver(), 'id="titulo-periodos"')[1:]
                numeros = [[Decimal(m.replace(' ', '').replace(',', '.')) for m in fila[1:]] for fila in filas]
                self.assertEqual(
                    numeros[:-1],
                    [list(f) for f in totales.order_by('numero_periodo').values_list(
                        'ventas_netas', 'contado', 'credito')],
                )
                self.assertEqual(numeros[-1], [sum(columna) for columna in zip(*numeros[:-1])])
                self.assertEqual(numeros[-1][0], numeros[-1][1] + numeros[-1][2])

    def test_las_palabras_siguen_el_tipo_de_periodo(self):
        self.caso_1()
        self.empresa.moneda = 'EUR'
        for tipo, uno, varios in (
            (TipoPeriodo.SEMANAL, 'semana', 'semanas'), (TipoPeriodo.TRIMESTRAL, 'trimestre', 'trimestres'),
            (TipoPeriodo.ANUAL, 'año', 'años'),
        ):
            with self.subTest(tipo=tipo):
                self.empresa.tipo_periodo = tipo
                self.empresa.save()
                respuesta = self.ver()
                self.assertContains(respuesta, f'para todos los productos y {varios}. El resto queda a crédito.')
                self.assertContains(respuesta, f'<h2 id="titulo-periodos">Por {uno}</h2>')
                self.assertContains(respuesta, f'<th scope="col">{uno.capitalize()}</th>')
                self.assertContains(respuesta, f'aplicado a las ventas netas de cada {uno}.')
                self.assertNotContains(respuesta, 'USD')
                self.assertNotRegex(respuesta.content.decode(), r'\bmes(es)?\b(?!-)')


class ResumenPantallaTests(DatosPresupuesto, SeccionConfiabilidad, TestCase):
    """HU-15 (TI-15.2): resumen del presupuesto, de principio a fin (CP-11, CP-12)."""

    SIN_PROYECCION = 'Esta empresa todavía no tiene una proyección.'
    SIN_REPARTO = 'No se pudieron repartir las unidades por línea.'
    SIN_PRECIO = 'Falta el precio de'
    SIN_ACTUALIZAR = 'Esta proyección no tiene todos sus montos calculados.'
    SIN_PORCENTAJE = 'Falta registrar el porcentaje de contado.'
    ENCABEZADO = [
        'Mes', 'Unidades', 'Ventas brutas', 'Descuento', 'Ventas netas', 'Contado', 'Crédito',
    ]

    def ver(self):
        respuesta = self.client.get(self.url_de('resumen'))
        self.assertEqual(respuesta.status_code, 200)
        return respuesta

    def indicadores(self, respuesta):
        """Los que recibe la pantalla: desde F-A24 van en el panel y en las tarjetas (ResumenDisenoTests)."""
        return [indicador['valor'] for indicador in respuesta.context['indicadores']]

    def cuadre(self, respuesta):
        """El resultado de cada regla en "Respaldo del cálculo"."""
        html = respuesta.content.decode().split('id="titulo-respaldo"')[1]
        reglas = [re.sub(r'<[^>]+>', '', li) for li in re.findall(r'<li.*?</li>', html, re.S)]
        if '>Cuentas sin revisar<' in html:
            return ['—'] * len(reglas)
        return [
            'No cuadra' if '(no cuadra)' in regla else '—' if '(sin revisar' in regla else 'Cuadra'
            for regla in reglas
        ]

    def comprobar_aviso(self, respuesta, esperado=None, enlace=None):
        """Un solo aviso, el esperado, con su enlace; ninguno si no falta nada."""
        for texto in (
            self.SIN_PROYECCION, self.SIN_REPARTO, self.SIN_PRECIO,
            self.SIN_ACTUALIZAR, self.SIN_PORCENTAJE,
        ):
            with self.subTest(texto=texto):
                self.assertContains(respuesta, texto, count=1 if texto == esperado else 0)
        self.assertContains(respuesta, 'class="aviso aviso-info"', count=1 if esperado else 0)
        if enlace:
            self.assertContains(respuesta, f'boton-pequeno" href="{enlace}"', count=1)

    # Rutas y acceso

    def test_exige_sesion(self):
        self.client.logout()
        respuesta = self.client.get(reverse('resumen'))
        self.assertRedirects(respuesta, f"{reverse('login')}?next=/resumen/")

    def test_lista_de_empresas_y_aviso_si_no_hay(self):
        respuesta = self.client.get(reverse('resumen'))
        self.assertContains(respuesta, 'Todavía no hay empresas registradas.')
        self.crear({'General': [10] * 5})
        respuesta = self.client.get(reverse('resumen'))
        self.assertContains(respuesta, f'href="/resumen/?empresa={self.empresa.pk}"')

    def test_empresa_inexistente_o_no_numerica_da_404(self):
        for valor in ('99999', 'abc'):
            with self.subTest(valor=valor):
                respuesta = self.client.get(f"{reverse('resumen')}?empresa={valor}")
                self.assertEqual(respuesta.status_code, 404)

    def test_contador_ve_solo_sus_empresas(self):
        self.crear({'General': [10] * 5})
        contador = crear_usuario(Rol.CONTADOR, 'contador')
        crear_empresa('Empresa propia', 'unidades', TipoPeriodo.MENSUAL, usuario=contador)
        self.client.force_login(contador)
        respuesta = self.client.get(reverse('resumen'))
        self.assertContains(respuesta, 'Empresa propia')
        self.assertNotContains(respuesta, 'Empresa de prueba')
        self.assertEqual(self.client.get(self.url_de('resumen')).status_code, 404)

    def test_gerente_no_entra_ni_ve_la_opcion_en_el_menu(self):
        self.crear({'General': [10] * 5})
        gerente = crear_usuario(Rol.GERENTE, 'gerente')
        UsuarioEmpresa.objects.create(usuario=gerente, empresa=self.empresa)
        self.client.force_login(gerente)
        respuesta = self.client.get(self.url_de('resumen'))
        self.assertRedirects(respuesta, reverse('inicio'), fetch_redirect_response=False)
        self.assertNotContains(self.client.get(reverse('inicio')), reverse('resumen'))

    def test_solo_consulta(self):
        self.crear({'General': [10] * 5})
        self.assertEqual(self.client.post(self.url_de('resumen')).status_code, 405)

    def test_menu_marca_la_opcion_como_activa(self):
        self.assertContains(
            self.client.get(reverse('resumen')),
            '<a href="/resumen/" class="menu-opcion activa" aria-current="page">',
        )

    # Resultados

    def test_caso_1(self):
        self.caso_1()
        respuesta = self.ver()
        self.assertContains(respuesta, 'Y = 760,0000 + 80,0000X')
        self.assertEqual(self.tabla(respuesta), [
            self.ENCABEZADO,
            ['M6', '1 240', '47 678,00', '0,00', '47 678,00', '28 606,80', '19 071,20'],
            ['M7', '1 320', '50 754,00', '1 128,60', '49 625,40', '29 775,24', '19 850,16'],
            ['M8', '1 400', '53 830,00', '1 117,20', '52 712,80', '31 627,68', '21 085,12'],
            ['Total', '3 960', '152 262,00', '2 245,80', '150 016,20', '90 009,72', '60 006,48'],
        ])
        self.assertEqual(
            self.indicadores(respuesta), ['38,45 USD', '10,56 %', '1,47 %', 'Damas']
        )
        self.assertEqual(self.cuadre(respuesta), ['Cuadra'] * 3)
        self.comprobar_aviso(respuesta)

    def test_caso_2(self):
        self.caso_2()
        respuesta = self.ver()
        self.assertContains(respuesta, 'Y = 195,4667 + 14,3429X')
        self.assertEqual(self.tabla(respuesta), [
            self.ENCABEZADO,
            ['M7', '296', '443,30', '0,00', '443,30', '310,31', '132,99'],
            ['M8', '310', '465,00', '26,04', '438,96', '307,27', '131,69'],
            ['M9', '325', '487,50', '0,00', '487,50', '341,25', '146,25'],
            ['M10', '339', '507,90', '0,00', '507,90', '355,53', '152,37'],
            ['Total', '1 270', '1 903,70', '26,04', '1 877,66', '1 314,36', '563,30'],
        ])
        self.assertEqual(
            self.indicadores(respuesta), ['1,50 USD', '14,57 %', '1,37 %', 'Snacks']
        )
        self.assertEqual(self.cuadre(respuesta), ['Cuadra'] * 3)

    def test_los_nombres_siguen_los_del_historial_en_las_cuatro_pantallas(self):
        """CP-35: después de Mayo, Junio, Julio y Agosto (HU-11, TI-11.3)."""
        self.caso_1()
        for numero, mes in enumerate(('Enero', 'Febrero', 'Marzo', 'Abril', 'Mayo'), start=1):
            self.presupuesto.periodos_historicos.filter(numero=numero).update(etiqueta=mes)
        self.proyectar()
        for pantalla in ('proyeccion_unidades', 'descuentos', 'contado_credito', 'resumen'):
            respuesta = self.client.get(self.url_de(pantalla))
            for nombre in ('Junio', 'Julio', 'Agosto'):
                with self.subTest(pantalla=pantalla, nombre=nombre):
                    # En una celda o en un encabezado de la tabla.
                    self.assertContains(respuesta, f'>{nombre}</t')
            with self.subTest(pantalla=pantalla):
                self.assertNotContains(respuesta, 'Periodo 6')

    def test_los_trimestres_con_anio_siguen_en_el_anio_siguiente(self):
        """F-A25: después de T4 2025, T1 2026, al proyectar y al agregar un periodo."""
        self.caso_1()
        nombres = ('T4 2024', 'T1 2025', 'T2 2025', 'T3 2025', 'T4 2025')
        for numero, nombre in enumerate(nombres, start=1):
            self.presupuesto.periodos_historicos.filter(numero=numero).update(etiqueta=nombre)
        self.proyectar()
        respuesta = self.client.get(self.url_de('proyeccion_unidades'))
        for nombre in ('T1 2026', 'T2 2026', 'T3 2026'):
            with self.subTest(nombre=nombre):
                self.assertContains(respuesta, f'>{nombre}</t')
        self.assertNotContains(respuesta, 'Periodo 6')
        nuevo = self.client.get(reverse('historial_periodo_nuevo', args=[self.presupuesto.empresa_id]))
        self.assertEqual(nuevo.context['form']['etiqueta'].value(), 'T1 2026')

    def test_la_ecuacion_es_la_de_la_proyeccion_guardada(self):
        self.caso_1()
        servicios.agregar_periodo(
            self.presupuesto, 'M6', {clave: 1 for clave in self.claves.values()}
        )
        self.assertContains(self.ver(), 'Y = 760,0000 + 80,0000X')

    def test_un_monto_alterado_no_cuadra(self):
        self.caso_1()
        DetalleProyeccion.objects.filter(categoria=None, numero_periodo=7).update(
            descuento=Decimal('1128.61')
        )
        self.assertEqual(self.cuadre(self.ver()), ['Cuadra', 'No cuadra', 'Cuadra'])

    # R² y confiabilidad (HU-11, TI-11.2)

    def ver_recta(self):
        """La pantalla "Proyección" de la misma empresa."""
        return self.client.get(self.url_de('proyeccion'))

    def vender(self, serie):
        """Cambia las ventas de una empresa con una sola línea, sin proyectar."""
        ventas = VentaHistorica.objects.filter(periodo__presupuesto=self.presupuesto)
        for numero, unidades in enumerate(serie, start=1):
            ventas.filter(periodo__numero=numero).update(unidades=unidades)

    def test_r2_sin_su_procedimiento(self):
        self.caso_1()
        respuesta = self.ver()
        self.comprobar_confiabilidad(respuesta, 'R² = 0,9907', 'Alta')
        self.assertNotContains(respuesta, 'Σ(Y')

    def test_niveles_de_confiabilidad_y_sus_avisos(self):
        self.crear({'General': [10] * 5})
        for serie, r2, nivel, aviso in self.NIVELES:
            with self.subTest(serie=serie):
                self.vender(serie)
                self.proyectar()
                self.comprobar_confiabilidad(self.ver(), r2, nivel, aviso)

    def test_el_r2_es_el_guardado_hasta_proyectar_otra_vez(self):
        self.crear({'General': [100, 115, 110, 130, 135]})
        self.proyectar()
        self.vender([100] * 5)
        self.comprobar_confiabilidad(self.ver(), 'R² = 0,8705', 'Media')
        self.comprobar_confiabilidad(self.ver_recta(), 'No aplica', 'No aplica', 'no_aplica')
        self.proyectar()
        self.comprobar_confiabilidad(self.ver(), 'No aplica', 'No aplica', 'no_aplica')

    def test_proyeccion_anterior_a_la_confiabilidad(self):
        self.caso_1()
        self.presupuesto.proyecciones.update(r2=None, confiabilidad='NO_APLICA')
        respuesta = self.ver()
        self.comprobar_confiabilidad(respuesta, None, None, 'anterior')
        self.assertNotContains(respuesta, 'No aplica')
        boton = f'href="{self.url_de("proyeccion_unidades")}">Ir a proyectar otra vez</a>'
        self.assertContains(respuesta, boton, count=1)
        # Hacer lo que dice el aviso la calcula.
        self.proyectar()
        self.comprobar_confiabilidad(self.ver(), 'R² = 0,9907', 'Alta')

    def test_el_mismo_r2_en_las_dos_pantallas(self):
        """0,0928497... se guarda como 0,092850; redondeado directo se vería 0,0928."""
        self.crear({'General': [230, 165, 120, 230, 150]})
        self.proyectar()
        for respuesta in (self.ver_recta(), self.ver()):
            self.comprobar_confiabilidad(respuesta, 'R² = 0,0929', 'Baja', 'baja')

    # Lo que falta

    def test_horizonte_de_un_periodo_no_tiene_crecimiento(self):
        self.caso_1(horizonte=1)
        respuesta = self.ver()
        self.assertEqual(self.indicadores(respuesta), ['38,45 USD', '—', '0,00 %', 'Damas'])
        self.comprobar_aviso(respuesta)

    def test_sin_proyeccion(self):
        self.crear({'General': [10] * 5})
        respuesta = self.ver()
        self.comprobar_aviso(respuesta, self.SIN_PROYECCION, self.url_de('proyeccion_unidades'))
        self.assertNotContains(respuesta, '<table')
        self.assertNotContains(respuesta, 'Respaldo del cálculo')

    def test_sin_reparto(self):
        self.crear({n: [3 if i == j else 0 for j in range(5)] for i, n in enumerate('ABCDE')})
        self.precios({n: '1' for n in 'ABCDE'})
        self.contado('60')
        self.proyectar(1)
        respuesta = self.ver()
        self.assertEqual(self.tabla(respuesta)[-1], ['Total', '3'] + ['—'] * 5)
        self.assertEqual(self.indicadores(respuesta), ['—'] * 4)
        self.assertEqual(self.cuadre(respuesta), ['—'] * 3)
        self.comprobar_aviso(respuesta, self.SIN_REPARTO, self.url_de('participacion'))

    def test_sin_un_precio_y_al_registrarlo_otra_vez(self):
        self.caso_1()
        completo = self.tabla(self.ver())
        self.precios({'Niños': None})
        respuesta = self.ver()
        self.assertContains(respuesta, 'Y = 760,0000 + 80,0000X')
        self.assertEqual(self.tabla(respuesta)[-1], ['Total', '3 960'] + ['—'] * 5)
        self.assertEqual(self.indicadores(respuesta), ['—'] * 4)
        self.assertEqual(self.cuadre(respuesta), ['—'] * 3)
        self.comprobar_aviso(
            respuesta, self.SIN_PRECIO, reverse('precio_lista', args=[self.empresa.pk])
        )
        self.assertContains(respuesta, 'Falta el precio de Niños.')
        self.precios({'Niños': '28'})
        self.assertEqual(self.tabla(self.ver()), completo)

    def test_sin_porcentaje_de_contado_se_ve_lo_demas(self):
        self.caso_1()
        self.contado(None)
        respuesta = self.ver()
        self.assertEqual(
            self.tabla(respuesta)[-1],
            ['Total', '3 960', '152 262,00', '2 245,80', '150 016,20', '—', '—'],
        )
        self.assertNotIn('—', self.indicadores(respuesta))
        self.assertEqual(self.cuadre(respuesta), ['Cuadra', 'Cuadra', '—'])
        self.comprobar_aviso(respuesta, self.SIN_PORCENTAJE, self.url_de('contado_credito'))

    def test_cero_por_ciento_de_contado_es_un_dato(self):
        self.caso_1()
        self.contado('0')
        respuesta = self.ver()
        self.assertEqual(self.tabla(respuesta)[-1][-2:], ['0,00', '150 016,20'])
        self.comprobar_aviso(respuesta)

    def test_proyeccion_guardada_en_una_version_anterior(self):
        self.caso_1()
        detalles = DetalleProyeccion.objects.filter(proyeccion__presupuesto=self.presupuesto)
        for faltan in (
            {'contado': None, 'credito': None},
            {'ventas_brutas': None, 'descuento': None, 'ventas_netas': None},
        ):
            detalles.update(**faltan)
            self.comprobar_aviso(
                self.ver(), self.SIN_ACTUALIZAR, self.url_de('proyeccion_unidades')
            )
        # Hacer lo que dice el aviso los calcula.
        self.proyectar()
        self.comprobar_aviso(self.ver())


class ResumenDisenoTests(DatosPresupuesto, TestCase):
    """F-A24 (TI-00.6), partes 2 y 3: elegir empresa, panel, tarjetas, tabla y respaldo de "Resumen"."""

    MESES = ('Enero', 'Febrero', 'Marzo', 'Abril', 'Mayo')

    def ver(self, periodo=None):
        url = self.url_de('resumen') + ('' if periodo is None else f'&periodo={periodo}')
        respuesta = self.client.get(url)
        self.assertEqual(respuesta.status_code, 200)
        return respuesta

    def una_linea(self, unidades, horizonte=3, precio='2', contado='50', nombres=None, **empresa):
        """Una empresa con una sola categoría, ya proyectada."""
        self.crear({'General': unidades})
        for numero, nombre in enumerate(nombres or [], start=1):
            self.presupuesto.periodos_historicos.filter(numero=numero).update(etiqueta=nombre)
        if empresa:
            Empresa.objects.filter(pk=self.empresa.pk).update(**empresa)
        self.precios({'General': precio})
        self.contado(contado)
        self.proyectar(horizonte)

    def netas(self, montos):
        """Cambia las ventas netas guardadas de cada periodo."""
        totales = DetalleProyeccion.objects.filter(
            proyeccion__presupuesto=self.presupuesto, categoria=None
        ).order_by('numero_periodo')
        for detalle, monto in zip(totales, montos):
            DetalleProyeccion.objects.filter(pk=detalle.pk).update(ventas_netas=Decimal(monto))

    # Lectura de la pantalla

    def texto(self, html):
        return ' '.join(re.sub(r'<[^>]+>', ' ', html).split())

    def panel(self, respuesta):
        """Lo que dice el panel: título, valor, detalle, cambios y unidades."""
        html = respuesta.content.decode().split('<section class="cuadro-periodos panel-resumen"')[1]
        html = html.split('</section>')[0]

        def parrafo(clase):
            partes = re.findall(rf'<p class="panel-{clase}"[^>]*>(.*?)</p>', html, re.S)
            return self.texto(partes[0]) if partes else None

        return {
            'titulo': self.texto(re.search(r'<h2.*?</h2>', html, re.S).group()),
            'valor': parrafo('valor'), 'detalle': parrafo('detalle'),
            'cambios': parrafo('cambios'), 'unidades': parrafo('unidades'),
        }

    def botones(self, respuesta):
        """(dirección, elegido, texto que oye un lector de pantalla) de cada botón."""
        html = respuesta.content.decode()
        if 'class="botones-vista"' not in html:
            return []
        html = html.split('class="botones-vista"')[1].split('</nav>')[0]
        return [
            (direccion.replace('&amp;', '&'), bool(marca),
             self.texto(re.sub(r'<span aria-hidden="true">.*?</span>', '', texto)))
            for direccion, marca, texto in re.findall(
                r'<a href="([^"]*)"( aria-current="true")?>(.*?)</a>', html, re.S
            )
        ]

    def tarjetas(self, respuesta):
        """{título: [dato grande, detalle, [(nombre, valor), ...]]}, en orden."""
        html = respuesta.content.decode()
        if '<div class="tarjetas-resumen">' not in html:
            return {}
        html = html.split('<div class="tarjetas-resumen">')[1].split('aria-labelledby="titulo-tabla"')[0]
        tarjetas = {}
        for tarjeta in re.findall(r'<section class="cuadro-periodos" aria.*?</section>', html, re.S):
            dato, detalle = map(self.texto, re.findall(r'<p.*?</p>', tarjeta, re.S))
            pares = re.findall(r'<dt>(.*?)</dt>\s*<dd>(.*?)</dd>', tarjeta, re.S)
            tarjetas[self.texto(re.search(r'<h2.*?</h2>', tarjeta).group())] = [dato, detalle, pares]
        return tarjetas

    def barras(self, respuesta):
        return respuesta.context['panel']['grafico']['barras']

    # Elegir empresa

    def estados(self):
        html = self.client.get(reverse('resumen')).content.decode()
        return dict(
            (self.texto(nombre), estado) for nombre, estado in re.findall(
                r'<strong>([^<]*)</strong>.*?<span class="insignia [^"]*">([^<]*)</span>',
                html.split('<div class="rejilla-empresas">')[1], re.S,
            )
        )

    def test_el_estado_de_cada_empresa_es_el_de_sus_avisos(self):
        """"Completo" solo si al abrir el resumen no sale el aviso de un dato que falta."""
        def comprobar(aviso):
            datos = self.ver().context
            self.assertEqual(datos['aviso'], aviso)
            esperado = {None: 'Completo', 'sin_proyeccion': 'Falta proyectar'}.get(aviso, 'Faltan datos')
            self.assertEqual(self.estados(), {'Empresa de prueba': esperado})

        self.crear({'General': [10] * 5})
        comprobar('sin_proyeccion')
        self.empresa.delete()
        self.caso_1()
        comprobar(None)
        self.contado('0')
        comprobar(None)
        self.contado(None)
        comprobar('sin_porcentaje')
        self.contado('60')
        self.precios({'Niños': None})
        comprobar('sin_precio')
        self.precios({'Niños': '28'})
        # Borrado en el admin: los montos siguen guardados.
        PrecioLinea.objects.filter(presupuesto=self.presupuesto, categoria__nombre='Damas').delete()
        comprobar('sin_precio')
        self.precios({'Damas': '38'})
        # Una categoría creada después de proyectar todavía no cuenta.
        crear_categoria(self.empresa, 'Nueva')
        comprobar(None)
        DetalleProyeccion.objects.update(contado=None, credito=None)
        comprobar('sin_actualizar')
        DetalleProyeccion.objects.filter(categoria__isnull=False).delete()
        comprobar('sin_reparto')

    def test_elegir_empresa_no_consulta_por_cada_una(self):
        self.caso_1()
        with CaptureQueriesContext(connection) as con_una:
            self.client.get(reverse('resumen'))
        consultas = len(con_una)
        for numero in range(3):
            Empresa.objects.filter(pk=self.empresa.pk).update(nombre=f'Empresa {numero}')
            self.caso_1()
        with CaptureQueriesContext(connection) as con_cuatro:
            respuesta = self.client.get(reverse('resumen'))
        self.assertEqual(respuesta.content.decode().count('>Completo<'), 4)
        self.assertEqual(len(con_cuatro), consultas)

    # Panel, periodo elegido y tarjetas

    def comprobar_igual_a_la_tabla(self):
        """Cada monto del panel y de las tarjetas, igual al de la tabla: con todos y con cada periodo."""
        periodos = servicios.obtener_distribucion(servicios.proyeccion_vigente(self.presupuesto))
        tabla = self.tabla(self.ver())[1:]
        self.assertEqual(len(tabla), len(periodos) + 1)
        casos = [(None, tabla[-1], periodos)]
        if len(periodos) > 1:
            casos += [(p['numero'], fila, [p]) for p, fila in zip(periodos, tabla)]
        for numero, (_, unidades, brutas, descuento, netas, contado, credito), usados in casos:
            with self.subTest(periodo=numero):
                respuesta = self.ver(numero)
                self.assertEqual(self.tabla(respuesta)[1:], tabla)  # La tabla no cambia al elegir.
                panel, tarjetas = self.panel(respuesta), self.tarjetas(respuesta)
                self.assertEqual(panel['valor'], netas)
                self.assertTrue(panel['unidades'].startswith(f'{unidades} unidades'))
                self.assertEqual(
                    list(tarjetas), ['Cobras al momento', 'Lo que más vendes', 'Descuentos que das']
                )
                cobras = tarjetas['Cobras al momento']
                self.assertEqual(cobras[0], f'{contado} USD')
                self.assertEqual([valor for _, valor in cobras[2]], [contado, credito])
                descuentos = tarjetas['Descuentos que das']
                self.assertEqual(descuentos[0], f'{descuento} USD')
                self.assertEqual(
                    descuentos[2], [('Ventas brutas', brutas), ('Ventas netas', netas)]
                )
                # Lo de todas las categorías suma las ventas brutas, y la primera es la mayor.
                categorias = tarjetas['Lo que más vendes'][2]
                valores = [Decimal(v.replace(' ', '').replace(',', '.')) for _, v in categorias]
                self.assertEqual(views._monto(sum(valores)), brutas)
                # Los indicadores se comprueban aparte, con los montos guardados.
                suma = sum(p['total'].ventas_brutas for p in usados)
                promedio = suma / sum(p['total'].unidades for p in usados)
                self.assertIn(f'precio promedio de {views._monto(promedio)} USD', panel['unidades'])
                rebaja = sum(p['total'].descuento for p in usados)
                self.assertEqual(
                    descuentos[1], f'El {views._monto(100 * rebaja / suma)} % de tus ventas brutas.'
                    if rebaja else 'No diste descuentos.',
                )

    def test_cada_monto_coincide_con_la_tabla(self):
        for horizonte in (1, 3, 12):
            with self.subTest(horizonte=horizonte):
                self.caso_1(horizonte)
                self.comprobar_igual_a_la_tabla()
                self.empresa.delete()
        self.caso_2()
        self.comprobar_igual_a_la_tabla()

    def test_todos_los_periodos(self):
        self.caso_1()
        respuesta = self.ver()
        self.assertEqual(self.panel(respuesta), {
            'titulo': 'De M6 a M8 esperas vender', 'valor': '150 016,20',
            'detalle': 'USD, ya con descuentos', 'cambios': '↑ Crecen 10,56 % del primer al último mes',
            'unidades': '3 960 unidades, a un precio promedio de 38,45 USD antes de descuentos.',
        })
        self.assertEqual(self.tarjetas(respuesta), {
            'Cobras al momento': [
                '90 009,72 USD', 'El 60 % de tus ventas netas.',
                [('Contado · 60 %', '90 009,72'), ('Crédito · 40 %', '60 006,48')],
            ],
            'Lo que más vendes': [
                'Damas', 'Ventas brutas por categoría.',
                [('Damas', '67 716,00'), ('Caballeros', '62 370,00'), ('Niños', '22 176,00')],
            ],
            'Descuentos que das': [
                '2 245,80 USD', 'El 1,47 % de tus ventas brutas.',
                [('Ventas brutas', '152 262,00'), ('Ventas netas', '150 016,20')],
            ],
        })
        url = self.url_de('resumen')
        self.assertEqual(self.botones(respuesta), [
            (url, True, 'Los 3 meses'), (f'{url}&periodo=6', False, 'M6'),
            (f'{url}&periodo=7', False, 'M7'), (f'{url}&periodo=8', False, 'M8'),
        ])
        self.assertNotContains(respuesta, 'fila-elegida')
        self.assertNotContains(respuesta, 'con-elegida')

    def test_un_periodo_elegido(self):
        self.caso_1()
        respuesta = self.ver(7)
        self.assertEqual(self.panel(respuesta), {
            'titulo': 'En M7 esperas vender', 'valor': '49 625,40',
            'detalle': 'USD, ya con descuentos', 'cambios': 'Mes 2 de 3',
            'unidades': '1 320 unidades, a un precio promedio de 38,45 USD antes de descuentos.',
        })
        self.assertEqual([elegido for _, elegido, _ in self.botones(respuesta)], [False, False, True, False])
        self.assertEqual([barra['elegida'] for barra in self.barras(respuesta)], [False] * 6 + [True, False])
        filas = re.findall(
            r'<tr class="fila-elegida" aria-current="true">\s*<th scope="row">(.*?)</th>', respuesta.content.decode()
        )
        self.assertEqual(filas, ['M7'])

    def test_un_periodo_desconocido_muestra_todos(self):
        self.caso_1()
        todos = self.panel(self.ver())
        for valor in ('5', '9', '0', '-7', 'abc', '', '07', '٧', '7.0'):
            with self.subTest(valor=valor):
                self.assertEqual(self.panel(self.ver(valor)), todos)

    def test_el_reporte_es_siempre_de_todos_los_periodos(self):
        self.caso_1()
        for periodo in (None, 7):
            with self.subTest(periodo=periodo):
                html = self.ver(periodo).content.decode()
                (direccion,) = re.findall(r'<a [^>]*href="([^"]*)"[^>]*>Descargar reporte</a>', html)
                self.assertEqual(direccion, self.url_de('resumen_reporte'))
        pedidos = []
        for url in (self.url_de('resumen_reporte'), self.url_de('resumen_reporte') + '&periodo=7'):
            with patch('web.views.generar_reporte', return_value=b'%PDF-') as generar:
                self.client.get(url)
            pedidos.append(reporte._filas_periodo(generar.call_args.args[0]))
        self.assertEqual(pedidos[0], pedidos[1])
        self.assertEqual([fila[0] for fila in pedidos[0]], ['M6', 'M7', 'M8', 'Total'])

    def test_un_solo_periodo_no_tiene_botones(self):
        self.una_linea([10, 20, 30, 40, 50], horizonte=1)
        for periodo in (None, 6):
            respuesta = self.ver(periodo)
            panel = self.panel(respuesta)
            self.assertEqual(panel['titulo'], 'En M6 esperas vender')
            self.assertEqual(panel['cambios'], 'No hay con qué comparar')
            self.assertEqual(self.botones(respuesta), [])
            self.assertNotContains(respuesta, 'fila-elegida')

    def test_como_cambian_las_ventas(self):
        self.una_linea([10, 20, 30, 40, 50])
        for montos, texto in (
            (('100', '50', '103.52'), '↑ Crecen 3,52 % del primer al último mes'),
            (('1', '50', '1235.6'), '↑ Crecen 123 460,00 % del primer al último mes'),
            (('100', '500', '45.65'), '↓ Bajan 54,35 % del primer al último mes'),
            (('100', '500', '0'), '↓ Bajan 100,00 % del primer al último mes'),
            (('100', '500', '100'), 'No cambian del primer al último mes'),
            (('0', '500', '100'), 'No hay con qué comparar'),
        ):
            with self.subTest(montos=montos):
                self.netas(montos)
                self.assertEqual(self.panel(self.ver())['cambios'], texto)

    def test_las_palabras_son_las_del_tipo_de_periodo(self):
        self.una_linea([10, 20, 30, 40, 50])
        for tipo, rango, boton, uno in (
            (TipoPeriodo.SEMANAL, 'de la primera a la última semana', 'Las 3 semanas', 'Semana 1 de 3'),
            (TipoPeriodo.TRIMESTRAL, 'del primer al último trimestre', 'Los 3 trimestres', 'Trimestre 1 de 3'),
            (TipoPeriodo.ANUAL, 'del primer al último año', 'Los 3 años', 'Año 1 de 3'),
        ):
            with self.subTest(tipo=tipo):
                Empresa.objects.filter(pk=self.empresa.pk).update(
                    tipo_periodo=tipo, unidad_medida='quintales de Café', moneda='EUR'
                )
                respuesta = self.ver()
                panel = self.panel(respuesta)
                self.assertTrue(panel['cambios'].endswith(rango))
                self.assertEqual(panel['detalle'], 'EUR, ya con descuentos')
                self.assertIn('quintales de Café, a un precio promedio de 2,00 EUR', panel['unidades'])
                self.assertEqual(self.botones(respuesta)[0][2], boton)
                self.assertEqual(self.panel(self.ver(6))['cambios'], uno)
                titulo = respuesta.context['panel']['grafico']['titulo']
                self.assertEqual(titulo, f"Quintales de Café por {uno.split()[0].lower()}")

    def test_nombres_en_las_frases_los_botones_y_el_grafico(self):
        """En una frase, en minúscula; cortos solo donde falta espacio, con el completo para el lector."""
        self.una_linea([10, 20, 30, 40, 50], horizonte=4, nombres=self.MESES)
        respuesta = self.ver()
        self.assertEqual(self.panel(respuesta)['titulo'], 'De junio a septiembre esperas vender')
        self.assertContains(
            respuesta, '<span aria-hidden="true">Sep</span><span class="solo-lector">Septiembre</span>'
        )
        self.assertEqual([nombre for _, _, nombre in self.botones(respuesta)][-1], 'Septiembre')
        self.assertEqual([barra['nombre'] for barra in self.barras(respuesta)][-2:], ['Ago', 'Sep'])
        self.assertIn('Septiembre 90', respuesta.context['panel']['grafico']['texto'])

    def test_nombre_corto_solo_si_es_una_palabra_y_un_numero(self):
        for nombre, corto in (
            ('Septiembre', 'Sep'), ('Septiembre 2026', 'Sep\n2026'), ('Semana 7', 'S7'),
            ('Periodo 16', 'P16'), ('época 3', 'É3'), ('T7', 'T7'), ('2026', '2026'),
            ('Feria', 'Feria'), ('Feria de mayo', 'Feria de mayo'), ('Feria 2 b', 'Feria 2 b'), ('—', '—'),
        ):
            with self.subTest(nombre=nombre):
                self.assertEqual(views._nombre_corto(nombre), corto)

    # Tarjetas

    def test_una_sola_categoria(self):
        """Criterio 2 de HU-15: la categoría líder se ve siempre."""
        self.una_linea([10, 20, 30, 40, 50])
        respuesta = self.ver()
        self.assertEqual(
            self.tarjetas(respuesta)['Lo que más vendes'],
            ['General', 'Es tu única categoría.', [('Ventas brutas', '420,00')]],
        )
        self.assertNotContains(respuesta, 'por categoría')
        self.precios({'General': None})
        self.assertEqual(self.tarjetas(self.ver()), {
            'Lo que más vendes': ['General', 'Es tu única categoría.', [('Unidades', '210')]],
        })

    def test_hasta_cuatro_categorias_salen_todas_y_con_cinco_se_suman(self):
        for cantidad, esperado in (
            (4, [('A', '10,00'), ('B', '9,00'), ('C', '8,00'), ('D', '7,00')]),
            (5, [('A', '10,00'), ('B', '9,00'), ('C', '8,00'), ('Otras (2)', '13,00')]),
        ):
            with self.subTest(cantidad=cantidad):
                nombres = 'ABCDE'[:cantidad]
                self.crear({nombre: [10 - i] * 5 for i, nombre in enumerate(nombres)})
                self.precios({nombre: '1' for nombre in nombres})
                self.contado('50')
                self.proyectar(1)
                self.assertEqual(self.tarjetas(self.ver())['Lo que más vendes'][2], esperado)
                self.empresa.delete()

    def test_otras_puede_sumar_mas_que_la_primera(self):
        """La escala es la de la mayor de todas, y arriba va siempre la categoría líder."""
        self.crear({nombre: [10 - i] * 5 for i, nombre in enumerate('ABCDEFGH')})
        self.precios({nombre: '1' for nombre in 'ABCDEFGH'})
        self.contado('50')
        self.proyectar(1)
        respuesta = self.ver()
        self.assertEqual(self.tarjetas(respuesta)['Lo que más vendes'], [
            'A', 'Ventas brutas por categoría.',
            [('A', '10,00'), ('B', '9,00'), ('C', '8,00'), ('Otras (5)', '25,00')],
        ])
        anchos = [barra['ancho'] for barra in respuesta.context['tarjetas']['mas_vendes']['barras']]
        self.assertEqual(anchos, ['40.00', '36.00', '32.00', '100.00'])

    def test_un_empate_lo_gana_la_primera_categoria(self):
        self.crear({'Zeta': [5] * 5, 'Alfa': [5] * 5, 'Beta': [9] * 5, 'Gama': [9] * 5})
        self.precios({nombre: '1' for nombre in ('Zeta', 'Alfa', 'Beta', 'Gama')})
        self.contado('50')
        self.proyectar()
        respuesta = self.ver()
        dato, _, categorias = self.tarjetas(respuesta)['Lo que más vendes']
        self.assertEqual([nombre for nombre, _ in categorias], ['Beta', 'Gama', 'Zeta', 'Alfa'])
        self.assertEqual(dato, respuesta.context['indicadores'][3]['valor'])

    def test_los_productos_van_sumados_en_su_categoria(self):
        self.caso_2()
        self.assertEqual(
            self.tarjetas(self.ver())['Lo que más vendes'][2],
            [('Snacks', '1 064,70'), ('Bebidas', '839,00')],
        )

    def test_todo_o_nada_al_contado(self):
        self.caso_1()
        for porcentaje, ancho, con_credito in (('0', '', True), ('100', '100.00', False)):
            with self.subTest(porcentaje=porcentaje):
                self.contado(porcentaje)
                respuesta = self.ver()
                reparto = respuesta.context['tarjetas']['cobras']['reparto']
                self.assertEqual((reparto['ancho'], reparto['con_credito']), (ancho, con_credito))
                self.assertEqual(
                    self.tarjetas(respuesta)['Cobras al momento'][1], f'El {porcentaje} % de tus ventas netas.'
                )

    # Lo que falta

    def test_sin_un_precio_va_en_unidades(self):
        self.caso_1()
        self.precios({'Niños': None})
        respuesta = self.ver()
        self.assertEqual(self.panel(respuesta), {
            'titulo': 'De M6 a M8 esperas vender', 'valor': '3 960', 'detalle': 'unidades',
            'cambios': 'Faltan precios para verlo en dinero', 'unidades': None,
        })
        self.assertEqual(self.tarjetas(respuesta), {'Lo que más vendes': [
            'Damas', 'Unidades por categoría.',
            [('Damas', '1 782'), ('Caballeros', '1 386'), ('Niños', '792')],
        ]})
        panel = self.panel(self.ver(8))
        self.assertEqual(panel['valor'], '1 400')
        self.assertEqual(panel['cambios'], 'Mes 3 de 3 Faltan precios para verlo en dinero')

    def test_sin_reparto_no_hay_tarjetas_ni_faltan_precios(self):
        self.crear({n: [3 if i == j else 0 for j in range(5)] for i, n in enumerate('ABCDE')})
        self.proyectar(1)
        respuesta = self.ver()
        panel = self.panel(respuesta)
        self.assertEqual((panel['valor'], panel['detalle'], panel['cambios']), ('3', 'unidades', None))
        self.assertEqual(self.tarjetas(respuesta), {})

    def test_sin_porcentaje_de_contado(self):
        self.caso_1()
        self.contado(None)
        respuesta = self.ver()
        self.assertEqual(self.panel(respuesta)['valor'], '150 016,20')
        tarjetas = self.tarjetas(respuesta)
        self.assertEqual(
            tarjetas['Cobras al momento'], ['—', 'Registra el porcentaje de contado para verlo.', []]
        )
        self.assertEqual(len(tarjetas), 3)

    def test_proyeccion_de_una_version_anterior(self):
        self.caso_1()
        detalles = DetalleProyeccion.objects.filter(proyeccion__presupuesto=self.presupuesto)
        detalles.update(contado=None, credito=None)
        self.assertEqual(
            self.tarjetas(self.ver())['Cobras al momento'], ['—', 'Proyecta otra vez para verlo.', []]
        )
        detalles.update(ventas_brutas=None, descuento=None, ventas_netas=None)
        respuesta = self.ver()
        panel = self.panel(respuesta)
        self.assertEqual((panel['valor'], panel['cambios']), ('3 960', None))
        self.assertEqual(list(self.tarjetas(respuesta)), ['Lo que más vendes'])

    def test_sin_proyeccion_solo_sale_el_aviso(self):
        self.crear({'General': [10] * 5})
        respuesta = self.ver(6)
        for texto in ('panel-resumen', 'tarjetas-resumen', 'Descargar reporte'):
            self.assertNotContains(respuesta, texto)

    # Tabla y respaldo del cálculo

    def respaldo(self, respuesta):
        """Las tres columnas: [título, texto, [reglas]]."""
        html = respuesta.content.decode().split('id="titulo-respaldo"')[1].split('</section>')[0]
        return [
            [self.texto(re.sub(r'<span class="marca.*?</span>', '', re.search(r'<h3>.*?</h3>', columna, re.S)[0])),
             self.texto(re.search(r'<p>.*?</p>', columna, re.S)[0]),
             [self.texto(li) for li in re.findall(r'<li.*?</li>', columna, re.S)]]
            for columna in re.split(r'(?=<h3>)', html)[1:]
        ]

    REGLAS = [
        'Suma de las líneas = total del periodo', 'Ventas brutas − descuentos = ventas netas',
        'Contado + crédito = ventas netas',
    ]

    def test_titulo_y_columnas_de_la_tabla(self):
        self.caso_1()
        for tipo, titulo in (
            (TipoPeriodo.SEMANAL, 'Semana a semana'), (TipoPeriodo.MENSUAL, 'Mes a mes'),
            (TipoPeriodo.TRIMESTRAL, 'Trimestre a trimestre'), (TipoPeriodo.ANUAL, 'Año a año'),
        ):
            with self.subTest(tipo=tipo):
                Empresa.objects.filter(pk=self.empresa.pk).update(
                    tipo_periodo=tipo, unidad_medida='cajas', moneda='EUR'
                )
                respuesta = self.ver()
                self.assertContains(respuesta, f'<h2 id="titulo-tabla">{titulo}</h2>')
                self.assertContains(respuesta, 'Unidades en cajas y montos en EUR.')
                self.assertEqual(self.tabla(respuesta)[0], [
                    titulo.split()[0], 'Unidades', 'Ventas brutas', 'Descuento', 'Ventas netas',
                    'Contado', 'Crédito',
                ])

    def test_respaldo_del_calculo(self):
        self.caso_1()
        respuesta = self.ver()
        confiabilidad, ecuacion, cuentas = self.respaldo(respuesta)
        self.assertEqual(confiabilidad[0], 'Confiabilidad alta · R² = 0,9907')
        self.assertIn('Alta si R² ≥ 0,90; Media de 0,70 a menos de 0,90; Baja si es menor a 0,70.', confiabilidad[1])
        self.assertEqual(ecuacion[0], 'Y = 760,0000 + 80,0000X')
        self.assertEqual(cuentas, ['Las cuentas cuadran', 'Se comprobó en los 3 meses:', self.REGLAS])
        # Siempre a la vista, y sin el diseño anterior.
        html = respuesta.content.decode().split('<main')[1]
        for texto in ('<details', 'bloque-oscuro', 'Controles de cuadre'):
            self.assertNotIn(texto, html)
        # Con un periodo elegido, las cuentas siguen siendo las de todos.
        self.assertEqual(self.respaldo(self.ver(7)), self.respaldo(respuesta))

    def test_donde_se_comprobaron_las_cuentas(self):
        self.una_linea([10, 20, 30, 40, 50], horizonte=1, nombres=self.MESES)
        self.assertEqual(self.respaldo(self.ver())[2][1], 'Se comprobó en junio:')
        self.proyectar(2)
        Empresa.objects.filter(pk=self.empresa.pk).update(tipo_periodo=TipoPeriodo.SEMANAL)
        self.assertEqual(self.respaldo(self.ver())[2][1], 'Se comprobó en las 2 semanas:')

    def test_cuentas_que_no_cuadran_o_sin_revisar(self):
        self.caso_1()
        uno, dos, tres = self.REGLAS
        self.contado(None)
        self.assertEqual(self.respaldo(self.ver())[2], [
            'Las cuentas cuadran', 'Se comprobó en los 3 meses:',
            [uno, dos, f'{tres} (sin revisar: falta el porcentaje de contado)'],
        ])
        self.contado('60')
        total = DetalleProyeccion.objects.filter(categoria=None, numero_periodo=7)
        total.update(descuento=Decimal('1128.61'))
        respuesta = self.ver()
        self.assertEqual(self.respaldo(respuesta)[2], [
            'Las cuentas no cuadran', 'Se comprobó en los 3 meses:', [uno, f'{dos} (no cuadra)', tres],
        ])
        self.assertContains(respuesta, 'class="regla-falla"', count=1)
        self.contado(None)
        total.update(descuento=Decimal('1128.61'))
        self.assertEqual(self.respaldo(self.ver())[2][0], 'Las cuentas no cuadran')
        self.precios({'Niños': None})
        self.assertEqual(
            self.respaldo(self.ver())[2],
            ['Cuentas sin revisar', 'Faltan precios para comprobarlas:', self.REGLAS],
        )

    def test_cuentas_de_una_version_anterior(self):
        self.caso_1()
        detalles = DetalleProyeccion.objects.filter(proyeccion__presupuesto=self.presupuesto)
        detalles.update(contado=None, credito=None)
        self.assertEqual(self.respaldo(self.ver())[2][2][2], f'{self.REGLAS[2]} (sin revisar: falta un monto)')
        detalles.update(ventas_brutas=None, descuento=None, ventas_netas=None)
        self.assertEqual(
            self.respaldo(self.ver())[2],
            ['Cuentas sin revisar', 'Faltan montos para comprobarlas:', self.REGLAS],
        )

    def test_el_aviso_de_confiabilidad_va_arriba(self):
        """Baja, "No aplica" y sin calcular: el aviso antes del panel, y el respaldo solo lo nombra."""
        self.una_linea([200, 230, 210, 250, 240])
        for cambio, aviso, titulo in (
            ({}, 'La confiabilidad es baja.', 'Confiabilidad baja · R² = 0,5814'),
            ({'r2': None, 'confiabilidad': 'NO_APLICA'}, 'Esta proyección no tiene su confiabilidad calculada.',
             'Confiabilidad sin calcular'),
        ):
            with self.subTest(titulo=titulo):
                self.presupuesto.proyecciones.update(**cambio)
                html = self.ver().content.decode()
                self.assertEqual(html.count(aviso), 1)
                self.assertLess(html.index(aviso), html.index('panel-resumen"'))
                self.assertEqual(self.respaldo(self.ver())[0][0], titulo)
        self.empresa.delete()
        self.una_linea([100] * 5)
        html = self.ver().content.decode()
        self.assertLess(html.index('El R² no aplica.'), html.index('panel-resumen"'))
        self.assertEqual(self.respaldo(self.ver())[0][0], 'Confiabilidad: no aplica')

    # Gráfico

    def test_los_datos_del_grafico(self):
        """Los 6 últimos vendidos y todos los proyectados; las barras empiezan en 0."""
        self.una_linea([80, 10, 20, 30, 40, 50, 60, 70], horizonte=2)
        respuesta = self.ver()
        barras = self.barras(respuesta)
        self.assertEqual([barra['nombre'] for barra in barras], [f'M{n}' for n in range(3, 11)])
        vigente = servicios.proyeccion_vigente(self.presupuesto)
        puntos = servicios.obtener_grafico(vigente)[2:]
        valores = [p['real'] if p['proyectado'] is None else p['proyectado'] for p in puntos]
        self.assertEqual([barra['valor'] for barra in barras], [str(valor) for valor in valores])
        self.assertEqual([barra['proyectado'] for barra in barras], [False] * 6 + [True] * 2)
        self.assertEqual(
            [barra['alto'] for barra in barras],
            [f'{Decimal(100) * valor / max(valores):.2f}' for valor in valores],
        )
        vendidos, proyectados = (
            ', '.join(f'M{p["numero"]} {valor}' for p, valor in zip(puntos, valores) if cual(p))
            for cual in (lambda p: p['proyectado'] is None, lambda p: p['proyectado'] is not None)
        )
        self.assertContains(
            respuesta, f'role="img" aria-label="Unidades por mes. Ya vendido: {vendidos}. Por vender: {proyectados}."'
        )

    def test_con_mas_de_doce_barras_no_hay_numeros_encima(self):
        self.una_linea([10, 20, 30, 40, 50, 60], horizonte=6)
        html = self.ver().content.decode().split('class="barras-resumen')[1].split('</section>')[0]
        self.assertEqual(html.count('<strong>'), 12)
        self.proyectar(7)
        html = self.ver().content.decode().split('class="barras-resumen')[1].split('</section>')[0]
        self.assertEqual((html.count('<strong>'), html.count('class="barra-resumen"')), (0, 13))

    def test_el_nombre_del_elegido_se_ve_siempre(self):
        self.una_linea([10, 20, 30, 40, 50, 60], horizonte=12)
        for elegido in (None, 7, 8, 18):
            with self.subTest(elegido=elegido):
                visibles = [b['nombre'] for b in self.barras(self.ver(elegido)) if not b['alterna']]
                self.assertEqual(len(visibles), 9)
                self.assertIn(f'M{elegido or 18}', visibles)

    def test_un_periodo_eliminado_despues_de_proyectar_conserva_su_lugar(self):
        self.una_linea([10, 20, 30, 40, 50, 60])
        servicios.eliminar_ultimo_periodo(self.presupuesto)
        respuesta = self.ver()
        barras = self.barras(respuesta)
        self.assertEqual(len(barras), 9)
        self.assertEqual((barras[5]['nombre'], barras[5]['valor'], barras[5]['alto']), ('—', '—', ''))
        self.assertIn('un periodo sin datos', respuesta.context['panel']['grafico']['texto'])

    def test_todo_en_cero(self):
        self.crear({'A': [0] * 5, 'B': [0] * 5})
        servicios.guardar_participacion_manual(
            self.presupuesto, dict(zip(self.claves.values(), map(Decimal, ('0.5', '0.5'))))
        )
        self.precios({'A': '1', 'B': '1'})
        self.contado('50')
        self.proyectar()
        respuesta = self.ver()
        panel = self.panel(respuesta)
        self.assertEqual((panel['valor'], panel['cambios']), ('0,00', 'No hay con qué comparar'))
        self.assertEqual(panel['unidades'], '0 unidades.')
        self.assertEqual({barra['alto'] for barra in self.barras(respuesta)}, {''})
        self.assertEqual(self.tarjetas(respuesta)['Descuentos que das'][:2], ['0,00 USD', 'No diste descuentos.'])

    def test_un_nombre_con_signos_no_rompe_la_pantalla(self):
        self.crear({'<b>Té & "café"</b>': [10, 20, 30, 40, 50]})
        Empresa.objects.filter(pk=self.empresa.pk).update(unidad_medida='"cajas" & <i>más')
        self.presupuesto.periodos_historicos.filter(numero=5).update(etiqueta='<u>"M5"')
        self.precios({'<b>Té & "café"</b>': '2'})
        self.proyectar()
        respuesta = self.ver()
        for texto in ('<b>Té', '<i>más', '<u>'):
            self.assertNotContains(respuesta, texto)
        self.assertContains(respuesta, '&lt;b&gt;Té &amp; &quot;café&quot;&lt;/b&gt;')


class ReporteResumenTests(DatosPresupuesto, TestCase):
    """HU-17: el resumen en PDF, con los mismos valores que la pantalla."""

    TITULOS = [
        'Tendencia de las ventas', 'Presupuesto por periodo (USD)', 'Por categoría y producto',
        'Indicadores', 'Controles de cuadre',
    ]

    # Lectura del reporte

    def descargar(self):
        """Descarga el reporte y devuelve la respuesta; los datos que usó quedan en self.datos."""
        with patch('web.views.generar_reporte', wraps=reporte.generar_reporte) as generar:
            respuesta = self.client.get(self.url_de('resumen_reporte'))
        self.assertEqual(respuesta.status_code, 200)
        self.assertTrue(respuesta.content.startswith(b'%PDF-'))
        self.datos = generar.call_args.args[0]
        return respuesta

    def partes(self):
        self.descargar()
        return reporte.partes_reporte(self.datos)

    def leer(self, pieza):
        """Los textos de un párrafo, una celda o una tabla, en orden."""
        if isinstance(pieza, str):
            return [pieza]
        if isinstance(pieza, Paragraph):
            return [pieza.getPlainText().replace('\xa0', ' ')]
        if isinstance(pieza, Table):
            pieza = [celda for fila in pieza._cellvalues for celda in fila]
        if isinstance(pieza, (list, tuple)):
            return [texto for parte in pieza for texto in self.leer(parte)]
        return []  # Un espacio o un salto de hoja.

    def filas(self, tabla):
        return [[' '.join(self.leer(celda)) for celda in fila] for fila in tabla._cellvalues]

    def tabla_de(self, partes, titulo):
        """La primera tabla que sigue a un título."""
        inicio = next(i for i, parte in enumerate(partes) if self.leer(parte) == [titulo])
        return next(parte for parte in partes[inicio:] if isinstance(parte, Table))

    def ver_resumen(self):
        return self.client.get(self.url_de('resumen'))

    def hojas(self, datos):
        """Lo que se dibujó en cada hoja: {hoja: [título, tabla o gráfico]}, y el PDF."""
        hojas, dibujar = {}, Flowable.drawOn

        def anotar(pieza, lienzo, *args, **kwargs):
            es_titulo = isinstance(pieza, Paragraph) and pieza.style.name == 'titulo'
            if es_titulo or isinstance(pieza, (Table, Drawing)):
                hojas.setdefault(lienzo.getPageNumber(), []).append(pieza)
            return dibujar(pieza, lienzo, *args, **kwargs)

        with patch.object(Flowable, 'drawOn', anotar):
            return hojas, reporte.generar_reporte(datos)

    # Valores (CP-01, CP-03, CP-09, CP-11 y CP-12)

    def comprobar_igual_a_la_pantalla(self, partes):
        """La tabla por periodo, igual a la que se ve en "Resumen"; lo demás, a los datos que recibe.

        Desde F-A24 la pantalla muestra los indicadores y el cuadre con otras palabras.
        """
        respuesta = self.ver_resumen()
        datos = respuesta.context
        en_reporte = self.filas(self.tabla_de(partes, 'Presupuesto por periodo (USD)'))
        en_pantalla = self.tabla(respuesta)
        self.assertEqual(en_reporte[1:], en_pantalla[1:])  # Los títulos de las columnas sí cambian.
        self.assertEqual(len(en_pantalla), len(datos['filas']) + 2)
        self.assertEqual(
            self.leer(self.tabla_de(partes, 'Indicadores')),
            [i[campo] for i in datos['indicadores'] for campo in ('valor', 'nombre', 'detalle')],
        )
        resultados = {True: 'Cuadra', False: 'No cuadra', None: '—'}
        self.assertEqual(
            self.filas(self.tabla_de(partes, 'Controles de cuadre'))[1:],
            [[control['regla'], resultados[control['cumple']]] for control in datos['controles']],
        )
        ecuacion = datos['ecuacion']
        self.assertContains(respuesta, ecuacion)
        self.assertIn([f'Ecuación de la recta: {ecuacion}'], [self.leer(p) for p in partes])

    def test_caso_1(self):
        self.caso_1()
        partes = self.partes()
        self.comprobar_igual_a_la_pantalla(partes)
        textos = self.leer(partes)
        self.assertIn('Ecuación de la recta: Y = 760,0000 + 80,0000X', textos)
        for texto in ('3 960 unidades', '150 016,20 USD', 'Alta', 'confiabilidad (R² = 0,9907)'):
            self.assertIn(texto, textos)
        por_periodo = self.filas(self.tabla_de(partes, 'Presupuesto por periodo (USD)'))
        self.assertEqual([fila[1] for fila in por_periodo[1:]], ['1 240', '1 320', '1 400', '3 960'])
        self.assertEqual(
            por_periodo[-1],
            ['Total', '3 960', '152 262,00', '2 245,80', '150 016,20', '90 009,72', '60 006,48'],
        )
        self.assertEqual(self.filas(self.tabla_de(partes, 'Por categoría y producto')), [
            ['Categoría y producto', 'Unidades', 'Ventas brutas (USD)'],
            ['Damas', '1 782', '67 716,00'],
            ['Caballeros', '1 386', '62 370,00'],
            ['Niños', '792', '22 176,00'],
            ['Total', '3 960', '152 262,00'],
        ])
        self.assertIn('Total de los 3 periodos', textos)
        self.assertEqual(self.datos['avisos'], [])

    def test_caso_2_con_subtotal_por_categoria(self):
        self.caso_2()
        partes = self.partes()
        self.comprobar_igual_a_la_pantalla(partes)
        self.assertIn('confiabilidad (R² = 0,9581)', self.leer(partes))
        por_periodo = self.filas(self.tabla_de(partes, 'Presupuesto por periodo (USD)'))
        self.assertEqual(
            [fila[1] for fila in por_periodo[1:]], ['296', '310', '325', '339', '1 270']
        )
        self.assertEqual(
            por_periodo[-1],
            ['Total', '1 270', '1 903,70', '26,04', '1 877,66', '1 314,36', '563,30'],
        )
        tabla = self.tabla_de(partes, 'Por categoría y producto')
        self.assertEqual(self.filas(tabla)[1:], [
            ['Bebidas', '763', '839,00'],
            ['Jugo', '508', '635,00'],
            ['Agua', '255', '204,00'],
            ['Snacks', '507', '1 064,70'],
            ['Total', '1 270', '1 903,70'],
        ])
        # Los productos van con sangría, debajo de su categoría.
        sangrias = [fila[0][0].style.leftIndent > 0 for fila in tabla._cellvalues[1:]]
        self.assertEqual(sangrias, [False, True, True, False, False])

    def test_el_detalle_tiene_los_totales_de_proyeccion_de_unidades(self):
        self.caso_2()
        self.descargar()
        vigente = servicios.proyeccion_vigente(self.presupuesto)
        periodos = servicios.obtener_distribucion(vigente)
        for clave, filas in (
            ('unidades', views._filas_distribucion(periodos)),
            ('ventas_brutas', views._filas_ventas_brutas(periodos)),
        ):
            self.assertEqual([f[clave] for f in self.datos['detalle']], [f['total'] for f in filas])

    def test_encabezado_y_orden_de_las_partes(self):
        self.caso_1()
        partes = self.partes()
        textos = self.leer(partes)
        fecha = self.datos['fecha'].strftime('%d/%m/%Y')
        self.assertEqual(textos[:4], [
            'Presupuesto de ventas', 'Empresa de prueba', 'M6 a M8 · unidades · USD',
            f'Generado el {fecha} por usuario_prueba',
        ])
        self.assertEqual([texto for texto in textos if texto in self.TITULOS], self.TITULOS)

    def test_un_solo_periodo(self):
        self.caso_1(horizonte=1)
        textos = self.leer(self.partes())
        self.assertIn('M6 · unidades · USD', textos)
        self.assertIn('Total del periodo', textos)

    def test_un_control_que_no_cuadra(self):
        self.caso_1()
        DetalleProyeccion.objects.filter(categoria=None, numero_periodo=7).update(
            descuento=Decimal('1128.61')
        )
        self.comprobar_igual_a_la_pantalla(self.partes())

    # Avisos

    def comprobar_avisos(self, *titulos):
        """Los avisos esperados, con el mismo texto y en el mismo orden que en "Resumen"."""
        textos = self.leer(self.partes())
        html = self.ver_resumen().content.decode()
        pantalla = [
            ' '.join(re.sub(r'<[^>]+>', '', re.sub(r'<a .*?</a>', '', aviso, flags=re.S)).split())
            for aviso in re.findall(
                r'<div class="aviso aviso-(?:info|advertencia)" role="status">\s*<span.*?</span>'
                r'(.*?)</div>', html, re.S
            )
        ]
        self.assertEqual([' '.join(aviso) for aviso in self.datos['avisos']], pantalla)
        self.assertEqual([titulo for titulo, _ in self.datos['avisos']], list(titulos))
        for aviso in self.datos['avisos']:
            for texto in aviso:
                self.assertIn(texto, textos)

    def test_pendiente_de_recalcular(self):
        """CP-27: sigue el último resultado guardado."""
        self.caso_1()
        periodo = self.presupuesto.periodos_historicos.get(numero=5)
        servicios.editar_periodo(periodo, 'M5', dict(zip(self.claves.values(), (540, 420, 240))))
        self.comprobar_avisos('La proyección está pendiente de recalcular.')
        self.assertEqual([f['unidades'] for f in self.datos['filas']], ['1 240', '1 320', '1 400'])

    def test_sin_un_precio(self):
        """CP-20: se ven las unidades y ningún monto."""
        self.caso_1()
        self.precios({'Niños': None})
        self.comprobar_avisos('Falta el precio de Niños.')
        partes = reporte.partes_reporte(self.datos)
        self.comprobar_igual_a_la_pantalla(partes)
        self.assertEqual(self.filas(self.tabla_de(partes, 'Por categoría y producto'))[1:], [
            ['Damas', '1 782', '—'], ['Caballeros', '1 386', '—'], ['Niños', '792', '—'],
            ['Total', '3 960', '—'],
        ])

    def test_sin_reparto(self):
        self.crear({n: [3 if i == j else 0 for j in range(5)] for i, n in enumerate('ABCDE')})
        self.proyectar(1)
        # Las ventas son todas iguales: el R² tampoco aplica.
        self.comprobar_avisos('No se pudieron repartir las unidades por línea.', 'El R² no aplica.')
        partes = reporte.partes_reporte(self.datos)
        # En lugar de la tabla va el motivo: también está en el aviso.
        self.assertEqual(self.leer(partes).count(self.datos['detalle_aviso']), 2)
        self.assertNotIn('Categoría y producto', self.leer(partes))

    def test_sin_porcentaje_de_contado(self):
        self.caso_1()
        self.contado(None)
        self.comprobar_avisos('Falta registrar el porcentaje de contado.')
        self.comprobar_igual_a_la_pantalla(reporte.partes_reporte(self.datos))

    def test_version_anterior(self):
        self.caso_1()
        self.presupuesto.proyecciones.update(r2=None, confiabilidad='NO_APLICA')
        DetalleProyeccion.objects.update(ventas_brutas=None, descuento=None, ventas_netas=None)
        self.comprobar_avisos(
            'Esta proyección no tiene todos sus montos calculados.',
            'Esta proyección no tiene su confiabilidad calculada.',
        )

    def test_niveles_de_confiabilidad(self):
        """CP-06 y CP-14."""
        self.crear({'General': [10] * 5})
        self.precios({'General': '2'})
        self.contado('50')
        titulos = {'baja': ['La confiabilidad es baja.'], 'no_aplica': ['El R² no aplica.'], None: []}
        ventas = VentaHistorica.objects.filter(periodo__presupuesto=self.presupuesto)
        for serie, r2, nivel, aviso in SeccionConfiabilidad.NIVELES:
            with self.subTest(serie=serie):
                for numero, unidades in enumerate(serie, start=1):
                    ventas.filter(periodo__numero=numero).update(unidades=unidades)
                self.proyectar()
                self.comprobar_avisos(*titulos[aviso])
                textos = self.leer(reporte.partes_reporte(self.datos))
                self.assertIn(nivel, textos)
                esperado = f'confiabilidad ({r2})' if r2.startswith('R²') else 'confiabilidad'
                self.assertIn(esperado, textos)

    def test_disponibilidad(self):
        """CP-13 y D-H9: la misma alerta, y nada si alcanza o no está registrada."""
        self.caso_1()
        self.comprobar_avisos()
        self.disponibilidad({6: 1240, 7: 5000})
        self.comprobar_avisos()
        self.disponibilidad({6: 1300, 7: 1300, 8: 1300})
        self.comprobar_avisos('La disponibilidad no alcanza para lo proyectado.')
        self.assertEqual(
            self.datos['avisos'][0][1], 'M7: faltan 20. M8: faltan 100. Cantidades en unidades.'
        )

    # Hoja y tablas largas

    def test_doce_periodos_en_filas_y_en_hoja_vertical(self):
        self.caso_1(horizonte=12)
        tabla = self.filas(self.tabla_de(self.partes(), 'Presupuesto por periodo (USD)'))
        self.assertEqual(
            [fila[0] for fila in tabla], ['Periodo', *(f'M{n}' for n in range(6, 18)), 'Total']
        )
        self.assertEqual(reporte._hoja(self.datos), A4)

    def test_montos_muy_grandes_en_hoja_horizontal(self):
        self.caso_1(horizonte=12)
        self.descargar()
        grande, unidades = '99 999 999 999 999,99', '99 999 999 999'
        self.datos.update(
            filas=[{**f, 'unidades': unidades, 'montos': [grande] * 5} for f in self.datos['filas']],
            total_unidades=unidades,
            total_montos=[grande] * 5,
            detalle=[{**d, 'unidades': unidades, 'ventas_brutas': grande} for d in self.datos['detalle']],
        )
        self.assertEqual(reporte._hoja(self.datos), landscape(A4))
        ancho = landscape(A4)[0] - 2 * reporte.MARGEN
        for parte in reporte.partes_reporte(self.datos):
            if isinstance(parte, Table):
                self.assertLessEqual(sum(parte._argW), ancho + 0.01)
        minimos = reporte._anchos_periodo(self.datos)
        self.assertLessEqual(sum(minimos), ancho)
        self.assertTrue(reporte.generar_reporte(self.datos).startswith(b'%PDF-'))

    def test_tablas_largas_y_ningun_titulo_solo(self):
        """Con cada cantidad de productos cambia dónde termina la hoja."""
        self.caso_1(horizonte=12)
        self.descargar()
        largo = 'Producto con un nombre tan largo que ocupa más de una línea de la tabla ' * 2
        for cantidad in (*range(1, 45, 2), 120):
            with self.subTest(cantidad=cantidad):
                nombres = [f'{largo if n % 7 == 0 else "Producto"} {n}' for n in range(cantidad)]
                self.datos['detalle'] = [
                    {'nombre': n, 'es_producto': True, 'unidades': '1', 'ventas_brutas': '1,00'}
                    for n in nombres
                ]
                hojas, _ = self.hojas(self.datos)
                vistas = []
                for piezas in hojas.values():
                    # Después de un título siempre va su tabla, o el gráfico, en la misma hoja.
                    self.assertNotIsInstance(piezas[-1], Paragraph)
                    for pieza in piezas:
                        if isinstance(pieza, Table):
                            filas = self.filas(pieza)
                            if filas[0][0] == 'Categoría y producto':
                                self.assertGreater(len(filas), 2)
                                vistas += [fila[0] for fila in filas[1:]]
                self.assertEqual(vistas, [*(' '.join(n.split()) for n in nombres), 'Total'])
        self.assertGreater(len(hojas), 3)

    # Gráfico de tendencia (TI-17.2)

    def grafico(self, partes=None):
        """El gráfico del reporte. Lo suyo está suelto en él, y la leyenda, en un grupo."""
        (dibujo,) = [parte for parte in partes or self.partes() if isinstance(parte, Drawing)]
        return dibujo

    def figuras(self, dibujo, tipo):
        return [figura for figura in dibujo.contents if isinstance(figura, tipo)]

    def textos_grafico(self, dibujo):
        return [figura.text for figura in self.figuras(dibujo, String)]

    def comprobar_grafico(self):
        """Los textos de la web, y cada figura en la posición que da _datos_grafico."""
        dibujo, datos = self.grafico(), self.datos['grafico']
        html = self.client.get(self.url_de('proyeccion_unidades')).content.decode()
        inicio = html.index('<svg class="tendencia-dibujo')
        web = ElementTree.fromstring(html[inicio:html.index('</svg>', inicio) + len('</svg>')])
        self.assertCountEqual(self.textos_grafico(dibujo), [e.text for e in web.iter('text')])

        def esperados(puntos):
            return [(float(p['x']), datos['alto'] - float(p['y'])) for p in puntos]

        circulos = [(c.cx, c.cy) for c in self.figuras(dibujo, Circle)]
        rombos = [
            ((min(r.points[::2]) + max(r.points[::2])) / 2,
             (min(r.points[1::2]) + max(r.points[1::2])) / 2)
            for r in self.figuras(dibujo, Polygon)
        ]
        for vistos, puntos in ((circulos, datos['reales']), (rombos, datos['proyectados'])):
            self.assertEqual(len(vistos), len(puntos))
            for visto, esperado in zip(vistos, esperados(puntos)):
                self.assertAlmostEqual(visto[0], esperado[0])
                self.assertAlmostEqual(visto[1], esperado[1])
        return dibujo

    def test_grafico_del_caso_1(self):
        self.caso_1()
        dibujo = self.comprobar_grafico()
        textos = self.textos_grafico(dibujo)
        for texto in ('1 240', '1 320', '1 400', 'M1', 'M8', 'Unidades', 'Mes'):
            self.assertIn(texto, textos)
        self.assertEqual(
            [punto['valor'] for punto in self.datos['grafico']['reales']],
            ['850', '920', '980', '1 080', '1 170'],
        )
        # Las ventas suben en cada periodo: cada punto está más arriba que el anterior.
        alturas = [circulo.cy for circulo in self.figuras(dibujo, Circle)]
        self.assertEqual(alturas, sorted(set(alturas)))
        # La recta va del primer periodo al último proyectado, que está sobre ella.
        recta = next(f for f in self.figuras(dibujo, Line) if f.strokeColor == reporte.RECTA)
        self.assertAlmostEqual(recta.x1, self.figuras(dibujo, Circle)[0].cx)
        self.assertGreater(recta.y2, recta.y1)
        ultimo = self.datos['grafico']['proyectados'][-1]
        self.assertAlmostEqual(recta.x2, float(ultimo['x']))
        self.assertAlmostEqual(recta.y2, dibujo.height - reporte.ALTO_LEYENDA - float(ultimo['y']))

    def test_grafico_del_caso_2(self):
        self.caso_2()
        textos = self.textos_grafico(self.comprobar_grafico())
        for texto in ('296', '310', '325', '339'):
            self.assertIn(texto, textos)

    def test_leyenda_del_grafico(self):
        self.caso_1()
        dibujo = self.grafico()
        (leyenda,) = self.figuras(dibujo, Group)
        self.assertEqual(
            [f.text for f in leyenda.contents if isinstance(f, String)],
            ['Ventas reales', 'Recta de tendencia', 'Proyección'],
        )
        self.assertEqual(
            [type(f) for f in leyenda.contents if not isinstance(f, String)], [Circle, Line, Polygon]
        )

    def test_el_eje_dice_el_periodo_de_la_empresa(self):
        self.caso_1()
        for tipo, nombre in (
            (TipoPeriodo.SEMANAL, 'Semana'), (TipoPeriodo.MENSUAL, 'Mes'),
            (TipoPeriodo.TRIMESTRAL, 'Trimestre'), (TipoPeriodo.ANUAL, 'Año'),
        ):
            with self.subTest(tipo=tipo):
                Empresa.objects.filter(pk=self.empresa.pk).update(tipo_periodo=tipo)
                (titulo,) = [
                    f for f in self.figuras(self.comprobar_grafico(), String) if f.text == nombre
                ]
                self.assertEqual(titulo.fontName, reporte.NEGRITA)

    def test_unidad_con_signos_y_letras_raras_en_el_grafico(self):
        self.caso_1()
        for unidad, letra in (('<b>cajas & más', reporte.NEGRITA), ('şişe', reporte.RESERVA)):
            with self.subTest(unidad=unidad):
                Empresa.objects.filter(pk=self.empresa.pk).update(unidad_medida=unidad)
                texto = unidad[:1].upper() + unidad[1:]
                (titulo,) = [f for f in self.figuras(self.grafico(), String) if f.text == texto]
                self.assertEqual(titulo.fontName, letra)
                self.assertTrue(reporte.generar_reporte(self.datos).startswith(b'%PDF-'))

    def test_el_grafico_va_entre_la_ecuacion_y_la_tabla_por_periodo(self):
        self.caso_1()
        partes = self.partes()
        lugar = partes.index(self.grafico(partes))
        self.assertTrue(any('Ecuación de la recta' in t for t in self.leer(partes[:lugar])))
        self.assertNotIn('Presupuesto por periodo (USD)', self.leer(partes[:lugar]))
        self.assertIn('Presupuesto por periodo (USD)', self.leer(partes[lugar:]))

    def test_el_grafico_entra_en_la_hoja(self):
        """En vertical y en horizontal, con pocos y con muchos periodos, sin deformarse."""
        for horizonte in (1, 3, 12):
            self.caso_1(horizonte=horizonte)
            dibujo = self.comprobar_grafico()
            for hoja in (A4, landscape(A4)):
                with self.subTest(horizonte=horizonte, hoja=hoja):
                    ancho = hoja[0] - 2 * reporte.MARGEN
                    (dibujo,) = [
                        p for p in reporte._tendencia(self.datos, ancho) if isinstance(p, Drawing)
                    ]
                    visto = dibujo.wrap(ancho, hoja[1])
                    self.assertLessEqual(visto[0], ancho + 0.01)
                    self.assertLessEqual(dibujo.renderScale, 1)
                    self.assertAlmostEqual(visto[0] / visto[1], dibujo.width / dibujo.height)
                    x1, y1, x2, y2 = dibujo.getBounds()
                    self.assertGreaterEqual(min(x1, y1), 0)
                    self.assertLessEqual(x2, dibujo.width)
                    self.assertLessEqual(y2, dibujo.height)
            Empresa.objects.filter(pk=self.empresa.pk).update(nombre=f'Empresa {horizonte}')

    def test_el_titulo_y_el_grafico_van_en_la_misma_hoja(self):
        """Con cada cantidad de avisos cambia el lugar que queda en la hoja."""
        self.caso_1()
        self.descargar()
        distintas = set()
        for cantidad in range(0, 16):
            with self.subTest(cantidad=cantidad):
                self.datos['avisos'] = [('Un aviso.', 'Con su explicación.')] * cantidad
                hojas, _ = self.hojas(self.datos)
                (hoja,) = [n for n, ps in hojas.items() if any(isinstance(p, Drawing) for p in ps)]
                lugar = next(i for i, p in enumerate(hojas[hoja]) if isinstance(p, Drawing))
                self.assertEqual(self.leer(hojas[hoja][lugar - 1]), ['Tendencia de las ventas'])
                distintas.add(hoja)
        self.assertEqual(distintas, {1, 2})

    # Botón en "Resumen" (TI-17.2)

    def test_boton_que_descarga_el_reporte(self):
        self.caso_1()
        html = self.ver_resumen().content.decode()
        (direccion,) = re.findall(r'<a [^>]*href="([^"]*)"[^>]*>Descargar reporte</a>', html)
        self.assertEqual(direccion, self.url_de('resumen_reporte'))
        self.assertEqual(self.client.get(direccion)['Content-Type'], 'application/pdf')

    def test_sin_boton_si_no_hay_que_descargar(self):
        self.crear({'General': [10] * 5})
        self.assertNotContains(self.ver_resumen(), 'Descargar reporte')
        self.assertNotContains(self.client.get(reverse('resumen')), 'Descargar reporte')

    def test_la_negrita_es_otra_letra(self):
        """Con el mismo nombre interno, el visor de PDF las mostraría iguales."""
        self.caso_1()
        contenido = self.descargar().content
        for nombre in (b'BricolageGrotesque-Regular', b'BricolageGrotesque-Bold'):
            self.assertIn(nombre, contenido)

    # Nombres

    def test_nombres_con_signos_y_letras_de_otro_idioma(self):
        self.crear({'<b>Té & café</b> / <i>Şeker': [10, 11, 12, 13, 14]})
        Empresa.objects.filter(pk=self.empresa.pk).update(
            nombre='Uno & <font size=90>Dos', unidad_medida='<u>cajas & más'
        )
        self.proyectar()
        textos = self.leer(self.partes())
        for texto in ('Uno & <font size=90>Dos', '<b>Té & café</b>', '<i>Şeker', '<u>cajas & más'):
            with self.subTest(texto=texto):
                self.assertIn(texto, textos)

    def test_nombre_del_archivo(self):
        fecha = datetime(2027, 1, 5).date()
        for nombre, esperado in (
            ('Ñandú & Más, S.A.', 'nandu-mas-sa'),
            ('Uno_Dos  (Quito)', 'uno-dos-quito'),
            ('x' * 150, 'x' * 60),
            ('a' * 59 + ' bc', 'a' * 59),
            ('***', 'empresa'),
            ('中文', 'empresa'),
        ):
            with self.subTest(nombre=nombre):
                self.assertEqual(
                    views._nombre_reporte(Empresa(nombre=nombre), fecha),
                    f'resumen-{esperado}-2027-01-05.pdf',
                )

    def test_descarga_con_la_fecha_de_ecuador(self):
        """A las 02:00 en UTC del 6 todavía es el 5 en Ecuador."""
        self.caso_1()
        momento = datetime(2027, 1, 6, 2, tzinfo=timezone.utc)
        with patch('django.utils.timezone.now', return_value=momento):
            respuesta = self.client.get(self.url_de('resumen_reporte'))
        self.assertEqual(respuesta['Content-Type'], 'application/pdf')
        self.assertEqual(
            respuesta['Content-Disposition'],
            'attachment; filename="resumen-empresa-de-prueba-2027-01-05.pdf"',
        )
        self.assertIn('no-store', respuesta['Cache-Control'])

    # Acceso

    def test_exige_sesion(self):
        self.crear({'General': [10] * 5})
        self.client.logout()
        respuesta = self.client.get(self.url_de('resumen_reporte'))
        self.assertEqual(respuesta.status_code, 302)
        self.assertTrue(respuesta.url.startswith(reverse('login')))

    def test_solo_quien_ve_la_empresa(self):
        self.caso_1()
        contador, otro = crear_usuario(Rol.CONTADOR, 'contador'), crear_usuario(Rol.CONTADOR, 'otro')
        gerente = crear_usuario(Rol.GERENTE, 'gerente')
        for usuario in (contador, gerente):
            UsuarioEmpresa.objects.create(usuario=usuario, empresa=self.empresa)
        self.client.force_login(otro)
        self.assertEqual(self.client.get(self.url_de('resumen_reporte')).status_code, 404)
        self.client.force_login(gerente)
        self.assertRedirects(
            self.client.get(self.url_de('resumen_reporte')), reverse('inicio'),
            fetch_redirect_response=False,
        )
        self.client.force_login(contador)
        self.descargar()
        self.assertEqual(self.datos['usuario'], 'contador')

    def test_empresa_que_no_existe_o_falta(self):
        for consulta in ('', '?empresa=', '?empresa=abc', '?empresa=99999'):
            with self.subTest(consulta=consulta):
                respuesta = self.client.get(reverse('resumen_reporte') + consulta)
                self.assertEqual(respuesta.status_code, 404)

    def test_solo_get(self):
        self.crear({'General': [10] * 5})
        self.assertEqual(self.client.post(self.url_de('resumen_reporte')).status_code, 405)

    def test_sin_proyeccion_lleva_al_resumen(self):
        self.crear({'General': [10] * 5})
        self.assertRedirects(self.client.get(self.url_de('resumen_reporte')), self.url_de('resumen'))


class DisponibilidadFormTests(SimpleTestCase):
    """HU-28 (TI-28.2): una casilla opcional por periodo, de números enteros."""

    PERIODOS = [{'numero': 6, 'etiqueta': 'Junio'}, {'numero': 7, 'etiqueta': 'Julio'}]

    def formulario(self, junio, julio):
        datos = {'disponibilidad_6': junio, 'disponibilidad_7': julio}
        return forms.DisponibilidadForm(self.PERIODOS, {}, datos)

    def test_valores_validos(self):
        for texto, unidades in (
            ('1300', 1300), ('1 300', 1300), ('1\xa0300', 1300), ('0', 0),
            ('', None), ('  ', None), ('2147483647', 2147483647),
        ):
            with self.subTest(texto=texto):
                form = self.formulario(texto, '7')
                self.assertTrue(form.is_valid(), form.errors)
                self.assertEqual(form.disponibilidad(), {6: unidades, 7: 7})

    def test_valores_invalidos(self):
        """Django tomaría "1.000" como 1: aquí el punto se rechaza."""
        no_es_entero = 'Escribe un número entero, sin puntos ni comas, por ejemplo 120.'
        for texto, mensaje in (
            ('1.000', no_es_entero), ('12.000', no_es_entero), ('1,300', no_es_entero),
            ('1.5', no_es_entero), ('abc', no_es_entero),
            ('-5', 'La disponibilidad no puede ser negativa.'),
            ('2147483648', 'El número es demasiado grande.'),
        ):
            with self.subTest(texto=texto):
                form = self.formulario(texto, '7')
                self.assertEqual(form.errors, {'disponibilidad_6': [mensaje]})

    def test_muestra_lo_registrado(self):
        form = forms.DisponibilidadForm(self.PERIODOS, {6: 0, 9: 50})
        self.assertIn('value="0"', str(form.casilla(6)))
        self.assertNotIn('value=', str(form.casilla(7)))
        self.assertNotIn('disponibilidad_9', form.fields)


class DisponibilidadPantallaTests(DatosPresupuesto, TestCase):
    """HU-28 (TI-28.2): pantalla "Disponibilidad", con una casilla por periodo proyectado."""

    SIN_PROYECCION = 'Primero proyecta las unidades'

    def ver(self):
        respuesta = self.client.get(self.url_de('disponibilidad'))
        self.assertEqual(respuesta.status_code, 200)
        return respuesta

    def enviar(self, valores):
        """valores: {numero de periodo: lo que se escribe en su casilla}."""
        datos = {f'disponibilidad_{numero}': texto for numero, texto in valores.items()}
        return self.client.post(self.url_de('disponibilidad'), datos, follow=True)

    def guardada(self):
        return servicios.obtener_disponibilidad(self.presupuesto)

    # Rutas y acceso

    def test_exige_sesion(self):
        self.client.logout()
        respuesta = self.client.get(reverse('disponibilidad'))
        self.assertRedirects(respuesta, f"{reverse('login')}?next=/disponibilidad/")

    def test_lista_de_empresas_y_aviso_si_no_hay(self):
        respuesta = self.client.get(reverse('disponibilidad'))
        self.assertContains(respuesta, 'Todavía no hay empresas registradas.')
        self.crear({'General': [10] * 5})
        respuesta = self.client.get(reverse('disponibilidad'))
        self.assertContains(respuesta, f'href="/disponibilidad/?empresa={self.empresa.pk}"')

    def test_empresa_inexistente_o_no_numerica_da_404(self):
        for valor in ('99999', 'abc'):
            with self.subTest(valor=valor):
                respuesta = self.client.get(f"{reverse('disponibilidad')}?empresa={valor}")
                self.assertEqual(respuesta.status_code, 404)

    def test_contador_ve_y_cambia_solo_sus_empresas(self):
        self.crear({'General': [10] * 5})
        self.proyectar()
        contador = crear_usuario(Rol.CONTADOR, 'contador')
        crear_empresa('Empresa propia', 'unidades', TipoPeriodo.MENSUAL, usuario=contador)
        self.client.force_login(contador)
        respuesta = self.client.get(reverse('disponibilidad'))
        self.assertContains(respuesta, 'Empresa propia')
        self.assertNotContains(respuesta, 'Empresa de prueba')
        self.assertEqual(self.client.get(self.url_de('disponibilidad')).status_code, 404)
        self.assertEqual(self.enviar({6: '5'}).status_code, 404)
        self.assertEqual(self.guardada(), {})

    def test_gerente_no_entra_ni_ve_la_opcion_en_el_menu(self):
        self.crear({'General': [10] * 5})
        self.proyectar()
        gerente = crear_usuario(Rol.GERENTE, 'gerente')
        UsuarioEmpresa.objects.create(usuario=gerente, empresa=self.empresa)
        self.client.force_login(gerente)
        respuesta = self.client.get(self.url_de('disponibilidad'))
        self.assertRedirects(respuesta, reverse('inicio'), fetch_redirect_response=False)
        self.enviar({6: '5'})
        self.assertEqual(self.guardada(), {})
        self.assertNotContains(self.client.get(reverse('inicio')), reverse('disponibilidad'))

    def test_menu_marca_la_opcion_como_activa(self):
        self.assertContains(
            self.client.get(reverse('disponibilidad')),
            '<a href="/disponibilidad/" class="menu-opcion activa" aria-current="page">',
        )

    def test_sin_proyeccion_avisa_y_no_hay_formulario(self):
        self.crear({'General': [10] * 5})
        respuesta = self.ver()
        self.assertContains(respuesta, self.SIN_PROYECCION, count=1)
        self.assertContains(
            respuesta, f'boton-pequeno" href="{self.url_de("proyeccion_unidades")}"', count=1
        )
        self.assertNotContains(respuesta, 'data-cambios=')
        self.assertNotContains(respuesta, '<table')
        # Un envío sin proyección tampoco guarda nada.
        self.assertContains(self.enviar({6: '5'}), self.SIN_PROYECCION)
        self.assertEqual(self.guardada(), {})

    # Registrar

    def filas(self, respuesta):
        return self.tabla(respuesta, '>¿Cuánto puedes ofrecer?')

    def resultados(self, respuesta):
        return [fila[-1] for fila in self.filas(respuesta)[1:]]

    def casillas(self, respuesta):
        """Lo que muestra la casilla de cada periodo; una vacía es ''."""
        casillas = re.findall(
            r'<input type="text" name="disponibilidad_(\d+)"([^>]*)>', respuesta.content.decode()
        )
        return {
            int(numero): ''.join(re.findall(r' value="([^"]*)"', atributos))
            for numero, atributos in casillas
        }

    def test_una_casilla_por_periodo_en_la_unidad_de_la_empresa(self):
        self.caso_1()
        Empresa.objects.filter(pk=self.empresa.pk).update(unidad_medida='pares')
        for numero, mes in enumerate(('Enero', 'Febrero', 'Marzo', 'Abril', 'Mayo'), start=1):
            self.presupuesto.periodos_historicos.filter(numero=numero).update(etiqueta=mes)
        self.proyectar()
        respuesta = self.ver()
        self.assertContains(respuesta, 'En pares, por mes.', count=1)
        self.assertEqual(self.filas(respuesta), [
            ['Mes', 'Proyectado', 'Disponible', '¿Alcanza?'],
            # "Proyectaste" y la unidad se ven solo en pantallas angostas, que no tienen los títulos.
            ['Junio', 'Proyectaste 1 240 pares', '', 'Sin dato'],
            ['Julio', 'Proyectaste 1 320 pares', '', 'Sin dato'],
            ['Agosto', 'Proyectaste 1 400 pares', '', 'Sin dato'],
        ])
        self.assertEqual(self.casillas(respuesta), {6: '', 7: '', 8: ''})
        self.assertContains(respuesta, '<label for="id_disponibilidad_6">Junio</label>', count=1)

    def test_registrar_un_0_y_quitar_el_dato(self):
        """PA-28.1: 1 300, 0 y vacío; después se vacía el segundo periodo."""
        self.caso_1()
        respuesta = self.enviar({6: '1 300', 7: '0', 8: ''})
        self.assertRedirects(respuesta, self.url_de('disponibilidad'))
        self.assertContains(respuesta, 'Disponibilidad guardada.')
        self.assertEqual(self.guardada(), {6: 1300, 7: 0})
        self.assertEqual(self.casillas(respuesta), {6: '1300', 7: '0', 8: ''})
        self.assertEqual(self.resultados(respuesta), ['Alcanza', 'Faltan 1 320', 'Sin dato'])

        respuesta = self.enviar({6: '1300', 7: '', 8: ''})
        self.assertEqual(self.guardada(), {6: 1300})
        self.assertEqual(self.resultados(respuesta), ['Alcanza', 'Sin dato', 'Sin dato'])

    def test_un_dato_invalido_no_guarda_ninguno(self):
        self.caso_1()
        self.disponibilidad({6: 1300})
        respuesta = self.enviar({6: '1250', 7: '1.000', 8: '-5'})
        self.assertEqual(self.guardada(), {6: 1300})
        self.assertNotContains(respuesta, 'Disponibilidad guardada.')
        for texto in (
            'No se guardó nada.',
            'Escribe un número entero, sin puntos ni comas, por ejemplo 120.',
            'La disponibilidad no puede ser negativa.',
        ):
            with self.subTest(texto=texto):
                self.assertContains(respuesta, texto, count=1)
        # Se conserva lo escrito, para corregirlo.
        self.assertEqual(self.casillas(respuesta), {6: '1250', 7: '1.000', 8: '-5'})

    def test_un_horizonte_menor_conserva_lo_guardado(self):
        self.caso_1()
        self.enviar({6: '1300', 7: '1300', 8: '1300'})
        self.proyectar(1)
        respuesta = self.enviar({6: '1200'})
        self.assertEqual(self.casillas(respuesta), {6: '1200'})
        self.assertEqual(self.guardada(), {6: 1200, 7: 1300, 8: 1300})
        self.proyectar(3)
        respuesta = self.ver()
        self.assertEqual(self.casillas(respuesta), {6: '1200', 7: '1300', 8: '1300'})
        self.assertEqual(self.resultados(respuesta), ['Faltan 40', 'Faltan 20', 'Faltan 100'])


class DisponibilidadDisenoTests(DatosPresupuesto, TestCase):
    """F-A24, parte 1: elegir empresa, las filas con su barra, los avisos y los errores de "Disponibilidad"."""

    def ver(self):
        respuesta = self.client.get(self.url_de('disponibilidad'))
        self.assertEqual(respuesta.status_code, 200)
        return respuesta

    def enviar(self, valores):
        datos = {f'disponibilidad_{numero}': texto for numero, texto in valores.items()}
        return self.client.post(self.url_de('disponibilidad'), datos, follow=True)

    def casilla(self, respuesta, numero):
        return re.search(rf'<input[^>]*name="disponibilidad_{numero}"[^>]*>', respuesta.content.decode())[0]

    def filas(self, respuesta):
        """De cada periodo: (resultado, ancho de lo cubierto o None, si hay parte amarilla); sin barra, None."""
        filas = []
        for celda in re.findall(r'<div class="resultado-disponible">(.*?)</div>', respuesta.content.decode(), re.S):
            resultado = re.search(r'<strong[^>]*>(.*?)</strong>', celda)[1]
            if 'barra-disponible' not in celda:
                filas.append((resultado, None))
                continue
            ancho = re.search(r'style="width: ([^"]*)%"', celda)
            filas.append((resultado, (ancho and ancho[1], 'class="barra-falta"' in celda)))
        return filas

    def renombrar(self, nombre):
        self.empresa.nombre = nombre
        self.empresa.save()

    # Elegir empresa

    def test_las_tarjetas_dicen_si_alcanza_o_lo_que_falta(self):
        esperados = {}
        for nombre, valores, texto in (
            ('Todas', {6: 1240, 7: 5000, 8: 1400}, 'Alcanza'),
            ('Una no', {6: 5000, 7: 5000, 8: 1399}, 'No alcanza'),
            ('Una no y otra sin dato', {8: 0}, 'No alcanza'),
            ('Faltan algunas', {6: 5000}, 'Falta registrar'),
            ('Ninguna', {}, 'Falta registrar'),
            # Un dato de un periodo que la proyección no tiene no cuenta.
            ('De otro periodo', {9: 5000}, 'Falta registrar'),
        ):
            self.caso_1()
            self.disponibilidad(valores)
            self.renombrar(nombre)
            esperados[self.empresa.pk] = texto
        self.crear({'A': [10] * 5})
        self.disponibilidad({6: 1})
        self.renombrar('Sin proyectar')
        esperados[self.empresa.pk] = 'Falta proyectar'
        html = self.client.get(reverse('disponibilidad')).content.decode()
        self.assertEqual({
            int(pk): re.search(r'class="insignia[^"]*">(.*?)</span>', tarjeta)[1]
            for pk, tarjeta in re.findall(
                r'<a class="tarjeta-elegir" href="/disponibilidad/\?empresa=(\d+)">(.*?)</a>', html, re.S
            )
        }, esperados)

    def test_las_tarjetas_no_consultan_por_cada_empresa(self):
        self.caso_1()
        with CaptureQueriesContext(connection) as con_una:
            self.client.get(reverse('disponibilidad'))
        consultas = len(con_una)
        for i in range(3):
            self.renombrar(f'Otra {i}')
            self.caso_1()
        with self.assertNumQueries(consultas):
            self.client.get(reverse('disponibilidad'))

    # Filas y barras

    def test_la_barra_sigue_lo_guardado(self):
        self.caso_1()
        self.assertEqual(self.filas(self.ver()), [('Sin dato', None)] * 3)
        self.disponibilidad({6: 1240, 7: 330, 8: 0})
        self.assertEqual(self.filas(self.ver()), [
            ('Alcanza', ('100.00', False)),
            ('Faltan 990', ('25.00', True)),
            ('Faltan 1 400', (None, True)),
        ])
        # Falta muy poco: queda la parte amarilla, y los estilos le dan un ancho mínimo.
        self.disponibilidad({8: 1399})
        self.assertEqual(self.filas(self.ver())[2], ('Falta 1', ('99.93', True)))

    def test_un_periodo_proyectado_en_cero_alcanza(self):
        self.crear({'General': [0] * 5})
        self.proyectar(2)
        self.disponibilidad({6: 0})
        self.assertEqual(self.filas(self.ver()), [('Alcanza', ('100.00', False)), ('Sin dato', None)])

    def test_uno_tres_y_doce_periodos(self):
        for horizonte in (1, 3, 12):
            with self.subTest(horizonte=horizonte):
                self.caso_1(horizonte)
                self.assertEqual(len(self.filas(self.ver())), horizonte)
                self.renombrar(f'Con {horizonte}')

    def test_las_palabras_siguen_el_tipo_de_periodo(self):
        self.caso_1()
        self.empresa.unidad_medida = 'pares'
        for tipo, uno, ese in (
            (TipoPeriodo.SEMANAL, 'semana', 'esa'), (TipoPeriodo.TRIMESTRAL, 'trimestre', 'ese'),
            (TipoPeriodo.ANUAL, 'año', 'ese'),
        ):
            with self.subTest(tipo=tipo):
                self.empresa.tipo_periodo = tipo
                self.empresa.save()
                respuesta = self.ver()
                self.assertContains(respuesta, f'Cuánto puedes ofrecer en cada {uno} que proyectaste.')
                self.assertContains(
                    respuesta, f'En pares, por {uno}. Si dejas una casilla vacía, {ese} {uno} no se compara;'
                )
                self.assertContains(respuesta, f'role="columnheader">{uno.capitalize()}</th>')
                self.assertNotRegex(respuesta.content.decode(), r'\bmes(es)?\b(?!-)')

    def test_los_nombres_se_escapan(self):
        self.caso_1()
        self.renombrar('<b>Uno</b>')
        DetalleProyeccion.objects.filter(numero_periodo=6).update(etiqueta='<i>Feria</i>')
        respuesta = self.ver()
        self.assertNotContains(respuesta, '<b>Uno')
        self.assertContains(respuesta, '&lt;i&gt;Feria&lt;/i&gt;</label>', count=1)

    # Avisos, errores y cambios sin guardar

    def test_aviso_de_recalculo(self):
        self.caso_1()
        titulo = 'La proyección está pendiente de recalcular.'
        self.assertNotContains(self.ver(), titulo)
        Presupuesto.objects.filter(pk=self.presupuesto.pk).update(pendiente_recalculo=True)
        respuesta = self.ver()
        self.assertContains(respuesta, titulo, count=1)
        self.assertContains(respuesta, f'href="{self.url_de("proyeccion_unidades")}">Ir a proyectar otra vez</a>', count=1)

    def test_los_avisos_de_cambios_salen_ocultos(self):
        self.caso_1()
        self.disponibilidad({6: 1300, 7: 0})
        respuesta = self.ver()
        # Con "enteros", vacío y 0 son distintos, y "1 200" es igual a "1200".
        self.assertContains(respuesta, 'data-cambios="enteros"', count=1)
        self.assertContains(respuesta, 'data-sin-guardar hidden>Tienes cambios sin guardar.', count=2)
        # Lo guardado va como se escribe: un 0 no es una casilla vacía.
        for numero, valor in ((6, '1300'), (7, '0'), (8, '')):
            with self.subTest(numero=numero):
                self.assertIn(f' data-guardado="{valor}"', self.casilla(respuesta, numero))

    def test_un_error_conserva_lo_escrito_y_el_resultado_guardado(self):
        self.caso_1()
        self.disponibilidad({6: 1300, 7: 1300})
        for texto, mensaje in (
            ('1.200', 'Escribe un número entero, sin puntos ni comas, por ejemplo 120.'),
            ('abc', 'Escribe un número entero, sin puntos ni comas, por ejemplo 120.'),
            ('-5', 'La disponibilidad no puede ser negativa.'),
        ):
            with self.subTest(texto=texto):
                respuesta = self.enviar({6: '1 200', 7: texto, 8: ''})
                self.assertContains(respuesta, f'id="id_disponibilidad_7_error">{mensaje}</small>', count=1)
                self.assertContains(respuesta, 'class="error-campo"', count=1)
                self.assertIn(' value="1 200"', self.casilla(respuesta, 6))
                casilla = self.casilla(respuesta, 7)
                for atributo in (f' value="{texto}"', ' data-guardado="1300"', ' autofocus', ' aria-invalid="true"'):
                    self.assertIn(atributo, casilla)
                self.assertNotIn(' autofocus', self.casilla(respuesta, 6))
                self.assertEqual(
                    [resultado for resultado, _ in self.filas(respuesta)], ['Alcanza', 'Faltan 20', 'Sin dato']
                )
                self.assertEqual(servicios.obtener_disponibilidad(self.presupuesto), {6: 1300, 7: 1300})


class DisponibilidadAlertasTests(DatosPresupuesto, TestCase):
    """HU-28 (TI-28.2): lo que falta en cada periodo, en "Disponibilidad" y en "Resumen"."""

    ALERTA = 'La disponibilidad no alcanza para lo proyectado.'

    def ver(self, pantalla):
        respuesta = self.client.get(self.url_de(pantalla))
        self.assertEqual(respuesta.status_code, 200)
        return respuesta

    def alerta(self, pantalla):
        """Lo que dice la alerta después de su título, sin el botón; '' si no hay alerta."""
        html = self.ver(pantalla).content.decode()
        self.assertLessEqual(html.count(self.ALERTA), 1)
        texto = html.partition(self.ALERTA)[2].partition('</div>')[0].partition('<a ')[0]
        return ' '.join(re.sub(r'<[^>]+>', '', texto).split())

    def comprobar(self, resultados, alerta):
        """El resultado de cada periodo y la alerta, que es la misma en las dos pantallas."""
        filas = self.tabla(self.ver('disponibilidad'), '>¿Cuánto puedes ofrecer?')[1:]
        self.assertEqual([fila[-1] for fila in filas], resultados)
        for pantalla in ('disponibilidad', 'resumen'):
            with self.subTest(pantalla=pantalla):
                self.assertEqual(self.alerta(pantalla), alerta)

    def test_cp_13_caso_1(self):
        self.caso_1()
        self.disponibilidad({6: 1300, 7: 1300, 8: 1300})
        self.comprobar(
            ['Alcanza', 'Faltan 20', 'Faltan 100'],
            'M7: faltan 20. M8: faltan 100. Cantidades en unidades.',
        )

    def test_cp_13_caso_2(self):
        self.caso_2()
        self.disponibilidad({7: 320, 8: 320, 9: 320, 10: 320})
        self.comprobar(
            ['Alcanza', 'Alcanza', 'Faltan 5', 'Faltan 19'],
            'M9: faltan 5. M10: faltan 19. Cantidades en unidades.',
        )

    def test_1400_proyectadas_y_1200_disponibles(self):
        """Criterio 2: la diferencia es 200."""
        self.caso_1()
        self.disponibilidad({8: 1200})
        self.comprobar(['Sin dato', 'Sin dato', 'Faltan 200'], 'M8: faltan 200. Cantidades en unidades.')

    def test_falta_una_y_faltan_miles(self):
        self.caso_1()
        self.disponibilidad({6: 1239, 7: 0})
        self.comprobar(
            ['Falta 1', 'Faltan 1 320', 'Sin dato'],
            'M6: falta 1. M7: faltan 1 320. Cantidades en unidades.',
        )

    def test_sin_alerta_si_alcanza_o_no_hay_dato(self):
        self.caso_1()
        self.comprobar(['Sin dato'] * 3, '')
        self.disponibilidad({6: 1240, 7: 5000})
        self.comprobar(['Alcanza', 'Alcanza', 'Sin dato'], '')

    def test_en_el_resumen_lleva_a_la_pantalla(self):
        self.caso_1()
        self.disponibilidad({8: 1200})
        boton = f'boton-pequeno" href="{self.url_de("disponibilidad")}"'
        self.assertContains(self.ver('resumen'), boton, count=1)
        self.assertNotContains(self.ver('disponibilidad'), boton)

    def test_sale_aunque_falte_un_precio(self):
        self.caso_1()
        self.precios({'Niños': None})
        self.disponibilidad({8: 1200})
        self.comprobar(['Sin dato', 'Sin dato', 'Faltan 200'], 'M8: faltan 200. Cantidades en unidades.')
        self.assertContains(self.ver('resumen'), 'Falta el precio de Niños.', count=1)

    def test_sale_aunque_no_se_pueda_repartir(self):
        self.crear({n: [3 if i == j else 0 for j in range(5)] for i, n in enumerate('ABCDE')})
        self.proyectar(1)
        self.disponibilidad({6: 1})
        self.comprobar(['Faltan 2'], 'M6: faltan 2. Cantidades en unidades.')

    def test_no_cambia_las_unidades_ni_los_montos(self):
        """Criterio 3 y PA-28.3: solo cambian las alertas, y se conservan al proyectar otra vez."""
        self.caso_1()
        montos = self.tabla(self.ver('resumen'))
        self.assertEqual([fila[1] for fila in montos[1:]], ['1 240', '1 320', '1 400', '3 960'])
        self.disponibilidad({6: 500, 7: 500, 8: 500})
        for momento in ('al registrar', 'al proyectar otra vez'):
            with self.subTest(momento=momento):
                self.assertEqual(self.tabla(self.ver('resumen')), montos)
                self.comprobar(
                    ['Faltan 740', 'Faltan 820', 'Faltan 900'],
                    'M6: faltan 740. M7: faltan 820. M8: faltan 900. Cantidades en unidades.',
                )
            self.proyectar()


class AvisoRecalculoTests(DatosPresupuesto, TestCase):
    """HU-31 (TI-31.2): el aviso en el historial, "Proyección de unidades" y "Resumen"."""

    TITULO = 'La proyección está pendiente de recalcular.'
    CAMBIO = 'El historial, las categorías o los productos cambiaron después de guardarla.'
    RESULTADO = 'El presupuesto muestra el último resultado guardado hasta que'
    # Donde empieza lo que se ve de la proyección guardada, debajo de los avisos.
    # En "Resumen", la tabla: el gráfico de antes lleva las ventas de hoy, y lo comprueba ResumenDisenoTests.
    INICIO = {'proyeccion_unidades': LISTA, 'resumen': 'id="titulo-tabla"'}

    # Acciones, con los formularios de la web

    def url_historial(self):
        return reverse('historial_lista', args=[self.empresa.pk])

    def ver(self, pantalla):
        url = self.url_historial() if pantalla == 'historial' else self.url_de(pantalla)
        respuesta = self.client.get(url)
        self.assertEqual(respuesta.status_code, 200)
        return respuesta

    def editar(self, numero, unidades, etiqueta):
        """Edita un periodo; las unidades van en el orden de las líneas."""
        casillas = {
            f'unidades_{categoria}_{producto or 0}': valor
            for (categoria, producto), valor in zip(self.claves.values(), unidades)
        }
        respuesta = self.client.post(
            reverse('historial_periodo_editar', args=[self.empresa.pk, numero]),
            {'etiqueta': etiqueta, **casillas},
        )
        self.assertRedirects(respuesta, self.url_historial())

    def caso_1_pendiente(self):
        """El Caso 1 ya proyectado, con mayo de 1 170 a 1 200."""
        self.caso_1()
        self.editar(5, [540, 420, 240], 'M5')

    # Lectura de las pantallas

    def aviso(self, respuesta):
        """Lo que dice el aviso después de su título, con su botón; '' si no sale."""
        html = respuesta.content.decode()
        self.assertLessEqual(html.count(self.TITULO), 1)
        texto = html.partition(self.TITULO)[2].partition('</div>')[0]
        return ' '.join(re.sub(r'<[^>]+>', '', texto).split())

    def comprobar_aviso(self, sale):
        """Sale, o no, en las tres pantallas."""
        for pantalla in ('historial', 'proyeccion_unidades', 'resumen'):
            with self.subTest(pantalla=pantalla):
                self.assertEqual(bool(self.aviso(self.ver(pantalla))), sale)

    def comprobar_orden(self, respuesta, *textos):
        """Los textos salen una sola vez y en ese orden."""
        html = respuesta.content.decode()
        self.assertEqual([html.count(texto) for texto in textos], [1] * len(textos))
        self.assertEqual(sorted(textos, key=html.index), list(textos))

    def resultado(self, pantalla):
        """Todo lo que se ve de la proyección guardada: unidades, montos y ecuación."""
        _, inicio, resto = self.ver(pantalla).content.decode().partition(self.INICIO[pantalla])
        self.assertTrue(inicio)
        # Sin el gráfico, que va antes de la lista, ni sus valores: sus ventas reales son las de hoy,
        # y lo comprueba GraficoTendenciaTests.
        resto = re.sub(r'<details.*?</details>', '', resto, flags=re.S)
        return re.sub(r'<input[^>]*csrfmiddlewaretoken[^>]*>', '', resto)

    def unidades(self, respuesta):
        """Las unidades de cada periodo y su total, en "Proyección"."""
        return [valor for _, valor in leer_lista(respuesta)]

    # Criterios 1 y 2

    def test_cp_27(self):
        self.caso_1()
        self.comprobar_aviso(False)
        antes = {pantalla: self.resultado(pantalla) for pantalla in self.INICIO}
        fecha = self.presupuesto.proyecciones.get().fecha_calculo
        self.editar(5, [540, 420, 240], 'M5')
        self.comprobar_aviso(True)
        # Se ve el último resultado, sin ningún cambio; abrir las pantallas no recalcula.
        self.assertEqual(
            self.unidades(self.ver('proyeccion_unidades')), ['1 240', '1 320', '1 400', '3 960']
        )
        for pantalla, resultado in antes.items():
            with self.subTest(pantalla=pantalla):
                self.assertEqual(self.resultado(pantalla), resultado)
        self.assertEqual(self.presupuesto.proyecciones.get().fecha_calculo, fecha)
        # "Proyectar y guardar" es la confirmación.
        self.proyectar()
        self.comprobar_aviso(False)
        self.assertEqual(
            self.unidades(self.ver('proyeccion_unidades')), ['1 264', '1 350', '1 436', '4 050']
        )
        self.assertContains(self.ver('resumen'), 'Y = 748,0000 + 86,0000X')

    def test_sale_con_cada_cambio(self):
        self.crear({'Bebidas / Jugo': [10, 20, 30, 40, 50]})
        ((categoria, producto),) = self.claves.values()
        cambios = [
            ('historial_periodo_nuevo', self.empresa.pk,
             {'etiqueta': 'M6', f'unidades_{categoria}_{producto}': 60}),
            ('historial_eliminar_ultimo', self.empresa.pk, {}),
            ('producto_crear', categoria, {f'producto-{categoria}-nombre': 'Agua'}),
            ('categoria_crear', self.empresa.pk, {'nombre': 'Snacks'}),
        ]
        for nombre, pk, datos in cambios:
            with self.subTest(cambio=nombre):
                self.proyectar()
                self.comprobar_aviso(False)
                respuesta = self.client.post(reverse(nombre, args=[pk]), datos)
                self.assertEqual(respuesta.status_code, 302)
                self.comprobar_aviso(True)

    def test_no_sale_si_no_hay_nada_que_recalcular(self):
        self.crear({'General': [10, 20, 30, 40, 50]})
        self.editar(5, [55], 'M5')
        self.comprobar_aviso(False)  # Todavía no hay una proyección.
        self.proyectar()
        self.editar(5, [55], 'Mayo')
        self.comprobar_aviso(False)  # Solo cambió la etiqueta.

    def test_que_dice_y_a_donde_lleva(self):
        self.caso_1_pendiente()
        boton = f'href="{self.url_de("proyeccion_unidades")}">Ir a proyectar otra vez</a>'
        for pantalla in ('historial', 'resumen'):
            with self.subTest(pantalla=pantalla):
                respuesta = self.ver(pantalla)
                self.assertEqual(
                    self.aviso(respuesta),
                    f'{self.CAMBIO} {self.RESULTADO} proyectes otra vez. Ir a proyectar otra vez',
                )
                self.assertContains(respuesta, boton, count=1)
        respuesta = self.ver('proyeccion_unidades')
        self.assertEqual(
            self.aviso(respuesta), f'{self.CAMBIO} {self.RESULTADO} presiones "Proyectar y guardar".'
        )
        self.comprobar_orden(
            respuesta, self.TITULO, 'Proyectar y guardar</button>', LISTA
        )

    def test_guardar_otros_datos_no_lo_quita(self):
        self.caso_1_pendiente()
        partes = dict(zip(self.claves.values(), map(Decimal, ('0.50', '0.30', '0.20'))))
        guardar = {
            'precio': lambda: self.precios({'Damas': '40', 'Caballeros': '45', 'Niños': '28'}),
            'descuento': lambda: self.descuentos({('Damas', 6): '10'}),
            'contado': lambda: self.contado('50'),
            'participacion': lambda: servicios.guardar_participacion_manual(self.presupuesto, partes),
            'disponibilidad': lambda: self.disponibilidad({6: 1200}),
        }
        for dato, accion in guardar.items():
            with self.subTest(dato=dato):
                accion()
                self.comprobar_aviso(True)
                self.assertEqual(
                    self.unidades(self.ver('proyeccion_unidades')), ['1 240', '1 320', '1 400', '3 960']
                )

    # Criterio 3: el último resultado se conserva

    def test_con_cuatro_periodos_se_ve_el_ultimo_resultado(self):
        self.caso_1()
        antes = self.resultado('proyeccion_unidades')
        self.client.post(reverse('historial_eliminar_ultimo', args=[self.empresa.pk]))
        self.comprobar_aviso(True)
        self.comprobar_orden(self.ver('historial'), 'Falta 1 periodo para', self.TITULO, '<table')
        url = self.url_de('proyeccion_unidades')
        respuestas = {
            'al abrir': self.client.get(url),
            'desde una página abierta antes': self.client.post(url, {'horizonte': 5}),
        }
        for momento, respuesta in respuestas.items():
            with self.subTest(momento=momento):
                self.comprobar_orden(
                    respuesta, 'No se puede proyectar.', 'hay 4.', self.TITULO,
                    LISTA,
                )
                self.assertEqual(
                    self.aviso(respuesta),
                    f'{self.CAMBIO} {self.RESULTADO} completes el historial y proyectes otra vez. '
                    'Ir al historial',
                )
                self.assertContains(
                    respuesta, f'href="{self.url_historial()}">Ir al historial</a>', count=1
                )
                # Sin el formulario ni la frase que nombra su botón.
                self.assertNotContains(respuesta, 'name="horizonte"')
                self.assertNotContains(respuesta, 'Proyectar y guardar')
                self.assertEqual(self.unidades(respuesta), ['1 240', '1 320', '1 400', '3 960'])
        self.assertEqual(self.resultado('proyeccion_unidades'), antes)
        self.presupuesto.refresh_from_db()
        self.assertEqual(self.presupuesto.horizonte, 3)

    def test_con_negativos_sigue_guardada_la_anterior(self):
        """CP-05, con una proyección ya guardada de un periodo, que da 0."""
        self.crear({'General': [500, 400, 300, 200, 100]})
        self.proyectar(1)
        url = self.url_de('proyeccion_unidades')
        # Si el historial no cambió, los negativos no sacan el aviso.
        respuesta = self.client.post(url, {'horizonte': 3})
        self.assertEqual(self.aviso(respuesta), '')
        self.assertContains(respuesta, 'Sigue guardada la proyección anterior.', count=1)
        self.editar(5, [90], 'M5')
        respuesta = self.client.post(url, {'horizonte': 3})
        self.comprobar_orden(
            respuesta, 'La proyección tiene valores negativos y no se guardó.', self.TITULO,
            '>Proyección calculada, sin guardar</h2>',
        )
        self.assertEqual(
            self.aviso(respuesta),
            f'{self.CAMBIO} Estos valores no se guardaron: sigue guardada la proyección anterior.',
        )
        # Lo dice el aviso de pendiente: el de negativos no lo repite.
        self.assertNotContains(respuesta, 'Sigue guardada la proyección anterior.')
        self.assertEqual(self.unidades(respuesta), ['−8', '−110', '−212', '−330'])
        self.assertEqual(self.unidades(self.ver('proyeccion_unidades')), ['0', '0'])
        self.comprobar_aviso(True)

    # Junto a otros mensajes

    def test_con_un_horizonte_no_valido(self):
        self.caso_1_pendiente()
        respuesta = self.client.post(self.url_de('proyeccion_unidades'), {'horizonte': 0})
        # Desde F-A21 se sigue viendo el último resultado.
        self.comprobar_orden(
            respuesta, self.TITULO, 'Escribe un número entero de 1 a 12.', LISTA
        )
        self.assertIn('hasta que presiones "Proyectar y guardar".', self.aviso(respuesta))
        self.assertEqual(self.unidades(respuesta), ['1 240', '1 320', '1 400', '3 960'])

    def test_en_el_resumen_sale_antes_que_los_otros_avisos(self):
        self.caso_1_pendiente()
        self.contado(None)
        self.disponibilidad({8: 1200})
        self.comprobar_orden(
            self.ver('resumen'), self.TITULO, 'Falta registrar el porcentaje de contado.',
            'La disponibilidad no alcanza para lo proyectado.', 'Ecuación de la recta',
        )


class CompararReferenciaTests(DatosPresupuesto, TestCase):
    """HU-34 (TI-34.2): "Comparar con otros valores", en "Proyección de unidades"."""

    TITULO = '<h2 id="titulo-comparar">Comparar con otros valores</h2>'
    USA_COMA = 'Usa coma para los decimales, por ejemplo 80,5.'
    ES_UN_NUMERO = 'Escribe un número, por ejemplo 80,5.'
    LOS_DOS = 'Escribe los dos valores, o deja los dos vacíos.'
    PARA_COMPARAR = 'Escribe los dos valores para comparar.'
    SIN_TABLA = (
        'Escribe los dos valores y presiona "Comparar" para ver la diferencia de cada mes.'
    )
    PARA_QUITAR = 'Para quitar la comparación, vacía las dos casillas y presiona "Comparar".'

    # Acciones

    def url(self):
        return self.url_de('proyeccion_unidades')

    def enviar(self, a, b, follow=True, **otros):
        """Pulsa "Comparar" en la sección."""
        datos = {'accion': 'guardar_referencia', 'a_referencia': a, 'b_referencia': b, **otros}
        return self.client.post(self.url(), datos, follow=follow)

    def guardados(self):
        return Presupuesto.objects.values_list('a_referencia', 'b_referencia').get(
            pk=self.presupuesto.pk
        )

    def referencia(self, a, b):
        """Deja los valores ya guardados, sin pasar por la pantalla."""
        Presupuesto.objects.filter(pk=self.presupuesto.pk).update(
            a_referencia=a and Decimal(a), b_referencia=b and Decimal(b)
        )

    def eliminar_ultimo(self):
        self.client.post(reverse('historial_eliminar_ultimo', args=[self.empresa.pk]))

    # Lectura de la pantalla

    def seccion(self, respuesta=None):
        """El HTML de la sección; '' si no sale."""
        html = (respuesta or self.client.get(self.url())).content.decode()
        self.assertLessEqual(html.count('<section id="comparar"'), 1)
        return html.partition('<section id="comparar"')[2].partition('</section>')[0]

    def filas(self, respuesta=None):
        """La comparación de cada periodo, sin los títulos; [] si no sale."""
        tabla = self.seccion(respuesta).partition('tabla-historial')[2]
        cuerpo = tabla.partition('<tbody>')[2].partition('</table>')[0]
        return [
            [' '.join(re.sub(r'<[^>]+>', '', celda).split())
             for celda in re.findall(r'<t[hd][^>]*>(.*?)</t[hd]>', fila, re.S)]
            for fila in re.findall(r'<tr>(.*?)</tr>', cuerpo, re.S)
        ]

    def casilla(self, campo, respuesta=None):
        """La etiqueta <input> de una de las dos casillas."""
        [casilla] = re.findall(rf'<input[^>]*name="{campo}"[^>]*>', self.seccion(respuesta))
        return casilla

    def valores_oficiales(self, respuesta=None):
        """La fila "Oficial" de a y b, encima de las casillas."""
        fila = self.seccion(respuesta).partition('<th scope="row">Oficial</th>')[2]
        return re.findall(r'<td>(.*?)</td>', fila.partition('</tr>')[0])

    def errores(self, respuesta):
        """Los errores de las casillas: [(id, texto)], en orden."""
        return re.findall(
            r'<small class="error-campo" id="([^"]+)">(.*?)</small>', self.seccion(respuesta)
        )

    def oficial(self, respuesta):
        """Las unidades de la proyección oficial, con su total."""
        return [valor for _, valor in leer_lista(respuesta)]

    # Lo que no puede cambiar

    def test_guardar_no_proyecta_ni_cambia_el_horizonte(self):
        self.caso_1()

        def oficial():
            presupuesto = Presupuesto.objects.get(pk=self.presupuesto.pk)
            return (
                presupuesto.horizonte,
                list(Proyeccion.objects.values()),
                list(DetalleProyeccion.objects.order_by('id').values()),
            )

        antes = oficial()
        for a, b in (('766', '80'), ('', '')):
            with self.subTest(a=a, b=b):
                self.enviar(a, b, horizonte='7')
                self.assertEqual(oficial(), antes)
                self.assertEqual(antes[0], 3)

    def test_funciona_con_cuatro_periodos(self):
        self.caso_1()
        self.eliminar_ultimo()
        respuesta = self.client.get(self.url())
        self.assertContains(respuesta, 'No se puede proyectar.')
        self.assertIn('name="a_referencia"', self.seccion(respuesta))
        respuesta = self.enviar('766', '80')
        self.assertEqual(self.guardados(), (Decimal('766'), Decimal('80')))
        self.assertEqual(self.filas(respuesta)[-1], ['Total', '3 960', '3 978', '+18'])
        # Un error también se ve ahí.
        respuesta = self.enviar('1.000', '80')
        self.assertIn(self.USA_COMA, self.seccion(respuesta))

    def test_con_un_error_sigue_a_la_vista_lo_escrito_y_lo_oficial(self):
        self.caso_1()
        self.referencia('700', '90')
        respuesta = self.enviar('76.5', '−81', horizonte='99')
        self.assertEqual(respuesta.status_code, 200)
        self.assertEqual(self.guardados(), (Decimal('700'), Decimal('90')))
        self.assertEqual(self.oficial(respuesta), ['1 240', '1 320', '1 400', '3 960'])
        casilla_a = self.casilla('a_referencia', respuesta)
        self.assertIn('value="76.5"', casilla_a)
        self.assertIn(' autofocus', casilla_a)
        self.assertIn('aria-invalid="true"', casilla_a)
        casilla_b = self.casilla('b_referencia', respuesta)
        self.assertIn('value="−81"', casilla_b)
        self.assertNotIn(' autofocus', casilla_b)
        self.assertEqual(self.seccion(respuesta).count(self.USA_COMA), 1)
        # El formulario del horizonte sale como al abrir la pantalla.
        self.assertContains(respuesta, 'name="horizonte" value="3"')
        self.assertNotContains(respuesta, 'Escribe un número entero')
        self.assertNotContains(respuesta, 'Comparación actualizada.')
        # La tabla sigue con lo que está guardado: 700 + 90 x 6 = 1240.
        self.assertEqual(self.filas(respuesta)[0], ['M6', '1 240', '1 240', '0'])

    def test_sin_proyeccion_vigente_un_envio_no_guarda_nada(self):
        self.crear({'General': [850, 920, 980, 1080, 1170]})
        self.assertEqual(self.seccion(), '')
        for a, b in (('766', '80'), ('1.000', '')):
            with self.subTest(a=a, b=b):
                respuesta = self.enviar(a, b, horizonte='3')
                self.assertEqual(self.seccion(respuesta), '')
                self.assertContains(respuesta, 'Primero proyecta')
                self.assertEqual(self.guardados(), (None, None))
                self.assertFalse(Proyeccion.objects.exists())

    def test_el_resumen_no_cambia_y_la_recta_muestra_los_valores(self):
        self.caso_1()

        def resumen():
            # Sin el código de seguridad de los formularios, que cambia en cada visita.
            html = self.client.get(self.url_de('resumen')).content.decode()
            return re.sub(r'(name="csrfmiddlewaretoken" value=)"\w+"', r'\1', html)

        antes = resumen()
        self.enviar('766', '80')
        self.assertEqual(resumen(), antes)
        recta = self.client.get(self.url_de('proyeccion'))
        for texto in ('Valor de referencia', 'a = 766,0000', 'b = 80,0000', '760,0000'):
            self.assertContains(recta, texto)

    def test_con_la_proyeccion_pendiente_de_recalcular(self):
        self.caso_1()
        servicios.agregar_periodo(
            self.presupuesto, 'M6', dict.fromkeys(self.claves.values(), 500)
        )
        for respuesta in (self.enviar('766', '80'), self.client.get(self.url())):
            self.assertContains(respuesta, 'La proyección está pendiente de recalcular.')
            self.assertEqual(self.filas(respuesta)[0], ['M6', '1 240', '1 246', '+6'])

    # La sección

    def test_cp_23(self):
        self.caso_1()
        respuesta = self.enviar('766', '80')
        self.assertRedirects(respuesta, f'{self.url()}#comparar')
        self.assertEqual(self.filas(respuesta), [
            ['M6', '1 240', '1 246', '+6'],
            ['M7', '1 320', '1 326', '+6'],
            ['M8', '1 400', '1 406', '+6'],
            ['Total', '3 960', '3 978', '+18'],
        ])
        self.assertEqual(self.oficial(respuesta), ['1 240', '1 320', '1 400', '3 960'])
        self.assertNotIn('salen negativos', self.seccion(respuesta))

    def test_lugar_y_textos(self):
        self.caso_1()
        self.enviar('766', '80')
        respuesta = self.client.get(self.url())
        html = respuesta.content.decode()
        orden = [
            'Tendencia de las ventas</h2>', 'Por categoría y producto</h2>', self.TITULO,
            'Es solo para comparar. No cambia la proyección oficial ni el presupuesto.',
            '<th scope="col">Valor de a</th>', '<th scope="col">Valor de b</th>',
            '<th scope="row">Oficial</th>', '<td>760,0000</td>', '<td>80,0000</td>',
            '<th scope="row">Tus valores</th>', 'aria-label="Tu valor de a"',
            'aria-label="Tu valor de b"', '>Comparar</button>', self.PARA_QUITAR,
            'Mes</th>', 'class="celda-numero">Oficial</th>', 'Con tus valores</th>',
            'Diferencia</th>', '</main>',
        ]
        seccion = self.seccion(respuesta)
        for texto in orden[2:-1]:
            with self.subTest(texto=texto):
                self.assertEqual(seccion.count(texto), 1)
        lugares = [html.index(orden[0])]
        for texto in orden[1:]:
            lugares.append(html.index(texto, lugares[-1]))
        self.assertEqual(lugares, sorted(lugares))
        self.assertEqual(seccion.count('<button'), 1)
        self.assertNotIn('<a ', seccion)
        self.assertNotIn('Guardar', seccion)

    def test_el_valor_oficial_es_el_guardado(self):
        self.caso_2()
        # El historial cambia: la recta de hoy ya no es la de la proyección.
        periodo = self.presupuesto.periodos_historicos.get(numero=6)
        servicios.editar_periodo(periodo, 'M6', dict.fromkeys(self.claves.values(), 0))
        self.assertEqual(self.valores_oficiales(), ['195,4667', '14,3429'])

    def test_oficial_negativo_lleva_el_signo_menos(self):
        self.crear({'General': [500, 490, 480, 470, 460]})
        self.proyectar(1)
        self.assertEqual(self.valores_oficiales(), ['510,0000', '−10,0000'])

    # Quitar y completar

    def test_vaciar_las_dos_quita_los_valores(self):
        self.caso_1()
        self.enviar('766', '80')
        respuesta = self.enviar('', '  ')
        self.assertEqual(self.guardados(), (None, None))
        self.assertEqual(self.filas(respuesta), [])
        self.assertNotIn('value=', self.casilla('a_referencia', respuesta))

    def test_con_una_sola_el_error_va_en_la_vacia(self):
        self.caso_1()
        self.referencia('700', '90')
        for a, b, vacia, llena in (
            ('766', '', 'b_referencia', 'a_referencia'),
            ('', '0', 'a_referencia', 'b_referencia'),
        ):
            with self.subTest(vacia=vacia):
                respuesta = self.enviar(a, b)
                self.assertEqual(self.seccion(respuesta).count(self.LOS_DOS), 1)
                self.assertIn('aria-invalid="true"', self.casilla(vacia, respuesta))
                self.assertNotIn('aria-invalid', self.casilla(llena, respuesta))
                self.assertEqual(self.guardados(), (Decimal('700'), Decimal('90')))

    def test_un_solo_valor_del_admin(self):
        self.caso_1()
        self.referencia('766.12345678', None)
        self.assertIn('value="766,12345678"', self.casilla('a_referencia'))
        self.assertNotIn('value=', self.casilla('b_referencia'))
        self.assertEqual(self.filas(), [])

    def test_vacias_sin_nada_guardado_da_un_error(self):
        """No hay nada que quitar: no dice "Comparación quitada."."""
        self.caso_1()
        respuesta = self.enviar('', ' ')
        self.assertEqual(respuesta.redirect_chain, [])
        self.assertEqual(self.errores(respuesta), [('comparar-error', self.PARA_COMPARAR)])
        self.assertNotContains(respuesta, 'Comparación quitada.')
        for campo, con_cursor in (('a_referencia', True), ('b_referencia', False)):
            with self.subTest(campo=campo):
                casilla = self.casilla(campo, respuesta)
                self.assertIn('aria-invalid="true"', casilla)
                self.assertIn('aria-describedby="comparar-error"', casilla)
                self.assertEqual(' autofocus' in casilla, con_cursor)
        self.assertNotContains(self.client.get(self.url()), 'Comparación quitada.')

    def test_el_formulario_lleva_su_direccion_sin_el_ancla(self):
        """Sin ella, el envío conserva #comparar y el navegador no pone el cursor en el error."""
        self.caso_1()
        for nombre, respuesta in (
            ('al abrir', self.client.get(self.url())),
            ('después de comparar', self.enviar('766', '80')),
            ('con un error', self.enviar('1.000', '80')),
        ):
            with self.subTest(nombre):
                self.assertIn(
                    f'<form method="post" action="{self.url()}" novalidate>', self.seccion(respuesta)
                )

    def test_quita_un_solo_valor_que_dejo_el_admin(self):
        self.caso_1()
        for a, b in (('766', None), (None, '0')):
            with self.subTest(a=a, b=b):
                self.referencia(a, b)
                respuesta = self.enviar('', '')
                self.assertContains(respuesta, 'Comparación quitada.', count=1)
                self.assertEqual(self.errores(respuesta), [])
                self.assertEqual(self.guardados(), (None, None))

    def test_ayudas_segun_lo_guardado(self):
        """Una dice cómo quitar; la otra ocupa el lugar de la tabla."""
        self.caso_1()
        for a, b, quitar, sin_tabla in (
            (None, None, 0, 1), ('766', None, 1, 1), (None, '0', 1, 1),
            ('766', '80', 1, 0), ('0', '0', 1, 0),
        ):
            with self.subTest(a=a, b=b):
                self.referencia(a, b)
                seccion = self.seccion()
                self.assertEqual(seccion.count(self.PARA_QUITAR), quitar)
                self.assertEqual(seccion.count(self.SIN_TABLA), sin_tabla)
                self.assertEqual(bool(self.filas()), not sin_tabla)
                if quitar:
                    self.assertLess(
                        seccion.index('>Comparar</button>'), seccion.index(self.PARA_QUITAR)
                    )

    def test_los_errores_van_debajo_de_las_casillas_con_su_nombre(self):
        self.caso_1()
        id_a, id_b = 'id_a_referencia_error', 'id_b_referencia_error'
        for a, b, esperado in (
            ('1.000', '80', [(id_a, f'Valor de a: {self.USA_COMA}')]),
            ('766', '', [(id_b, f'Valor de b: {self.LOS_DOS}')]),
            ('1.000', 'abc', [
                (id_a, f'Valor de a: {self.USA_COMA}'), (id_b, f'Valor de b: {self.ES_UN_NUMERO}'),
            ]),
        ):
            with self.subTest(a=a, b=b):
                respuesta = self.enviar(a, b)
                self.assertEqual(self.errores(respuesta), esperado)
                seccion = self.seccion(respuesta)
                # Fuera de la tabla de las casillas, y antes del botón.
                self.assertNotIn('error-campo', seccion.partition('</table>')[0])
                self.assertLess(seccion.index('error-campo'), seccion.index('>Comparar</button>'))
                con_error = [identificador for identificador, _ in esperado]
                for campo, identificador in (('a_referencia', id_a), ('b_referencia', id_b)):
                    casilla = self.casilla(campo, respuesta)
                    enlazada = f'aria-describedby="{identificador}"' in casilla
                    self.assertEqual(enlazada, identificador in con_error)
                    self.assertEqual('aria-invalid="true"' in casilla, identificador in con_error)

    # Mensaje al guardar

    def test_el_mensaje_sale_una_vez_dentro_de_la_seccion(self):
        self.caso_1()
        primera = self.empresa
        for a, b, texto in (
            ('766', '80', 'Comparación actualizada.'), ('', '', 'Comparación quitada.')
        ):
            with self.subTest(texto=texto):
                respuesta = self.enviar(a, b)
                self.assertContains(respuesta, texto, count=1)
                self.assertNotContains(respuesta, 'class="mensajes"')
                seccion = self.seccion(respuesta)
                self.assertLess(seccion.index(texto), seccion.index('name="a_referencia"'))
                self.assertNotContains(self.client.get(self.url()), texto)
        # Si después de guardar se abre otra empresa, ahí no sale.
        self.assertRedirects(
            self.enviar('766', '80', follow=False), f'{self.url()}#comparar',
            fetch_redirect_response=False,
        )
        self.empresa = crear_empresa('Otra empresa', 'unidades', TipoPeriodo.MENSUAL)
        self.assertNotContains(self.client.get(self.url()), 'Comparación actualizada.')
        self.empresa = primera
        self.assertContains(self.client.get(self.url()), 'Comparación actualizada.', count=1)

    # Cómo se escribe

    def test_formas_de_escribir_un_numero(self):
        self.caso_1()
        for a, b, esperado_a, esperado_b, casilla_a, casilla_b in (
            ('80,5', '−20', '80.5', '-20', '80,5', '-20'),
            ('1 000', '-20,25', '1000', '-20.25', '1000', '-20,25'),
            (' 0 ', '0,0001', '0', '0.0001', '0', '0,0001'),
            ('9999999999,9999', '− 1 500', '9999999999.9999', '-1500', '9999999999,9999', '-1500'),
        ):
            with self.subTest(a=a, b=b):
                respuesta = self.enviar(a, b)
                self.assertEqual(self.guardados(), (Decimal(esperado_a), Decimal(esperado_b)))
                self.assertIn(f'value="{casilla_a}"', self.casilla('a_referencia', respuesta))
                self.assertIn(f'value="{casilla_b}"', self.casilla('b_referencia', respuesta))

    def test_rechaza_lo_que_no_es_un_numero_valido(self):
        self.caso_1()
        for valor, mensaje in (
            ('1.000', self.USA_COMA),
            ('766.5', self.USA_COMA),
            ('1.000,5', self.USA_COMA),
            ('abc', self.ES_UN_NUMERO),
            ('1e5', self.ES_UN_NUMERO),
            ('NaN', self.ES_UN_NUMERO),
            ('1,000,5', self.ES_UN_NUMERO),
            ('--5', self.ES_UN_NUMERO),
            ('1,00001', 'El valor admite como máximo 4 decimales.'),
            ('12345678901', 'El número es demasiado grande.'),
        ):
            for campo, envio in (
                ('a_referencia', (valor, '80')), ('b_referencia', ('766', valor))
            ):
                with self.subTest(valor=valor, campo=campo):
                    respuesta = self.enviar(*envio)
                    self.assertEqual(self.seccion(respuesta).count(mensaje), 1)
                    self.assertIn('aria-invalid="true"', self.casilla(campo, respuesta))
                    self.assertEqual(self.guardados(), (None, None))

    # Negativos

    def test_los_negativos_se_ven_con_un_aviso(self):
        self.caso_1()
        respuesta = self.enviar('100', '−20')
        self.assertEqual(self.filas(respuesta), [
            ['M6', '1 240', '−20', '−1 260'],
            ['M7', '1 320', '−40', '−1 360'],
            ['M8', '1 400', '−60', '−1 460'],
            ['Total', '3 960', '−120', '−4 080'],
        ])
        self.assertIn(
            '<strong>Con tus valores salen negativos: M6, M7 y M8.</strong> '
            'Así la proyección no sería válida. La oficial no cambia.',
            ' '.join(self.seccion(respuesta).split()),
        )
        # 0 es válido: 120 - 20 x 6 = 0. Solo se nombran los otros dos.
        self.assertIn('salen negativos: M7 y M8.', self.seccion(self.enviar('120', '-20')))
        self.assertIn('salen negativos: M8.', self.seccion(self.enviar('140', '-20')))


class ListaPorPeriodoTests(DatosPresupuesto, TestCase):
    """F-A21 (TI-00.6), parte 4: el ancho del gráfico y la lista por periodo."""

    def una_linea(self, ventas, horizonte=3, nombres=(), **cambios):
        self.crear({'General': ventas})
        Empresa.objects.filter(pk=self.empresa.pk).update(**cambios)
        for numero, nombre in enumerate(nombres, start=1):
            self.presupuesto.periodos_historicos.filter(numero=numero).update(etiqueta=nombre)
        return self.client.post(
            self.url_de('proyeccion_unidades'), {'horizonte': horizonte}, follow=True
        )

    def leer_dibujo(self, respuesta):
        """(ancho, [(x, número escrito)], x del último punto, nombres del eje)."""
        html = respuesta.content.decode()
        inicio = html.index('<svg class="tendencia-dibujo')
        dibujo = ElementTree.fromstring(html[inicio:html.index('</svg>', inicio) + len('</svg>')])
        textos = list(dibujo.iter('text'))
        return (
            int(dibujo.get('viewBox').split()[2]),
            [(float(e.get('x')), e.text) for e in textos if e.get('class') == 'tendencia-valor'],
            [e.text for e in textos if e.get('class') is None and e.get('text-anchor') == 'middle'],
        )

    def test_ancho_y_lista_segun_los_periodos(self):
        """(historial, proyectados): 600 con tabla al lado, o 900 con filas cortas debajo."""
        casos = {
            (5, 1): 600, (5, 3): 600, (5, 6): 600, (5, 7): 900, (5, 12): 900,
            (24, 1): 900, (24, 3): 900, (24, 7): 900, (24, 12): 900,
            (60, 1): 900, (60, 3): 900, (60, 12): 900,
        }
        for (historial, horizonte), esperado in casos.items():
            with self.subTest(historial=historial, horizonte=horizonte):
                respuesta = self.una_linea([200 + 5 * n for n in range(historial)], horizonte)
                ancho, numeros, _ = self.leer_dibujo(respuesta)
                self.assertEqual(ancho, esperado)
                self.assertContains(respuesta, 'con-lista-al-lado', count=int(ancho == 600))
                self.assertContains(respuesta, '<dl', count=int(ancho == 900))
                self.assertContains(respuesta, 'lista-larga', count=int((historial, horizonte) == (5, 6)))
                # Salen todos los números, o solo el último si no entran ni con 900.
                self.assertIn(len(numeros), (horizonte, 1))
                if historial == 5 or (historial, horizonte) in ((24, 1), (24, 3)):
                    self.assertEqual(len(numeros), horizonte)
                for (x, texto), (siguiente, _) in zip(numeros, numeros[1:]):
                    self.assertGreater(siguiente - x, 7.5 * len(texto))
                lista = leer_lista(respuesta)
                self.assertEqual(len(lista), horizonte + 1)
                self.assertEqual(lista[-2][1], numeros[-1][1])
                self.empresa.delete()

    def test_con_numeros_largos_tambien_usa_el_ancho_grande(self):
        """El mismo historial y los mismos 3 periodos: decide si entran los números."""
        for inicio, esperado in ((100, 600), (1000000, 900)):
            with self.subTest(inicio=inicio):
                respuesta = self.una_linea([inicio + 7 * n for n in range(7)])
                ancho, numeros, _ = self.leer_dibujo(respuesta)
                self.assertEqual((ancho, len(numeros)), (esperado, 3))
                self.empresa.delete()

    def test_lista_al_lado(self):
        respuesta = self.una_linea(
            [10, 20, 30, 40, 50], 3, ['Mayo 2026', 'Junio 2026', 'Julio 2026', 'Agosto 2026', 'Septiembre 2026'],
            unidad_medida='cajas',
        )
        self.assertContains(respuesta, '<h2 id="titulo-periodos">Cajas por mes</h2>', count=1)
        # Los nombres van completos en la lista y abreviados en el dibujo.
        self.assertEqual(leer_lista(respuesta), [
            ('Octubre 2026', '60'), ('Noviembre 2026', '70'), ('Diciembre 2026', '80'), ('Total', '210'),
        ])
        self.assertIn('Sep 2026', self.leer_dibujo(respuesta)[2])
        self.assertContains(respuesta, 'Mientras más lejana es la proyección', count=1)
        # La X solo está en los valores del gráfico.
        self.assertContains(respuesta, '<th scope="col" class="celda-numero">X</th>', count=1)
        self.assertContains(respuesta, 'Ver los valores del gráfico', count=1)

    def test_los_valores_del_grafico_van_en_su_propio_cuadro(self):
        """Fuera del cuadro del gráfico: gráfico, lista y valores, cerrados al entrar."""
        for horizonte in (3, 7):
            with self.subTest(horizonte=horizonte):
                html = self.una_linea([10, 20, 30, 40, 50], horizonte).content.decode()
                orden = ['class="grafico-y-lista', '<svg class="tendencia-dibujo', LISTA,
                         '<details class="cuadro-periodos tendencia-valores">', 'id="comparar"']
                self.assertEqual([html.count(texto) for texto in orden], [1] * len(orden))
                self.assertEqual(sorted(orden, key=html.index), orden)
                grafico = html.partition('<svg class="tendencia-dibujo')[2].partition('</section>')[0]
                self.assertNotIn('<details', grafico)
                # Donde el gráfico dice que están los números.
                self.assertIn('Los números están en los valores del gráfico, más abajo.', grafico)
                self.empresa.delete()

    def test_filas_cortas(self):
        respuesta = self.una_linea(
            [10, 20, 30, 40, 50], 12, ['Enero', 'Febrero', 'Marzo', 'Abril', 'Mayo'],
            tipo_periodo=TipoPeriodo.MENSUAL,
        )
        self.assertEqual(
            leer_lista(respuesta),
            [(nombre, str(60 + 10 * n)) for n, nombre in enumerate(
                ['Jun', 'Jul', 'Ago', 'Sep', 'Oct', 'Nov', 'Dic', 'Ene', 'Feb', 'Mar', 'Abr', 'May']
            )] + [('Total', '1 380')],
        )
        self.assertContains(respuesta, 'Mientras más lejana es la proyección', count=1)

    def test_solo_se_abrevian_los_meses(self):
        casos = {
            'Septiembre 2026': 'Sep 2026', 'Mayo': 'May', 'OCTUBRE': 'OCT', 'enero 2027': 'ene 2027',
            'Sep 2026': 'Sep 2026', 'Periodo 7': 'Periodo 7', 'T7': 'T7', '2026': '2026',
            'Semana 12': 'Semana 12', 'Marzo Norte': 'Marzo Norte', 'Marzo 26': 'Marzo 26', '': '',
        }
        for nombre, corto in casos.items():
            with self.subTest(nombre=nombre):
                self.assertEqual(views._abreviar_mes(nombre), corto)

    def test_titulos_con_otros_tipos_de_periodo(self):
        for tipo, uno in ((TipoPeriodo.SEMANAL, 'semana'), (TipoPeriodo.TRIMESTRAL, 'trimestre'),
                          (TipoPeriodo.ANUAL, 'año')):
            with self.subTest(tipo=tipo):
                respuesta = self.una_linea([10, 20, 30, 40, 50], tipo_periodo=tipo, unidad_medida='kg')
                self.assertContains(respuesta, f'>Kg por {uno}</h2>', count=1)
                self.assertContains(respuesta, f'text-anchor="middle">{uno.capitalize()}</text>', count=1)
                self.empresa.delete()

    def test_con_negativos(self):
        """Una sola frase con los periodos negativos, y la lista con su signo."""
        casos = {
            2: ('Sale negativo: T7. No se reemplaza por 0.', ['0', '−100']),
            4: ('Salen negativos: T7, T8 y T9. No se reemplazan por 0.', ['0', '−100', '−200', '−300']),
            7: ('Salen negativos: T7, T8, T9, T10, T11 y T12. No se reemplazan por 0.',
                ['0', '−100', '−200', '−300', '−400', '−500', '−600']),
        }
        for horizonte, (frase, valores) in casos.items():
            with self.subTest(horizonte=horizonte):
                respuesta = self.una_linea(
                    [500, 400, 300, 200, 100], horizonte, ['T1', 'T2', 'T3', 'T4', 'T5']
                )
                self.assertContains(respuesta, frase, count=1)
                self.assertContains(respuesta, '>Proyección calculada, sin guardar</h2>', count=1)
                self.assertEqual([valor for _, valor in leer_lista(respuesta)[:-1]], valores)
                rojos = re.findall(r'valor-negativo">([^<]+)<', respuesta.content.decode())
                self.assertEqual(rojos, valores[1:] + [leer_lista(respuesta)[-1][1]])
                self.assertContains(respuesta, '<dl', count=int(horizonte > 6))
                self.assertNotContains(respuesta, 'tendencia-dibujo')
                self.assertNotContains(respuesta, 'Ver los valores del gráfico')
                self.empresa.delete()


class PorCategoriaYComparacionTests(DatosPresupuesto, TestCase):
    """F-A21 (TI-00.6), parte 5: la tabla por categoría y producto, y el lugar de la comparación."""

    MESES = ['Abril 2026', 'Mayo 2026', 'Junio 2026', 'Julio 2026', 'Agosto 2026']

    def preparar(self, horizonte=3, con_precio=True, nombres=(), **cambios):
        self.crear({
            'Bebidas / Jugo': [10, 20, 30, 40, 50], 'Bebidas / Agua': [20, 20, 20, 20, 20],
            'Snacks': [5, 5, 5, 5, 5],
        })
        Empresa.objects.filter(pk=self.empresa.pk).update(**cambios)
        for numero, nombre in enumerate(nombres, start=1):
            self.presupuesto.periodos_historicos.filter(numero=numero).update(etiqueta=nombre)
        if con_precio:
            self.precios({'Bebidas / Jugo': '2', 'Bebidas / Agua': '1', 'Snacks': '3'})
        self.proyectar(horizonte)
        return self.ver()

    def ver(self):
        return self.client.get(self.url_de('proyeccion_unidades'))

    def parte(self, respuesta, inicio):
        """El HTML de una de las dos tablas, con su título y su aviso."""
        return respuesta.content.decode().split(f'id="{inicio}"')[1].split('</section>')[0].split(
            'id="por-brutas"')[0]

    def test_botones_y_titulos(self):
        """Los botones llegan ocultos: sin JavaScript se ven las dos tablas, cada una con su título."""
        respuesta = self.preparar()
        self.assertContains(respuesta, 'data-elegir-tabla hidden>', count=1)
        botones = re.findall(
            r'<button type="button" aria-controls="([^"]+)" aria-pressed="([^"]+)">(.*?)</button>',
            respuesta.content.decode(),
        )
        self.assertEqual(
            botones, [('por-unidades', 'true', 'Unidades'), ('por-brutas', 'false', 'Ventas brutas')]
        )
        for inicio, titulo in (('por-unidades', 'Unidades'), ('por-brutas', 'Ventas brutas (USD)')):
            self.assertContains(respuesta, f'<div id="{inicio}">', count=1)
            self.assertIn(f'<h3>{titulo}</h3>', self.parte(respuesta, inicio))
            self.assertIn('<table', self.parte(respuesta, inicio))

    def test_dicen_la_unidad_la_moneda_y_el_tipo_de_periodo(self):
        respuesta = self.preparar(moneda='PEN', unidad_medida='cajas', tipo_periodo=TipoPeriodo.SEMANAL)
        self.assertIn('Cajas de cada semana', self.parte(respuesta, 'por-unidades'))
        brutas = self.parte(respuesta, 'por-brutas')
        self.assertIn('<h3>Ventas brutas (PEN)</h3>', brutas)
        self.assertIn('En PEN: cajas por precio', brutas)
        self.assertNotContains(respuesta, 'USD')
        self.assertContains(respuesta, 'para ver la diferencia de cada semana.', count=1)
        Presupuesto.objects.filter(pk=self.presupuesto.pk).update(a_referencia=1, b_referencia=2)
        comparar = self.ver().content.decode().partition('<section id="comparar"')[2]
        self.assertIn('<th scope="col">Semana</th>', comparar)
        self.assertNotIn('Periodo</th>', comparar)

    def test_categorias_y_productos(self):
        respuesta = self.preparar()
        for inicio in ('por-unidades', 'por-brutas'):
            with self.subTest(tabla=inicio):
                filas = re.findall(
                    r'<tr class="fila-(categoria|producto)">\s*<th scope="row"><span>(.*?)</span></th>',
                    self.parte(respuesta, inicio),
                )
                self.assertEqual(filas, [
                    ('categoria', 'Bebidas'), ('producto', 'Jugo'), ('producto', 'Agua'),
                    ('categoria', 'Snacks'),
                ])

    def test_los_meses_se_abrevian_si_falta_espacio(self):
        """Hasta 6 van los dos nombres y el ancho de la pantalla decide; con más, solo el corto."""
        largo, corto = 'Septiembre 2026', 'Sep 2026'
        doble = f'<span class="mes-largo">{largo}</span><span class="mes-corto">{corto}</span>'
        for horizonte, veces in ((1, 2), (6, 2), (7, 0), (12, 0)):
            with self.subTest(horizonte=horizonte):
                respuesta = self.preparar(horizonte, nombres=self.MESES)
                tablas = self.parte(respuesta, 'por-unidades') + self.parte(respuesta, 'por-brutas')
                self.assertEqual(tablas.count(doble), veces)
                self.assertEqual(tablas.count(f'class="celda-numero">{corto}</th>'), 2 - veces)
                # Desde 4, el nombre corto sale también en una pantalla mediana.
                self.assertEqual(tablas.count('varios-periodos'), 2 if horizonte > 3 else 0)
                self.empresa.delete()
        # Un nombre que no es un mes sale una sola vez.
        self.assertNotContains(self.preparar(3), 'mes-corto')

    def test_ventas_brutas_sin_calcular(self):
        respuesta = self.preparar()
        DetalleProyeccion.objects.filter(proyeccion__presupuesto=self.presupuesto).update(ventas_brutas=None)
        respuesta = self.ver()
        aviso = 'Esta proyección se guardó antes de calcular las ventas brutas.'
        self.assertIn(aviso, self.parte(respuesta, 'por-brutas'))
        self.assertNotIn('<table', self.parte(respuesta, 'por-brutas'))
        self.assertIn('<table', self.parte(respuesta, 'por-unidades'))

    def test_comparar_con_muchos_periodos_usa_filas_bajas(self):
        """Así la tabla no queda mucho más alta que las casillas de al lado."""
        for horizonte, veces in ((6, 0), (7, 1)):
            with self.subTest(horizonte=horizonte):
                self.preparar(horizonte)
                Presupuesto.objects.filter(pk=self.presupuesto.pk).update(a_referencia=1, b_referencia=2)
                self.assertContains(self.ver(), 'tabla-baja', count=veces)
                self.empresa.delete()


class GraficoTendenciaTests(DatosPresupuesto, TestCase):
    """HU-10 (TI-10.2): ventas reales, recta y proyección, en "Proyección de unidades"."""

    MESES = ['Enero', 'Febrero', 'Marzo', 'Abril', 'Mayo']

    # Acciones

    def nombrar(self, nombres):
        """Cambia los nombres de los primeros periodos del historial."""
        for numero, nombre in enumerate(nombres, start=1):
            self.presupuesto.periodos_historicos.filter(numero=numero).update(etiqueta=nombre)

    def una_linea(self, ventas, horizonte=3, nombres=()):
        """Una empresa con una sola línea, ya proyectada."""
        self.crear({'General': ventas})
        self.nombrar(nombres)
        self.proyectar(horizonte)

    def ver(self):
        respuesta = self.client.get(self.url_de('proyeccion_unidades'))
        self.assertEqual(respuesta.status_code, 200)
        return respuesta

    # Lectura del dibujo

    def dibujo(self, respuesta=None):
        """El SVG de la página. Leerlo como XML comprueba que está bien escrito."""
        html = (respuesta or self.ver()).content.decode()
        inicio = html.index('<svg class="tendencia-dibujo')
        return ElementTree.fromstring(html[inicio:html.index('</svg>', inicio) + len('</svg>')])

    def con_clase(self, dibujo, etiqueta, clase):
        return [e for e in dibujo.iter(etiqueta) if e.get('class') == clase]

    def puntos(self, dibujo, clase):
        """{lo que dice al acercar el cursor: (x, y)} de los puntos con esa clase."""
        encontrados = {}
        for grupo in dibujo.iter('g'):
            if any(figura.get('class') == clase for figura in grupo):
                x, y = re.match(r'translate\((\S+) (\S+)\)', grupo.get('transform')).groups()
                encontrados[grupo.find('title').text] = (float(x), float(y))
        return encontrados

    def recta(self, dibujo):
        (linea,) = self.con_clase(dibujo, 'line', 'tendencia-recta')
        return [float(linea.get(extremo)) for extremo in ('x1', 'y1', 'x2', 'y2')]

    def altura(self, dibujo, x):
        """La y de la recta en esa x. Más arriba en la pantalla es una y menor."""
        x1, y1, x2, y2 = self.recta(dibujo)
        return y1 + (y2 - y1) * (x - x1) / (x2 - x1)

    def eje(self, dibujo, ancla):
        """Los textos de un eje: los valores van con "end", y los nombres con "middle"."""
        return [e for e in self.con_clase(dibujo, 'text', None) if e.get('text-anchor') == ancla]

    def textos(self, dibujo, ancla):
        return [e.text for e in self.eje(dibujo, ancla)]

    # Criterios de aceptación

    def caso_1_con_meses(self):
        self.caso_1()
        self.empresa.unidad_medida = 'pares'
        self.empresa.save()
        self.nombrar(self.MESES)
        self.proyectar()

    def test_caso_1(self):
        self.caso_1_con_meses()
        respuesta = self.ver()
        dibujo = self.dibujo(respuesta)
        self.assertEqual(
            list(self.puntos(dibujo, 'tendencia-real')),
            ['Enero: 850', 'Febrero: 920', 'Marzo: 980', 'Abril: 1 080', 'Mayo: 1 170'],
        )
        self.assertEqual(
            list(self.puntos(dibujo, 'tendencia-proyectado')),
            ['Junio: 1 240', 'Julio: 1 320', 'Agosto: 1 400'],
        )
        # Los ejes: el periodo y la unidad de medida.
        self.assertEqual(self.textos(dibujo, 'middle'), ['Ene', 'Feb', 'Mar', 'Abr', 'May', 'Jun', 'Jul', 'Ago'])
        self.assertEqual(self.textos(dibujo, 'end'), ['800', '1 000', '1 200', '1 400'])
        titulos = [e.text for e in self.con_clase(dibujo, 'text', 'tendencia-titulo')]
        self.assertEqual(titulos, ['Pares', 'Mes'])
        numeros = [e.text for e in self.con_clase(dibujo, 'text', 'tendencia-valor')]
        self.assertEqual(numeros, ['1 240', '1 320', '1 400'])

    def test_cada_cosa_va_en_su_lugar(self):
        self.caso_1_con_meses()
        dibujo = self.dibujo()
        reales = self.puntos(dibujo, 'tendencia-real')
        proyectados = self.puntos(dibujo, 'tendencia-proyectado')
        lugares = [*reales.values(), *proyectados.values()]
        # Un periodo al lado del otro, a la misma distancia y sobre su nombre.
        pasos = [b[0] - a[0] for a, b in zip(lugares, lugares[1:])]
        self.assertAlmostEqual(min(pasos), max(pasos), delta=0.25)
        self.assertGreater(min(pasos), 0)
        self.assertEqual([x for x, _ in lugares], [float(e.get('x')) for e in self.eje(dibujo, 'middle')])
        # La recta va del primero al último y pasa por los proyectados.
        x1, _, x2, _ = self.recta(dibujo)
        self.assertEqual((x1, x2), (lugares[0][0], lugares[-1][0]))
        for x, y in proyectados.values():
            self.assertAlmostEqual(y, self.altura(dibujo, x), delta=0.2)
        # Enero vendió más de lo que marca la recta, y marzo menos.
        enero, marzo = reales['Enero: 850'], reales['Marzo: 980']
        self.assertLess(enero[1], self.altura(dibujo, enero[0]) - 1)
        self.assertGreater(marzo[1], self.altura(dibujo, marzo[0]) + 1)
        # Agosto, con 1 400, está a la altura de esa marca del eje.
        marca = self.eje(dibujo, 'end')[-1]
        self.assertEqual((marca.text, float(marca.get('y'))), ('1 400', proyectados['Agosto: 1 400'][1]))
        # El fondo amarillo empieza entre mayo y junio.
        (futuro,) = self.con_clase(dibujo, 'rect', 'tendencia-futuro')
        self.assertLess(reales['Mayo: 1 170'][0], float(futuro.get('x')))
        self.assertGreater(proyectados['Junio: 1 240'][0], float(futuro.get('x')))

    def test_caso_2_y_su_tabla_de_valores(self):
        self.caso_2()
        respuesta = self.ver()
        dibujo = self.dibujo(respuesta)
        self.assertEqual(len(self.puntos(dibujo, 'tendencia-real')), 6)
        self.assertEqual(len(self.puntos(dibujo, 'tendencia-proyectado')), 4)
        titulos = [e.text for e in self.con_clase(dibujo, 'text', 'tendencia-titulo')]
        self.assertEqual(titulos, ['Unidades', 'Mes'])
        self.assertEqual(self.tabla(respuesta, 'Ver los valores'), [
            ['Mes', 'X', 'Ventas reales', 'Recta', 'Proyección'],
            ['M1', '1', '210', '210', '—'],
            ['M2', '2', '230', '224', '—'],
            ['M3', '3', '228', '238', '—'],
            ['M4', '4', '255', '253', '—'],
            ['M5', '5', '270', '267', '—'],
            ['M6', '6', '281', '282', '—'],
            ['M7', '7', '—', '296', '296'],
            ['M8', '8', '—', '310', '310'],
            ['M9', '9', '—', '325', '325'],
            ['M10', '10', '—', '339', '339'],
        ])

    def test_en_un_periodo_proyectado_la_recta_dice_lo_proyectado(self):
        """Redondear otra vez la recta guardada, con 8 decimales, daría 2 y no 3."""
        self.una_linea([1, 1, 1, 1, 2, 2, 2])
        self.assertEqual(self.tabla(self.ver(), 'Ver los valores')[9], ['M9', '9', '—', '3', '3'])

    # Dónde y cuándo sale

    def test_va_entre_la_proyeccion_y_la_distribucion(self):
        self.caso_1()
        titulos = re.findall(r'<h2[^>]*>(.*?)</h2>', self.ver().content.decode())
        self.assertEqual(titulos[:4], [
            'Tendencia de las ventas', 'Unidades por mes', 'Por categoría y producto',
            'Comparar con otros valores',
        ])

    def test_cuando_no_sale(self):
        self.crear({'General': [500, 400, 300, 200, 100]})
        self.assertNotContains(self.ver(), 'Tendencia de las ventas')  # Todavía no hay una proyección.
        self.proyectar(1)
        self.assertContains(self.ver(), 'Tendencia de las ventas', count=1)
        # Con negativos no sale (CP-05); fuera de rango se sigue viendo el de la guardada (F-A21).
        for horizonte, veces in ((3, 0), (13, 1)):
            with self.subTest(horizonte=horizonte):
                respuesta = self.client.post(
                    self.url_de('proyeccion_unidades'), {'horizonte': horizonte}
                )
                self.assertContains(respuesta, 'Tendencia de las ventas', count=veces)

    def test_si_cambia_el_historial_solo_se_mueve_la_venta_real(self):
        """CP-27 y CP-34: la recta y la proyección siguen siendo las guardadas."""
        self.una_linea([850, 920, 980, 1080, 1170])
        antes = self.dibujo()
        (clave,) = self.claves.values()
        periodo = self.presupuesto.periodos_historicos.get(numero=5)
        servicios.editar_periodo(periodo, 'M5', {clave: 1200})
        servicios.agregar_periodo(self.presupuesto, 'M6', {clave: 1250})
        ahora = self.dibujo()
        self.assertEqual(self.recta(ahora), self.recta(antes))
        proyectados = [self.puntos(d, 'tendencia-proyectado') for d in (antes, ahora)]
        self.assertEqual(proyectados[0], proyectados[1])
        reales = [self.puntos(d, 'tendencia-real') for d in (antes, ahora)]
        self.assertEqual(
            list(reales[1]), ['M1: 850', 'M2: 920', 'M3: 980', 'M4: 1 080', 'M5: 1 200']
        )
        self.assertLess(reales[1]['M5: 1 200'][1], reales[0]['M5: 1 170'][1])

    def test_un_periodo_eliminado_queda_sin_punto(self):
        """Con 4 periodos no se puede proyectar, pero el gráfico se sigue viendo (HU-31)."""
        self.una_linea([850, 920, 980, 1080, 1170], nombres=self.MESES)
        recta = self.recta(self.dibujo())
        servicios.eliminar_ultimo_periodo(self.presupuesto)
        respuesta = self.ver()
        dibujo = self.dibujo(respuesta)
        self.assertContains(respuesta, 'No se puede proyectar.')
        self.assertEqual(len(self.puntos(dibujo, 'tendencia-real')), 4)
        self.assertEqual(self.textos(dibujo, 'middle')[3:6], ['Abr', '—', 'Jun'])
        self.assertEqual(self.recta(dibujo), recta)
        self.assertEqual(self.tabla(respuesta, 'Ver los valores')[5], ['—', '5', '—', '1 160', '—'])

    # Escala y nombres

    def test_ventas_iguales_y_ventas_en_cero(self):
        """CP-14 y CP-17: la recta es horizontal, el eje empieza en 0 y un 0 no queda como "—"."""
        for venta, marcas in ((100, ['0', '50', '100', '150', '200']), (0, ['0', '1'])):
            with self.subTest(venta=venta):
                self.una_linea([venta] * 5)
                respuesta = self.ver()
                dibujo = self.dibujo(respuesta)
                self.assertEqual(self.textos(dibujo, 'end'), marcas)
                _, y1, _, y2 = self.recta(dibujo)
                self.assertEqual(y1, y2)
                valores = self.tabla(respuesta, 'Ver los valores')
                self.assertEqual(valores[1], ['M1', '1', str(venta), str(venta), '—'])
                self.assertEqual(valores[6], ['M6', '6', '—', str(venta), str(venta)])
                self.empresa.delete()

    def test_si_la_recta_baja_de_cero_se_resalta_el_cero(self):
        self.una_linea([0, 0, 0, 0, 100])
        dibujo = self.dibujo()
        self.assertEqual(self.textos(dibujo, 'end'), ['-50', '0', '50', '100', '150'])
        (eje,) = self.con_clase(dibujo, 'line', 'tendencia-eje')
        alturas = [y for _, y in self.puntos(dibujo, 'tendencia-real').values()]
        self.assertEqual(alturas[:4], [float(eje.get('y1'))] * 4)

    def test_con_muchos_periodos_nada_se_pisa_ni_se_sale(self):
        for cantidad, tamano in ((36, 'scale(1)'), (70, 'scale(0.6)')):
            with self.subTest(cantidad=cantidad):
                ventas = [500 + 12 * numero for numero in range(cantidad)]
                self.una_linea(ventas, 12, [f'Mes {numero} de 2026' for numero in range(1, cantidad + 1)])
                dibujo = self.dibujo()
                self.assertEqual(len(self.puntos(dibujo, 'tendencia-real')), cantidad)
                self.assertTrue(all(g.get('transform').endswith(tamano) for g in dibujo.iter('g')))
                nombres = [(float(e.get('x')), 7.5 * len(e.text)) for e in self.eje(dibujo, 'middle')]
                self.assertGreater(len(nombres), 3)
                for (x, ancho), (siguiente, _) in zip(nombres, nombres[1:]):
                    self.assertGreater(siguiente - x, ancho)
                # El último nombre siempre sale, y completo. Solo el último proyectado lleva su número.
                x, ancho = nombres[-1]
                self.assertEqual(x, self.recta(dibujo)[2])
                self.assertLess(x + ancho / 2, float(dibujo.get('viewBox').split()[2]))
                self.assertEqual(len(self.con_clase(dibujo, 'text', 'tendencia-valor')), 1)
                self.empresa.delete()

    def test_un_nombre_largo_se_corta_solo_en_el_eje(self):
        largo = 'Ventas de <enero> & febrero'
        self.una_linea([10, 20, 30, 40, 50], 2, [largo])
        respuesta = self.ver()
        dibujo = self.dibujo(respuesta)
        self.assertEqual(self.textos(dibujo, 'middle')[0], 'Ventas de <ener…')
        self.assertIn(f'{largo}: 10', self.puntos(dibujo, 'tendencia-real'))
        self.assertEqual(
            self.tabla(respuesta, 'Ver los valores')[1][0], 'Ventas de &lt;enero&gt; &amp; febrero'
        )


class CifrasGrandesPreciosYParticipacionTests(DatosPresupuesto, TestCase):
    """F-H5: si un monto no entra en la base, no se guarda nada y sale un mensaje."""

    MENSAJE = (
        'hay cifras demasiado grandes. '
        'Revisa si hay un número mal escrito en el historial o en los precios.'
    )

    def setUp(self):
        super().setUp()
        self.crear({'Comun': [900000] * 5, 'Cara': [100000] * 5})
        self.precios({'Comun': '1', 'Cara': '2'})

    def manual(self, comun, cara):
        servicios.guardar_participacion_manual(
            self.presupuesto,
            dict(zip(self.claves.values(), (Decimal(comun), Decimal(cara)))),
        )

    def usar(self, modo):
        servicios.cambiar_modo_participacion(self.presupuesto, modo)

    def guardado(self):
        """Todo lo que podria cambiar: modo, precios, porcentajes y filas de la proyeccion."""
        self.presupuesto.refresh_from_db()
        proyeccion = self.presupuesto.proyecciones.get()
        return (
            self.presupuesto.modo_participacion,
            list(self.presupuesto.precios.order_by('id').values()),
            list(self.presupuesto.participaciones_manuales.order_by('id').values()),
            list(proyeccion.detalles.order_by('id').values()),
        )

    def campos(self, prefijo, comun, cara):
        return {
            f'{prefijo}_{categoria}_{producto or 0}': valor
            for (categoria, producto), valor in zip(self.claves.values(), (comun, cara))
        }

    def comprobar(self, url, datos, inicio):
        antes = self.guardado()
        respuesta = self.client.post(url, datos, follow=True)
        self.assertContains(respuesta, f'{inicio} {self.MENSAJE}', count=1)
        self.assertEqual(self.guardado(), antes)
        return respuesta

    def test_precios(self):
        self.proyectar()
        respuesta = self.comprobar(
            reverse('precio_lista', args=[self.empresa.pk]),
            self.campos('precio', '3', '20000000'),
            'Los precios no se guardaron:',
        )
        self.assertNotContains(respuesta, 'Precios guardados.')
        # Lo escrito sigue en la casilla, para poder corregirlo.
        self.assertContains(respuesta, 'value="20000000"')

    def test_guardar_participacion_manual(self):
        for antes in ('sin porcentajes', 'con porcentajes'):
            with self.subTest(antes=antes):
                if antes == 'sin porcentajes':
                    self.precios({'Comun': '1', 'Cara': '5000000'})
                    self.proyectar()
                else:
                    self.manual('0.95', '0.05')
                self.comprobar(
                    self.url_de('participacion'),
                    {'accion': 'guardar_manual', **self.campos('porcentaje', '50', '50')},
                    'La participación no se guardó:',
                )

    def test_cambiar_a_calculada(self):
        self.manual('0.99', '0.01')
        self.precios({'Comun': '1', 'Cara': '20000000'})
        self.proyectar()
        respuesta = self.comprobar(
            self.url_de('participacion'), {'accion': 'usar_calculada'},
            'No se cambió la participación:',
        )
        self.assertContains(respuesta, 'value="usar_calculada"')

    def test_cambiar_a_manual(self):
        self.manual('0.50', '0.50')
        self.usar(Presupuesto.ModoParticipacion.CALCULADA)
        self.precios({'Comun': '1', 'Cara': '5000000'})
        self.proyectar()
        respuesta = self.comprobar(
            self.url_de('participacion'), {'accion': 'usar_manual'},
            'No se cambió la participación:',
        )
        self.assertContains(respuesta, 'value="usar_manual"')

    def test_los_servicios_avisan_y_conservan_el_modo(self):
        self.precios({'Comun': '1', 'Cara': '5000000'})
        self.proyectar()
        self.presupuesto.refresh_from_db()
        for accion in (
            lambda: self.manual('0.50', '0.50'),
            lambda: self.precios({'Cara': '20000000'}),
        ):
            with self.assertRaises(servicios.CifrasDemasiadoGrandes):
                accion()
            self.assertEqual(
                self.presupuesto.modo_participacion, Presupuesto.ModoParticipacion.CALCULADA
            )


class TarjetasEmpresasTests(DatosPresupuesto, TestCase):
    """F-A15 (TI-00.6): las tarjetas de Inicio y "Empresas", el menú y el formulario de empresa."""

    SERIE = [10, 20, 30, 40, 50]

    @classmethod
    def setUpTestData(cls):
        cls.contador = crear_usuario(Rol.CONTADOR, 'contador')
        cls.otro = crear_usuario(Rol.CONTADOR, 'otro')
        cls.superadmin = crear_usuario(Rol.SUPERADMIN, 'superadmin')
        cls.usuario = cls.contador

    def empresa_con(self, nombre, lineas=None, unidad='cajas', contador=None):
        """Una empresa del contador; queda en self.empresa y se puede proyectar."""
        self.crear(lineas or {'General': []})
        self.empresa.nombre, self.empresa.unidad_medida = nombre, unidad
        self.empresa.save()
        servicios.asignar_empresa(contador or self.contador, self.empresa)
        return self.empresa

    def tarjetas(self, respuesta):
        """{nombre: HTML de su tarjeta}, en el orden de la pantalla."""
        articulos = re.findall(r'<article class="tarjeta-empresa">.*?</article>', respuesta.content.decode(), re.S)
        return {re.search(r'<h3>(.*?)</h3>', articulo).group(1): articulo for articulo in articulos}

    def ver(self, nombre='empresa_lista', usuario=None):
        self.client.force_login(usuario or self.contador)
        respuesta = self.client.get(reverse(nombre))
        self.assertEqual(respuesta.status_code, 200)
        return respuesta

    def barras(self, tarjeta):
        """Cuántas barras hay de cada color: cada una empieza con una M en el trazo."""
        return tuple(
            sum(trazo.count('M') for trazo in re.findall(rf'class="barra-{color}" d="([^"]*)"', tarjeta))
            for color in ('vendido', 'proyectado')
        )

    # Tarjetas

    def test_datos_y_enlaces_de_una_tarjeta(self):
        pk = self.empresa_con('Taller Norte', unidad='docenas').pk
        # Las 03:15 del 25 en UTC son las 22:15 del 24 en Ecuador.
        Empresa.objects.update(creado_en=datetime(2026, 12, 25, 3, 15, tzinfo=timezone.utc))
        for pantalla in ('empresa_lista', 'inicio'):
            with self.subTest(pantalla=pantalla):
                tarjeta = self.tarjetas(self.ver(pantalla))['Taller Norte']
                self.assertIn('<p>Docenas · Mensual · USD<br>Registrada el 24/12/2026</p>', tarjeta)
                enlaces = re.findall(r'<a [^>]*?href="([^"]+)" aria-label="([^"]+)">([^<]+)</a>', tarjeta)
                self.assertEqual(enlaces, [
                    (f'/empresas/{pk}/editar/', 'Editar Taller Norte', 'Editar'),
                    (f'/empresas/{pk}/historial/', 'Historial de Taller Norte', 'Historial'),
                    (f'/proyeccion/unidades/?empresa={pk}', 'Proyección de Taller Norte', 'Proyección'),
                    (f'/resumen/?empresa={pk}', 'Resumen de Taller Norte', 'Resumen'),
                ])
                for direccion, _, texto in enlaces:
                    with self.subTest(enlace=texto):
                        self.assertContains(self.client.get(direccion), 'Taller Norte')

    def test_segun_su_historial_y_su_proyeccion(self):
        self.empresa_con('Sin historial')
        self.empresa_con('Vendida', {'General': [1000, 2000, 5000]})
        self.empresa_con('En cero', {'General': [0] * 5})
        self.empresa_con('Proyectada', {'General': self.SERIE})
        self.proyectar(12)
        tarjetas = self.tarjetas(self.ver())
        esperado = {
            'En cero': ('Sin proyección', (5, 0), '0'),
            'Proyectada': ('Con proyección', (5, 12), '50'),
            'Sin historial': ('Sin proyección', (0, 0), None),
            'Vendida': ('Sin proyección', (3, 0), '5 000'),
        }
        self.assertEqual(list(tarjetas), list(esperado))
        for nombre, (estado, barras, ultimo) in esperado.items():
            with self.subTest(empresa=nombre):
                tarjeta = tarjetas[nombre]
                self.assertRegex(tarjeta, rf'<span class="insignia [^"]+">{estado}</span>')
                self.assertEqual(self.barras(tarjeta), barras)
                if ultimo is None:
                    self.assertIn('Todavía no tiene historial de ventas.', tarjeta)
                    self.assertNotIn('class="barras"', tarjeta)
                    self.assertNotIn('Último periodo', tarjeta)
                else:
                    self.assertIn(
                        f'Último periodo: <strong><span class="cifra">{ultimo}</span> cajas</strong>', tarjeta
                    )
                    self.assertNotIn('Todavía no tiene', tarjeta)

    def test_historial_borrado_despues_de_proyectar(self):
        self.empresa_con('Proyectada', {'General': self.SERIE})
        self.proyectar()
        PeriodoHistorico.objects.all().delete()
        tarjeta = self.tarjetas(self.ver())['Proyectada']
        self.assertIn('Con proyección', tarjeta)
        self.assertIn('Todavía no tiene historial de ventas.', tarjeta)
        self.assertNotIn('class="barras"', tarjeta)

    def test_las_barras_van_en_proporcion_y_dentro_del_dibujo(self):
        barras = [{'unidades': valor, 'proyectado': False} for valor in (100, 50, 0, None)]
        dibujo = views._datos_barras(barras + [{'unidades': 100, 'proyectado': True}])
        # Punto más alto de cada barra: el trazo va 3,5 más abajo, por la esquina y medio borde.
        altos = [Decimal(y) - Decimal('3.5') for y in re.findall(r'M[\d.]+ 57V([\d.]+)q', dibujo['vendido'])]
        self.assertEqual(altos, [2, 29, 56])  # Desde 2 (la más alta) hasta 56 (la base, con 0).
        self.assertEqual(re.findall(r'M([\d.]+) ', dibujo['proyectado']), ['88.5'])  # Queda el hueco.
        self.assertEqual((dibujo['ancho'], dibujo['alto']), (5 * 22 - 4, 56))
        self.assertIsNone(views._datos_barras([]))

    # Inicio y "Empresas"

    def test_numeros_ultimas_y_enlace_de_inicio(self):
        for nombre in ('Beta', 'Alfa', 'Delta', 'Gama'):
            self.empresa_con(nombre, {'General': self.SERIE})
        self.proyectar()
        self.empresa_con('Ajena', contador=self.otro)
        casos = (
            (self.contador, ['Gama', 'Delta', 'Alfa'], 'Tus últimas empresas', 'las 4', (4, 1, 3), 'Tienes'),
            (self.superadmin, ['Ajena', 'Gama', 'Delta'], 'Últimas empresas', 'las 5', (5, 1, 4), 'Hay'),
            (self.otro, ['Ajena'], 'Tus últimas empresas', 'todas', (1, 0, 1), 'Tienes'),
        )
        for usuario, ultimas, titulo, enlace, (total, con, sin), verbo in casos:
            with self.subTest(usuario=usuario.username):
                inicio = self.ver('inicio', usuario)
                self.assertEqual(list(self.tarjetas(inicio)), ultimas)
                self.assertContains(inicio, f'<h2 class="titulo-seccion">{titulo}</h2>')
                self.assertContains(inicio, f'<a class="enlace" href="/empresas/">Ver {enlace}</a>')
                for numero, texto in ((total, 'Empresas'), (con, 'Con proyección'), (sin, 'Sin proyección')):
                    self.assertRegex(
                        inicio.content.decode(), rf'<strong>{numero}</strong>\s*<span>{texto}</span>'
                    )
                lista = self.ver('empresa_lista', usuario)
                self.assertEqual(len(self.tarjetas(lista)), total)
                self.assertContains(
                    lista, f'{verbo} {total}: {con} con proyección y {sin} sin proyección.'
                )

    def test_un_contador_no_ve_ni_cuenta_lo_de_otro(self):
        ajena = self.empresa_con('Ajena', {'General': self.SERIE}, contador=self.otro)
        servicios.asignar_empresa(crear_usuario(Rol.GERENTE, 'gerente_ajeno'), ajena)
        for pantalla in ('inicio', 'empresa_lista'):
            with self.subTest(pantalla=pantalla):
                self.assertNotContains(self.ver(pantalla), 'Ajena')
        self.assertEqual(
            set(self.ver('inicio').context['numeros'].values()), {0, None}
        )

    def test_los_gerentes_del_contador_son_los_de_su_lista(self):
        """Sin repetir al que tiene dos empresas, y con el desactivado, que la lista también muestra."""
        una, dos = self.empresa_con('Una'), self.empresa_con('Dos')
        varias, inactivo = crear_usuario(Rol.GERENTE, 'varias'), crear_usuario(Rol.GERENTE, 'inactivo')
        inactivo.is_active = False
        inactivo.save()
        for gerente, empresa in ((varias, una), (varias, dos), (inactivo, una)):
            servicios.asignar_empresa(gerente, empresa)
        self.assertEqual(self.ver('inicio').context['numeros']['gerentes'], 2)
        self.assertEqual(len(self.ver('gerente_lista').context['gerentes']), 2)
        self.assertEqual(self.ver('inicio', self.superadmin).context['numeros']['gerentes'], 1)

    def test_sin_empresas(self):
        inicio = self.ver('inicio')
        self.assertContains(inicio, 'Todavía no hay empresas registradas.')
        self.assertContains(
            inicio, '<a href="/empresas/nueva/" class="boton boton-pequeno">Registrar empresa</a>'
        )
        for respuesta in (inicio, self.ver()):
            self.assertEqual(self.tarjetas(respuesta), {})
            self.assertNotContains(respuesta, 'leyenda-barras')
        self.assertNotContains(inicio, 'Ver las')

    def test_las_pantallas_hacen_las_mismas_consultas_con_mas_empresas(self):
        def consultas(pantalla):
            with CaptureQueriesContext(connection) as capturadas:
                self.ver(pantalla)
            return len(capturadas)

        for numero in range(3):
            self.empresa_con(f'Empresa {numero}', {'General': self.SERIE})
            self.proyectar()
        antes = {pantalla: consultas(pantalla) for pantalla in ('inicio', 'empresa_lista')}
        for numero in range(3, 10):
            self.empresa_con(f'Empresa {numero}', {'General': self.SERIE})
            self.proyectar()
        for pantalla, cantidad in antes.items():
            with self.subTest(pantalla=pantalla):
                self.assertEqual(consultas(pantalla), cantidad)

    def test_ninguna_pantalla_pide_nada_a_internet(self):
        empresa = self.empresa_con('Taller Norte', {'General': self.SERIE})
        self.proyectar()
        for url in (reverse('inicio'), reverse('empresa_lista'), reverse('empresa_crear'),
                    reverse('empresa_editar', args=[empresa.pk])):
            with self.subTest(url=url):
                self.assertNotRegex(
                    self.client.get(url).content.decode(), r'(?:src|href|action)="(?:https?:)?//'
                )

    # Menú

    def test_cada_opcion_del_menu_lleva_su_icono_y_su_texto(self):
        opciones = re.findall(
            r'<a [^>]*class="menu-opcion[^>]*>\s*<svg class="icono" [^>]*aria-hidden="true">'
            r'<path d="([^"]+)"/></svg>\s*([^<]+?)\s*</a>', self.ver().content.decode(),
        )
        self.assertEqual([texto for _, texto in opciones], [
            'Inicio', 'Empresas', 'Categorías y productos', 'Historial de ventas', 'Precios',
            'Proyección', 'Participación', 'Descuentos', 'Contado y crédito', 'Disponibilidad',
            'Resumen', 'Gerentes', 'Cambiar contraseña',
        ])
        self.assertEqual(len({trazo for trazo, _ in opciones}), 13)  # Ninguno se repite.

    # Registrar y editar empresa

    def opciones_periodo(self, respuesta):
        """{valor: atributos} de cada botón de opción del tipo de periodo."""
        botones = re.findall(r'<input type="radio" name="tipo_periodo"[^>]*>', respuesta.content.decode())
        return {re.search(r'value="([^"]+)"', boton).group(1): boton for boton in botones}

    def test_registrar_elige_el_periodo_con_botones_de_opcion(self):
        respuesta = self.ver('empresa_crear')
        opciones = self.opciones_periodo(respuesta)
        self.assertEqual(list(opciones), ['SEMANAL', 'MENSUAL', 'TRIMESTRAL', 'ANUAL'])
        self.assertEqual([valor for valor in opciones if ' checked' in opciones[valor]], ['MENSUAL'])
        self.assertNotContains(respuesta, '<select')
        self.assertNotContains(respuesta, 'id="moneda"')
        for texto in (
            'Son tres datos. Lo demás se llena después.',
            'Cómo se cuentan las ventas. Elige una sugerencia o escribe otra.</small>',
            'Se usa en todos los cálculos. Ya no se puede cambiar cuando la empresa tiene '
            'historial de ventas o proyecciones.',
            'Moneda: <strong>USD</strong>. En esta versión siempre es dólares.',
            'Guardar empresa</button>',
        ):
            with self.subTest(texto=texto):
                self.assertContains(respuesta, texto, count=1)

    def test_sin_tipo_de_periodo_muestra_el_error(self):
        respuesta = self.client.post(reverse('empresa_crear'), {'nombre': 'X', 'unidad_medida': 'cajas'})
        requerido = forms.EmpresaForm.base_fields['tipo_periodo'].error_messages['required']
        self.assertContains(respuesta, f'<small class="error-campo">{requerido}</small>', count=1)
        self.assertFalse(Empresa.objects.exists())

    def test_editar_bloquea_el_periodo_si_ya_hay_datos(self):
        libre = self.empresa_con('Libre')
        con_datos = self.empresa_con('Con datos', {'General': [10]})
        for empresa, bloqueadas in ((libre, 0), (con_datos, 4)):
            with self.subTest(empresa=empresa.nombre):
                respuesta = self.client.get(reverse('empresa_editar', args=[empresa.pk]))
                opciones = self.opciones_periodo(respuesta)
                self.assertEqual(sum(' disabled' in boton for boton in opciones.values()), bloqueadas)
                self.assertIn(' checked', opciones['MENSUAL'])
                self.assertContains(respuesta, forms.MENSAJE_PERIODO_BLOQUEADO, count=1 if bloqueadas else 0)
                self.assertContains(respuesta, f'Cambia los datos de {empresa.nombre}.')
                self.assertContains(respuesta, 'Guardar cambios</button>')


class EmpresaFijadaTests(DatosPresupuesto, TestCase):
    """F-A18 (TI-00.6): la empresa fijada, que abren las opciones del menú."""

    LINEAS = {
        'Ropa / Camisa': [10, 20, 30, 40, 50],
        'Ropa / Falda': [5, 6, 7, 8, 9],
        'Pan': [20, 21, 22, 23, 24],
    }
    # Las nueve opciones: la URL del menú y la dirección que abren con una empresa fijada.
    OPCIONES = {
        'categoria_empresas': '/empresas/{}/categorias/',
        'historial_empresas': '/empresas/{}/historial/',
        'precio_empresas': '/empresas/{}/precios/',
        'proyeccion_unidades': '/proyeccion/unidades/?empresa={}',
        'participacion': '/participacion/?empresa={}',
        'descuentos': '/descuentos/?empresa={}',
        'contado_credito': '/contado-credito/?empresa={}',
        'disponibilidad': '/disponibilidad/?empresa={}',
        'resumen': '/resumen/?empresa={}',
    }
    # Las diez pantallas que tenían "Cambiar de empresa".
    PANTALLAS = [*OPCIONES.values(), '/proyeccion/?empresa={}']

    @classmethod
    def setUpTestData(cls):
        cls.usuario = crear_usuario(Rol.CONTADOR, 'contador')
        cls.otro = crear_usuario(Rol.CONTADOR, 'otro')

    def setUp(self):
        super().setUp()
        self.alfa = self.nueva('Alfa')
        self.beta = self.nueva('Beta')
        self.ajena = self.nueva('Ajena', self.otro)

    def nueva(self, nombre, contador=None):
        return crear_empresa(nombre, 'cajas', TipoPeriodo.MENSUAL, usuario=contador or self.usuario)

    def completa(self, nombre):
        """Una empresa del contador con todos sus datos y proyectada; queda en self.empresa."""
        self.crear(self.LINEAS)
        Empresa.objects.filter(pk=self.empresa.pk).update(nombre=nombre)
        self.empresa.refresh_from_db()
        servicios.asignar_empresa(self.usuario, self.empresa)
        self.precios({linea: '10' for linea in self.LINEAS})
        servicios.guardar_participacion_manual(self.presupuesto, {
            (self.claves['Pan'][0], None): Decimal('0.4'),
            (self.claves['Ropa / Camisa'][0], None): Decimal('0.6'),
            self.claves['Ropa / Camisa']: Decimal('0.5'),
            self.claves['Ropa / Falda']: Decimal('0.5'),
        })
        self.contado('60')
        self.proyectar()
        self.descuentos({('Pan', 6): '5'})
        self.disponibilidad({6: 100})
        return self.empresa

    def fijar(self, empresa, cliente=None, **datos):
        return (cliente or self.client).post(reverse('empresa_fijar', args=[empresa.pk]), datos)

    def soltar(self, empresa):
        return self.client.post(reverse('empresa_soltar', args=[empresa.pk]))

    def cuadro(self, respuesta):
        """El texto del cuadro del menú, sin etiquetas; None si no está."""
        cuadro = re.search(r'<div class="empresa-fijada.*?</div>', respuesta.content.decode(), re.S)
        return cuadro and ' '.join(re.sub(r'<[^>]+>', ' ', cuadro.group()).split())

    def comprobar_fijada(self, empresa):
        texto = f'Empresa fijada Cambiar {empresa.nombre}' if empresa else 'Sin empresa fijada Fijar una'
        self.assertEqual(self.cuadro(self.client.get(reverse('empresa_lista'))), texto)
        self.assertEqual(self.client.session.get('empresa_fijada'), empresa.pk if empresa else None)

    def aviso(self, url):
        """El texto del aviso "Estás viendo…"; None si no sale."""
        respuesta = self.client.get(url)
        self.assertEqual(respuesta.status_code, 200)
        return self.texto_aviso(respuesta)

    def texto_aviso(self, respuesta):
        aviso = re.search(r'<form class="aviso aviso-otra-empresa".*?</form>', respuesta.content.decode(), re.S)
        return aviso and ' '.join(re.sub(r'<[^>]+>', '', aviso.group()).split())

    # Fijar y soltar

    def test_fijar_cambiar_y_soltar(self):
        self.comprobar_fijada(None)
        self.assertRedirects(self.fijar(self.alfa), reverse('empresa_lista'))
        self.comprobar_fijada(self.alfa)
        self.fijar(self.beta)
        self.comprobar_fijada(self.beta)
        self.assertRedirects(self.soltar(self.beta), reverse('empresa_lista'))
        self.comprobar_fijada(None)

    def test_soltar_otra_no_suelta_la_fijada(self):
        """Una pestaña vieja, que todavía muestra otra empresa como fijada."""
        self.fijar(self.beta)
        self.soltar(self.alfa)
        self.comprobar_fijada(self.beta)

    def test_solo_por_post(self):
        self.fijar(self.alfa)
        for nombre in ('empresa_fijar', 'empresa_soltar'):
            with self.subTest(url=nombre):
                self.assertEqual(self.client.get(reverse(nombre, args=[self.beta.pk])).status_code, 405)
        self.comprobar_fijada(self.alfa)

    def test_empresa_ajena_o_que_no_existe(self):
        self.fijar(self.alfa)
        for nombre in ('empresa_fijar', 'empresa_soltar'):
            for pk in (self.ajena.pk, 999999):
                with self.subTest(url=nombre, pk=pk):
                    self.assertEqual(self.client.post(reverse(nombre, args=[pk])).status_code, 404)
                    self.comprobar_fijada(self.alfa)

    def test_perder_el_acceso_la_suelta_sin_error(self):
        paginas = [reverse(n) for n in ('inicio', 'cambiar_clave', 'gerente_lista', 'resumen')]
        for url in paginas:
            with self.subTest(url=url):
                servicios.asignar_empresa(self.usuario, self.alfa)
                self.fijar(self.alfa)
                UsuarioEmpresa.objects.filter(usuario=self.usuario, empresa=self.alfa).delete()
                respuesta = self.client.get(url)
                self.assertEqual(respuesta.status_code, 200)
                self.assertEqual(self.cuadro(respuesta), 'Sin empresa fijada Fijar una')
                self.assertNotIn('empresa_fijada', self.client.session)

    def test_empresa_borrada(self):
        self.fijar(self.alfa)
        self.alfa.delete()
        self.comprobar_fijada(None)

    def test_dos_usuarios_con_sesiones_distintas(self):
        otro = self.client_class()
        otro.force_login(self.otro)
        self.fijar(self.alfa)
        self.fijar(self.ajena, otro)
        self.comprobar_fijada(self.alfa)
        self.assertEqual(self.cuadro(otro.get(reverse('inicio'))), 'Empresa fijada Cambiar Ajena')

    def test_cerrar_sesion_la_pierde(self):
        self.fijar(self.alfa)
        self.client.post(reverse('logout'))
        self.client.force_login(self.usuario)
        self.comprobar_fijada(None)

    def test_cambiar_la_contrasena_la_conserva(self):
        self.fijar(self.alfa)
        nueva = 'otra-clave-segura-2026'
        respuesta = self.client.post(reverse('cambiar_clave'), {
            'old_password': CLAVE, 'new_password1': nueva, 'new_password2': nueva,
        })
        self.assertRedirects(respuesta, reverse('inicio'))
        self.comprobar_fijada(self.alfa)

    def test_registrar_una_empresa_no_la_fija(self):
        self.client.post(reverse('empresa_crear'), {
            'nombre': 'Taller Norte', 'unidad_medida': 'cajas', 'tipo_periodo': 'MENSUAL',
        })
        self.assertTrue(Empresa.objects.filter(nombre='Taller Norte').exists())
        self.comprobar_fijada(None)

    def test_el_gerente_ni_la_ve_ni_puede_fijar(self):
        gerente = crear_usuario(Rol.GERENTE, 'gerente')
        servicios.asignar_empresa(gerente, self.alfa)
        self.client.force_login(gerente)
        for nombre in ('empresa_fijar', 'empresa_soltar'):
            respuesta = self.client.post(reverse(nombre, args=[self.alfa.pk]))
            self.assertRedirects(respuesta, reverse('inicio'))
        self.assertNotIn('empresa_fijada', self.client.session)
        for nombre in ('inicio', 'cambiar_clave'):
            respuesta = self.client.get(reverse(nombre))
            self.assertIsNone(self.cuadro(respuesta))
            self.assertNotContains(respuesta, 'mpresa fijada')

    def test_un_contador_que_pasa_a_gerente_la_pierde(self):
        self.fijar(self.alfa)
        PerfilUsuario.objects.filter(usuario=self.usuario).update(rol=Rol.GERENTE)
        self.assertIsNone(self.cuadro(self.client.get(reverse('inicio'))))
        self.assertNotIn('empresa_fijada', self.client.session)

    def test_el_superadministrador_fija_cualquiera(self):
        self.client.force_login(crear_usuario(Rol.SUPERADMIN, 'superadmin'))
        self.fijar(self.ajena)
        self.comprobar_fijada(self.ajena)

    # "Empresas" e Inicio

    def test_la_fijada_va_primera_y_las_demas_en_su_orden(self):
        gama = self.nueva('Gama')

        def tarjetas():
            html = self.client.get(reverse('empresa_lista')).content.decode()
            return [
                (re.search(r'<h3>(.*?)</h3>', t).group(1),
                 re.search(r'<button[^>]*>.*?</svg>\s*(.*?)</button>', t, re.S).group(1),
                 re.search(r'action="([^"]+)"', t).group(1), 'tarjeta-empresa-fijada' in t)
                for t in re.findall(r'<article.*?</article>', html, re.S)
            ]

        def sin_fijar(empresa):
            return (empresa.nombre, 'Fijar empresa', f'/empresas/{empresa.pk}/fijar/', False)

        self.assertEqual(tarjetas(), [sin_fijar(e) for e in (self.alfa, self.beta, gama)])
        self.fijar(gama)
        self.assertEqual(tarjetas(), [
            ('Gama', 'Empresa fijada', f'/empresas/{gama.pk}/soltar/', True),
            sin_fijar(self.alfa), sin_fijar(self.beta),
        ])

    def test_las_tarjetas_de_inicio_no_llevan_el_boton(self):
        self.fijar(self.alfa)
        respuesta = self.client.get(reverse('inicio'))
        self.assertContains(respuesta, '<article class="tarjeta-empresa">', count=2)
        self.assertNotContains(respuesta, 'Fijar empresa')
        self.assertNotContains(respuesta, '/soltar/')

    # Las nueve opciones del menú

    def test_las_opciones_abren_la_fijada(self):
        self.fijar(self.alfa)
        for nombre, direccion in self.OPCIONES.items():
            with self.subTest(opcion=nombre):
                respuesta = self.client.get(reverse(nombre))
                self.assertRedirects(respuesta, direccion.format(self.alfa.pk))
        # La dirección de la recta sin empresa abre "Proyección" (F-A21).
        respuesta = self.client.get(reverse('proyeccion'), follow=True)
        self.assertEqual(
            respuesta.redirect_chain[-1][0], self.OPCIONES['proyeccion_unidades'].format(self.alfa.pk)
        )

    def test_sin_fijada_las_opciones_piden_elegir(self):
        for nombre in self.OPCIONES:
            with self.subTest(opcion=nombre):
                respuesta = self.client.get(reverse(nombre))
                self.assertContains(respuesta, 'Alfa')
                self.assertContains(respuesta, 'Beta')
                self.assertNotContains(respuesta, 'Ajena')

    def test_ya_no_sale_cambiar_de_empresa(self):
        empresa = self.completa('Completa')
        for fijada in (None, empresa):
            if fijada:
                self.fijar(fijada)
            for direccion in self.PANTALLAS:
                with self.subTest(pantalla=direccion, fijada=bool(fijada)):
                    respuesta = self.client.get(direccion.format(empresa.pk))
                    self.assertContains(respuesta, 'Completa')
                    self.assertNotContains(respuesta, 'Cambiar de empresa')

    # El aviso de estar viendo otra

    def test_avisa_en_las_pantallas_de_otra_empresa(self):
        empresa = self.completa('Completa')
        direcciones = [
            *self.PANTALLAS, '/empresas/{}/historial/nuevo/', '/empresas/{}/historial/1/editar/',
        ]
        for direccion in direcciones:
            url = direccion.format(empresa.pk)
            with self.subTest(pantalla=url):
                self.soltar(self.alfa)
                self.assertIsNone(self.aviso(url))
                self.fijar(self.alfa)
                self.assertEqual(
                    self.aviso(url), 'Estás viendo Completa. La empresa fijada es Alfa. Fijar esta'
                )
                if direccion in self.PANTALLAS:
                    self.assertIsNone(self.aviso(direccion.format(self.alfa.pk)))
        self.comprobar_fijada(self.alfa)  # Abrir otra no cambia la fijada.

    def test_fijar_esta_vuelve_a_la_misma_pagina(self):
        self.fijar(self.alfa)
        for direccion in self.PANTALLAS:
            url = direccion.format(self.beta.pk)
            with self.subTest(pantalla=url):
                self.fijar(self.alfa)
                html = self.client.get(url).content.decode()
                volver = re.search(r'name="volver" value="([^"]+)"', html).group(1)
                self.assertEqual(volver, url)
                self.assertRedirects(self.fijar(self.beta, volver=volver), url)
                self.assertIsNone(self.aviso(url))

    def test_fijar_esta_no_sale_del_sitio(self):
        for volver in ('https://otro.example/', '//otro.example/', 'javascript:alert(1)', '/\\otro.example', ''):
            with self.subTest(volver=volver):
                self.assertRedirects(self.fijar(self.alfa, volver=volver), reverse('empresa_lista'))

    def test_el_aviso_no_sale_en_editar_empresa(self):
        self.fijar(self.alfa)
        url = reverse('empresa_editar', args=[self.beta.pk])
        self.assertIsNone(self.aviso(url))
        respuesta = self.client.post(url, {'nombre': ''})  # Tampoco con errores.
        self.assertEqual(respuesta.status_code, 200)
        self.assertIsNone(self.texto_aviso(respuesta))

    def test_el_aviso_no_sale_en_gerentes(self):
        """En gerentes/<id>/empresas/ el número es del gerente, aunque coincida con el de una empresa."""
        gerente = get_user_model().objects.create_user(
            pk=self.beta.pk + 1000, username='gerente', password=CLAVE
        )
        PerfilUsuario.objects.create(usuario=gerente, rol=Rol.GERENTE)
        homonima = Empresa.objects.create(
            pk=gerente.pk, nombre='Mismo numero', unidad_medida='cajas', tipo_periodo=TipoPeriodo.MENSUAL
        )
        servicios.asignar_empresa(self.usuario, homonima)
        servicios.asignar_empresa(gerente, self.beta)
        self.fijar(self.alfa)
        for url in (
            reverse('gerente_editar', args=[gerente.pk]), reverse('gerente_lista'), reverse('gerente_crear')
        ):
            with self.subTest(url=url):
                self.assertIsNone(self.aviso(url))

    def test_el_aviso_no_sale_en_las_paginas_sin_empresa(self):
        self.fijar(self.alfa)
        for nombre in ('inicio', 'empresa_lista', 'empresa_crear', 'cambiar_clave'):
            with self.subTest(url=nombre):
                self.assertIsNone(self.aviso(reverse(nombre)))

    def test_al_agregar_un_producto_usa_la_empresa_de_su_categoria(self):
        """La dirección trae el número de la categoría, que puede ser también el de otra empresa."""
        self.fijar(self.alfa)
        categoria = Categoria.objects.create(pk=self.alfa.pk, empresa=self.beta, nombre='Ropa', orden=1)
        url = reverse('producto_crear', args=[categoria.pk])
        lista = reverse('categoria_lista', args=[self.beta.pk])
        respuesta = self.client.post(url, {f'producto-{categoria.pk}-nombre': ''})
        self.assertEqual(self.texto_aviso(respuesta), 'Estás viendo Beta. La empresa fijada es Alfa. Fijar esta')
        # Esa dirección solo acepta POST: "Fijar esta" vuelve a la lista de categorías.
        self.assertContains(respuesta, f'name="volver" value="{lista}"')
        respuesta = self.client.post(url, {f'producto-{categoria.pk}-nombre': 'Camisa'})
        self.assertRedirects(respuesta, lista)
        self.assertEqual(categoria.productos.get().nombre, 'Camisa')
        # Si la fijada es la de la categoría, no avisa.
        self.fijar(self.beta)
        respuesta = self.client.post(url, {f'producto-{categoria.pk}-nombre': ''})
        self.assertEqual(respuesta.status_code, 200)
        self.assertIsNone(self.texto_aviso(respuesta))

    def test_error_al_agregar_una_categoria(self):
        self.fijar(self.alfa)
        respuesta = self.client.post(reverse('categoria_crear', args=[self.beta.pk]), {'nombre': ''})
        self.assertContains(
            respuesta, f'name="volver" value="{reverse("categoria_lista", args=[self.beta.pk])}"'
        )

    def test_los_nombres_se_escapan(self):
        Empresa.objects.filter(pk=self.alfa.pk).update(nombre='<b>Uno</b>')
        self.fijar(self.alfa)
        respuesta = self.client.get(reverse('resumen'), {'empresa': self.beta.pk})
        self.assertNotContains(respuesta, '<b>Uno</b>')
        self.assertContains(respuesta, '&lt;b&gt;Uno&lt;/b&gt;', count=3)  # Dos en el menú y una en el aviso.

    # Manda la dirección, también al guardar

    def datos_de(self, empresa):
        """Todas las filas guardadas de una empresa, en todas las tablas."""
        consultas = [
            Empresa.objects.filter(pk=empresa.pk),
            Categoria.objects.filter(empresa=empresa),
            Producto.objects.filter(categoria__empresa=empresa),
            Presupuesto.objects.filter(empresa=empresa),
            VentaHistorica.objects.filter(periodo__presupuesto__empresa=empresa),
            DetalleProyeccion.objects.filter(proyeccion__presupuesto__empresa=empresa),
        ] + [
            modelo.objects.filter(presupuesto__empresa=empresa)
            for modelo in (PeriodoHistorico, PrecioLinea, ParticipacionManual, Proyeccion,
                           DescuentoLinea, Disponibilidad)
        ]
        return [list(consulta.order_by('pk').values()) for consulta in consultas]

    def enviar(self, pagina, datos, marca):
        """Envía el formulario de la página que tiene `marca`, a la dirección que él indica."""
        html = self.client.get(pagina).content.decode()
        formularios = [f for f in re.findall(r'<form.*?</form>', html, re.S) if marca in f]
        self.assertEqual(len(formularios), 1, f'{pagina}: {marca}')
        accion = re.match(r'<form[^>]*? action="([^"]+)"', formularios[0])
        respuesta = self.client.post(accion.group(1) if accion else pagina, datos)
        self.assertEqual(respuesta.status_code, 302, f'{pagina}: {marca}')

    def test_guardar_en_otra_no_toca_la_fijada(self):
        """Cada formulario de las diez pantallas; la recta y el resumen no tienen."""
        fijada = self.completa('Fijada')
        otra = self.completa('Otra')  # Desde aquí, self.claves son las de esta.
        self.fijar(fijada)
        ropa, camisa = self.claves['Ropa / Camisa']
        falda, pan = self.claves['Ropa / Falda'][1], self.claves['Pan'][0]
        unidades = {f'unidades_{ropa}_{camisa}': 60, f'unidades_{ropa}_{falda}': 10, f'unidades_{pan}_0': 25}
        porcentajes = {
            f'porcentaje_{ropa}_0': 70, f'porcentaje_{pan}_0': 30,
            f'porcentaje_{ropa}_{camisa}': 20, f'porcentaje_{ropa}_{falda}': 80,
        }
        historial = f'/empresas/{otra.pk}/historial/'
        participacion = f'/participacion/?empresa={otra.pk}'
        # Página, datos y un texto que identifica su formulario. Las líneas nuevas van al
        # final, porque los demás formularios piden los datos de todas.
        envios = [
            (f'{historial}1/editar/', {'etiqueta': 'Enero', **unidades}, 'name="etiqueta"'),
            (f'/empresas/{otra.pk}/precios/', {f'precio_{pan}_0': '7'}, 'Guardar precios'),
            (f'/proyeccion/unidades/?empresa={otra.pk}', {'horizonte': 4}, 'name="horizonte"'),
            (participacion, {'accion': 'usar_calculada'}, 'usar_calculada'),
            (participacion, {'accion': 'usar_manual'}, 'usar_manual'),
            (f'{participacion}&editar=1', {'accion': 'guardar_manual', **porcentajes}, 'guardar_manual'),
            (f'/descuentos/?empresa={otra.pk}', {f'descuento_{pan}_0_6': '9'}, f'descuento_{pan}_0_6'),
            (f'/contado-credito/?empresa={otra.pk}', {'porcentaje': '35'}, 'name="porcentaje"'),
            (f'/disponibilidad/?empresa={otra.pk}', {'disponibilidad_6': '77'}, 'name="disponibilidad_6"'),
            (historial, {}, 'id="eliminar-ultimo"'),
            (f'{historial}nuevo/', {'etiqueta': 'Junio', **unidades}, 'name="etiqueta"'),
            (f'/empresas/{otra.pk}/categorias/', {'nombre': 'Nueva'}, 'Agregar categoría</button>'),
            (f'/empresas/{otra.pk}/categorias/', {f'producto-{ropa}-nombre': 'Gorra'}, f'producto-{ropa}-nombre'),
        ]
        for pagina, datos, marca in envios:
            with self.subTest(pagina=pagina, formulario=marca):
                antes_fijada, antes_otra = self.datos_de(fijada), self.datos_de(otra)
                self.enviar(pagina, datos, marca)
                self.assertNotEqual(self.datos_de(otra), antes_otra)
                self.assertEqual(self.datos_de(fijada), antes_fijada)
        self.comprobar_fijada(fijada)

    def test_un_post_sin_empresa_no_guarda_en_la_fijada(self):
        fijada = self.completa('Fijada')
        self.fijar(fijada)
        antes = self.datos_de(fijada)
        pan = self.claves['Pan'][0]
        for nombre, datos in {
            'proyeccion_unidades': {'horizonte': 7},
            'participacion': {'accion': 'usar_calculada'},
            'descuentos': {f'descuento_{pan}_0_6': '50'},
            'contado_credito': {'porcentaje': '1'},
            'disponibilidad': {'disponibilidad_6': '1'},
        }.items():
            with self.subTest(url=nombre):
                self.assertEqual(self.client.post(reverse(nombre), datos).status_code, 302)
                self.assertEqual(self.datos_de(fijada), antes)

    def test_una_direccion_no_valida_no_abre_la_fijada(self):
        self.fijar(self.alfa)
        for nombre in ('proyeccion', 'participacion', 'descuentos', 'contado_credito', 'disponibilidad', 'resumen'):
            for valor in ('abc', self.ajena.pk):
                with self.subTest(url=nombre, valor=valor):
                    respuesta = self.client.get(reverse(nombre), {'empresa': valor})
                    self.assertEqual(respuesta.status_code, 404)


class PestanasProyeccionTests(DatosPresupuesto, TestCase):
    """F-A21 (TI-00.6): "Proyección" y "Cómo se calculó" son dos pestañas de la misma empresa."""

    PESTANAS = [('proyeccion_unidades', 'Proyección'), ('proyeccion', 'Cómo se calculó')]
    VENTAS = {'General': [10, 20, 30, 40, 50]}

    def pestanas(self, respuesta):
        """(dirección, texto, si es la activa) de cada pestaña."""
        html = respuesta.content.decode()
        (barra,) = re.findall(r'<nav class="pestanas"[^>]*>(.*?)</nav>', html, re.S)
        return [
            (direccion, texto, 'aria-current="page"' in otros)
            for direccion, otros, texto in re.findall(r'<a href="([^"]+)"([^>]*)>([^<]+)</a>', barra)
        ]

    def comprobar_pestanas(self, activa):
        """Abre la pestaña y comprueba las dos: la activa y a dónde lleva cada una."""
        respuesta = self.client.get(self.url_de(activa))
        self.assertEqual(respuesta.status_code, 200)
        self.assertEqual(self.pestanas(respuesta), [
            (self.url_de(nombre), texto, nombre == activa) for nombre, texto in self.PESTANAS
        ])
        return respuesta

    def tarjetas(self):
        """{dirección: texto} de las tarjetas para elegir empresa."""
        html = self.client.get(reverse('proyeccion_unidades')).content.decode()
        return {
            direccion: ' '.join(re.sub(r'<[^>]+>', ' ', tarjeta).split())
            for direccion, tarjeta in re.findall(
                r'<a class="tarjeta-elegir" href="([^"]+)">(.*?)</a>', html, re.S
            )
        }

    def test_las_dos_pestanas_llevan_a_la_misma_empresa(self):
        self.crear(self.VENTAS)
        for momento in ('sin proyectar', 'proyectada'):
            for nombre, _ in self.PESTANAS:
                with self.subTest(momento=momento, pestana=nombre):
                    respuesta = self.comprobar_pestanas(nombre)
                    self.assertContains(
                        respuesta, '<h1 class="titulo-pagina">Proyección de Empresa de prueba</h1>', count=1
                    )
                    # Los botones que cambiaban de pantalla ya no hacen falta.
                    self.assertNotContains(respuesta, 'Ver la recta')
                    self.assertNotContains(respuesta, 'Ir a proyectar')
                    # El menú sigue marcando "Proyección" en las dos.
                    self.assertContains(
                        respuesta,
                        '<a href="/proyeccion/unidades/" class="menu-opcion activa" aria-current="page">',
                        count=1,
                    )
            self.proyectar()

    def test_con_menos_de_5_periodos_tambien_salen(self):
        self.crear({'General': [10, 20, 30, 40]})
        for nombre, _ in self.PESTANAS:
            with self.subTest(pestana=nombre):
                self.assertContains(self.comprobar_pestanas(nombre), 'hay 4.')

    def test_la_descripcion_usa_el_periodo_y_la_unidad_de_la_empresa(self):
        self.crear(self.VENTAS)
        casos = {
            TipoPeriodo.SEMANAL: 'las próximas semanas',
            TipoPeriodo.MENSUAL: 'los próximos meses',
            TipoPeriodo.TRIMESTRAL: 'los próximos trimestres',
            TipoPeriodo.ANUAL: 'los próximos años',
        }
        for tipo, periodos in casos.items():
            Empresa.objects.filter(pk=self.empresa.pk).update(tipo_periodo=tipo, unidad_medida='litros')
            for nombre, _ in self.PESTANAS:
                with self.subTest(tipo=tipo, pestana=nombre):
                    self.assertContains(
                        self.client.get(self.url_de(nombre)),
                        f'Ventas esperadas en {periodos}, en litros, según las ventas registradas.',
                    )

    def test_empresa_sin_presupuesto_principal(self):
        """El menú entra por "Proyección": avisa, igual que la recta, en lugar de dar 404."""
        self.empresa = Empresa.objects.create(nombre='Sin presupuesto')
        for nombre, _ in self.PESTANAS:
            with self.subTest(pestana=nombre):
                respuesta = self.comprobar_pestanas(nombre)
                self.assertContains(respuesta, 'no tiene un «Presupuesto principal»', count=1)
                self.assertNotContains(respuesta, 'name="horizonte"')
        for datos in ({'horizonte': 3}, {'accion': 'guardar_referencia'}):
            with self.subTest(datos=datos):
                respuesta = self.client.post(self.url_de('proyeccion_unidades'), datos)
                self.assertContains(respuesta, 'no tiene un «Presupuesto principal»', count=1)

    # Elegir una empresa

    def test_elegir_empresa(self):
        self.crear(self.VENTAS)
        proyectada = self.url_de('proyeccion_unidades')
        self.proyectar()
        Empresa.objects.filter(pk=self.empresa.pk).update(nombre='Norte')
        self.crear({'General': [7]})
        sin_proyectar = self.url_de('proyeccion_unidades')
        Empresa.objects.filter(pk=self.empresa.pk).update(nombre='Sur', tipo_periodo=TipoPeriodo.SEMANAL)
        nueva = crear_empresa('Zona', 'cajas', TipoPeriodo.ANUAL)
        self.assertEqual(self.tarjetas(), {
            proyectada: 'N Norte 5 meses registrados Con proyección',
            sin_proyectar: 'S Sur 1 semana registrada Faltan 4 semanas',
            f"{reverse('proyeccion_unidades')}?empresa={nueva.pk}": 'Z Zona Anual Falta registrar el historial',
        })

    def test_elegir_empresa_dice_cuantos_periodos_faltan(self):
        """Con historial pero sin el mínimo para proyectar; con el mínimo, "Sin proyección"."""
        casos = [
            (TipoPeriodo.SEMANAL, 2, '2 semanas registradas Faltan 3 semanas'),
            (TipoPeriodo.MENSUAL, 4, '4 meses registrados Falta 1 mes'),
            (TipoPeriodo.ANUAL, 1, '1 año registrado Faltan 4 años'),
            (TipoPeriodo.TRIMESTRAL, 5, '5 trimestres registrados Sin proyección'),
        ]
        for numero, (tipo, cantidad, texto) in enumerate(casos):
            with self.subTest(tipo=tipo, cantidad=cantidad):
                self.crear({'General': [10] * cantidad})
                Empresa.objects.filter(pk=self.empresa.pk).update(nombre=f'E{numero}', tipo_periodo=tipo)
                self.assertEqual(
                    self.tarjetas()[self.url_de('proyeccion_unidades')], f'E E{numero} {texto}'
                )

    def test_elegir_empresa_con_proyeccion_y_pocos_periodos(self):
        """Si ya hay una proyección guardada, se dice eso aunque después se quiten periodos."""
        self.crear(self.VENTAS)
        self.proyectar()
        servicios.eliminar_ultimo_periodo(self.presupuesto)
        (texto,) = self.tarjetas().values()
        self.assertEqual(texto, 'E Empresa de prueba 4 meses registrados Con proyección')

    def test_elegir_empresa_cuenta_el_historial_de_hoy(self):
        """Un periodo registrado después de proyectar también cuenta."""
        self.crear(self.VENTAS)
        self.proyectar()
        self.presupuesto.periodos_historicos.create(numero=6, etiqueta='Periodo 6')
        (texto,) = self.tarjetas().values()
        self.assertEqual(texto, 'E Empresa de prueba 6 meses registrados Con proyección')

    def test_elegir_empresa_sin_empresas(self):
        respuesta = self.client.get(reverse('proyeccion_unidades'))
        self.assertContains(respuesta, 'Todavía no hay empresas registradas.')
        self.assertContains(respuesta, f'href="{reverse("empresa_crear")}"')


class ComoSeCalculoTests(DatosPresupuesto, TestCase):
    """F-A21 (TI-00.6), parte 2: los cuatro cuadros de "Cómo se calculó"."""

    def ver(self):
        return self.client.get(self.url_de('proyeccion'))

    def texto(self, respuesta=None):
        """Lo que se lee en la pantalla, sin etiquetas y con un solo espacio."""
        html = (respuesta or self.ver()).content.decode()
        return ' '.join(re.sub(r'<[^>]+>', ' ', html).split())

    def empresa_con(self, **cambios):
        Empresa.objects.filter(pk=self.empresa.pk).update(**cambios)

    def test_cuatro_cuadros_numerados(self):
        self.crear({'General': [10, 20, 30, 40, 50]})
        self.assertEqual(
            re.findall(
                r'<span class="cuadro-numero" aria-hidden="true">(\d)</span>.*?<h2[^>]*>(.*?)</h2>',
                self.ver().content.decode(), re.S,
            ),
            [('1', 'Historial y sumas'), ('2', 'Pendiente e intercepto'),
             ('3', 'Ecuación de la recta'), ('4', 'Confiabilidad')],
        )

    def test_palabras_del_periodo_y_unidad_de_la_empresa(self):
        self.crear({'General': [10, 20, 30, 40, 50]})
        for tipo, uno in ((TipoPeriodo.SEMANAL, 'semana'), (TipoPeriodo.MENSUAL, 'mes'),
                          (TipoPeriodo.TRIMESTRAL, 'trimestre'), (TipoPeriodo.ANUAL, 'año')):
            self.empresa_con(tipo_periodo=tipo, unidad_medida='litros')
            respuesta = self.ver()
            texto = self.texto(respuesta)
            self.assertContains(respuesta, f'<th scope="col">{uno.capitalize()}</th>')
            for frase in (
                f'Y es el total de litros de cada {uno}. X es su número de orden.',
                f'Con ella se proyecta cada {uno}.',
                f'Ŷ es lo que marca la recta en cada {uno}.',
                # La interpretación es la de calculos, sin cambiar palabras (D-A1).
                'Cada periodo se venden en promedio 10,0000 unidades más.',
            ):
                with self.subTest(tipo=tipo, frase=frase):
                    self.assertIn(frase, texto)

    # El ejemplo

    def test_ejemplo_con_cp_01(self):
        """El primer periodo por proyectar, con el valor de CP-03."""
        self.caso_1()
        for numero, mes in ((4, 'Abril 2026'), (5, 'Mayo 2026')):
            self.presupuesto.periodos_historicos.filter(numero=numero).update(etiqueta=mes)
        self.assertIn(
            'Ejemplo, junio 2026 (X = 6): 760,0000 + 80,0000 × 6 = 1 240,0000, '
            'que se redondea a 1 240 unidades.',
            self.texto(),
        )

    def test_ejemplo_con_los_signos(self):
        """Con b o a negativas y con un resultado negativo no queda "+ −" ni el guion del teclado."""
        casos = [
            # b negativa y resultado negativo: se muestra tal cual, sin cambiarlo por 0.
            ([90, 70, 50, 30, 10], '110,0000 − 20,0000 × 6 = −10,0000, que se redondea a −10 unidades.'),
            # a negativa.
            ([0, 0, 0, 10, 10], '−5,0000 + 3,0000 × 6 = 13,0000, que se redondea a 13 unidades.'),
            # b = 0.
            ([10] * 5, '10,0000 + 0,0000 × 6 = 10,0000, que se redondea a 10 unidades.'),
            # Entre −1 y 0: el signo no se pierde.
            ([8, 6, 5, 3, 1], '9,7000 − 1,7000 × 6 = −0,5000, que se redondea a −1 unidades.'),
        ]
        for serie, ejemplo in casos:
            with self.subTest(serie=serie):
                self.crear({'General': serie})
                self.empresa_con(nombre=f'Empresa {serie}')
                texto = self.texto()
                self.assertIn(ejemplo, texto)
                self.assertNotIn('+ −', texto)
                self.assertNotRegex(texto, r'[=ab] ?-\d|= -')

    def test_pendiente_intercepto_y_ecuacion_con_signo_menos(self):
        self.crear({'General': [0, 0, 0, 10, 10]})
        self.assertIn('a = −5,0000', self.texto())
        self.assertIn('Y = −5,0000 + 3,0000X', self.texto())
        self.empresa_con(nombre='Otra')
        self.crear({'General': [90, 70, 50, 30, 10]})
        self.assertIn('b = −20,0000', self.texto())
        self.assertIn('Y = 110,0000 − 20,0000X', self.texto())

    def test_ejemplo_con_a_y_b_completos(self):
        """Con a y b de 4 decimales daría otro resultado; el ejemplo da el que se proyecta."""
        self.crear({'General': [10000, 10000, 10000, 10000, 10000, 10001]})
        # b = 1/7 y a = 9999,6667: a mano, con 4 decimales, saldría 10 000,6670.
        self.assertIn('× 7 = 10 000,6667, que se redondea a 10 001 unidades.', self.texto())
        self.proyectar(horizonte=1)
        self.assertEqual(
            DetalleProyeccion.objects.get(proyeccion__presupuesto=self.presupuesto, categoria=None).unidades,
            10001,
        )

    # Avisos

    def test_aviso_de_pendiente_de_recalcular(self):
        self.crear({'General': [10, 20, 30, 40, 50]})
        titulo = 'La proyección está pendiente de recalcular.'
        propio = (
            'Estos números salen del historial de hoy y pueden no coincidir con los de "Proyección", '
            'que muestra la última guardada.'
        )
        self.assertNotIn(titulo, self.texto())
        self.proyectar()
        self.assertNotIn(titulo, self.texto())
        servicios.eliminar_ultimo_periodo(self.presupuesto)
        # Sin recta no hay números que comparar: solo dice dónde está lo guardado.
        texto = self.texto()
        self.assertEqual(texto.count(titulo), 1)
        self.assertNotIn(propio, texto)
        self.assertIn('En "Proyección" se sigue viendo la última guardada.', texto)
        self.assertIn('hay 4.', texto)
        servicios.agregar_periodo(self.presupuesto, 'M5', dict.fromkeys(self.claves.values(), 70))
        respuesta = self.ver()
        texto = self.texto(respuesta)
        self.assertEqual(texto.count(titulo), 1)
        self.assertIn(propio, texto)
        self.assertNotIn('Ir a proyectar otra vez', texto)

    def test_valor_de_referencia_al_final(self):
        self.crear({'General': [10, 20, 30, 40, 50]})
        self.assertNotIn('Valor de referencia', self.texto())
        nota = 'Se muestra aparte y no reemplaza los valores calculados.'
        for a, b, esperado in ((Decimal('3'), Decimal('-2.5'), 'a = 3,0000 y b = −2,5000.'),
                               (Decimal('3'), None, 'a = 3,0000.'),
                               (None, Decimal('0'), 'b = 0,0000.')):
            with self.subTest(a=a, b=b):
                Presupuesto.objects.filter(pk=self.presupuesto.pk).update(a_referencia=a, b_referencia=b)
                self.assertIn(f'Valor de referencia: {esperado} {nota}', self.texto())

    # b o a que son 0 salvo por la precisión

    def test_un_cero_no_lleva_signo_menos(self):
        """Con estas ventas a vale 0, pero la división da −0,00…01."""
        self.crear({'General': [0, 2, 0, 9, 9, 3, 6]})
        self.proyectar()
        texto = self.texto()
        for frase in ('a = 0,0000', 'Y = 0,0000 + 1,0357X', '0,0000 + 1,0357 × 8 = 8,2857'):
            self.assertIn(frase, texto)
        # "Proyección" ya no escribe la ecuación (F-A21): ahí la a se ve en la comparación.
        for pantalla, frase in (('proyeccion', '0,0000 + 1,0357X'), ('resumen', '0,0000 + 1,0357X'),
                                ('proyeccion_unidades', 'Oficial 0,0000 1,0357')):
            with self.subTest(pantalla=pantalla):
                texto = ' '.join(self.texto(self.client.get(self.url_de(pantalla))).split())
                self.assertNotRegex(texto, '[-−]0,0000')
                self.assertIn(frase, texto)

    def test_una_pendiente_casi_cero_y_negativa(self):
        """La ecuación, el ejemplo y la interpretación dicen lo mismo: ni "−0,0000" ni "menos"."""
        casi = replace(views.calcular_recta([10] * 5), b=Decimal('-1E-27'))
        self.crear({'General': [10] * 5})
        with patch('web.views.calcular_recta', return_value=casi):
            texto = self.texto()
        for frase in ('b = 0,0000', 'Y = 10,0000 + 0,0000X', '10,0000 + 0,0000 × 6 = 10,0000',
                      'Cada periodo se venden en promedio 0,0000 unidades más.'):
            self.assertIn(frase, texto)


class ParteDeArribaProyeccionTests(DatosPresupuesto, TestCase):
    """F-A21 (TI-00.6), parte 3: avisos, tarjetas, fila para proyectar y primera vez."""

    PENDIENTE = 'La proyección está pendiente de recalcular.'
    BAJA = 'La confiabilidad es baja.'
    NEGATIVOS = 'La proyección tiene valores negativos y no se guardó.'
    GRANDES = 'La proyección no se guardó: hay cifras demasiado grandes.'
    CORTO = 'No se puede proyectar.'
    PRIMERA = 'Todavía no hay una proyección'

    def ver(self):
        return self.client.get(self.url_de('proyeccion_unidades'))

    def enviar(self, horizonte):
        return self.client.post(self.url_de('proyeccion_unidades'), {'horizonte': horizonte})

    def texto(self, respuesta):
        html = respuesta.content.decode()
        return ' '.join(re.sub(r'<[^>]+>', ' ', html).split())

    def tarjetas(self, respuesta=None):
        """[(valor, detalle)] de las tarjetas, en orden."""
        return re.findall(
            r'<div class="tarjeta-dato">\s*<strong>(.*?)</strong>\s*<span>(.*?)</span>\s*</div>',
            (respuesta or self.ver()).content.decode(), re.S,
        )

    def avisos(self, respuesta):
        """Los títulos de los avisos, en el orden en que se leen."""
        return re.findall(
            r'<div class="aviso aviso-(?:error|advertencia)"[^>]*>.*?<strong>(.*?)</strong>',
            respuesta.content.decode(), re.S,
        )

    def empresa_con(self, **cambios):
        Empresa.objects.filter(pk=self.empresa.pk).update(**cambios)

    def nombrar(self, *nombres):
        for numero, nombre in enumerate(nombres, start=1):
            self.presupuesto.periodos_historicos.filter(numero=numero).update(etiqueta=nombre)

    def pendiente(self):
        """Quita y agrega un periodo: queda pendiente, con el mismo mínimo de periodos."""
        servicios.eliminar_ultimo_periodo(self.presupuesto)
        servicios.agregar_periodo(self.presupuesto, 'M5', dict.fromkeys(self.claves.values(), 70))

    # Tarjetas

    def test_tarjetas_con_cp_01_y_cp_03(self):
        self.caso_1()
        self.nombrar('Enero', 'Febrero', 'Marzo', 'Abril', 'Mayo')
        self.proyectar()
        self.assertEqual(self.tarjetas(), [
            ('3 960 unidades', 'en total, de junio a agosto'),
            ('+80,0 unidades', 'cada mes, en promedio'),
            ('Alta', 'confiabilidad (R² = 0,9907)'),
        ])

    def test_tarjetas_con_un_solo_periodo_y_otro_tipo(self):
        self.crear({'General': [10, 20, 30, 40, 50]})
        self.empresa_con(tipo_periodo=TipoPeriodo.SEMANAL, unidad_medida='cajas')
        self.nombrar('Semana 1', 'Semana 2', 'Semana 3', 'Semana 4', 'Semana 5')
        self.proyectar(1)
        self.assertEqual(self.tarjetas()[:2], [
            ('60 cajas', 'en total, en Semana 6'), ('+10,0 cajas', 'cada semana, en promedio'),
        ])
        self.empresa_con(tipo_periodo=TipoPeriodo.MENSUAL)
        self.nombrar('Febrero', 'Marzo', 'Abril', 'Mayo', 'Junio')
        self.proyectar(1)
        self.assertEqual(self.tarjetas()[0], ('60 cajas', 'en total, en julio'))

    def test_tarjeta_de_la_pendiente(self):
        """Signo y 1 decimal; 0 sin signo; 4 decimales si con 1 se vería 0,0 sin serlo."""
        self.crear({'General': [10, 20, 30, 40, 50]})
        self.proyectar()
        casos = [
            ('-5.88571429', '−5,9'), ('8.65', '+8,7'), ('1234.56', '+1 234,6'), ('0.05', '+0,1'),
            ('0', '0'), ('0.0412', '+0,0412'), ('-0.0412', '−0,0412'), ('-0.00000001', '0'),
        ]
        for b, texto in casos:
            with self.subTest(b=b):
                self.presupuesto.proyecciones.update(b=Decimal(b))
                self.assertEqual(self.tarjetas()[1], (f'{texto} unidades', 'cada mes, en promedio'))

    def test_tarjeta_de_la_confiabilidad(self):
        for numero, (serie, r2, nivel, _) in enumerate(SeccionConfiabilidad.NIVELES):
            with self.subTest(serie=serie):
                self.crear({'General': serie})
                self.empresa_con(nombre=f'E{numero}')
                self.proyectar()
                detalle = 'confiabilidad' if r2 == 'No aplica' else f'confiabilidad ({r2})'
                self.assertEqual(self.tarjetas()[2], (nivel, detalle))
        # Guardada antes de que existiera el R².
        self.presupuesto.proyecciones.update(
            r2=None, confiabilidad=Proyeccion.Confiabilidad.NO_APLICA, b=Decimal('3')
        )
        self.assertEqual(self.tarjetas()[2], ('Sin calcular', 'confiabilidad'))

    def test_tarjetas_de_la_guardada_y_no_del_historial_de_hoy(self):
        self.caso_1()
        antes = self.tarjetas()
        self.assertEqual(len(antes), 3)
        self.pendiente()
        self.assertEqual(self.tarjetas(), antes)

    # Avisos

    def test_sin_nada_que_avisar(self):
        self.caso_1()
        self.assertEqual(self.avisos(self.ver()), [])

    def test_varios_avisos_juntos_y_sin_repetir(self):
        self.crear({'General': [200, 230, 210, 250, 240]})
        self.precios({'General': '1'})  # Sin precio saldría también su aviso, más abajo.
        self.proyectar()
        self.assertEqual(self.avisos(self.ver()), [self.BAJA])
        servicios.eliminar_ultimo_periodo(self.presupuesto)
        self.assertEqual(self.avisos(self.ver()), [self.CORTO, self.PENDIENTE, self.BAJA])
        servicios.agregar_periodo(self.presupuesto, 'M5', dict.fromkeys(self.claves.values(), 2147483647))
        respuesta = self.enviar(3)
        self.assertEqual(self.avisos(respuesta), [self.GRANDES, self.PENDIENTE, self.BAJA])
        self.assertEqual(self.texto(respuesta).count('Sigue guardada la proyección anterior.'), 1)
        self.assertEqual(len(self.tarjetas(respuesta)), 3)

    def test_aviso_sin_confiabilidad_guardada_no_lleva_boton(self):
        """El botón abriría esta misma pantalla; en "Resumen" sí hace falta."""
        self.caso_1()
        self.presupuesto.proyecciones.update(r2=None, confiabilidad=Proyeccion.Confiabilidad.NO_APLICA)
        titulo = 'Esta proyección no tiene su confiabilidad calculada.'
        respuesta = self.ver()
        self.assertEqual(self.avisos(respuesta), [titulo])
        self.assertNotContains(respuesta, 'Ir a proyectar otra vez')
        self.assertContains(self.client.get(self.url_de('resumen')), 'Ir a proyectar otra vez', count=1)

    # Fila para proyectar

    def casilla(self, respuesta):
        (casilla,) = re.findall(r'<input[^>]*name="horizonte"[^>]*>', respuesta.content.decode())
        return casilla

    def test_fila_para_proyectar(self):
        self.crear({'General': [10, 20, 30, 40, 50]})
        self.proyectar()
        for tipo, varios in ((TipoPeriodo.SEMANAL, 'Semanas'), (TipoPeriodo.MENSUAL, 'Meses'),
                             (TipoPeriodo.TRIMESTRAL, 'Trimestres'), (TipoPeriodo.ANUAL, 'Años')):
            with self.subTest(tipo=tipo):
                self.empresa_con(tipo_periodo=tipo)
                respuesta = self.ver()
                self.assertContains(
                    respuesta, f'<label for="id_horizonte">{varios} a proyectar</label>', count=1
                )
                self.assertContains(respuesta, '>De 1 a 12</small>', count=1)
                self.assertContains(respuesta, 'Guardada el ', count=1)
                self.assertNotContains(respuesta, self.PRIMERA)

    def test_horizonte_no_valido(self):
        """El error junto a la casilla, lo escrito y el último resultado; no se guarda nada."""
        self.caso_1()
        antes = self.tarjetas()
        for valor in ('0', '13', '2.5', 'abc', ''):
            with self.subTest(valor=valor):
                respuesta = self.enviar(valor)
                self.assertContains(
                    respuesta,
                    '<small class="error-campo" id="id_horizonte_error">'
                    'Escribe un número entero de 1 a 12.</small>', count=1,
                )
                casilla = self.casilla(respuesta)
                if valor:
                    self.assertIn(f'value="{valor}"', casilla)
                else:
                    self.assertNotIn('value=', casilla)
                self.assertIn('aria-invalid="true"', casilla)
                self.assertIn('id_horizonte_error', casilla)
                self.assertIn(' autofocus', casilla)
                # Con type="number" el navegador borraría lo que no es un número.
                self.assertIn('type="text"', casilla)
                self.assertEqual(self.tarjetas(respuesta), antes)
                self.assertContains(respuesta, LISTA, count=1)
                self.assertContains(respuesta, 'id="comparar"')
                self.assertEqual(self.presupuesto.proyecciones.count(), 1)
                self.presupuesto.refresh_from_db()
                self.assertEqual(self.presupuesto.horizonte, 3)
        self.assertNotIn('autofocus', self.casilla(self.ver()))

    # Primera vez

    def test_primera_vez(self):
        self.crear({'General': [10, 20, 30, 40, 50, 60]})
        self.nombrar('Enero', 'Febrero', 'Marzo', 'Abril', 'Mayo', 'Junio')
        respuesta = self.ver()
        texto = self.texto(respuesta)
        self.assertContains(respuesta, f'<h2 id="titulo-primera">{self.PRIMERA}</h2>', count=1)
        self.assertIn('Se calcula con las 6 ventas mensuales que registraste, de enero a junio.', texto)
        self.assertIn('Mientras más lejana es la proyección, mayor es la incertidumbre.', texto)
        self.assertIn('value="3"', self.casilla(respuesta))
        for ajeno in ('Guardada el', LISTA, 'tarjeta-dato', '<table'):
            self.assertNotContains(respuesta, ajeno)
        self.assertEqual(self.avisos(respuesta), [])
        for tipo, ventas in ((TipoPeriodo.SEMANAL, 'semanales'), (TipoPeriodo.TRIMESTRAL, 'trimestrales'),
                             (TipoPeriodo.ANUAL, 'anuales')):
            with self.subTest(tipo=tipo):
                self.empresa_con(tipo_periodo=tipo)
                self.assertIn(f'las 6 ventas {ventas} que registraste', self.texto(self.ver()))

    def test_primera_vez_con_un_error(self):
        self.crear({'General': [10, 20, 30, 40, 50]})
        respuesta = self.enviar('13')
        self.assertContains(respuesta, self.PRIMERA, count=1)
        self.assertContains(respuesta, 'Escribe un número entero de 1 a 12.', count=1)
        self.assertIn('value="13"', self.casilla(respuesta))
        self.assertFalse(self.presupuesto.proyecciones.exists())

    # Lo que no se guarda

    def test_con_negativos_solo_avisos_y_tabla(self):
        self.crear({'General': [500, 400, 300, 200, 100]})
        for momento in ('sin guardada', 'con guardada'):
            with self.subTest(momento=momento):
                cuantas = self.presupuesto.proyecciones.count()
                respuesta = self.enviar(3)
                self.assertEqual(self.avisos(respuesta), [self.NEGATIVOS])
                self.assertEqual(self.tarjetas(respuesta), [])
                self.assertContains(respuesta, '<td class="celda-numero valor-negativo">−100</td>', count=1)
                self.assertContains(
                    respuesta, 'Sigue guardada la proyección anterior.', count=int(cuantas > 0)
                )
                for ajeno in (self.PRIMERA, 'Guardada el', 'Tendencia de las ventas', 'id="comparar"',
                              'Por categoría y producto'):
                    self.assertNotContains(respuesta, ajeno)
                # La casilla sigue, para probar con menos periodos.
                self.assertIn('value="3"', self.casilla(respuesta))
                self.assertEqual(self.presupuesto.proyecciones.count(), cuantas)
            self.proyectar(1)

    # Menos de 5 periodos

    def test_con_menos_de_5_periodos(self):
        self.caso_1()
        antes = self.tarjetas()
        servicios.eliminar_ultimo_periodo(self.presupuesto)
        respuesta = self.ver()
        self.assertNotContains(respuesta, 'name="horizonte"')
        self.assertEqual(self.tarjetas(respuesta), antes)
        self.assertContains(respuesta, 'Guardada el ', count=1)
        # Sin una guardada: solo el motivo.
        self.presupuesto.proyecciones.all().delete()
        respuesta = self.ver()
        self.assertEqual(self.tarjetas(respuesta), [])
        self.assertNotContains(respuesta, self.PRIMERA)
        self.assertContains(respuesta, self.CORTO, count=1)
