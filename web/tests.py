"""Pruebas funcionales de la plantilla base, el menú y el inicio de sesión (TI-01.3)."""

import re
from pathlib import Path

from django.conf import settings
from django.contrib.auth import get_user_model
from django.test import SimpleTestCase, TestCase
from django.urls import reverse

CLAVE = 'clave-de-prueba-2026'


def crear_usuario():
    return get_user_model().objects.create_user(
        username='usuario_prueba', password=CLAVE, first_name='Ana', last_name='Prueba'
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

    def test_solo_inicio_tiene_enlace_en_el_menu(self):
        enlaces = re.findall(r'<a [^>]*class="menu-opcion[^"]*"', self.html)
        self.assertEqual(len(enlaces), 1)
        self.assertIn('href="/"', enlaces[0])
        self.assertEqual(self.html.count('class="menu-opcion deshabilitada"'), 5)
        self.assertNotIn('href="#"', self.html)

    def test_menu_muestra_usuario_y_cerrar_sesion(self):
        self.assertContains(self.respuesta, 'Ana Prueba')
        self.assertContains(self.respuesta, 'action="/logout/"')
        self.assertContains(self.respuesta, 'Cerrar sesión')

    def test_usa_la_hoja_de_estilos_y_el_script_generales(self):
        self.assertContains(self.respuesta, 'web/css/estilos.css')
        self.assertContains(self.respuesta, 'web/js/principal.js')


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
            if archivo.is_file()
        ]
        self.assertTrue(archivos)
        for archivo in archivos:
            with self.subTest(archivo=archivo.name):
                texto = archivo.read_text(encoding='utf-8')
                self.assertIsNone(self.PROHIBIDOS.search(texto))
