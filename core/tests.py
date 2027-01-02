import json
import os
import subprocess
import sys
from decimal import Decimal
from io import StringIO
from unittest.mock import patch

from django.conf import settings
from django.contrib.auth import get_user_model
from django.contrib.auth.models import AnonymousUser
from django.contrib.auth.password_validation import validate_password
from django.core.exceptions import ValidationError
from django.core.management import CommandError, call_command
from django.db import IntegrityError, connection, transaction
from django.db.migrations.executor import MigrationExecutor
from django.test import Client, SimpleTestCase, TestCase, TransactionTestCase, override_settings
from django.test.utils import CaptureQueriesContext
from django.urls import reverse

from calculos.servicios import serie_total

from . import servicios
from .models import (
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
from .servicios import (
    MENSAJE_EMPRESA_AJENA,
    MENSAJE_FALTA_EMPRESA,
    MENSAJE_GERENTE_DESACTIVADO,
    MENSAJE_NO_ES_GERENTE,
    MENSAJE_PRIMER_PRODUCTO,
    PRESUPUESTO_PRINCIPAL,
    GerenteExistente,
    agregar_gerente,
    agregar_periodo,
    asignar_empresa,
    aviso_resumen,
    buscar_usuario,
    cambiar_clave_temporal,
    cambiar_modo_participacion,
    categoria_tiene_datos_como_linea,
    categorias_con_datos_como_linea,
    categorias_por_empresa,
    crear_categoria,
    crear_empresa,
    crear_gerente,
    crear_producto,
    crear_superadmin_inicial,
    cuatro_decimales,
    editar_periodo,
    eliminar_ultimo_periodo,
    empresa_tiene_datos,
    empresas_visibles,
    generar_clave_temporal,
    gerentes_visibles,
    guardar_descuentos,
    guardar_disponibilidad,
    guardar_empresas_gerente,
    guardar_porcentaje_contado,
    guardar_precios,
    guardar_valores_referencia,
    historial_por_empresa,
    lineas_sin_precio,
    lineas_venta,
    marcar_clave_temporal,
    numeros_panel,
    obtener_disponibilidad,
    obtener_historial,
    obtener_precios,
    obtener_proyeccion_referencia,
    periodo_anterior,
    periodos_con_ventas,
    precios_por_empresa,
    presupuesto_principal,
    quitar_empresa,
    resumen_historial,
    resumen_presupuesto,
    sugerir_etiqueta,
    rol_usuario,
    tarjetas_empresas,
    texto_ecuacion,
    tiene_clave_temporal,
    unidades_de_periodo,
    validar_clave_nueva,
)


class ModelosSprint1Test(TestCase):
    def setUp(self):
        self.empresa = Empresa.objects.create(
            nombre="Empresa Demo",
            unidad_medida="unidades",
            moneda="USD",
            tipo_periodo=TipoPeriodo.ANUAL,
        )
        self.presupuesto = Presupuesto.objects.create(empresa=self.empresa)
        self.categoria = Categoria.objects.create(empresa=self.empresa, nombre="Bebidas", orden=1)
        self.producto = Producto.objects.create(categoria=self.categoria, nombre="Jugo", orden=1)
        self.periodo = PeriodoHistorico.objects.create(
            presupuesto=self.presupuesto,
            numero=1,
            etiqueta="2026",
        )

    def test_tipo_periodo_incluye_anual(self):
        self.assertEqual(self.empresa.tipo_periodo, "ANUAL")
        self.assertIn("ANUAL", [opcion[0] for opcion in TipoPeriodo.choices])

    def test_presupuesto_valores_por_defecto_y_horizonte(self):
        self.assertEqual(self.presupuesto.nombre, "Presupuesto principal")
        self.assertEqual(self.presupuesto.horizonte, 3)
        self.assertEqual(self.presupuesto.modo_participacion, "CALCULADA")
        self.assertFalse(self.presupuesto.pendiente_recalculo)

        self.presupuesto.horizonte = 13
        with self.assertRaises(ValidationError):
            self.presupuesto.full_clean()

    def test_unicidad_empresa_categoria_producto(self):
        with self.assertRaises(IntegrityError):
            with transaction.atomic():
                Empresa.objects.create(nombre="Empresa Demo")

        with self.assertRaises(IntegrityError):
            with transaction.atomic():
                Categoria.objects.create(empresa=self.empresa, nombre="Bebidas")

        with self.assertRaises(IntegrityError):
            with transaction.atomic():
                Producto.objects.create(categoria=self.categoria, nombre="Jugo")

    def test_unicidad_venta_historica(self):
        VentaHistorica.objects.create(
            periodo=self.periodo,
            categoria=self.categoria,
            producto=self.producto,
            unidades=10,
        )
        with self.assertRaises(IntegrityError):
            with transaction.atomic():
                VentaHistorica.objects.create(
                    periodo=self.periodo,
                    categoria=self.categoria,
                    producto=self.producto,
                    unidades=20,
                )

        VentaHistorica.objects.create(
            periodo=self.periodo,
            categoria=self.categoria,
            producto=None,
            unidades=5,
        )
        with self.assertRaises(IntegrityError):
            with transaction.atomic():
                VentaHistorica.objects.create(
                    periodo=self.periodo,
                    categoria=self.categoria,
                    producto=None,
                    unidades=8,
                )

    def test_precio_y_participacion_validaciones(self):
        precio = PrecioLinea.objects.create(
            presupuesto=self.presupuesto,
            categoria=self.categoria,
            producto=self.producto,
            precio=Decimal("1.50"),
        )
        self.assertEqual(precio.precio, Decimal("1.50"))

        participacion = ParticipacionManual.objects.create(
            presupuesto=self.presupuesto,
            categoria=self.categoria,
            producto=self.producto,
            porcentaje=Decimal("0.6000"),
        )
        self.assertEqual(participacion.porcentaje, Decimal("0.6000"))

        precio_invalido = PrecioLinea(
            presupuesto=self.presupuesto,
            categoria=self.categoria,
            producto=None,
            precio=Decimal("0.00"),
        )
        with self.assertRaises(ValidationError):
            precio_invalido.full_clean()

    def test_proyeccion_decimal_y_detalle(self):
        proyeccion = Proyeccion.objects.create(
            presupuesto=self.presupuesto,
            n=5,
            suma_x=Decimal("15.000000"),
            suma_y=Decimal("5000.000000"),
            suma_x2=Decimal("55.000000"),
            suma_xy=Decimal("15800.000000"),
            a=Decimal("760.00000000"),
            b=Decimal("80.00000000"),
            r2=None,
            confiabilidad=Proyeccion.Confiabilidad.NO_APLICA,
            horizonte=3,
            vigente=True,
        )
        detalle = DetalleProyeccion.objects.create(
            proyeccion=proyeccion,
            numero_periodo=6,
            etiqueta="Junio",
            categoria=None,
            producto=None,
            participacion=Decimal("1.0000"),
            unidades=1240,
        )
        self.assertIsNone(proyeccion.r2)
        self.assertEqual(detalle.unidades, 1240)

    def test_unicidad_detalle_proyeccion(self):
        proyeccion = Proyeccion.objects.create(
            presupuesto=self.presupuesto,
            n=5,
            suma_x=Decimal("15.000000"),
            suma_y=Decimal("5000.000000"),
            suma_x2=Decimal("55.000000"),
            suma_xy=Decimal("15800.000000"),
            a=Decimal("760.00000000"),
            b=Decimal("80.00000000"),
            horizonte=3,
        )
        categoria_sin_productos = Categoria.objects.create(
            empresa=self.empresa, nombre="Snacks", orden=2
        )
        lineas = [
            (None, None, Decimal("1.0000")),  # fila del total
            (categoria_sin_productos, None, Decimal("0.4000")),  # categoria sin productos
            (self.categoria, self.producto, Decimal("0.6000")),  # producto
        ]
        for categoria, producto, participacion in lineas:
            DetalleProyeccion.objects.create(
                proyeccion=proyeccion,
                numero_periodo=6,
                etiqueta="Junio",
                categoria=categoria,
                producto=producto,
                participacion=participacion,
                unidades=100,
            )
            with self.assertRaises(IntegrityError):
                with transaction.atomic():
                    DetalleProyeccion.objects.create(
                        proyeccion=proyeccion,
                        numero_periodo=6,
                        etiqueta="Junio",
                        categoria=categoria,
                        producto=producto,
                        participacion=participacion,
                        unidades=200,
                    )

        # La misma linea en otro periodo si se permite.
        DetalleProyeccion.objects.create(
            proyeccion=proyeccion,
            numero_periodo=7,
            etiqueta="Julio",
            categoria=None,
            producto=None,
            participacion=Decimal("1.0000"),
            unidades=100,
        )
        self.assertEqual(proyeccion.detalles.count(), 4)

    def test_detalle_proyeccion_participacion_obligatoria(self):
        proyeccion = Proyeccion.objects.create(
            presupuesto=self.presupuesto,
            n=5,
            suma_x=Decimal("15.000000"),
            suma_y=Decimal("5000.000000"),
            suma_x2=Decimal("55.000000"),
            suma_xy=Decimal("15800.000000"),
            a=Decimal("760.00000000"),
            b=Decimal("80.00000000"),
            horizonte=3,
        )
        sin_participacion = DetalleProyeccion(
            proyeccion=proyeccion,
            numero_periodo=6,
            etiqueta="Junio",
            unidades=100,
        )
        with self.assertRaises(ValidationError):
            sin_participacion.full_clean()
        with self.assertRaises(IntegrityError):
            with transaction.atomic():
                sin_participacion.save()

        total = DetalleProyeccion.objects.create(
            proyeccion=proyeccion,
            numero_periodo=6,
            etiqueta="Junio",
            participacion=Decimal("1.0000"),
            unidades=100,
        )
        total.refresh_from_db()
        self.assertEqual(total.participacion, Decimal("1.0000"))


class CrearEmpresaTests(TestCase):
    def test_crea_empresa_con_moneda_usd(self):
        empresa = crear_empresa("Ferreteria Sol", "cajas", TipoPeriodo.TRIMESTRAL)
        empresa.refresh_from_db()
        self.assertEqual(empresa.nombre, "Ferreteria Sol")
        self.assertEqual(empresa.unidad_medida, "cajas")
        self.assertEqual(empresa.tipo_periodo, "TRIMESTRAL")
        self.assertEqual(empresa.moneda, "USD")

    def test_crea_un_solo_presupuesto_principal(self):
        empresa = crear_empresa("Ferreteria Sol", "unidades", TipoPeriodo.MENSUAL)
        presupuestos = empresa.presupuestos.all()
        self.assertEqual(presupuestos.count(), 1)
        self.assertEqual(presupuestos[0].nombre, "Presupuesto principal")
        self.assertEqual(presupuestos[0].horizonte, 3)

    def test_quita_espacios_al_inicio_y_al_final_del_nombre(self):
        empresa = crear_empresa("  Ferreteria Sol  ", "unidades", TipoPeriodo.MENSUAL)
        self.assertEqual(empresa.nombre, "Ferreteria Sol")

    def test_si_falla_no_queda_presupuesto_suelto(self):
        crear_empresa("Ferreteria Sol", "unidades", TipoPeriodo.MENSUAL)
        with self.assertRaises(IntegrityError):
            crear_empresa("Ferreteria Sol", "unidades", TipoPeriodo.ANUAL)
        self.assertEqual(Empresa.objects.count(), 1)
        self.assertEqual(Presupuesto.objects.count(), 1)


# Pruebas de participación (HU-12, TI-12.1). Usan la base de datos de prueba.

class EmpresaNombreYDatosTests(TestCase):
    """HU-02 (TI-02.2): nombre sin distinguir mayusculas y empresa con datos."""

    def setUp(self):
        self.empresa = crear_empresa("Ferreteria Sol", "unidades", TipoPeriodo.MENSUAL)

    def test_nombre_con_otras_mayusculas_no_se_guarda(self):
        with self.assertRaises(IntegrityError):
            with transaction.atomic():
                Empresa.objects.create(nombre="ferreteria sol")
        with self.assertRaises(IntegrityError):
            with transaction.atomic():
                Empresa.objects.create(nombre="FERRETERIA SOL")
        self.assertEqual(Empresa.objects.count(), 1)

    def test_full_clean_da_el_mensaje_en_espanol(self):
        otra = Empresa(nombre="FERRETERIA SOL")
        with self.assertRaises(ValidationError) as error:
            otra.full_clean()
        self.assertIn("Ya existe una empresa con ese nombre.", str(error.exception))

    def test_sin_datos(self):
        self.assertFalse(empresa_tiene_datos(self.empresa))

    def test_con_periodo_historico(self):
        presupuesto = self.empresa.presupuestos.get()
        PeriodoHistorico.objects.create(presupuesto=presupuesto, numero=1, etiqueta="Enero")
        self.assertTrue(empresa_tiene_datos(self.empresa))

    def test_con_proyeccion(self):
        Proyeccion.objects.create(
            presupuesto=self.empresa.presupuestos.get(),
            n=5,
            suma_x=Decimal("15"),
            suma_y=Decimal("100"),
            suma_x2=Decimal("55"),
            suma_xy=Decimal("320"),
            a=Decimal("10"),
            b=Decimal("2"),
            horizonte=3,
        )
        self.assertTrue(empresa_tiene_datos(self.empresa))

    def test_datos_de_otra_empresa_no_cuentan(self):
        otra = crear_empresa("Panaderia Luna", "unidades", TipoPeriodo.MENSUAL)
        PeriodoHistorico.objects.create(
            presupuesto=otra.presupuestos.get(), numero=1, etiqueta="Enero"
        )
        self.assertFalse(empresa_tiene_datos(self.empresa))

class CategoriasProductosTests(TestCase):
    """HU-03 (TI-03.1): nombres sin mayusculas, orden y primer producto (D-H4 y D-H5)."""

    def setUp(self):
        self.empresa = crear_empresa("Ferreteria Sol", "unidades", TipoPeriodo.MENSUAL)
        self.otra_empresa = crear_empresa("Panaderia Luna", "unidades", TipoPeriodo.MENSUAL)
        self.presupuesto = self.empresa.presupuestos.get()

    def test_categoria_repetida_sin_mayusculas_no_se_guarda(self):
        Categoria.objects.create(empresa=self.empresa, nombre="Bebidas")
        for nombre in ["bebidas", "BEBIDAS"]:
            with self.subTest(nombre=nombre):
                with self.assertRaises(IntegrityError):
                    with transaction.atomic():
                        Categoria.objects.create(empresa=self.empresa, nombre=nombre)
        Categoria.objects.create(empresa=self.otra_empresa, nombre="bebidas")
        self.assertEqual(Categoria.objects.count(), 2)

    def test_producto_repetido_sin_mayusculas_no_se_guarda(self):
        bebidas = Categoria.objects.create(empresa=self.empresa, nombre="Bebidas")
        snacks = Categoria.objects.create(empresa=self.empresa, nombre="Snacks")
        Producto.objects.create(categoria=bebidas, nombre="Jugo")
        with self.assertRaises(IntegrityError):
            with transaction.atomic():
                Producto.objects.create(categoria=bebidas, nombre="JUGO")
        Producto.objects.create(categoria=snacks, nombre="jugo")
        self.assertEqual(Producto.objects.count(), 2)

    def test_full_clean_da_los_mensajes_en_espanol(self):
        bebidas = Categoria.objects.create(empresa=self.empresa, nombre="Bebidas")
        Producto.objects.create(categoria=bebidas, nombre="Jugo")
        with self.assertRaises(ValidationError) as error:
            Categoria(empresa=self.empresa, nombre="BEBIDAS").full_clean()
        self.assertIn("Ya existe una categoría con ese nombre en esta empresa.", str(error.exception))
        with self.assertRaises(ValidationError) as error:
            Producto(categoria=bebidas, nombre="jugo").full_clean()
        self.assertIn("Ya existe un producto con ese nombre en esta categoría.", str(error.exception))

    def test_crear_categoria_quita_espacios_y_pone_orden(self):
        primera = crear_categoria(self.empresa, "  Bebidas  ")
        segunda = crear_categoria(self.empresa, "Snacks")
        tercera = crear_categoria(self.empresa, "Limpieza")
        de_otra = crear_categoria(self.otra_empresa, "Pan")
        self.assertEqual(primera.nombre, "Bebidas")
        self.assertEqual([primera.orden, segunda.orden, tercera.orden], [1, 2, 3])
        self.assertEqual(de_otra.orden, 1)

    def test_crear_producto_quita_espacios_y_pone_orden_por_categoria(self):
        bebidas = crear_categoria(self.empresa, "Bebidas")
        snacks = crear_categoria(self.empresa, "Snacks")
        jugo = crear_producto(bebidas, " Jugo ")
        agua = crear_producto(bebidas, "Agua")
        papas = crear_producto(snacks, "Papas")
        self.assertEqual(jugo.nombre, "Jugo")
        self.assertEqual([jugo.orden, agua.orden, papas.orden], [1, 2, 1])

    def test_sin_datos_la_categoria_acepta_su_primer_producto(self):
        snacks = crear_categoria(self.empresa, "Snacks")
        self.assertFalse(categoria_tiene_datos_como_linea(snacks))
        crear_producto(snacks, "Papas")
        self.assertEqual(snacks.productos.count(), 1)

    def test_con_datos_como_categoria_no_acepta_su_primer_producto(self):
        periodo = PeriodoHistorico.objects.create(
            presupuesto=self.presupuesto, numero=1, etiqueta="Enero"
        )
        datos = {
            "venta historica": lambda c: VentaHistorica.objects.create(
                periodo=periodo, categoria=c, unidades=10
            ),
            "precio": lambda c: PrecioLinea.objects.create(
                presupuesto=self.presupuesto, categoria=c, precio=Decimal("2.50")
            ),
            "participacion manual": lambda c: ParticipacionManual.objects.create(
                presupuesto=self.presupuesto, categoria=c, porcentaje=Decimal("1.0000")
            ),
        }
        for nombre, crear_dato in datos.items():
            with self.subTest(dato=nombre):
                categoria = crear_categoria(self.empresa, f"Categoria con {nombre}")
                crear_dato(categoria)
                self.assertTrue(categoria_tiene_datos_como_linea(categoria))
                with self.assertRaises(ValidationError) as error:
                    crear_producto(categoria, "Producto nuevo")
                self.assertEqual(
                    error.exception.messages,
                    [MENSAJE_PRIMER_PRODUCTO.format(categoria=categoria.nombre)],
                )
                self.assertFalse(categoria.productos.exists())

    def test_datos_de_un_producto_no_bloquean_otro_producto(self):
        bebidas = crear_categoria(self.empresa, "Bebidas")
        jugo = crear_producto(bebidas, "Jugo")
        PrecioLinea.objects.create(
            presupuesto=self.presupuesto, categoria=bebidas, producto=jugo, precio=Decimal("1.25")
        )
        self.assertFalse(categoria_tiene_datos_como_linea(bebidas))
        crear_producto(bebidas, "Agua")
        self.assertEqual(bebidas.productos.count(), 2)

    def test_categorias_con_datos_como_linea(self):
        """F-A19: las de toda la empresa en una sola consulta, sin contar los datos de sus productos."""
        periodo = PeriodoHistorico.objects.create(presupuesto=self.presupuesto, numero=1, etiqueta="E")
        libre, venta, precio, manual, con_producto, ajena = (
            crear_categoria(self.empresa, nombre) for nombre in ("A", "B", "C", "D", "E", "F")
        )
        VentaHistorica.objects.create(periodo=periodo, categoria=venta, unidades=0)
        for categoria in (precio, ajena):
            PrecioLinea.objects.create(presupuesto=self.presupuesto, categoria=categoria, precio=1)
        ParticipacionManual.objects.create(
            presupuesto=self.presupuesto, categoria=manual, porcentaje=Decimal("1")
        )
        VentaHistorica.objects.create(
            periodo=periodo, categoria=con_producto,
            producto=crear_producto(con_producto, "P"), unidades=5,
        )
        with self.assertNumQueries(1):
            con_datos = categorias_con_datos_como_linea([libre, venta, precio, manual, con_producto])
        self.assertEqual(con_datos, {venta.pk, precio.pk, manual.pk})
        self.assertEqual(categorias_con_datos_como_linea([]), set())

    def test_categorias_por_empresa(self):
        """F-A19: en el orden recibido, con sus nombres en orden y las mismas consultas para todas."""
        for nombre in ("Zapatos", "Abrigos"):
            crear_categoria(self.empresa, nombre)
        vacia = crear_empresa("Sin nada", "cajas", TipoPeriodo.MENSUAL)
        with self.assertNumQueries(1):
            filas = categorias_por_empresa([vacia, self.empresa])
        self.assertEqual(filas, [
            {"empresa": vacia, "categorias": []},
            {"empresa": self.empresa, "categorias": ["Zapatos", "Abrigos"]},
        ])


class PreciosTests(TestCase):
    """HU-05 (TI-05.1): precios por linea del presupuesto."""

    def setUp(self):
        self.empresa = crear_empresa("Ferreteria Sol", "unidades", TipoPeriodo.MENSUAL)
        self.presupuesto = self.empresa.presupuestos.get()
        self.bebidas = crear_categoria(self.empresa, "Bebidas")
        self.jugo = crear_producto(self.bebidas, "Jugo")
        self.agua = crear_producto(self.bebidas, "Agua")
        self.snacks = crear_categoria(self.empresa, "Snacks")
        self.clave_jugo = (self.bebidas.id, self.jugo.id)
        self.clave_agua = (self.bebidas.id, self.agua.id)
        self.clave_snacks = (self.snacks.id, None)

    def precio(self, categoria, producto=None):
        return PrecioLinea.objects.get(
            presupuesto=self.presupuesto, categoria=categoria, producto=producto
        ).precio

    def test_obtener_precios_da_las_lineas_en_orden(self):
        lineas = obtener_precios(self.presupuesto)
        self.assertEqual(
            [linea["nombre"] for linea in lineas],
            ["Bebidas / Jugo", "Bebidas / Agua", "Snacks"],
        )
        self.assertEqual([linea["precio"] for linea in lineas], [None, None, None])
        self.assertIsNone(lineas[2]["producto"])

    def test_lineas_sin_precio(self):
        guardar_precios(self.presupuesto, {self.clave_jugo: Decimal("1.25")})
        self.assertEqual(
            [linea["nombre"] for linea in lineas_sin_precio(self.presupuesto)],
            ["Bebidas / Agua", "Snacks"],
        )
        guardar_precios(
            self.presupuesto,
            {self.clave_agua: Decimal("0.80"), self.clave_snacks: Decimal("2.10")},
        )
        self.assertEqual(lineas_sin_precio(self.presupuesto), [])

    def test_guardar_crea_actualiza_y_borra(self):
        guardar_precios(
            self.presupuesto,
            {self.clave_jugo: Decimal("1.25"), self.clave_snacks: Decimal("2.10")},
        )
        self.assertEqual(self.precio(self.bebidas, self.jugo), Decimal("1.25"))
        self.assertEqual(self.precio(self.snacks), Decimal("2.10"))
        guardar_precios(self.presupuesto, {self.clave_jugo: Decimal("1.30"), self.clave_snacks: None})
        self.assertEqual(self.precio(self.bebidas, self.jugo), Decimal("1.30"))
        self.assertFalse(PrecioLinea.objects.filter(categoria=self.snacks).exists())
        self.assertEqual(PrecioLinea.objects.count(), 1)

    def test_guardar_rechaza_y_no_cambia_nada(self):
        otra = crear_empresa("Panaderia Luna", "unidades", TipoPeriodo.MENSUAL)
        pan = crear_producto(crear_categoria(otra, "Pan"), "Baguette")
        invalidos = {
            "categoria con productos": {(self.bebidas.id, None): Decimal("1.00")},
            "producto de otra empresa": {(pan.categoria_id, pan.id): Decimal("1.00")},
            "cero": {self.clave_agua: Decimal("0")},
            "negativo": {self.clave_agua: Decimal("-1.00")},
            "tres decimales": {self.clave_agua: Decimal("2.755")},
        }
        for caso, precios in invalidos.items():
            with self.subTest(caso=caso):
                with self.assertRaises(ValidationError):
                    guardar_precios(self.presupuesto, {self.clave_jugo: Decimal("9.99"), **precios})
                self.assertEqual(PrecioLinea.objects.count(), 0)

    def test_la_base_de_datos_no_acepta_precio_cero(self):
        with self.assertRaises(IntegrityError):
            with transaction.atomic():
                PrecioLinea.objects.create(
                    presupuesto=self.presupuesto, categoria=self.snacks, precio=Decimal("0")
                )


class _BaseParticipacion(TestCase):
    """Crea el Caso 2 (sección 6.2): Bebidas con Jugo y Agua, Snacks sin productos."""

    def setUp(self):
        self.empresa = Empresa.objects.create(
            nombre="Distribuidora de prueba",
            tipo_periodo=TipoPeriodo.TRIMESTRAL,
        )
        self.presupuesto = Presupuesto.objects.create(empresa=self.empresa)
        self.bebidas = Categoria.objects.create(empresa=self.empresa, nombre="Bebidas", orden=1)
        self.snacks = Categoria.objects.create(empresa=self.empresa, nombre="Snacks", orden=2)
        self.jugo = Producto.objects.create(categoria=self.bebidas, nombre="Jugo", orden=1)
        self.agua = Producto.objects.create(categoria=self.bebidas, nombre="Agua", orden=2)
        jugo = [84, 92, 91, 102, 108, 112]
        agua = [42, 46, 46, 51, 54, 57]
        snacks = [84, 92, 91, 102, 108, 112]
        for numero in range(1, 7):
            periodo = PeriodoHistorico.objects.create(
                presupuesto=self.presupuesto, numero=numero, etiqueta=f"T{numero}"
            )
            VentaHistorica.objects.create(
                periodo=periodo, categoria=self.bebidas, producto=self.jugo,
                unidades=jugo[numero - 1],
            )
            VentaHistorica.objects.create(
                periodo=periodo, categoria=self.bebidas, producto=self.agua,
                unidades=agua[numero - 1],
            )
            VentaHistorica.objects.create(
                periodo=periodo, categoria=self.snacks, unidades=snacks[numero - 1]
            )

    def porcentajes_validos(self):
        return {
            (self.bebidas.id, None): Decimal("0.6000"),
            (self.snacks.id, None): Decimal("0.4000"),
            (self.bebidas.id, self.jugo.id): Decimal("0.7000"),
            (self.bebidas.id, self.agua.id): Decimal("0.3000"),
        }


class PruebaObtenerParticipacion(_BaseParticipacion):
    def test_modo_calculado_cp_07(self):
        from core.servicios import obtener_participacion

        resultado = obtener_participacion(self.presupuesto)
        bebidas, snacks = resultado
        self.assertEqual(bebidas["categoria"], self.bebidas)
        self.assertEqual(bebidas["unidades"], 885)
        self.assertEqual(bebidas["unidades_grupo"], 1474)
        self.assertEqual(bebidas["participacion"], Decimal("0.6004"))
        self.assertEqual(bebidas["origen"], "CALCULADA")
        self.assertEqual(snacks["unidades"], 589)
        self.assertEqual(snacks["participacion"], Decimal("0.3996"))
        self.assertEqual(snacks["productos"], [])
        jugo, agua = bebidas["productos"]
        self.assertEqual(jugo["producto"], self.jugo)
        self.assertEqual(jugo["unidades"], 589)
        self.assertEqual(jugo["unidades_grupo"], 885)
        self.assertEqual(jugo["participacion"], Decimal("0.6655"))
        self.assertEqual(agua["participacion"], Decimal("0.3345"))
        self.assertEqual(agua["origen"], "CALCULADA")

    def test_modo_manual_lee_las_filas(self):
        from core.servicios import guardar_participacion_manual, obtener_participacion

        guardar_participacion_manual(self.presupuesto, self.porcentajes_validos())
        bebidas, snacks = obtener_participacion(self.presupuesto)
        self.assertEqual(bebidas["participacion"], Decimal("0.6000"))
        self.assertEqual(bebidas["origen"], "MANUAL")
        self.assertEqual(bebidas["productos"][0]["participacion"], Decimal("0.7000"))
        self.assertEqual(bebidas["productos"][0]["origen"], "MANUAL")
        self.assertEqual(snacks["participacion"], Decimal("0.4000"))

    def test_modo_manual_con_fila_faltante(self):
        from calculos.servicios import ParticipacionInvalida
        from core.servicios import guardar_participacion_manual, obtener_participacion

        guardar_participacion_manual(self.presupuesto, self.porcentajes_validos())
        ParticipacionManual.objects.filter(producto=self.agua).delete()
        with self.assertRaises(ParticipacionInvalida) as contexto:
            obtener_participacion(self.presupuesto)
        self.assertIn("Agua", str(contexto.exception))

    def test_categoria_con_productos_sin_ventas(self):
        """HU-33: queda en 0, igual que sus productos, y no da error."""
        from core.servicios import obtener_participacion

        VentaHistorica.objects.filter(categoria=self.bebidas).update(unidades=0)
        bebidas, snacks = obtener_participacion(self.presupuesto)
        self.assertEqual(bebidas["participacion"], Decimal("0"))
        self.assertEqual([p["participacion"] for p in bebidas["productos"]], [Decimal("0")] * 2)
        self.assertEqual(snacks["participacion"], Decimal("1"))


class PruebaGuardarParticipacionManual(_BaseParticipacion):
    def test_guarda_y_pone_modo_manual(self):
        from core.servicios import guardar_participacion_manual

        guardar_participacion_manual(self.presupuesto, self.porcentajes_validos())
        self.presupuesto.refresh_from_db()
        self.assertEqual(self.presupuesto.modo_participacion, "MANUAL")
        self.assertEqual(self.presupuesto.participaciones_manuales.count(), 4)

    def test_cp_08_no_guarda_nada(self):
        from calculos.servicios import ParticipacionInvalida
        from core.servicios import guardar_participacion_manual

        porcentajes = self.porcentajes_validos()
        porcentajes[(self.snacks.id, None)] = Decimal("0.3500")
        with self.assertRaises(ParticipacionInvalida):
            guardar_participacion_manual(self.presupuesto, porcentajes)
        self.presupuesto.refresh_from_db()
        self.assertEqual(self.presupuesto.modo_participacion, "CALCULADA")
        self.assertEqual(self.presupuesto.participaciones_manuales.count(), 0)

    def test_productos_que_no_suman_cien(self):
        from calculos.servicios import ParticipacionInvalida
        from core.servicios import guardar_participacion_manual

        porcentajes = self.porcentajes_validos()
        porcentajes[(self.bebidas.id, self.agua.id)] = Decimal("0.2000")
        with self.assertRaises(ParticipacionInvalida):
            guardar_participacion_manual(self.presupuesto, porcentajes)
        self.assertEqual(self.presupuesto.participaciones_manuales.count(), 0)

    def test_guardar_dos_veces_reemplaza(self):
        from core.servicios import guardar_participacion_manual

        guardar_participacion_manual(self.presupuesto, self.porcentajes_validos())
        porcentajes = self.porcentajes_validos()
        porcentajes[(self.bebidas.id, None)] = Decimal("0.5000")
        porcentajes[(self.snacks.id, None)] = Decimal("0.5000")
        guardar_participacion_manual(self.presupuesto, porcentajes)
        self.assertEqual(self.presupuesto.participaciones_manuales.count(), 4)
        fila = ParticipacionManual.objects.get(categoria=self.bebidas, producto__isnull=True)
        self.assertEqual(fila.porcentaje, Decimal("0.5000"))

    def test_falta_una_linea(self):
        from calculos.servicios import ParticipacionInvalida
        from core.servicios import guardar_participacion_manual

        porcentajes = self.porcentajes_validos()
        del porcentajes[(self.bebidas.id, self.agua.id)]
        with self.assertRaises(ParticipacionInvalida):
            guardar_participacion_manual(self.presupuesto, porcentajes)
        self.assertEqual(self.presupuesto.participaciones_manuales.count(), 0)


# Pruebas de guardar_proyeccion (HU-09, TI-09.1).


class PruebaGuardarProyeccion(TestCase):
    def setUp(self):
        from django.contrib.auth import get_user_model

        self.usuario = get_user_model().objects.create_user(
            username="contador", password="clave-de-prueba"
        )
        empresa = Empresa.objects.create(nombre="Empresa de prueba")
        self.presupuesto = Presupuesto.objects.create(empresa=empresa)

    def _proyectar(self, serie, h):
        from calculos.servicios import calcular_r2, calcular_recta, proyectar

        recta = calcular_recta(serie)
        resultado_r2 = calcular_r2(serie, recta.a, recta.b)
        return recta, resultado_r2, proyectar(recta.a, recta.b, recta.n, h)

    def test_guarda_caso_impar(self):
        from core.servicios import guardar_proyeccion

        recta, resultado_r2, valores = self._proyectar([850, 920, 980, 1080, 1170], 3)
        proyeccion = guardar_proyeccion(
            self.presupuesto, recta, resultado_r2, valores, self.usuario
        )
        proyeccion.refresh_from_db()
        self.assertEqual(proyeccion.n, 5)
        self.assertEqual(proyeccion.suma_x, Decimal("15"))
        self.assertEqual(proyeccion.suma_y, Decimal("5000"))
        self.assertEqual(proyeccion.suma_x2, Decimal("55"))
        self.assertEqual(proyeccion.suma_xy, Decimal("15800"))
        self.assertEqual(proyeccion.a, Decimal("760"))
        self.assertEqual(proyeccion.b, Decimal("80"))
        self.assertEqual(proyeccion.horizonte, 3)
        self.assertTrue(proyeccion.vigente)
        self.assertEqual(proyeccion.r2, Decimal("0.990712"))
        self.assertEqual(proyeccion.confiabilidad, "ALTA")
        self.assertEqual(proyeccion.creado_por, self.usuario)
        detalles = list(proyeccion.detalles.order_by("numero_periodo"))
        self.assertEqual([d.numero_periodo for d in detalles], [6, 7, 8])
        self.assertEqual([d.unidades for d in detalles], [1240, 1320, 1400])
        for detalle in detalles:
            self.assertIsNone(detalle.categoria)
            self.assertIsNone(detalle.producto)
            self.assertEqual(detalle.participacion, Decimal("1.0000"))
            self.assertEqual(detalle.etiqueta, f"Periodo {detalle.numero_periodo}")

    def test_caso_par_redondea_solo_al_guardar(self):
        from core.servicios import guardar_proyeccion

        recta, resultado_r2, valores = self._proyectar([210, 230, 228, 255, 270, 281], 3)
        self.assertNotEqual(recta.a, Decimal("195.46666667"))
        proyeccion = guardar_proyeccion(
            self.presupuesto, recta, resultado_r2, valores, self.usuario
        )
        proyeccion.refresh_from_db()
        self.assertEqual(proyeccion.a, Decimal("195.46666667"))
        self.assertEqual(proyeccion.b, Decimal("14.34285714"))
        self.assertEqual((proyeccion.r2, proyeccion.confiabilidad), (Decimal("0.958142"), "ALTA"))
        self.assertEqual(
            [d.unidades for d in proyeccion.detalles.order_by("numero_periodo")],
            [296, 310, 325],
        )

    def test_la_anterior_deja_de_ser_vigente(self):
        from core.servicios import guardar_proyeccion

        datos = self._proyectar([850, 920, 980, 1080, 1170], 3)
        primera = guardar_proyeccion(self.presupuesto, *datos, self.usuario)
        segunda = guardar_proyeccion(self.presupuesto, *datos, self.usuario)
        primera.refresh_from_db()
        self.assertFalse(primera.vigente)
        self.assertTrue(segunda.vigente)
        self.assertEqual(self.presupuesto.proyecciones.filter(vigente=True).count(), 1)

    def test_cp_05_no_se_guarda(self):
        from core.servicios import guardar_proyeccion

        datos = self._proyectar([500, 400, 300, 200, 100], 3)
        with self.assertRaises(ValueError):
            guardar_proyeccion(self.presupuesto, *datos, self.usuario)
        self.assertEqual(Proyeccion.objects.count(), 0)
        self.assertEqual(DetalleProyeccion.objects.count(), 0)

    # Cifras que no entran en la base (F-H4)

    LIMITE = 2147483647

    def test_las_unidades_en_el_limite_se_guardan(self):
        from core.servicios import guardar_proyeccion

        datos = self._proyectar([self.LIMITE] * 5, 1)
        proyeccion = guardar_proyeccion(self.presupuesto, *datos, self.usuario)
        self.assertEqual(proyeccion.detalles.get(categoria=None).unidades, self.LIMITE)

    def test_cifras_demasiado_grandes_no_se_guardan(self):
        from core.servicios import CifrasDemasiadoGrandes, guardar_proyeccion

        anterior = guardar_proyeccion(
            self.presupuesto, *self._proyectar([100, 200, 300, 400, 500], 3), self.usuario
        )
        casos = {
            "una unidad de más": ([self.LIMITE - resta for resta in (5, 4, 3, 2, 1)], 2),
            "sumatorias": ([self.LIMITE] * 36, 1),
        }
        for caso, (serie, horizonte) in casos.items():
            with self.subTest(caso):
                with self.assertRaises(CifrasDemasiadoGrandes):
                    guardar_proyeccion(
                        self.presupuesto, *self._proyectar(serie, horizonte), self.usuario
                    )
                self.assertEqual(self.presupuesto.proyecciones.get(), anterior)
                anterior.refresh_from_db()
                self.assertTrue(anterior.vigente)
                self.assertEqual(anterior.detalles.filter(categoria=None).count(), 3)

    def test_otro_error_de_la_base_no_se_confunde_con_cifras_grandes(self):
        from dataclasses import replace

        from django.db import DataError

        from core.servicios import guardar_proyeccion

        recta, resultado_r2, valores = self._proyectar([100, 200, 300, 400, 500], 1)
        valores = [replace(valores[0], etiqueta="x" * 61)]
        with self.assertRaises(DataError):
            guardar_proyeccion(self.presupuesto, recta, resultado_r2, valores, self.usuario)

    def test_atomicidad(self):
        from unittest import mock

        from core.servicios import guardar_proyeccion

        datos = self._proyectar([850, 920, 980, 1080, 1170], 3)
        anterior = guardar_proyeccion(self.presupuesto, *datos, self.usuario)
        with mock.patch.object(
            DetalleProyeccion.objects, "bulk_create", side_effect=RuntimeError("falla simulada")
        ):
            with self.assertRaises(RuntimeError):
                guardar_proyeccion(self.presupuesto, *datos, self.usuario)
        anterior.refresh_from_db()
        self.assertTrue(anterior.vigente)
        self.assertEqual(Proyeccion.objects.count(), 1)
        self.assertEqual(DetalleProyeccion.objects.count(), 3)

    # R² y nivel (HU-11, TI-11.2)

    def test_guarda_el_r2_y_su_nivel(self):
        """CP-06, CP-14 y ventas que varían con b = 0."""
        from core.servicios import guardar_proyeccion

        casos = (
            ([100, 115, 110, 130, 135], Decimal("0.870482"), "MEDIA"),
            ([200, 230, 210, 250, 240], Decimal("0.581395"), "BAJA"),
            ([100, 100, 100, 100, 100], None, "NO_APLICA"),
            ([100, 110, 100, 110, 100], Decimal("0"), "BAJA"),
        )
        for serie, r2, nivel in casos:
            with self.subTest(serie=serie):
                proyeccion = guardar_proyeccion(
                    self.presupuesto, *self._proyectar(serie, 3), self.usuario
                )
                proyeccion.refresh_from_db()
                self.assertEqual((proyeccion.r2, proyeccion.confiabilidad), (r2, nivel))

    def test_guarda_el_nivel_tal_como_llega(self):
        """0,8999996 es Media aunque, con 6 decimales, se guarde como 0,900000."""
        from dataclasses import replace

        from core.servicios import guardar_proyeccion

        recta, resultado_r2, valores = self._proyectar([100, 115, 110, 130, 135], 3)
        casi_alta = replace(resultado_r2, r2=Decimal("0.8999996"))
        proyeccion = guardar_proyeccion(self.presupuesto, recta, casi_alta, valores, self.usuario)
        proyeccion.refresh_from_db()
        self.assertEqual((proyeccion.r2, proyeccion.confiabilidad), (Decimal("0.900000"), "MEDIA"))

    def test_los_niveles_de_calculos_son_los_del_modelo(self):
        from calculos.servicios import clasificar_confiabilidad

        niveles = {clasificar_confiabilidad(r2) for r2 in (1, Decimal("0.8"), 0, None)}
        self.assertEqual(niveles, set(Proyeccion.Confiabilidad.values))


class PruebaConfiabilidadGuardada(SimpleTestCase):
    """Cómo se lee el R² de una proyección guardada (HU-11, TI-11.2)."""

    def nivel(self, r2, b, guardado):
        proyeccion = Proyeccion(r2=r2 and Decimal(r2), b=Decimal(b), confiabilidad=guardado)
        return servicios.confiabilidad_guardada(proyeccion)

    def test_con_r2_es_el_nivel_guardado(self):
        for r2, guardado in (("0.990712", "ALTA"), ("0.870482", "MEDIA"), ("0.581395", "BAJA")):
            with self.subTest(guardado=guardado):
                self.assertEqual(self.nivel(r2, "80", guardado), guardado)

    def test_un_r2_de_cero_es_un_dato(self):
        """Con ventas muy dispersas se guarda 0,000000, aunque la b no sea 0."""
        for b in ("0", "0.1"):
            with self.subTest(b=b):
                self.assertEqual(self.nivel("0.000000", b, "BAJA"), "BAJA")

    def test_sin_r2_no_aplica_solo_si_b_es_cero(self):
        self.assertEqual(self.nivel(None, "0", "NO_APLICA"), "NO_APLICA")

    def test_sin_r2_y_con_otra_b_es_anterior_a_la_historia(self):
        for b in ("80", "-14.34285714"):
            with self.subTest(b=b):
                self.assertIsNone(self.nivel(None, b, "NO_APLICA"))

    def test_texto_r2_parte_de_los_6_decimales_que_se_guardan(self):
        from calculos.servicios import calcular_r2, calcular_recta

        serie = [230, 165, 120, 230, 150]
        recta = calcular_recta(serie)
        completo = calcular_r2(serie, recta.a, recta.b).r2
        # El completo es 0,0928497...: redondeado directo no daría lo que se guarda.
        self.assertEqual(cuatro_decimales(completo), "0,0928")
        self.assertEqual(servicios.texto_r2(completo), "0,0929")
        self.assertEqual(servicios.texto_r2(Decimal("0.092850")), "0,0929")
        self.assertEqual(servicios.texto_r2(Decimal("0")), "0,0000")


# Historial (HU-08, TI-08.3).


class PruebaObtenerHistorial(TestCase):
    """obtener_historial lee periodos y líneas del Caso 2 sin sumar nada."""

    JUGO = [84, 92, 91, 102, 108, 112]
    AGUA = [42, 46, 46, 51, 54, 57]
    SNACKS = [84, 92, 91, 102, 108, 112]

    def setUp(self):
        empresa = Empresa.objects.create(nombre="Empresa Caso 2", tipo_periodo=TipoPeriodo.TRIMESTRAL)
        self.presupuesto = Presupuesto.objects.create(empresa=empresa)
        # Snacks se crea primero pero va segunda por su orden.
        snacks = Categoria.objects.create(empresa=empresa, nombre="Snacks", orden=2)
        bebidas = Categoria.objects.create(empresa=empresa, nombre="Bebidas", orden=1)
        jugo = Producto.objects.create(categoria=bebidas, nombre="Jugo", orden=1)
        agua = Producto.objects.create(categoria=bebidas, nombre="Agua", orden=2)
        # Los periodos se crean en desorden para comprobar que se ordenan por número.
        for numero in [3, 1, 2, 6, 4, 5]:
            periodo = PeriodoHistorico.objects.create(
                presupuesto=self.presupuesto, numero=numero, etiqueta=f"T{numero}"
            )
            i = numero - 1
            VentaHistorica.objects.create(periodo=periodo, categoria=bebidas, producto=jugo, unidades=self.JUGO[i])
            VentaHistorica.objects.create(periodo=periodo, categoria=bebidas, producto=agua, unidades=self.AGUA[i])
            VentaHistorica.objects.create(periodo=periodo, categoria=snacks, unidades=self.SNACKS[i])
        self.bebidas = bebidas
        self.agua = agua

    def test_caso_2_devuelve_numeros_etiquetas_y_lineas(self):
        from .servicios import obtener_historial

        historial = obtener_historial(self.presupuesto)
        self.assertEqual(historial["numeros"], [1, 2, 3, 4, 5, 6])
        self.assertEqual(historial["etiquetas"], ["T1", "T2", "T3", "T4", "T5", "T6"])
        self.assertEqual(historial["lineas"], [self.JUGO, self.AGUA, self.SNACKS])

    def test_no_suma_las_lineas(self):
        from calculos.servicios import serie_total

        from .servicios import obtener_historial

        historial = obtener_historial(self.presupuesto)
        self.assertEqual(len(historial["lineas"]), 3)
        self.assertEqual(serie_total(historial["lineas"]), [210, 230, 228, 255, 270, 281])

    def test_venta_que_falta_cuenta_como_cero(self):
        from .servicios import obtener_historial

        VentaHistorica.objects.filter(producto=self.agua, periodo__numero=4).delete()
        historial = obtener_historial(self.presupuesto)
        self.assertEqual(historial["lineas"][1], [42, 46, 46, 0, 54, 57])

    def test_venta_de_categoria_con_productos_no_se_cuenta(self):
        from .servicios import obtener_historial

        periodo = self.presupuesto.periodos_historicos.get(numero=1)
        VentaHistorica.objects.create(periodo=periodo, categoria=self.bebidas, unidades=999)
        historial = obtener_historial(self.presupuesto)
        self.assertEqual(historial["lineas"], [self.JUGO, self.AGUA, self.SNACKS])

    def test_presupuesto_sin_historial(self):
        from .servicios import obtener_historial

        otro = Presupuesto.objects.create(empresa=self.presupuesto.empresa, nombre="Otro")
        historial = obtener_historial(otro)
        self.assertEqual(historial["numeros"], [])
        self.assertEqual(historial["etiquetas"], [])
        self.assertEqual(historial["lineas"], [[], [], []])


# Historial de ventas (HU-04, TI-04.2).


class PruebaAvisoHistorial(TestCase):
    """aviso_historial avisa cuántos periodos faltan, sin impedir guardar (D-R2)."""

    def setUp(self):
        empresa = Empresa.objects.create(nombre="Empresa Aviso")
        self.presupuesto = Presupuesto.objects.create(empresa=empresa)
        self.otro = Presupuesto.objects.create(empresa=empresa, nombre="Otro")

    def crear_periodos(self, numeros, presupuesto=None):
        for numero in numeros:
            PeriodoHistorico.objects.create(
                presupuesto=presupuesto or self.presupuesto, numero=numero, etiqueta=f"P{numero}"
            )

    def test_sin_periodos(self):
        from .servicios import aviso_historial

        self.assertEqual(
            aviso_historial(self.presupuesto),
            "Faltan 5 periodos para poder calcular la recta (se necesitan al menos 5).",
        )

    def test_con_cuatro_periodos_falta_uno(self):
        from .servicios import aviso_historial

        self.crear_periodos([1, 2, 3, 4])
        self.assertEqual(
            aviso_historial(self.presupuesto),
            "Falta 1 periodo para poder calcular la recta (se necesitan al menos 5).",
        )

    def test_con_cinco_o_mas_no_hay_aviso(self):
        from .servicios import aviso_historial

        self.crear_periodos([1, 2, 3, 4, 5])
        self.assertIsNone(aviso_historial(self.presupuesto))
        self.crear_periodos([6])
        self.assertIsNone(aviso_historial(self.presupuesto))

    def test_con_huecos_usa_el_mensaje_de_validar_historial(self):
        from calculos.servicios import HistorialInvalido, validar_historial

        from .servicios import aviso_historial

        self.crear_periodos([1, 2, 4, 5, 6])
        with self.assertRaises(HistorialInvalido) as contexto:
            validar_historial([1, 2, 4, 5, 6])
        self.assertEqual(aviso_historial(self.presupuesto), str(contexto.exception))

    def test_los_periodos_de_otro_presupuesto_no_cuentan(self):
        from .servicios import aviso_historial

        self.crear_periodos([1, 2, 3, 4, 5], presupuesto=self.otro)
        self.crear_periodos([1, 2])
        self.assertEqual(
            aviso_historial(self.presupuesto),
            "Faltan 3 periodos para poder calcular la recta (se necesitan al menos 5).",
        )


class PruebaServiciosHistorial(TestCase):
    """Servicios de la tabla editable del historial (HU-04, TI-04.1)."""

    def setUp(self):
        self.empresa = Empresa.objects.create(nombre="Empresa Historial")
        self.presupuesto = Presupuesto.objects.create(empresa=self.empresa)
        # Una categoria con dos productos y otra sin productos: tres lineas.
        self.cat_a = Categoria.objects.create(empresa=self.empresa, nombre="Categoria A", orden=1)
        self.prod_a1 = Producto.objects.create(categoria=self.cat_a, nombre="Producto 1", orden=1)
        self.prod_a2 = Producto.objects.create(categoria=self.cat_a, nombre="Producto 2", orden=2)
        self.cat_b = Categoria.objects.create(empresa=self.empresa, nombre="Categoria B", orden=2)
        otra = Empresa.objects.create(nombre="Otra empresa")
        self.cat_otra = Categoria.objects.create(empresa=otra, nombre="Ajena")

    def unidades(self, a1=10, a2=20, b=30):
        return {
            (self.cat_a.id, self.prod_a1.id): a1,
            (self.cat_a.id, self.prod_a2.id): a2,
            (self.cat_b.id, None): b,
        }

    def test_lineas_venta_en_orden_y_sin_la_categoria_con_productos(self):
        from .servicios import lineas_venta

        lineas = lineas_venta(self.empresa)
        self.assertEqual(
            [(l["categoria"], l["producto"], l["nombre"]) for l in lineas],
            [
                (self.cat_a, self.prod_a1, "Categoria A / Producto 1"),
                (self.cat_a, self.prod_a2, "Categoria A / Producto 2"),
                (self.cat_b, None, "Categoria B"),
            ],
        )

    def test_agregar_periodo_numera_y_crea_una_venta_por_linea(self):
        from .servicios import agregar_periodo

        primero = agregar_periodo(self.presupuesto, "Enero", self.unidades())
        segundo = agregar_periodo(self.presupuesto, "Febrero", self.unidades(1, 2, 3))
        self.assertEqual((primero.numero, primero.etiqueta), (1, "Enero"))
        self.assertEqual((segundo.numero, segundo.etiqueta), (2, "Febrero"))
        self.assertEqual(
            sorted(primero.ventas.values_list("categoria_id", "producto_id", "unidades")),
            sorted([(c, p, u) for (c, p), u in self.unidades().items()]),
        )
        self.assertEqual(segundo.ventas.count(), 3)

    def test_agregar_periodo_continua_despues_del_mayor(self):
        from .servicios import agregar_periodo

        PeriodoHistorico.objects.create(presupuesto=self.presupuesto, numero=3, etiqueta="P3")
        self.assertEqual(agregar_periodo(self.presupuesto, "P4", self.unidades()).numero, 4)

    def test_agregar_periodo_rechaza_si_falta_una_linea(self):
        from .servicios import agregar_periodo

        unidades = self.unidades()
        del unidades[(self.cat_b.id, None)]
        with self.assertRaises(ValidationError):
            agregar_periodo(self.presupuesto, "Enero", unidades)
        self.assertFalse(PeriodoHistorico.objects.exists())
        self.assertFalse(VentaHistorica.objects.exists())

    def test_agregar_periodo_rechaza_una_linea_de_otra_empresa(self):
        from .servicios import agregar_periodo

        unidades = self.unidades()
        unidades[(self.cat_otra.id, None)] = 5
        with self.assertRaises(ValidationError):
            agregar_periodo(self.presupuesto, "Enero", unidades)
        self.assertFalse(PeriodoHistorico.objects.exists())

    def test_editar_periodo_cambia_etiqueta_y_unidades_y_crea_la_que_falta(self):
        from .servicios import agregar_periodo, editar_periodo, unidades_de_periodo

        periodo = agregar_periodo(self.presupuesto, "Enero", self.unidades())
        # Una linea nueva despues de registrar el periodo: no tiene fila.
        cat_c = Categoria.objects.create(empresa=self.empresa, nombre="Categoria C", orden=3)
        nuevas = self.unidades(11, 22, 33)
        nuevas[(cat_c.id, None)] = 44
        editar_periodo(periodo, "Enero corregido", nuevas)
        periodo.refresh_from_db()
        self.assertEqual(periodo.etiqueta, "Enero corregido")
        self.assertEqual(unidades_de_periodo(periodo), nuevas)
        self.assertEqual(periodo.ventas.count(), 4)

    def test_editar_periodo_rechaza_si_falta_una_linea_sin_guardar(self):
        from .servicios import agregar_periodo, editar_periodo, unidades_de_periodo

        periodo = agregar_periodo(self.presupuesto, "Enero", self.unidades())
        unidades = self.unidades(0, 0, 0)
        del unidades[(self.cat_a.id, self.prod_a1.id)]
        with self.assertRaises(ValidationError):
            editar_periodo(periodo, "Otro", unidades)
        periodo.refresh_from_db()
        self.assertEqual(periodo.etiqueta, "Enero")
        self.assertEqual(unidades_de_periodo(periodo), self.unidades())

    def test_eliminar_ultimo_periodo_borra_solo_el_mayor_y_sus_ventas(self):
        from .servicios import agregar_periodo, eliminar_ultimo_periodo

        agregar_periodo(self.presupuesto, "Enero", self.unidades())
        agregar_periodo(self.presupuesto, "Febrero", self.unidades())
        self.assertEqual(eliminar_ultimo_periodo(self.presupuesto), 2)
        self.assertEqual(
            list(self.presupuesto.periodos_historicos.values_list("numero", flat=True)), [1]
        )
        self.assertEqual(VentaHistorica.objects.count(), 3)

    def test_eliminar_ultimo_periodo_sin_periodos(self):
        from .servicios import eliminar_ultimo_periodo

        with self.assertRaisesMessage(ValidationError, "No hay periodos para eliminar."):
            eliminar_ultimo_periodo(self.presupuesto)

    def test_periodos_con_ventas_deja_none_en_la_linea_sin_fila(self):
        from .servicios import agregar_periodo, lineas_venta, periodos_con_ventas

        periodo = agregar_periodo(self.presupuesto, "Enero", self.unidades())
        Categoria.objects.create(empresa=self.empresa, nombre="Categoria C", orden=3)
        filas = periodos_con_ventas(self.presupuesto, lineas_venta(self.empresa))
        self.assertEqual(len(filas), 1)
        self.assertEqual(filas[0]["periodo"], periodo)
        self.assertEqual(filas[0]["valores"], [10, 20, 30, None])


# Distribución por línea y recálculo (HU-13, TI-13.2).


class PruebaPantallasHistorial(TestCase):
    """F-A19 (TI-00.6): lo que leen las pantallas del historial de ventas."""

    def setUp(self):
        self.empresa = crear_empresa("Taller Norte", "cajas", TipoPeriodo.MENSUAL)
        self.presupuesto = self.empresa.presupuestos.get()
        self.ropa = crear_categoria(self.empresa, "Ropa")
        self.pan = crear_categoria(self.empresa, "Pan")

    def registrar(self, *periodos):
        """Cada periodo: (nombre, unidades de Ropa, unidades de Pan); None es un dato vacío."""
        for nombre, *unidades in periodos:
            periodo = PeriodoHistorico.objects.create(
                presupuesto=self.presupuesto, etiqueta=nombre,
                numero=self.presupuesto.periodos_historicos.count() + 1,
            )
            for categoria, valor in zip((self.ropa, self.pan), unidades):
                if valor is not None:
                    VentaHistorica.objects.create(periodo=periodo, categoria=categoria, unidades=valor)

    def resumen(self):
        filas = periodos_con_ventas(self.presupuesto, lineas_venta(self.empresa))
        with self.assertNumQueries(0):
            resumen = resumen_historial(filas)
        mejor = resumen["mejor"]
        return [fila["total"] for fila in filas], resumen["total"], mejor and mejor["periodo"].etiqueta

    def test_totales_y_mejor_periodo(self):
        self.registrar(("A", 10, 5), ("B", 20, 1), ("C", 3, 4))
        self.assertEqual(self.resumen(), ([15, 21, 7], 43, "B"))

    def test_si_dos_empatan_el_mas_reciente(self):
        self.registrar(("A", 10, 5), ("B", 7, 8), ("C", 1, 1))
        self.assertEqual(self.resumen(), ([15, 15, 2], 32, "B"))

    def test_un_dato_vacio_no_suma_y_sin_ninguno_no_hay_total(self):
        self.registrar(("A", 10, None), ("B", None, None), ("C", 0, None))
        self.assertEqual(self.resumen(), ([10, None, 0], 10, "A"))

    def test_sin_ventas_no_hay_mejor_periodo(self):
        self.assertEqual(self.resumen(), ([], None, None))
        self.registrar(("A", 0, 0), ("B", 0, 0))
        self.assertEqual(self.resumen(), ([0, 0], 0, None))

    def test_periodo_anterior(self):
        self.registrar(("Mayo", 10, None), ("Junio", 20, 0))
        self.assertIsNone(periodo_anterior(self.presupuesto, 1))
        self.assertEqual(
            periodo_anterior(self.presupuesto, 2),
            {"etiqueta": "Mayo", "unidades": {(self.ropa.pk, None): 10}},
        )
        # Al agregar: el que sigue todavía no existe.
        self.assertEqual(
            periodo_anterior(self.presupuesto, 3),
            {"etiqueta": "Junio", "unidades": {(self.ropa.pk, None): 20, (self.pan.pk, None): 0}},
        )

    def test_sugerir_etiqueta(self):
        casos = (
            (["Mayo", "Junio"], "Julio"),
            (["Noviembre 2026", "Diciembre 2026"], "Enero 2027"),
            (["Semana 9", "Semana 10"], "Semana 11"),
            (["T05", "T06"], "T07"),
            (["T3 2025", "T4 2025"], "T1 2026"),  # F-A25.
            (["2025", "2026"], "2027"),
            # "Periodo" es también el nombre de relleno: aquí sí sigue la forma.
            (["Periodo 1", "Periodo 2"], "Periodo 3"),
            (["Periodo 7", "Periodo 8"], "Periodo 9"),
            # Aquí la función solo devuelve el de relleno.
            (["Feria", "Rebajas"], ""),
            (["Periodo 2", "Periodo 1"], ""),
            (["Abril", "Junio"], ""),
            (["T" * 58 + "98", "T" * 58 + "99"], ""),  # El que sigue no entra en 60 letras.
            (["Mayo"], ""),
            ([], ""),
        )
        for nombres, esperado in casos:
            with self.subTest(nombres=nombres):
                self.presupuesto.periodos_historicos.all().delete()
                for numero, nombre in enumerate(nombres, start=1):
                    PeriodoHistorico.objects.create(
                        presupuesto=self.presupuesto, numero=numero, etiqueta=nombre
                    )
                self.assertEqual(sugerir_etiqueta(self.presupuesto), esperado)

    def test_historial_por_empresa(self):
        self.registrar(("A", 10, 5), ("B", 20, None))
        vacia = crear_empresa("Vacia", "cajas", TipoPeriodo.MENSUAL)
        sin_presupuesto = Empresa.objects.create(nombre="Del admin")

        def leer(empresas):
            with CaptureQueriesContext(connection) as consultas:
                filas = historial_por_empresa(empresas)
            return [(fila["empresa"], fila["vendido"]) for fila in filas], len(consultas)

        filas, pocas = leer([vacia, self.empresa, sin_presupuesto])
        self.assertEqual(filas, [(vacia, []), (self.empresa, [15, 20]), (sin_presupuesto, [])])
        otras = [crear_empresa(f"E{i}", "cajas", TipoPeriodo.MENSUAL) for i in range(6)]
        for empresa in otras:
            clave = (crear_categoria(empresa, "X").pk, None)
            agregar_periodo(empresa.presupuestos.get(), "P1", {clave: 3})
        filas, muchas = leer([self.empresa, *otras])
        self.assertEqual([vendido for _, vendido in filas], [[15, 20]] + [[3]] * 6)
        self.assertEqual(muchas, pocas)


class PruebaPreciosPorEmpresa(TestCase):
    """F-A19 (TI-00.6): cuántos precios tiene cada empresa, para elegir una."""

    def leer(self, empresas):
        with CaptureQueriesContext(connection) as consultas:
            filas = precios_por_empresa(empresas)
        return [(fila["empresa"], fila["con_precio"], fila["lineas"]) for fila in filas], len(consultas)

    def test_cuenta_las_lineas_con_precio(self):
        empresa = crear_empresa("Taller Norte", "cajas", TipoPeriodo.MENSUAL)
        ropa = crear_categoria(empresa, "Ropa")
        camisa, _ = crear_producto(ropa, "Camisa"), crear_producto(ropa, "Falda")
        pan = crear_categoria(empresa, "Pan")
        presupuesto = empresa.presupuestos.get()
        guardar_precios(presupuesto, {(ropa.pk, camisa.pk): Decimal("2"), (pan.pk, None): Decimal("3")})
        # Dos precios que no cuentan: el de una categoría con productos y el de otro presupuesto.
        PrecioLinea.objects.create(presupuesto=presupuesto, categoria=ropa, precio=Decimal("9"))
        otro = Presupuesto.objects.create(empresa=empresa, nombre="Otro")
        PrecioLinea.objects.create(
            presupuesto=otro, categoria=ropa, producto=ropa.productos.get(nombre="Falda"), precio=Decimal("9")
        )
        vacia = crear_empresa("Vacia", "cajas", TipoPeriodo.MENSUAL)
        sin_presupuesto = Empresa.objects.create(nombre="Del admin")

        filas, pocas = self.leer([vacia, empresa, sin_presupuesto])
        self.assertEqual(filas, [(vacia, 0, 0), (empresa, 2, 3), (sin_presupuesto, 0, 0)])
        otras = [crear_empresa(f"E{i}", "cajas", TipoPeriodo.MENSUAL) for i in range(6)]
        for otra in otras:
            clave = (crear_categoria(otra, "X").pk, None)
            guardar_precios(otra.presupuestos.get(), {clave: Decimal("1")})
        filas, muchas = self.leer([empresa, *otras])
        self.assertEqual([fila[1:] for fila in filas], [(2, 3)] + [(1, 1)] * 6)
        self.assertEqual(muchas, pocas)


class _BaseDistribucion(TestCase):
    """Empresas pequeñas, con historial opcional, para repartir su proyección."""

    CASO_1_SERIE = [850, 920, 980, 1080, 1170]
    CASO_2_SERIE = [210, 230, 228, 255, 270, 281]

    def crear(self, categorias, ventas=None):
        """categorias: {nombre: [productos]}. ventas: {nombre o "Cat / Prod": [unidades]}.

        Deja en self.claves la clave (categoria_id, producto_id) de cada línea.
        """
        empresa = crear_empresa("Empresa de prueba", "unidades", TipoPeriodo.MENSUAL)
        presupuesto = empresa.presupuestos.get()
        self.claves = {}
        for nombre, productos in categorias.items():
            categoria = crear_categoria(empresa, nombre)
            self.claves[nombre] = (categoria.id, None)
            for nombre_producto in productos:
                producto = crear_producto(categoria, nombre_producto)
                self.claves[f"{nombre} / {nombre_producto}"] = (categoria.id, producto.id)
        periodos = {}
        for nombre, serie in (ventas or {}).items():
            categoria_id, producto_id = self.claves[nombre]
            for numero, unidades in enumerate(serie, start=1):
                if numero not in periodos:
                    periodos[numero] = PeriodoHistorico.objects.create(
                        presupuesto=presupuesto, numero=numero, etiqueta=f"P{numero}"
                    )
                VentaHistorica.objects.create(
                    periodo=periodos[numero],
                    categoria_id=categoria_id,
                    producto_id=producto_id,
                    unidades=unidades,
                )
        return presupuesto

    def caso_1(self):
        presupuesto = self.crear({"Damas": [], "Caballeros": [], "Niños": []})
        self.manual(presupuesto, {"Damas": "0.45", "Caballeros": "0.35", "Niños": "0.20"})
        return presupuesto

    def caso_2(self):
        return self.crear(
            {"Bebidas": ["Jugo", "Agua"], "Snacks": []},
            {
                "Bebidas / Jugo": [84, 92, 91, 102, 108, 112],
                "Bebidas / Agua": [42, 46, 46, 51, 54, 57],
                "Snacks": [84, 92, 91, 102, 108, 112],
            },
        )

    def tres_iguales(self):
        """Tres categorías con las mismas ventas: 3 unidades se reparten 1, 1 y 1."""
        return self.crear({n: [] for n in "ABC"}, {n: [1] * 5 for n in "ABC"})

    def cinco_iguales(self):
        """Cinco categorías al 20 %: con 3 unidades el remanente calculado es -1."""
        ventas = {n: [3 if i == j else 0 for j in range(5)] for i, n in enumerate("ABCDE")}
        return self.crear({n: [] for n in "ABCDE"}, ventas)

    def solo_vende_la_primera(self):
        """Cinco categorías y solo vende A: 3 unidades calculadas dan 3, 0, 0, 0 y 0."""
        return self.crear({n: [] for n in "ABCDE"}, {"A": [3] * 5})

    # Con 3 unidades el remanente manual es -1 (CP-10 a).
    VEINTE_CADA_UNA = {n: "0.2" for n in "ABCDE"}

    def manual(self, presupuesto, porcentajes):
        from core.servicios import guardar_participacion_manual

        guardar_participacion_manual(
            presupuesto, {self.claves[n]: Decimal(v) for n, v in porcentajes.items()}
        )

    def proyectar(self, presupuesto, serie, h=3):
        from calculos.servicios import calcular_r2, calcular_recta, proyectar
        from core.servicios import guardar_proyeccion

        recta = calcular_recta(serie)
        resultado_r2 = calcular_r2(serie, recta.a, recta.b)
        valores = proyectar(recta.a, recta.b, recta.n, h)
        return guardar_proyeccion(presupuesto, recta, resultado_r2, valores, None)

    def reparto(self, proyeccion):
        """Unidades por línea de cada periodo, en orden: [[...], [...]]."""
        from core.servicios import obtener_distribucion

        return [
            [fila.unidades for fila in periodo["lineas"]]
            for periodo in obtener_distribucion(proyeccion)
        ]

    def totales(self, proyeccion):
        return list(
            proyeccion.detalles.filter(categoria__isnull=True)
            .order_by("numero_periodo")
            .values_list("unidades", flat=True)
        )


class PruebaGuardarDistribucion(_BaseDistribucion):
    def test_cp_09_caso_1(self):
        proyeccion = self.proyectar(self.caso_1(), self.CASO_1_SERIE)
        self.assertEqual(
            self.reparto(proyeccion), [[558, 434, 248], [594, 462, 264], [630, 490, 280]]
        )
        self.assertEqual(self.totales(proyeccion), [1240, 1320, 1400])
        self.assertEqual(proyeccion.detalles.count(), 12)

    def test_cp_09_caso_2(self):
        proyeccion = self.proyectar(self.caso_2(), self.CASO_2_SERIE, 4)
        self.assertEqual(
            self.reparto(proyeccion),
            [[118, 60, 118], [124, 62, 124], [130, 65, 130], [136, 68, 135]],
        )
        # En un producto se guarda la participación de su categoría (paso 7).
        filas = proyeccion.detalles.filter(numero_periodo=7, categoria__isnull=False)
        partes = {
            (fila.categoria_id, fila.producto_id): (fila.participacion, fila.etiqueta)
            for fila in filas
        }
        self.assertEqual(
            partes,
            {
                self.claves["Bebidas / Jugo"]: (Decimal("0.6655"), "Periodo 7"),
                self.claves["Bebidas / Agua"]: (Decimal("0.3345"), "Periodo 7"),
                self.claves["Snacks"]: (Decimal("0.3996"), "Periodo 7"),
            },
        )

    def test_cp_18_caso_3(self):
        presupuesto = self.crear({n: [] for n in "ABCD"})
        self.manual(presupuesto, {"A": "0.40", "B": "0.30", "C": "0.20", "D": "0.10"})
        proyeccion = self.proyectar(presupuesto, self.CASO_2_SERIE, 4)
        reparto = self.reparto(proyeccion)
        self.assertEqual(
            reparto,
            [[118, 89, 59, 30], [124, 93, 62, 31], [130, 98, 65, 32], [136, 102, 68, 33]],
        )
        self.assertEqual([sum(fila) for fila in reparto], self.totales(proyeccion))

    def test_cp_10_linea_con_cero_por_ciento(self):
        presupuesto = self.tres_iguales()
        self.manual(presupuesto, {"A": "0.5", "B": "0.5", "C": "0"})
        proyeccion = self.proyectar(presupuesto, [3] * 5)
        self.assertEqual(self.reparto(proyeccion), [[2, 1, 0]] * 3)
        self.assertEqual(self.totales(proyeccion), [3, 3, 3])

    def test_cp_10_al_proyectar_quedan_solo_los_totales(self):
        presupuesto = self.cinco_iguales()
        self.manual(presupuesto, self.VEINTE_CADA_UNA)
        proyeccion = self.proyectar(presupuesto, [3] * 5)
        self.assertTrue(proyeccion.vigente)
        self.assertEqual(self.totales(proyeccion), [3, 3, 3])
        self.assertEqual(proyeccion.detalles.count(), 3)
        presupuesto.refresh_from_db()
        self.assertEqual(presupuesto.modo_participacion, "MANUAL")

    def test_falta_un_porcentaje_quedan_solo_los_totales(self):
        presupuesto = self.caso_1()
        crear_categoria(presupuesto.empresa, "Gorras")
        proyeccion = self.proyectar(presupuesto, self.CASO_1_SERIE)
        self.assertEqual(self.totales(proyeccion), [1240, 1320, 1400])
        self.assertEqual(proyeccion.detalles.count(), 3)

    def test_un_error_inesperado_en_las_lineas_deshace_todo(self):
        from unittest import mock

        presupuesto = self.caso_1()
        anterior = self.proyectar(presupuesto, self.CASO_1_SERIE)
        with mock.patch("core.servicios._filas_por_linea", side_effect=RuntimeError("falla")):
            with self.assertRaises(RuntimeError):
                self.proyectar(presupuesto, self.CASO_1_SERIE)
        anterior.refresh_from_db()
        self.assertTrue(anterior.vigente)
        self.assertEqual(Proyeccion.objects.count(), 1)
        self.assertEqual(DetalleProyeccion.objects.count(), 12)


class PruebaRecalcularPresupuesto(_BaseDistribucion):
    def test_sin_vigente_no_hace_nada(self):
        from core.servicios import proyeccion_vigente, recalcular_presupuesto

        presupuesto = self.caso_1()
        self.assertIsNone(proyeccion_vigente(presupuesto))
        recalcular_presupuesto(presupuesto, repartir=True)
        recalcular_presupuesto(presupuesto)
        self.assertFalse(Proyeccion.objects.exists())

    def test_repartir_reemplaza_las_lineas_y_conserva_los_totales(self):
        from core.servicios import recalcular_presupuesto

        presupuesto = self.caso_1()
        proyeccion = self.proyectar(presupuesto, self.CASO_1_SERIE)
        valores_nuevos = {"Damas": "0.20", "Caballeros": "0.35", "Niños": "0.45"}
        for nombre, valor in valores_nuevos.items():
            presupuesto.participaciones_manuales.filter(
                categoria_id=self.claves[nombre][0]
            ).update(porcentaje=Decimal(valor))
        ids_totales = set(
            proyeccion.detalles.filter(categoria__isnull=True).values_list("id", flat=True)
        )
        recalcular_presupuesto(presupuesto, repartir=True)
        self.assertEqual(
            self.reparto(proyeccion), [[248, 434, 558], [264, 462, 594], [280, 490, 630]]
        )
        self.assertEqual(self.totales(proyeccion), [1240, 1320, 1400])
        self.assertEqual(
            set(proyeccion.detalles.filter(categoria__isnull=True).values_list("id", flat=True)),
            ids_totales,
        )
        self.assertEqual(Proyeccion.objects.count(), 1)

    def test_sin_repartir_conserva_las_unidades(self):
        from core.servicios import recalcular_presupuesto

        presupuesto = self.caso_2()
        proyeccion = self.proyectar(presupuesto, self.CASO_2_SERIE, 4)
        antes = self.reparto(proyeccion)
        VentaHistorica.objects.filter(categoria_id=self.claves["Snacks"][0]).update(unidades=900)
        recalcular_presupuesto(presupuesto)
        self.assertEqual(self.reparto(proyeccion), antes)

    def test_reparte_una_proyeccion_que_solo_tenia_totales(self):
        from core.servicios import recalcular_presupuesto

        presupuesto = self.caso_1()
        proyeccion = self.proyectar(presupuesto, self.CASO_1_SERIE)
        proyeccion.detalles.filter(categoria__isnull=False).delete()
        recalcular_presupuesto(presupuesto, repartir=True)
        self.assertEqual(self.reparto(proyeccion)[0], [558, 434, 248])


class PruebaCambiarParticipacion(_BaseDistribucion):
    def test_guardar_porcentajes_reparte_la_vigente(self):
        presupuesto = self.tres_iguales()
        proyeccion = self.proyectar(presupuesto, [3] * 5)
        self.assertEqual(self.reparto(proyeccion), [[1, 1, 1]] * 3)
        self.manual(presupuesto, {"A": "1", "B": "0", "C": "0"})
        self.assertEqual(self.reparto(proyeccion), [[3, 0, 0]] * 3)

    def test_cambiar_de_modo_reparte_la_vigente(self):
        from core.servicios import cambiar_modo_participacion

        presupuesto = self.tres_iguales()
        self.manual(presupuesto, {"A": "1", "B": "0", "C": "0"})
        proyeccion = self.proyectar(presupuesto, [3] * 5)
        cambiar_modo_participacion(presupuesto, "CALCULADA")
        self.assertEqual(self.reparto(proyeccion), [[1, 1, 1]] * 3)
        cambiar_modo_participacion(presupuesto, "MANUAL")
        self.assertEqual(self.reparto(proyeccion), [[3, 0, 0]] * 3)
        self.assertEqual(presupuesto.participaciones_manuales.count(), 3)

    def test_cp_10_al_guardar_porcentajes_no_cambia_nada(self):
        from calculos.servicios import DistribucionInvalida

        presupuesto = self.solo_vende_la_primera()
        proyeccion = self.proyectar(presupuesto, [3] * 5)
        self.assertEqual(self.reparto(proyeccion), [[3, 0, 0, 0, 0]] * 3)
        with self.assertRaises(DistribucionInvalida):
            self.manual(presupuesto, self.VEINTE_CADA_UNA)
        self.assertEqual(presupuesto.modo_participacion, "CALCULADA")
        presupuesto.refresh_from_db()
        self.assertEqual(presupuesto.modo_participacion, "CALCULADA")
        self.assertFalse(ParticipacionManual.objects.exists())
        self.assertEqual(self.reparto(proyeccion), [[3, 0, 0, 0, 0]] * 3)

    def test_cp_10_al_guardar_conserva_los_porcentajes_anteriores(self):
        from calculos.servicios import DistribucionInvalida

        presupuesto = self.cinco_iguales()
        self.manual(presupuesto, {"A": "0", "B": "1", "C": "0", "D": "0", "E": "0"})
        proyeccion = self.proyectar(presupuesto, [3] * 5)
        with self.assertRaises(DistribucionInvalida):
            self.manual(presupuesto, self.VEINTE_CADA_UNA)
        presupuesto.refresh_from_db()
        self.assertEqual(presupuesto.modo_participacion, "MANUAL")
        guardados = presupuesto.participaciones_manuales.order_by("categoria_id")
        self.assertEqual(
            list(guardados.values_list("porcentaje", flat=True)),
            [Decimal(valor) for valor in (0, 1, 0, 0, 0)],
        )
        self.assertEqual(self.reparto(proyeccion), [[0, 3, 0, 0, 0]] * 3)

    def rechaza_modo(self, presupuesto, proyeccion, modo, texto):
        """El modo no cambia (ni en memoria ni en la base) y el reparto se conserva."""
        from calculos.servicios import ParticipacionInvalida
        from core.servicios import cambiar_modo_participacion

        modo_antes, reparto_antes = presupuesto.modo_participacion, self.reparto(proyeccion)
        self.assertNotEqual(modo_antes, modo)
        with self.assertRaises(ParticipacionInvalida) as contexto:
            cambiar_modo_participacion(presupuesto, modo)
        self.assertIn(texto, str(contexto.exception))
        self.assertEqual(presupuesto.modo_participacion, modo_antes)
        presupuesto.refresh_from_db()
        self.assertEqual(presupuesto.modo_participacion, modo_antes)
        self.assertTrue(any(reparto_antes))
        self.assertEqual(self.reparto(proyeccion), reparto_antes)

    def test_usar_manual_con_remanente_negativo(self):
        from core.servicios import cambiar_modo_participacion

        presupuesto = self.solo_vende_la_primera()
        self.manual(presupuesto, self.VEINTE_CADA_UNA)
        cambiar_modo_participacion(presupuesto, "CALCULADA")
        proyeccion = self.proyectar(presupuesto, [3] * 5)
        self.rechaza_modo(presupuesto, proyeccion, "MANUAL", "corrige los porcentajes")

    def test_usar_calculada_con_remanente_negativo(self):
        presupuesto = self.cinco_iguales()
        self.manual(presupuesto, {"A": "1", "B": "0", "C": "0", "D": "0", "E": "0"})
        proyeccion = self.proyectar(presupuesto, [3] * 5)
        self.rechaza_modo(presupuesto, proyeccion, "CALCULADA", "usa la participación manual")

    def test_usar_manual_con_un_porcentaje_que_falta(self):
        from core.servicios import cambiar_modo_participacion

        presupuesto = self.tres_iguales()
        self.manual(presupuesto, {"A": "1", "B": "0", "C": "0"})
        cambiar_modo_participacion(presupuesto, "CALCULADA")
        proyeccion = self.proyectar(presupuesto, [3] * 5)
        crear_categoria(presupuesto.empresa, "Gorras")
        self.rechaza_modo(presupuesto, proyeccion, "MANUAL", "Gorras")

    def test_usar_calculada_sin_ventas(self):
        presupuesto = self.caso_1()
        proyeccion = self.proyectar(presupuesto, self.CASO_1_SERIE)
        self.rechaza_modo(presupuesto, proyeccion, "CALCULADA", "no tiene ventas")

    def test_sin_vigente_solo_cambia_el_modo(self):
        from core.servicios import cambiar_modo_participacion

        presupuesto = self.caso_1()
        cambiar_modo_participacion(presupuesto, "CALCULADA")
        presupuesto.refresh_from_db()
        self.assertEqual(presupuesto.modo_participacion, "CALCULADA")
        self.assertFalse(Proyeccion.objects.exists())


class PruebaLeerDistribucion(_BaseDistribucion):
    def test_obtener_distribucion(self):
        from core.servicios import obtener_distribucion

        proyeccion = self.proyectar(self.caso_2(), self.CASO_2_SERIE, 2)
        periodos = obtener_distribucion(proyeccion)
        self.assertEqual([p["numero"] for p in periodos], [7, 8])
        self.assertEqual([p["etiqueta"] for p in periodos], ["Periodo 7", "Periodo 8"])
        self.assertEqual([p["total"].unidades for p in periodos], [296, 310])
        for periodo in periodos:
            self.assertEqual(
                [(fila.categoria_id, fila.producto_id) for fila in periodo["lineas"]],
                [self.claves[n] for n in ("Bebidas / Jugo", "Bebidas / Agua", "Snacks")],
            )

    def test_las_lineas_siguen_el_orden_de_las_categorias(self):
        presupuesto = self.caso_1()
        proyeccion = self.proyectar(presupuesto, self.CASO_1_SERIE)
        Categoria.objects.filter(pk=self.claves["Damas"][0]).update(orden=99)
        self.assertEqual(self.reparto(proyeccion)[0], [434, 248, 558])

    def test_motivo_con_reparto(self):
        from core.servicios import motivo_sin_reparto

        self.assertIsNone(motivo_sin_reparto(self.proyectar(self.caso_1(), self.CASO_1_SERIE)))

    def test_motivo_con_remanente_negativo_manual(self):
        from core.servicios import motivo_sin_reparto

        presupuesto = self.cinco_iguales()
        self.manual(presupuesto, self.VEINTE_CADA_UNA)
        motivo = motivo_sin_reparto(self.proyectar(presupuesto, [3] * 5))
        self.assertIn("«E» quedaría con -1", motivo)
        self.assertIn("corrige los porcentajes", motivo)

    def test_motivo_con_participacion_calculada_recomienda_la_manual(self):
        from core.servicios import motivo_sin_reparto

        presupuesto = self.cinco_iguales()
        proyeccion = self.proyectar(presupuesto, [3] * 5)
        self.assertEqual(self.reparto(proyeccion), [[], [], []])
        self.assertIn("usa la participación manual", motivo_sin_reparto(proyeccion))
        presupuesto.refresh_from_db()
        self.assertEqual(presupuesto.modo_participacion, "CALCULADA")

    def test_motivo_si_ahora_ya_se_puede_repartir(self):
        from core.servicios import motivo_sin_reparto

        proyeccion = self.proyectar(self.caso_1(), self.CASO_1_SERIE)
        proyeccion.detalles.filter(categoria__isnull=False).delete()
        self.assertIn("proyecta otra vez", motivo_sin_reparto(proyeccion))
        self.assertEqual(proyeccion.detalles.count(), 3)


class PruebaSinVentasDesdeElHistorial(_BaseDistribucion):
    """HU-33 (TI-33.2): del historial al reparto, con líneas y grupos sin ventas."""

    def partes(self, presupuesto):
        """Participación calculada de las categorías, en orden."""
        from core.servicios import obtener_participacion

        return [dato["participacion"] for dato in obtener_participacion(presupuesto)]

    def test_cp_15_linea_sin_ventas(self):
        presupuesto = self.crear(
            {"A": [], "B": [], "C": []}, {"A": [20] * 5, "B": [20] * 5, "C": [0] * 5}
        )
        self.assertEqual(self.partes(presupuesto), [Decimal("0.5"), Decimal("0.5"), Decimal("0")])
        proyeccion = self.proyectar(presupuesto, [301] * 5, 1)
        self.assertEqual(self.reparto(proyeccion), [[151, 150, 0]])

    def test_cp_16_la_ultima_linea_no_vendio(self):
        presupuesto = self.crear(
            {n: [] for n in "ABCD"},
            {"A": [1, 0, 0, 0, 0], "B": [0, 1, 0, 0, 0], "C": [1, 1, 1, 1, 0], "D": [0] * 5},
        )
        self.assertEqual(
            self.partes(presupuesto),
            [Decimal("0.1667"), Decimal("0.1667"), Decimal("0.6666"), Decimal("0")],
        )
        proyeccion = self.proyectar(presupuesto, [60] * 5, 1)
        self.assertEqual(self.reparto(proyeccion), [[10, 10, 40, 0]])

    def test_cp_17_empresa_sin_ventas(self):
        from core.servicios import motivo_sin_reparto

        presupuesto = self.crear({"A": [], "B": []}, {"A": [0] * 5, "B": [0] * 5})
        self.assertEqual(self.partes(presupuesto), [Decimal("0"), Decimal("0")])
        proyeccion = self.proyectar(presupuesto, [0] * 5)
        self.assertEqual(self.totales(proyeccion), [0, 0, 0])
        self.assertEqual(self.reparto(proyeccion), [[], [], []])
        self.assertIn("La empresa no tiene ventas", motivo_sin_reparto(proyeccion))

    def test_un_grupo_sin_ventas_no_impide_repartir_los_demas(self):
        presupuesto = self.crear(
            {"A": [], "B": [], "C": ["P1", "P2"]},
            {"A": [30] * 5, "B": [10] * 5, "C / P1": [0] * 5, "C / P2": [0] * 5},
        )
        self.assertEqual(self.partes(presupuesto), [Decimal("0.75"), Decimal("0.25"), Decimal("0")])
        proyeccion = self.proyectar(presupuesto, [40] * 5, 1)
        self.assertEqual(self.reparto(proyeccion), [[30, 10, 0, 0]])


class PruebaObtenerTendencia(_BaseDistribucion):
    """Lo vendido y lo que marca la recta en cada periodo (HU-11, TI-11.2; CP-31)."""

    def preparar(self, serie):
        """Una empresa con una sola línea, ya proyectada."""
        self.presupuesto = self.crear({"General": []}, {"General": serie})
        self.proyectar(self.presupuesto, serie)

    def tendencia(self):
        """La de la proyección leída de la base: con la a y la b de 8 decimales."""
        return servicios.obtener_tendencia(servicios.proyeccion_vigente(self.presupuesto))

    def filas(self, *campos):
        return [tuple(fila[campo] for campo in campos) for fila in self.tendencia()]

    def test_caso_1(self):
        self.preparar(self.CASO_1_SERIE)
        self.assertEqual(self.tendencia(), [
            {"numero": 1, "etiqueta": "P1", "unidades": 850, "tendencia": 840},
            {"numero": 2, "etiqueta": "P2", "unidades": 920, "tendencia": 920},
            {"numero": 3, "etiqueta": "P3", "unidades": 980, "tendencia": 1000},
            {"numero": 4, "etiqueta": "P4", "unidades": 1080, "tendencia": 1080},
            {"numero": 5, "etiqueta": "P5", "unidades": 1170, "tendencia": 1160},
        ])

    def test_caso_2_suma_todas_las_lineas(self):
        self.presupuesto = self.caso_2()
        self.proyectar(self.presupuesto, self.CASO_2_SERIE, 4)
        self.assertEqual(
            self.filas("unidades", "tendencia"),
            [(210, 210), (230, 224), (228, 238), (255, 253), (270, 267), (281, 282)],
        )

    def test_las_ventas_son_las_de_hoy_y_la_recta_la_guardada(self):
        self.preparar(self.CASO_1_SERIE)
        periodo = self.presupuesto.periodos_historicos.get(numero=5)
        servicios.editar_periodo(periodo, "Quinto", {self.claves["General"]: 1500})
        self.assertEqual(
            self.filas("numero", "etiqueta", "unidades", "tendencia")[-1],
            (5, "Quinto", 1500, 1160),
        )

    def test_un_periodo_nuevo_no_entra_y_uno_eliminado_no_aparece(self):
        self.preparar(self.CASO_1_SERIE)
        servicios.agregar_periodo(self.presupuesto, "P6", {self.claves["General"]: 1300})
        self.assertEqual(self.filas("numero"), [(1,), (2,), (3,), (4,), (5,)])
        for _ in range(2):
            servicios.eliminar_ultimo_periodo(self.presupuesto)
        self.assertEqual(
            self.filas("numero", "tendencia"), [(1, 840), (2, 920), (3, 1000), (4, 1080)]
        )

    def test_un_hueco_no_corre_a_los_demas(self):
        """Solo puede pasar si se borra un periodo desde el admin."""
        self.preparar(self.CASO_1_SERIE)
        self.presupuesto.periodos_historicos.get(numero=2).delete()
        self.assertEqual(
            self.filas("numero", "tendencia"), [(1, 840), (3, 1000), (4, 1080), (5, 1160)]
        )

    def test_puede_ser_negativa(self):
        self.preparar([0, 0, 0, 0, 100])
        self.assertEqual(self.filas("tendencia"), [(-20,), (0,), (20,), (40,), (60,)])


class PruebaObtenerGrafico(_BaseDistribucion):
    """Lo que dibuja el gráfico de tendencia, periodo por periodo (HU-10, TI-10.1)."""

    def preparar(self, serie):
        """Una empresa con una sola línea, ya proyectada a 3 periodos."""
        self.presupuesto = self.crear({"General": []}, {"General": serie})
        self.proyectar(self.presupuesto, serie)

    def grafico(self):
        """El de la proyección leída de la base: con la a y la b de 8 decimales."""
        return servicios.obtener_grafico(servicios.proyeccion_vigente(self.presupuesto))

    def columna(self, campo):
        return [fila[campo] for fila in self.grafico()]

    def test_caso_1(self):
        """CP-03 y CP-31: lo vendido, la recta completa y lo proyectado."""
        self.preparar(self.CASO_1_SERIE)
        campos = ("numero", "etiqueta", "real", "recta", "proyectado")
        esperado = [
            (1, "P1", 850, 840, None),
            (2, "P2", 920, 920, None),
            (3, "P3", 980, 1000, None),
            (4, "P4", 1080, 1080, None),
            (5, "P5", 1170, 1160, None),
            (6, "Periodo 6", None, 1240, 1240),
            (7, "Periodo 7", None, 1320, 1320),
            (8, "Periodo 8", None, 1400, 1400),
        ]
        self.assertEqual(self.grafico(), [dict(zip(campos, fila)) for fila in esperado])

    def test_caso_2_suma_todas_las_lineas_y_no_redondea_la_recta(self):
        """CP-03 y CP-31: redondeada, la recta va de 210 a 339."""
        self.presupuesto = self.caso_2()
        self.proyectar(self.presupuesto, self.CASO_2_SERIE, 4)
        self.assertEqual(self.columna("real"), [210, 230, 228, 255, 270, 281] + [None] * 4)
        self.assertEqual(self.columna("proyectado"), [None] * 6 + [296, 310, 325, 339])
        recta = [
            "209.80952381", "224.15238095", "238.49523809", "252.83809523", "267.18095237",
            "281.52380951", "295.86666665", "310.20952379", "324.55238093", "338.89523807",
        ]
        self.assertEqual(self.columna("recta"), [Decimal(valor) for valor in recta])

    def test_ventas_iguales(self):
        """CP-14: la recta es horizontal."""
        self.preparar([100] * 5)
        self.assertEqual(self.columna("real"), [100] * 5 + [None] * 3)
        self.assertEqual(self.columna("recta"), [100] * 8)
        self.assertEqual(self.columna("proyectado"), [None] * 5 + [100] * 3)

    def test_la_recta_puede_bajar_de_cero(self):
        """Y una venta de 0 es un dato: no queda vacía."""
        self.preparar([0, 0, 0, 0, 100])
        self.assertEqual(self.columna("real"), [0, 0, 0, 0, 100] + [None] * 3)
        self.assertEqual(self.columna("recta"), [-20, 0, 20, 40, 60, 80, 100, 120])

    def test_las_ventas_son_las_de_hoy_y_la_recta_la_guardada(self):
        self.preparar(self.CASO_1_SERIE)
        esperado = self.grafico()
        periodo = self.presupuesto.periodos_historicos.get(numero=5)
        servicios.editar_periodo(periodo, "Quinto", {self.claves["General"]: 1500})
        esperado[4].update(etiqueta="Quinto", real=1500)
        self.assertEqual(self.grafico(), esperado)

    def test_un_periodo_nuevo_sale_solo_como_proyectado(self):
        """CP-34: hasta proyectar otra vez; entonces sale como vendido."""
        self.preparar(self.CASO_1_SERIE)
        esperado = self.grafico()
        servicios.agregar_periodo(self.presupuesto, "P6", {self.claves["General"]: 1250})
        self.assertEqual(self.grafico(), esperado)
        self.proyectar(self.presupuesto, self.CASO_1_SERIE + [1250])
        self.assertEqual(self.columna("numero"), [1, 2, 3, 4, 5, 6, 7, 8, 9])
        sexto = self.grafico()[5]
        self.assertEqual(
            (sexto["etiqueta"], sexto["real"], sexto["proyectado"]), ("P6", 1250, None)
        )

    def test_un_periodo_eliminado_conserva_su_lugar(self):
        """Queda solo con la recta, sin nombre ni venta."""
        self.preparar(self.CASO_1_SERIE)
        esperado = self.grafico()
        servicios.eliminar_ultimo_periodo(self.presupuesto)
        esperado[4].update(etiqueta=None, real=None)
        self.assertEqual(self.grafico(), esperado)

    def test_lo_proyectado_es_lo_guardado(self):
        """Como en la tabla: redondear otra vez la recta, con 8 decimales, daría 2 y no 3."""
        self.preparar([1, 1, 1, 1, 2, 2, 2])
        noveno = self.grafico()[8]
        self.assertEqual((noveno["recta"], noveno["proyectado"]), (Decimal("2.49999996"), 3))

    def test_una_fila_por_periodo_con_cualquier_horizonte(self):
        self.preparar(self.CASO_1_SERIE)
        for h in (1, 12):
            with self.subTest(horizonte=h):
                self.proyectar(self.presupuesto, self.CASO_1_SERIE, h)
                self.assertEqual(self.columna("numero"), list(range(1, 5 + h + 1)))
                proyectado = [1160 + 80 * paso for paso in range(1, h + 1)]
                self.assertEqual(self.columna("proyectado"), [None] * 5 + proyectado)


class PruebaValoresReferencia(_BaseDistribucion):
    """Valores de referencia de a y b, y su proyección para comparar (HU-34, TI-34.1)."""

    def guardar(self, a, b):
        """Guarda los dos; un texto pasa a Decimal y None queda como None."""
        guardar_valores_referencia(
            self.presupuesto, *(None if valor is None else Decimal(valor) for valor in (a, b))
        )

    def guardados(self):
        """La a y la b leídas de la base, no las del objeto en memoria."""
        return Presupuesto.objects.values_list("a_referencia", "b_referencia").get(
            pk=self.presupuesto.pk
        )

    def preparar(self, h=3):
        """El Caso 1 en una sola línea, ya proyectado."""
        self.presupuesto = self.crear({"General": []}, {"General": self.CASO_1_SERIE})
        self.proyectar(self.presupuesto, self.CASO_1_SERIE, h)

    def referencia(self):
        """La de la proyección vigente, todo leído de la base."""
        presupuesto = Presupuesto.objects.get(pk=self.presupuesto.pk)
        return obtener_proyeccion_referencia(servicios.proyeccion_vigente(presupuesto))

    def columna(self, campo):
        return [fila[campo] for fila in self.referencia()["filas"]]

    # Guardar los dos valores

    def test_guarda_los_dos_valores_y_none_los_quita(self):
        self.presupuesto = self.crear({"A": []})
        for a, b in (("766", "80"), ("0", "0"), ("195.4667", "-14.3429")):
            with self.subTest(a=a, b=b):
                self.guardar(a, b)
                self.assertEqual(self.guardados(), (Decimal(a), Decimal(b)))
        self.guardar(None, None)
        self.assertEqual(self.guardados(), (None, None))

    def test_rechaza_valores_no_validos_y_conserva_los_anteriores(self):
        self.presupuesto = self.crear({"A": []})
        self.guardar("766", "80")
        for a, b, campo, motivo in (
            (None, "80", "a_referencia", "los dos valores"),
            ("766", None, "b_referencia", "los dos valores"),
            ("0", None, "b_referencia", "los dos valores"),
            ("1.00001", "80", "a_referencia", "4 decimales"),
            ("766", "-1.00001", "b_referencia", "4 decimales"),
            ("10000000000", "80", "a_referencia", "demasiado grande"),
            ("766", "-10000000000", "b_referencia", "demasiado grande"),
            ("1E+40", "80", "a_referencia", "demasiado grande"),
            ("NaN", "80", "a_referencia", "Escribe un número"),
            ("766", "Infinity", "b_referencia", "Escribe un número"),
        ):
            with self.subTest(a=a, b=b):
                with self.assertRaises(ValidationError) as contexto:
                    self.guardar(a, b)
                errores = contexto.exception.message_dict
                self.assertEqual(list(errores), [campo])
                self.assertIn(motivo, errores[campo][0])
                self.assertEqual(self.guardados(), (Decimal("766"), Decimal("80")))
                self.assertEqual(self.presupuesto.a_referencia, Decimal("766"))
                self.assertEqual(self.presupuesto.b_referencia, Decimal("80"))

    def test_si_los_dos_estan_mal_senala_los_dos(self):
        self.presupuesto = self.crear({"A": []})
        with self.assertRaises(ValidationError) as contexto:
            self.guardar("1.00001", "10000000000")
        self.assertEqual(set(contexto.exception.message_dict), {"a_referencia", "b_referencia"})

    def test_acepta_el_valor_mas_grande_y_lo_proyecta(self):
        """10 cifras enteras y 4 decimales, con el horizonte más largo."""
        self.preparar(h=12)
        mayor = "9999999999.9999"
        for signo in ("", "-"):
            with self.subTest(signo=signo):
                self.guardar(signo + mayor, signo + mayor)
                self.assertEqual(self.guardados(), (Decimal(signo + mayor),) * 2)
                # a + b·17 = 18 veces el valor: 179 999 999 999,9982.
                self.assertEqual(self.columna("referencia")[-1], int(signo + "180000000000"))

    def test_no_cambia_los_de_otra_empresa(self):
        self.presupuesto = self.crear({"A": []})
        otra = crear_empresa("Otra empresa", "unidades", TipoPeriodo.MENSUAL).presupuestos.get()
        self.guardar("766", "80")
        otra.refresh_from_db()
        self.assertEqual((otra.a_referencia, otra.b_referencia), (None, None))

    # Lo oficial no cambia

    def test_no_cambia_la_proyeccion_ni_el_presupuesto(self):
        """CP-23: siguen con la a calculada (760)."""
        self.presupuesto = self.caso_1()
        guardar_precios(
            self.presupuesto,
            {
                self.claves["Damas"]: Decimal("38"),
                self.claves["Caballeros"]: Decimal("45"),
                self.claves["Niños"]: Decimal("28"),
            },
        )
        guardar_porcentaje_contado(self.presupuesto, Decimal("60"))
        vigente = self.proyectar(self.presupuesto, self.CASO_1_SERIE)

        def oficial():
            propios = ("a_referencia", "b_referencia", "actualizado_en")
            presupuesto = Presupuesto.objects.filter(pk=self.presupuesto.pk).values().get()
            return (
                {campo: valor for campo, valor in presupuesto.items() if campo not in propios},
                list(Proyeccion.objects.values()),
                list(DetalleProyeccion.objects.order_by("id").values()),
                resumen_presupuesto(Proyeccion.objects.get(pk=vigente.pk)),
            )

        antes = oficial()
        self.assertEqual(antes[1][0]["a"], Decimal("760"))
        for a, b in (("766", "80"), (None, None)):
            with self.subTest(a=a, b=b):
                self.guardar(a, b)
                self.assertEqual(oficial(), antes)

    def test_no_pone_ni_quita_la_marca_de_recalculo(self):
        self.preparar()
        for marca in (False, True):
            with self.subTest(marca=marca):
                Presupuesto.objects.filter(pk=self.presupuesto.pk).update(pendiente_recalculo=marca)
                # El objeto en memoria sigue con la marca anterior: tampoco debe guardarla.
                self.guardar("766", "80")
                guardada = Presupuesto.objects.get(pk=self.presupuesto.pk).pendiente_recalculo
                self.assertEqual(guardada, marca)

    # La proyección de referencia

    def test_caso_1(self):
        """CP-23: la referencia, la oficial y la diferencia."""
        self.preparar()
        self.guardar("766", "80")
        campos = ("numero", "etiqueta", "oficial", "referencia", "diferencia")
        filas = [
            (6, "Periodo 6", 1240, 1246, 6),
            (7, "Periodo 7", 1320, 1326, 6),
            (8, "Periodo 8", 1400, 1406, 6),
        ]
        self.assertEqual(
            self.referencia(),
            {
                "filas": [dict(zip(campos, fila)) for fila in filas],
                "total_oficial": 3960,
                "total_referencia": 3978,
                "total_diferencia": 18,
            },
        )

    def test_none_si_falta_alguno(self):
        """El admin puede dejar uno solo; un 0 sí cuenta como valor."""
        self.preparar()
        for a, b in ((None, None), (Decimal("766"), None), (None, Decimal("80"))):
            with self.subTest(a=a, b=b):
                Presupuesto.objects.filter(pk=self.presupuesto.pk).update(
                    a_referencia=a, b_referencia=b
                )
                self.assertIsNone(self.referencia())
        self.guardar("0", "0")
        self.assertEqual(self.columna("referencia"), [0, 0, 0])

    def test_los_negativos_no_se_cambian_por_cero(self):
        self.preparar()
        self.guardar("100", "-20")
        self.assertEqual(self.columna("referencia"), [-20, -40, -60])
        self.assertEqual(self.columna("diferencia"), [-1260, -1360, -1460])
        referencia = self.referencia()
        self.assertEqual(referencia["total_referencia"], -120)
        self.assertEqual(referencia["total_diferencia"], -4080)

    def test_redondeo_aritmetico_y_total_de_lo_redondeado(self):
        """0,5 sube y -2,5 da -3, igual que Excel."""
        self.preparar()
        for a, unidades in (("0.5", 1), ("-2.5", -3)):
            with self.subTest(a=a):
                self.guardar(a, "0")
                self.assertEqual(self.columna("referencia"), [unidades] * 3)
                self.assertEqual(self.referencia()["total_referencia"], unidades * 3)

    def test_usa_todos_los_decimales_que_dejo_el_admin(self):
        """Con 4 decimales, 0,49999999 pasaría a 0,5 y daría 1."""
        self.preparar()
        Presupuesto.objects.filter(pk=self.presupuesto.pk).update(
            a_referencia=Decimal("0.49999999"), b_referencia=Decimal("0")
        )
        self.assertEqual(self.columna("referencia"), [0, 0, 0])

    def test_usa_la_proyeccion_guardada_y_no_el_historial_de_hoy(self):
        self.preparar()
        self.guardar("766", "80")
        DetalleProyeccion.objects.filter(numero_periodo=6).update(etiqueta="Junio")
        esperado = self.referencia()
        self.assertEqual(self.columna("etiqueta"), ["Junio", "Periodo 7", "Periodo 8"])

        def eliminar_dos():
            eliminar_ultimo_periodo(self.presupuesto)
            eliminar_ultimo_periodo(self.presupuesto)
            self.assertEqual(self.presupuesto.periodos_historicos.count(), 4)

        def cambiar_horizonte():
            self.presupuesto.horizonte = 5
            self.presupuesto.save(update_fields=["horizonte"])

        for nombre, cambio in (
            ("un periodo mas", lambda: agregar_periodo(
                self.presupuesto, "P6", {self.claves["General"]: 1250}
            )),
            ("quedan 4 periodos", eliminar_dos),
            ("otro horizonte", cambiar_horizonte),
        ):
            with self.subTest(nombre):
                cambio()
                self.assertEqual(self.referencia(), esperado)


# HU-01 (TI-01.4): usuarios, roles, empresas asignadas, descuentos y montos.


def _usuario(nombre, rol=None, **extra):
    usuario = get_user_model().objects.create_user(username=nombre, password="clave-de-prueba", **extra)
    if rol is not None:
        PerfilUsuario.objects.create(usuario=usuario, rol=rol)
    return usuario


class PruebaModelosUsuarios(TestCase):
    def setUp(self):
        self.empresa = Empresa.objects.create(nombre="Empresa Uno", tipo_periodo=TipoPeriodo.MENSUAL)
        self.usuario = _usuario("contador", Rol.CONTADOR)

    def test_perfil_empieza_sin_clave_temporal(self):
        self.assertFalse(self.usuario.perfil.debe_cambiar_clave)
        self.assertEqual(self.usuario.perfil.rol, Rol.CONTADOR)

    def test_un_usuario_no_tiene_dos_perfiles(self):
        with self.assertRaises(IntegrityError), transaction.atomic():
            PerfilUsuario.objects.create(usuario=self.usuario, rol=Rol.GERENTE)

    def test_no_se_repite_la_empresa_del_usuario(self):
        UsuarioEmpresa.objects.create(usuario=self.usuario, empresa=self.empresa)
        with self.assertRaises(IntegrityError), transaction.atomic():
            UsuarioEmpresa.objects.create(usuario=self.usuario, empresa=self.empresa)

    def test_rol_invalido_se_rechaza(self):
        perfil = PerfilUsuario(usuario=_usuario("otro"), rol="JEFE")
        with self.assertRaises(ValidationError):
            perfil.full_clean()

    def test_contrasena_se_guarda_con_hash(self):
        self.assertNotEqual(self.usuario.password, "clave-de-prueba")
        self.assertNotIn("clave-de-prueba", self.usuario.password)
        self.assertTrue(self.usuario.check_password("clave-de-prueba"))
        self.assertFalse(self.usuario.check_password("otra-clave"))


class PruebaDescuentosYMontos(TestCase):
    def setUp(self):
        self.empresa = Empresa.objects.create(nombre="Empresa Uno", tipo_periodo=TipoPeriodo.MENSUAL)
        self.presupuesto = Presupuesto.objects.create(empresa=self.empresa)
        self.categoria = Categoria.objects.create(empresa=self.empresa, nombre="Linea A", orden=1)
        self.con_productos = Categoria.objects.create(empresa=self.empresa, nombre="Linea B", orden=2)
        self.producto = Producto.objects.create(categoria=self.con_productos, nombre="Producto 1", orden=1)

    def _descuento(self, porcentaje="5.00", producto=None, categoria=None, numero=6):
        return DescuentoLinea(
            presupuesto=self.presupuesto,
            categoria=categoria or (self.con_productos if producto else self.categoria),
            producto=producto,
            numero_periodo=numero,
            porcentaje=Decimal(porcentaje),
        )

    def test_un_descuento_por_linea_y_periodo_sin_producto(self):
        self._descuento().save()
        self._descuento(numero=7).save()
        with self.assertRaises(IntegrityError), transaction.atomic():
            self._descuento("3.00").save()

    def test_un_descuento_por_linea_y_periodo_con_producto(self):
        self._descuento(producto=self.producto).save()
        with self.assertRaises(IntegrityError), transaction.atomic():
            self._descuento("3.00", producto=self.producto).save()

    def test_porcentaje_de_0_a_100(self):
        self._descuento("0.00").full_clean()
        self._descuento("100.00").full_clean()
        for porcentaje in ("-0.01", "100.01"):
            with self.assertRaises(ValidationError):
                self._descuento(porcentaje).full_clean()

    def test_detalle_con_montos_vacios(self):
        usuario = _usuario("contador", Rol.CONTADOR)
        proyeccion = Proyeccion.objects.create(
            presupuesto=self.presupuesto, creado_por=usuario, n=5,
            suma_x=15, suma_y=15, suma_x2=55, suma_xy=55, a=1, b=0, horizonte=1,
        )
        detalle = DetalleProyeccion.objects.create(
            proyeccion=proyeccion, numero_periodo=6, etiqueta="Periodo 6",
            participacion=Decimal("1.0000"), unidades=10,
        )
        detalle.refresh_from_db()
        for campo in ("ventas_brutas", "descuento", "ventas_netas", "contado", "credito"):
            self.assertIsNone(getattr(detalle, campo))
        detalle.ventas_brutas = Decimal("1903.70")
        detalle.save()
        detalle.refresh_from_db()
        self.assertEqual(detalle.ventas_brutas, Decimal("1903.70"))


class PruebaRolYEmpresasVisibles(TestCase):
    def setUp(self):
        self.uno = Empresa.objects.create(nombre="Empresa Uno", tipo_periodo=TipoPeriodo.MENSUAL)
        self.dos = Empresa.objects.create(nombre="Empresa Dos", tipo_periodo=TipoPeriodo.MENSUAL)
        self.tres = Empresa.objects.create(nombre="Empresa Tres", tipo_periodo=TipoPeriodo.MENSUAL)

    def test_rol_de_cada_perfil(self):
        for rol in Rol:
            self.assertEqual(rol_usuario(_usuario(f"usuario_{rol}", rol)), rol)

    def test_superusuario_sin_perfil_es_superadmin(self):
        jefe = get_user_model().objects.create_superuser(username="jefe", password="clave-de-prueba")
        self.assertEqual(rol_usuario(jefe), Rol.SUPERADMIN)

    def test_usuario_sin_perfil_o_sin_sesion_no_tiene_rol(self):
        self.assertIsNone(rol_usuario(_usuario("sin_perfil")))
        self.assertIsNone(rol_usuario(AnonymousUser()))

    def test_superadmin_ve_todas(self):
        admin = _usuario("admin", Rol.SUPERADMIN)
        self.assertEqual(set(empresas_visibles(admin)), {self.uno, self.dos, self.tres})

    def test_contador_y_gerente_ven_solo_las_asignadas(self):
        contador = _usuario("contador", Rol.CONTADOR)
        gerente = _usuario("gerente", Rol.GERENTE)
        UsuarioEmpresa.objects.create(usuario=contador, empresa=self.uno)
        UsuarioEmpresa.objects.create(usuario=gerente, empresa=self.dos)
        self.assertEqual(list(empresas_visibles(contador)), [self.uno])
        self.assertEqual(list(empresas_visibles(gerente)), [self.dos])

    def test_gerente_con_empresas_de_dos_contadores(self):
        # Parte de datos de CP-25: cada contador asigna una empresa suya al mismo gerente.
        gerente = _usuario("gerente", Rol.GERENTE)
        for nombre, empresa in (("contador_a", self.uno), ("contador_b", self.dos)):
            UsuarioEmpresa.objects.create(usuario=_usuario(nombre, Rol.CONTADOR), empresa=empresa)
            UsuarioEmpresa.objects.create(usuario=gerente, empresa=empresa)
        self.assertEqual(set(empresas_visibles(gerente)), {self.uno, self.dos})

    def test_usuario_desactivado_o_sin_perfil_no_ve_ninguna(self):
        desactivado = _usuario("desactivado", Rol.SUPERADMIN, is_active=False)
        sin_perfil = _usuario("sin_perfil")
        UsuarioEmpresa.objects.create(usuario=sin_perfil, empresa=self.uno)
        self.assertFalse(empresas_visibles(desactivado).exists())
        self.assertFalse(empresas_visibles(sin_perfil).exists())
        self.assertFalse(empresas_visibles(AnonymousUser()).exists())

    def test_clave_temporal(self):
        gerente = _usuario("gerente", Rol.GERENTE)
        self.assertFalse(tiene_clave_temporal(gerente))
        gerente.perfil.debe_cambiar_clave = True
        gerente.perfil.save()
        self.assertTrue(tiene_clave_temporal(gerente))
        self.assertFalse(tiene_clave_temporal(_usuario("sin_perfil")))
        self.assertFalse(tiene_clave_temporal(AnonymousUser()))


class PruebaMigracionUsuarios(TransactionTestCase):
    antes = [("core", "0004_precio_mayor_que_cero")]
    despues = [("core", "0005_usuarios_descuentos_montos")]

    def test_usuarios_existentes_reciben_perfil(self):
        executor = MigrationExecutor(connection)
        executor.migrate(self.antes)
        apps_antes = executor.loader.project_state(self.antes).apps
        Usuario = apps_antes.get_model("auth", "User")
        Usuario.objects.create(username="jefe", is_superuser=True, is_staff=True)
        Usuario.objects.create(username="normal")

        executor = MigrationExecutor(connection)
        executor.loader.build_graph()
        executor.migrate(self.despues)
        apps_despues = executor.loader.project_state(self.despues).apps
        Perfil = apps_despues.get_model("core", "PerfilUsuario")
        Asignacion = apps_despues.get_model("core", "UsuarioEmpresa")

        perfiles = {p.usuario.username: p for p in Perfil.objects.select_related("usuario")}
        self.assertEqual(perfiles["jefe"].rol, "SUPERADMIN")
        self.assertEqual(perfiles["normal"].rol, "CONTADOR")
        self.assertFalse(any(p.debe_cambiar_clave for p in perfiles.values()))
        self.assertFalse(Asignacion.objects.exists())

        executor = MigrationExecutor(connection)
        executor.loader.build_graph()
        executor.migrate(executor.loader.graph.leaf_nodes())


class PruebaVentasBrutasGuardadas(_BaseDistribucion):
    """HU-14 (TI-14.2): ventas brutas dentro de recalcular_presupuesto (CP-11, CP-18, CP-19, CP-20)."""

    CASO_1_PRECIOS = {"Damas": "38", "Caballeros": "45", "Niños": "28"}
    CASO_2_PRECIOS = {"Bebidas / Jugo": "1.25", "Bebidas / Agua": "0.80", "Snacks": "2.10"}

    def precios(self, presupuesto, precios):
        guardar_precios(presupuesto, {self.claves[n]: Decimal(v) for n, v in precios.items()})

    def brutas_totales(self, proyeccion):
        return list(
            proyeccion.detalles.filter(categoria__isnull=True)
            .order_by("numero_periodo")
            .values_list("ventas_brutas", flat=True)
        )

    def brutas_lineas(self, proyeccion):
        from core.servicios import obtener_distribucion

        return [
            [fila.ventas_brutas for fila in periodo["lineas"]]
            for periodo in obtener_distribucion(proyeccion)
        ]

    def test_caso_1_cp_11(self):
        presupuesto = self.caso_1()
        self.precios(presupuesto, self.CASO_1_PRECIOS)
        proyeccion = self.proyectar(presupuesto, self.CASO_1_SERIE)
        self.assertEqual(
            self.brutas_lineas(proyeccion)[0],
            [Decimal("21204.00"), Decimal("19530.00"), Decimal("6944.00")],
        )
        totales = self.brutas_totales(proyeccion)
        self.assertEqual(totales, [Decimal("47678.00"), Decimal("50754.00"), Decimal("53830.00")])
        self.assertEqual(sum(totales), Decimal("152262.00"))

    def test_caso_2_cp_11(self):
        presupuesto = self.caso_2()
        self.precios(presupuesto, self.CASO_2_PRECIOS)
        proyeccion = self.proyectar(presupuesto, self.CASO_2_SERIE, h=4)
        totales = self.brutas_totales(proyeccion)
        self.assertEqual(
            totales,
            [Decimal("443.30"), Decimal("465.00"), Decimal("487.50"), Decimal("507.90")],
        )
        self.assertEqual(sum(totales), Decimal("1903.70"))

    def test_caso_3_cp_18(self):
        presupuesto = self.crear({n: [] for n in "ABCD"})
        self.manual(presupuesto, {"A": "0.40", "B": "0.30", "C": "0.20", "D": "0.10"})
        self.precios(presupuesto, {"A": "12.50", "B": "8.00", "C": "20.00", "D": "5.75"})
        proyeccion = self.proyectar(presupuesto, self.CASO_2_SERIE, h=4)
        totales = self.brutas_totales(proyeccion)
        self.assertEqual(totales[0], Decimal("3539.50"))
        self.assertEqual(sum(totales), Decimal("15210.50"))

    def test_cambiar_un_precio_recalcula_sin_proyectar_cp_19(self):
        presupuesto = self.caso_1()
        self.precios(presupuesto, self.CASO_1_PRECIOS)
        proyeccion = self.proyectar(presupuesto, self.CASO_1_SERIE)
        unidades = self.reparto(proyeccion)
        self.precios(presupuesto, {"Damas": "40"})
        self.assertEqual(self.reparto(proyeccion), unidades)
        self.assertEqual(sum(self.brutas_totales(proyeccion)), Decimal("155826.00"))

    def test_falta_un_precio_cp_20(self):
        from core.servicios import precios_faltantes

        presupuesto = self.caso_1()
        self.precios(presupuesto, {"Damas": "38", "Caballeros": "45"})
        proyeccion = self.proyectar(presupuesto, self.CASO_1_SERIE)
        self.assertEqual(precios_faltantes(proyeccion), ["Niños"])
        self.assertEqual(self.reparto(proyeccion)[0], [558, 434, 248])
        self.assertFalse(proyeccion.detalles.exclude(ventas_brutas=None).exists())
        # Al guardar el precio que faltaba, los montos se calculan solos.
        self.precios(presupuesto, {"Niños": "28"})
        self.assertEqual(precios_faltantes(proyeccion), [])
        self.assertEqual(sum(self.brutas_totales(proyeccion)), Decimal("152262.00"))

    def test_quitar_un_precio_deja_los_montos_vacios(self):
        presupuesto = self.caso_1()
        self.precios(presupuesto, self.CASO_1_PRECIOS)
        proyeccion = self.proyectar(presupuesto, self.CASO_1_SERIE)
        guardar_precios(presupuesto, {self.claves["Niños"]: None})
        self.assertFalse(proyeccion.detalles.exclude(ventas_brutas=None).exists())

    def test_una_linea_agregada_despues_no_cuenta(self):
        from core.servicios import precios_faltantes

        presupuesto = self.caso_1()
        self.precios(presupuesto, self.CASO_1_PRECIOS)
        proyeccion = self.proyectar(presupuesto, self.CASO_1_SERIE)
        crear_categoria(presupuesto.empresa, "Nueva")
        self.precios(presupuesto, {"Damas": "38"})
        self.assertEqual(precios_faltantes(proyeccion), [])
        self.assertEqual(sum(self.brutas_totales(proyeccion)), Decimal("152262.00"))

    def test_sin_reparto_los_montos_quedan_vacios(self):
        from core.servicios import precios_faltantes

        presupuesto = self.cinco_iguales()
        for nombre in "ABCDE":
            self.precios(presupuesto, {nombre: "1.00"})
        proyeccion = self.proyectar(presupuesto, [3, 3, 3, 3, 3], h=1)
        self.assertEqual(self.reparto(proyeccion), [[]])
        self.assertEqual(precios_faltantes(proyeccion), [])
        self.assertEqual(self.brutas_totales(proyeccion), [None])

    def test_guardar_precios_sin_proyeccion_vigente(self):
        presupuesto = self.caso_1()
        self.precios(presupuesto, self.CASO_1_PRECIOS)
        self.assertEqual(obtener_precios(presupuesto)[0]["precio"], Decimal("38"))


class PruebaGuardarPorcentajeContado(_BaseDistribucion):
    """HU-30 (TI-30.1): porcentaje de contado de cada empresa, de 0 a 100 o vacío."""

    def guardar(self, presupuesto, valor):
        from core.servicios import guardar_porcentaje_contado

        guardar_porcentaje_contado(presupuesto, None if valor is None else Decimal(valor))

    def guardado(self, presupuesto):
        """El porcentaje leído de la base, no el del objeto en memoria."""
        return Presupuesto.objects.get(pk=presupuesto.pk).porcentaje_contado

    def test_guarda_valores_validos_sin_proyeccion(self):
        presupuesto = self.crear({"A": []})
        for valor in ("0", "100", "33.33"):
            with self.subTest(valor=valor):
                self.guardar(presupuesto, valor)
                self.assertEqual(self.guardado(presupuesto), Decimal(valor))
        self.assertFalse(Proyeccion.objects.exists())

    def test_cero_es_un_dato_y_none_lo_quita(self):
        presupuesto = self.crear({"A": []})
        self.guardar(presupuesto, "0")
        self.assertIsNotNone(self.guardado(presupuesto))
        self.guardar(presupuesto, None)
        self.assertIsNone(self.guardado(presupuesto))

    def test_rechaza_valores_no_validos_y_conserva_el_anterior(self):
        presupuesto = self.crear({"A": []})
        self.guardar(presupuesto, "60")
        for valor, motivo in (
            ("-0.01", "entre 0 y 100"),
            ("100.01", "entre 0 y 100"),
            ("33.333", "2 decimales"),
        ):
            with self.subTest(valor=valor):
                with self.assertRaises(ValidationError) as contexto:
                    self.guardar(presupuesto, valor)
                self.assertIn(motivo, contexto.exception.messages[0])
                self.assertEqual(self.guardado(presupuesto), Decimal("60"))
                self.assertEqual(presupuesto.porcentaje_contado, Decimal("60"))

    def test_no_cambia_el_de_otra_empresa(self):
        presupuesto = self.crear({"A": []})
        otra = crear_empresa("Otra empresa", "unidades", TipoPeriodo.MENSUAL).presupuestos.get()
        self.guardar(otra, "70")
        self.guardar(presupuesto, "60")
        self.assertEqual(self.guardado(otra), Decimal("70"))

    def test_con_proyeccion_no_cambian_las_unidades_ni_el_reparto(self):
        presupuesto = self.caso_2()
        proyeccion = self.proyectar(presupuesto, self.CASO_2_SERIE, 4)
        reparto, totales = self.reparto(proyeccion), self.totales(proyeccion)
        # El historial cambia después de proyectar: si repartiera otra vez, se notaría.
        VentaHistorica.objects.filter(categoria_id=self.claves["Snacks"][0]).update(unidades=900)
        self.guardar(presupuesto, "70")
        self.assertEqual(self.guardado(presupuesto), Decimal("70"))
        self.assertEqual(self.reparto(proyeccion), reparto)
        self.assertEqual(self.totales(proyeccion), totales)

    def test_llama_al_recalculo_y_si_falla_no_guarda(self):
        from unittest import mock

        presupuesto = self.crear({"A": []})
        self.guardar(presupuesto, "60")
        with mock.patch("core.servicios.recalcular_presupuesto") as recalculo:
            self.guardar(presupuesto, "70")
        recalculo.assert_called_once_with(presupuesto)
        with mock.patch("core.servicios.recalcular_presupuesto", side_effect=RuntimeError("falla")):
            with self.assertRaises(RuntimeError):
                self.guardar(presupuesto, "80")
        self.assertEqual(self.guardado(presupuesto), Decimal("70"))


# HU-01 (TI-01.5): buscar y asignar usuarios, empresa del contador y admin de usuarios.


class PruebaBuscarYAsignar(TestCase):
    def setUp(self):
        self.pedro = _usuario("Pedro", Rol.GERENTE)
        self.empresa = Empresa.objects.create(nombre="Empresa Uno", tipo_periodo=TipoPeriodo.MENSUAL)

    def test_buscar_usuario_sin_mayusculas_ni_espacios(self):
        self.assertEqual(buscar_usuario("pedro"), self.pedro)
        self.assertEqual(buscar_usuario("  PEDRO "), self.pedro)
        self.assertIsNone(buscar_usuario("pablo"))
        self.assertIsNone(buscar_usuario(""))

    def test_asignar_empresa_no_duplica(self):
        asignar_empresa(self.pedro, self.empresa)
        asignar_empresa(self.pedro, self.empresa)
        self.assertEqual(UsuarioEmpresa.objects.filter(usuario=self.pedro).count(), 1)

    def test_empresa_creada_por_contador_se_le_asigna(self):
        contador = _usuario("contador", Rol.CONTADOR)
        empresa = crear_empresa("Empresa Dos", "unidades", TipoPeriodo.MENSUAL, usuario=contador)
        self.assertEqual(list(empresas_visibles(contador)), [empresa])

    def test_empresa_creada_por_superadmin_o_sin_usuario_no_se_asigna(self):
        admin = _usuario("admin", Rol.SUPERADMIN)
        crear_empresa("Empresa Dos", "unidades", TipoPeriodo.MENSUAL, usuario=admin)
        crear_empresa("Empresa Tres", "unidades", TipoPeriodo.MENSUAL)
        self.assertFalse(UsuarioEmpresa.objects.exists())


class PruebaAdminUsuarios(TestCase):
    def setUp(self):
        self.admin = _usuario("admin", Rol.SUPERADMIN, is_staff=True, is_superuser=True)
        self.client.force_login(self.admin)
        self.uno = Empresa.objects.create(nombre="Empresa Uno", tipo_periodo=TipoPeriodo.MENSUAL)
        self.dos = Empresa.objects.create(nombre="Empresa Dos", tipo_periodo=TipoPeriodo.MENSUAL)

    def _datos_nuevo(self, nombre, rol, empresas):
        datos = {
            "username": nombre,
            "password1": "Clave-segura-2026",
            "password2": "Clave-segura-2026",
            "usable_password": "true",
            "perfil-TOTAL_FORMS": "1",
            "perfil-INITIAL_FORMS": "0",
            "perfil-MIN_NUM_FORMS": "1",
            "perfil-MAX_NUM_FORMS": "1",
            "perfil-0-rol": rol,
            "empresas_asignadas-TOTAL_FORMS": str(len(empresas)),
            "empresas_asignadas-INITIAL_FORMS": "0",
            "empresas_asignadas-MIN_NUM_FORMS": "0",
            "empresas_asignadas-MAX_NUM_FORMS": "1000",
        }
        for i, empresa in enumerate(empresas):
            datos[f"empresas_asignadas-{i}-empresa"] = str(empresa.pk)
        return datos

    def _crear(self, nombre, rol, empresas=()):
        return self.client.post(
            reverse("admin:auth_user_add"), self._datos_nuevo(nombre, rol, list(empresas))
        )

    def test_crea_usuario_con_rol_y_varias_empresas(self):
        # Criterio 1 (PA-01.1).
        respuesta = self._crear("gerente", Rol.GERENTE, [self.uno, self.dos])
        self.assertEqual(respuesta.status_code, 302)
        gerente = get_user_model().objects.get(username="gerente")
        self.assertEqual(rol_usuario(gerente), Rol.GERENTE)
        self.assertEqual(set(empresas_visibles(gerente)), {self.uno, self.dos})
        self.assertTrue(gerente.check_password("Clave-segura-2026"))
        self.assertNotIn("Clave-segura-2026", gerente.password)

    def test_rol_obligatorio(self):
        datos = self._datos_nuevo("sinrol", "", [])
        respuesta = self.client.post(reverse("admin:auth_user_add"), datos)
        self.assertEqual(respuesta.status_code, 200)
        self.assertFalse(get_user_model().objects.filter(username="sinrol").exists())

    def test_nombre_repetido_sin_distinguir_mayusculas(self):
        _usuario("Pedro", Rol.GERENTE)
        respuesta = self._crear("pedro", Rol.CONTADOR)
        self.assertEqual(respuesta.status_code, 200)
        self.assertContains(respuesta, "Ya existe un usuario con ese nombre")
        self.assertEqual(get_user_model().objects.filter(username__iexact="pedro").count(), 1)

    def test_nombre_repetido_al_editar(self):
        _usuario("Pedro", Rol.GERENTE)
        otro = _usuario("otro", Rol.CONTADOR)
        respuesta = self.client.get(reverse("admin:auth_user_change", args=[otro.pk]))
        self.assertEqual(respuesta.status_code, 200)
        formulario = respuesta.context["adminform"].form
        datos = {campo: formulario[campo].value() or "" for campo in formulario.fields if campo != "password"}
        datos.update({
            "username": "PEDRO",
            "is_active": "on",
            "date_joined_0": otro.date_joined.strftime("%Y-%m-%d"),
            "date_joined_1": otro.date_joined.strftime("%H:%M:%S"),
            "perfil-TOTAL_FORMS": "1", "perfil-INITIAL_FORMS": "1",
            "perfil-MIN_NUM_FORMS": "1", "perfil-MAX_NUM_FORMS": "1",
            "perfil-0-id": str(otro.perfil.pk), "perfil-0-usuario": str(otro.pk),
            "perfil-0-rol": Rol.CONTADOR,
            "empresas_asignadas-TOTAL_FORMS": "0", "empresas_asignadas-INITIAL_FORMS": "0",
            "empresas_asignadas-MIN_NUM_FORMS": "0", "empresas_asignadas-MAX_NUM_FORMS": "1000",
        })
        datos.pop("last_login", None)
        respuesta = self.client.post(reverse("admin:auth_user_change", args=[otro.pk]), datos)
        self.assertContains(respuesta, "Ya existe un usuario con ese nombre")
        otro.refresh_from_db()
        self.assertEqual(otro.username, "otro")

    def test_el_rol_decide_el_acceso_al_admin(self):
        self._crear("jefe", Rol.SUPERADMIN)
        self._crear("contador", Rol.CONTADOR, [self.uno])
        jefe = get_user_model().objects.get(username="jefe")
        contador = get_user_model().objects.get(username="contador")
        self.assertTrue(jefe.is_staff and jefe.is_superuser)
        self.assertFalse(contador.is_staff or contador.is_superuser)

    def test_contador_no_entra_al_admin(self):
        contador = _usuario("contador", Rol.CONTADOR)
        self.client.force_login(contador)
        respuesta = self.client.get(reverse("admin:auth_user_changelist"))
        self.assertEqual(respuesta.status_code, 302)

    def test_lista_muestra_el_rol(self):
        _usuario("gerente", Rol.GERENTE)
        respuesta = self.client.get(reverse("admin:auth_user_changelist"))
        self.assertContains(respuesta, "Gerente")


class PruebaDescuentosGuardados(_BaseDistribucion):
    """HU-29 (TI-29.2): descuentos y ventas netas dentro de recalcular_presupuesto (CP-11, CP-19)."""

    CASO_1_PRECIOS = {"Damas": "38", "Caballeros": "45", "Niños": "28"}
    CASO_2_PRECIOS = {"Bebidas / Jugo": "1.25", "Bebidas / Agua": "0.80", "Snacks": "2.10"}
    # Sección 6.1: Damas 5 % en X = 7; Caballeros 4 % y Niños 3 % en X = 8.
    CASO_1_DESCUENTOS = {("Damas", 7): "5", ("Caballeros", 8): "4", ("Niños", 8): "3"}

    def precios(self, presupuesto, precios):
        guardar_precios(presupuesto, {self.claves[n]: Decimal(v) for n, v in precios.items()})

    def descuentos(self, presupuesto, descuentos):
        from core.servicios import guardar_descuentos

        guardar_descuentos(
            presupuesto,
            {
                (*self.claves[nombre], numero): (None if valor is None else Decimal(valor))
                for (nombre, numero), valor in descuentos.items()
            },
        )

    def totales(self, proyeccion, campo):
        return list(
            proyeccion.detalles.filter(categoria__isnull=True)
            .order_by("numero_periodo")
            .values_list(campo, flat=True)
        )

    def fila(self, proyeccion, nombre, numero):
        categoria_id, producto_id = self.claves[nombre]
        return proyeccion.detalles.get(
            categoria_id=categoria_id, producto_id=producto_id, numero_periodo=numero
        )

    def caso_1_proyectado(self):
        presupuesto = self.caso_1()
        self.precios(presupuesto, self.CASO_1_PRECIOS)
        return presupuesto, self.proyectar(presupuesto, self.CASO_1_SERIE)

    def test_caso_1_cp_11(self):
        presupuesto, proyeccion = self.caso_1_proyectado()
        self.descuentos(presupuesto, self.CASO_1_DESCUENTOS)
        damas = self.fila(proyeccion, "Damas", 7)
        self.assertEqual(damas.descuento, Decimal("1128.60"))
        self.assertEqual(damas.ventas_netas, Decimal("21443.40"))
        descuentos = self.totales(proyeccion, "descuento")
        netas = self.totales(proyeccion, "ventas_netas")
        self.assertEqual(descuentos, [Decimal("0.00"), Decimal("1128.60"), Decimal("1117.20")])
        self.assertEqual(sum(descuentos), Decimal("2245.80"))
        self.assertEqual(netas, [Decimal("47678.00"), Decimal("49625.40"), Decimal("52712.80")])
        self.assertEqual(sum(netas), Decimal("150016.20"))

    def test_caso_2_cp_11(self):
        presupuesto = self.caso_2()
        self.precios(presupuesto, self.CASO_2_PRECIOS)
        proyeccion = self.proyectar(presupuesto, self.CASO_2_SERIE, h=4)
        self.descuentos(presupuesto, {("Snacks", 8): "10"})
        self.assertEqual(self.fila(proyeccion, "Snacks", 8).descuento, Decimal("26.04"))
        self.assertEqual(sum(self.totales(proyeccion, "descuento")), Decimal("26.04"))
        self.assertEqual(
            self.totales(proyeccion, "ventas_netas"),
            [Decimal("443.30"), Decimal("438.96"), Decimal("487.50"), Decimal("507.90")],
        )
        self.assertEqual(sum(self.totales(proyeccion, "ventas_netas")), Decimal("1877.66"))

    def test_sin_descuentos_las_netas_son_las_brutas(self):
        _, proyeccion = self.caso_1_proyectado()
        self.assertEqual(self.totales(proyeccion, "descuento"), [Decimal("0.00")] * 3)
        self.assertEqual(
            self.totales(proyeccion, "ventas_netas"), self.totales(proyeccion, "ventas_brutas")
        )
        self.assertEqual(self.fila(proyeccion, "Damas", 6).descuento, Decimal("0.00"))

    def test_cambiar_un_precio_recalcula_cp_19(self):
        presupuesto, proyeccion = self.caso_1_proyectado()
        self.descuentos(presupuesto, self.CASO_1_DESCUENTOS)
        unidades = self.reparto(proyeccion)
        self.precios(presupuesto, {"Damas": "40"})
        self.assertEqual(self.reparto(proyeccion), unidades)
        self.assertEqual(sum(self.totales(proyeccion, "descuento")), Decimal("2305.20"))
        self.assertEqual(sum(self.totales(proyeccion, "ventas_netas")), Decimal("153520.80"))

    def test_guardar_y_quitar_un_descuento_recalcula(self):
        from core.models import DescuentoLinea

        presupuesto, proyeccion = self.caso_1_proyectado()
        self.descuentos(presupuesto, {("Damas", 7): "5"})
        self.assertEqual(self.fila(proyeccion, "Damas", 7).descuento, Decimal("1128.60"))
        self.descuentos(presupuesto, {("Damas", 7): "0"})
        self.assertEqual(self.fila(proyeccion, "Damas", 7).descuento, Decimal("0.00"))
        self.assertFalse(DescuentoLinea.objects.filter(presupuesto=presupuesto).exists())
        self.descuentos(presupuesto, {("Damas", 7): "5"})
        self.descuentos(presupuesto, {("Damas", 7): None})
        self.assertEqual(self.fila(proyeccion, "Damas", 7).descuento, Decimal("0.00"))
        self.assertFalse(DescuentoLinea.objects.filter(presupuesto=presupuesto).exists())

    def test_obtener_descuentos(self):
        from core.servicios import obtener_descuentos

        presupuesto, _ = self.caso_1_proyectado()
        self.descuentos(presupuesto, self.CASO_1_DESCUENTOS)
        guardados = obtener_descuentos(presupuesto)
        self.assertEqual(guardados[(*self.claves["Damas"], 7)], Decimal("5.00"))
        self.assertEqual(len(guardados), 3)

    def test_descuentos_guardados_antes_de_proyectar(self):
        presupuesto = self.caso_1()
        self.precios(presupuesto, self.CASO_1_PRECIOS)
        self.descuentos(presupuesto, self.CASO_1_DESCUENTOS)
        proyeccion = self.proyectar(presupuesto, self.CASO_1_SERIE)
        self.assertEqual(sum(self.totales(proyeccion, "descuento")), Decimal("2245.80"))
        self.assertEqual(sum(self.totales(proyeccion, "ventas_netas")), Decimal("150016.20"))

    def test_descuento_fuera_de_la_proyeccion_no_cambia_nada(self):
        presupuesto, proyeccion = self.caso_1_proyectado()
        self.descuentos(presupuesto, {("Damas", 20): "50"})
        self.assertEqual(sum(self.totales(proyeccion, "descuento")), Decimal("0.00"))
        self.assertEqual(sum(self.totales(proyeccion, "ventas_netas")), Decimal("152262.00"))

    def test_falta_un_precio_deja_los_montos_vacios(self):
        presupuesto = self.caso_1()
        self.precios(presupuesto, {"Damas": "38", "Caballeros": "45"})
        self.descuentos(presupuesto, self.CASO_1_DESCUENTOS)
        proyeccion = self.proyectar(presupuesto, self.CASO_1_SERIE)
        valores = set(proyeccion.detalles.values_list("descuento", "ventas_netas"))
        self.assertEqual(valores, {(None, None)})

    def test_valores_invalidos_no_guardan_nada(self):
        from core.models import DescuentoLinea
        from core.servicios import guardar_descuentos

        presupuesto, _ = self.caso_1_proyectado()
        otra = crear_empresa("Otra empresa", "unidades", TipoPeriodo.MENSUAL)
        ajena = crear_categoria(otra, "Ajena")
        damas = self.claves["Damas"]
        for descuentos in (
            {(*damas, 7): Decimal("-1")},
            {(*damas, 7): Decimal("101")},
            {(*damas, 7): Decimal("5.125")},
            {(*damas, 0): Decimal("5")},
            {(ajena.id, None, 7): Decimal("5")},
            {(*damas, 7): Decimal("5"), (*damas, 8): Decimal("101")},
        ):
            with self.subTest(descuentos=descuentos), self.assertRaises(ValidationError):
                guardar_descuentos(presupuesto, descuentos)
        self.assertFalse(DescuentoLinea.objects.exists())


class PruebaContadoCreditoGuardado(_BaseDistribucion):
    """HU-30 (TI-30.1): contado y crédito dentro de recalcular_presupuesto (CP-12, CP-19)."""

    CASO_1_PRECIOS = {"Damas": "38", "Caballeros": "45", "Niños": "28"}
    CASO_2_PRECIOS = {"Bebidas / Jugo": "1.25", "Bebidas / Agua": "0.80", "Snacks": "2.10"}
    # Sección 6.1: Damas 5 % en X = 7; Caballeros 4 % y Niños 3 % en X = 8.
    CASO_1_DESCUENTOS = {("Damas", 7): "5", ("Caballeros", 8): "4", ("Niños", 8): "3"}
    CASO_1_NETAS = ["47678.00", "49625.40", "52712.80"]
    CASO_1_CONTADO = ["28606.80", "29775.24", "31627.68"]
    CASO_1_CREDITO = ["19071.20", "19850.16", "21085.12"]

    def precios(self, presupuesto, precios):
        guardar_precios(
            presupuesto,
            {self.claves[n]: (None if v is None else Decimal(v)) for n, v in precios.items()},
        )

    def descuentos(self, presupuesto, descuentos):
        from core.servicios import guardar_descuentos

        guardar_descuentos(
            presupuesto,
            {
                (*self.claves[nombre], numero): Decimal(valor)
                for (nombre, numero), valor in descuentos.items()
            },
        )

    def porcentaje(self, presupuesto, valor):
        from core.servicios import guardar_porcentaje_contado

        guardar_porcentaje_contado(presupuesto, None if valor is None else Decimal(valor))

    def montos(self, proyeccion, campo):
        """Un monto de la fila del total de cada periodo, leído de la base."""
        return list(
            proyeccion.detalles.filter(categoria__isnull=True)
            .order_by("numero_periodo")
            .values_list(campo, flat=True)
        )

    def comprobar(self, proyeccion, netas, contado, credito):
        """Montos por periodo; además, contado + crédito = ventas netas en cada uno."""
        for campo, esperados in (("ventas_netas", netas), ("contado", contado), ("credito", credito)):
            self.assertEqual(self.montos(proyeccion, campo), [Decimal(v) for v in esperados], campo)
        for fila in proyeccion.detalles.filter(categoria__isnull=True):
            self.assertEqual(fila.contado + fila.credito, fila.ventas_netas)

    def comprobar_sumas(self, proyeccion, netas, contado, credito):
        for campo, esperado in (("ventas_netas", netas), ("contado", contado), ("credito", credito)):
            self.assertEqual(sum(self.montos(proyeccion, campo)), Decimal(esperado), campo)

    def comprobar_vacios(self, proyeccion):
        valores = set(proyeccion.detalles.values_list("contado", "credito"))
        self.assertEqual(valores, {(None, None)})

    def caso_1_proyectado(self, porcentaje="60"):
        presupuesto = self.caso_1()
        self.precios(presupuesto, self.CASO_1_PRECIOS)
        self.descuentos(presupuesto, self.CASO_1_DESCUENTOS)
        if porcentaje is not None:
            self.porcentaje(presupuesto, porcentaje)
        return presupuesto, self.proyectar(presupuesto, self.CASO_1_SERIE)

    def test_caso_1_cp_12(self):
        _, proyeccion = self.caso_1_proyectado()
        self.comprobar(proyeccion, self.CASO_1_NETAS, self.CASO_1_CONTADO, self.CASO_1_CREDITO)
        self.comprobar_sumas(proyeccion, "150016.20", "90009.72", "60006.48")

    def test_caso_2_cp_12(self):
        presupuesto = self.caso_2()
        self.precios(presupuesto, self.CASO_2_PRECIOS)
        self.descuentos(presupuesto, {("Snacks", 8): "10"})
        self.porcentaje(presupuesto, "70")
        proyeccion = self.proyectar(presupuesto, self.CASO_2_SERIE, h=4)
        self.comprobar(
            proyeccion,
            ["443.30", "438.96", "487.50", "507.90"],
            ["310.31", "307.27", "341.25", "355.53"],
            ["132.99", "131.69", "146.25", "152.37"],
        )
        self.comprobar_sumas(proyeccion, "1877.66", "1314.36", "563.30")

    def test_cambiar_un_precio_recalcula_sin_proyectar_cp_19(self):
        presupuesto, proyeccion = self.caso_1_proyectado()
        unidades = self.reparto(proyeccion)
        self.precios(presupuesto, {"Damas": "40"})
        self.assertEqual(self.reparto(proyeccion), unidades)
        self.comprobar_sumas(proyeccion, "153520.80", "92112.48", "61408.32")

    def test_cambiar_un_descuento_recalcula(self):
        presupuesto, proyeccion = self.caso_1_proyectado()
        self.descuentos(presupuesto, {("Damas", 7): "0"})
        self.comprobar_sumas(proyeccion, "151144.80", "90686.88", "60457.92")

    def test_cambiar_el_porcentaje_recalcula(self):
        presupuesto, proyeccion = self.caso_1_proyectado()
        self.porcentaje(presupuesto, "50")
        self.comprobar_sumas(proyeccion, "150016.20", "75008.10", "75008.10")

    def test_cambiar_la_participacion_recalcula(self):
        presupuesto, proyeccion = self.caso_1_proyectado()
        self.manual(presupuesto, {"Damas": "0.50", "Caballeros": "0.30", "Niños": "0.20"})
        self.comprobar_sumas(proyeccion, "148630.80", "89178.48", "59452.32")

    def test_cero_y_cien_por_ciento(self):
        presupuesto, proyeccion = self.caso_1_proyectado("0")
        ceros = ["0.00"] * 3
        self.comprobar(proyeccion, self.CASO_1_NETAS, ceros, self.CASO_1_NETAS)
        self.porcentaje(presupuesto, "100")
        self.comprobar(proyeccion, self.CASO_1_NETAS, self.CASO_1_NETAS, ceros)

    def test_sin_porcentaje_quedan_vacios_y_las_netas_no(self):
        presupuesto, proyeccion = self.caso_1_proyectado(None)
        self.comprobar_vacios(proyeccion)
        self.assertEqual(sum(self.montos(proyeccion, "ventas_netas")), Decimal("150016.20"))
        self.porcentaje(presupuesto, "60")
        self.comprobar_sumas(proyeccion, "150016.20", "90009.72", "60006.48")
        # Quitarlo borra los montos que había.
        self.porcentaje(presupuesto, None)
        self.comprobar_vacios(proyeccion)

    def test_sin_un_precio_quedan_vacios(self):
        presupuesto, proyeccion = self.caso_1_proyectado()
        self.assertNotIn(None, self.montos(proyeccion, "contado"))
        self.precios(presupuesto, {"Niños": None})
        self.comprobar_vacios(proyeccion)
        self.precios(presupuesto, {"Niños": "28"})
        self.comprobar_sumas(proyeccion, "150016.20", "90009.72", "60006.48")

    def test_sin_reparto_quedan_vacios(self):
        presupuesto = self.cinco_iguales()
        self.precios(presupuesto, {n: "1.00" for n in "ABCDE"})
        self.porcentaje(presupuesto, "60")
        proyeccion = self.proyectar(presupuesto, [3, 3, 3, 3, 3], h=1)
        self.assertEqual(self.reparto(proyeccion), [[]])
        self.comprobar_vacios(proyeccion)

    def test_las_filas_por_linea_no_llevan_contado_ni_credito(self):
        _, proyeccion = self.caso_1_proyectado()
        self.assertNotIn(None, self.montos(proyeccion, "contado"))
        lineas = proyeccion.detalles.filter(categoria__isnull=False)
        self.assertEqual(set(lineas.values_list("contado", "credito")), {(None, None)})


# HU-01 (TI-01.6): gerentes del contador, D-H7 y contraseña temporal en el admin.


class PruebaAgregarGerente(TestCase):
    def setUp(self):
        self.uno = Empresa.objects.create(nombre="Empresa Uno", tipo_periodo=TipoPeriodo.MENSUAL)
        self.dos = Empresa.objects.create(nombre="Empresa Dos", tipo_periodo=TipoPeriodo.MENSUAL)

    def test_quitar_empresa(self):
        gerente = _usuario("gerente", Rol.GERENTE)
        asignar_empresa(gerente, self.uno)
        asignar_empresa(gerente, self.dos)
        quitar_empresa(gerente, self.uno)
        quitar_empresa(gerente, self.uno)
        self.assertEqual(list(empresas_visibles(gerente)), [self.dos])

    def test_crea_gerente_con_clave_temporal_y_hash(self):
        gerente, creado = agregar_gerente("Pedro", "Clave-segura-2026", self.uno)
        self.assertTrue(creado)
        self.assertEqual(rol_usuario(gerente), Rol.GERENTE)
        self.assertTrue(tiene_clave_temporal(gerente))
        self.assertTrue(gerente.check_password("Clave-segura-2026"))
        self.assertNotIn("Clave-segura-2026", gerente.password)
        self.assertEqual(list(empresas_visibles(gerente)), [self.uno])

    def test_gerente_existente_solo_recibe_la_empresa(self):
        pedro = _usuario("Pedro", Rol.GERENTE)
        asignar_empresa(pedro, self.uno)
        clave_antes = pedro.password
        gerente, creado = agregar_gerente(" pedro ", "Otra-clave-2026", self.dos)
        self.assertFalse(creado)
        self.assertEqual(gerente, pedro)
        gerente.refresh_from_db()
        self.assertEqual(gerente.password, clave_antes)
        self.assertFalse(tiene_clave_temporal(gerente))
        self.assertEqual(set(empresas_visibles(gerente)), {self.uno, self.dos})
        self.assertEqual(get_user_model().objects.count(), 1)

    def test_rechaza_usuario_que_no_es_gerente_activo(self):
        # D-H7: se rechaza sin agregar la empresa, sin cambiar el rol y sin reactivar.
        casos = [
            _usuario("contador", Rol.CONTADOR),
            _usuario("jefe", Rol.SUPERADMIN),
            _usuario("inactivo", Rol.GERENTE, is_active=False),
            _usuario("sin_perfil"),
        ]
        for usuario in casos:
            with self.subTest(usuario=usuario.username):
                with self.assertRaisesMessage(ValidationError, MENSAJE_NO_ES_GERENTE):
                    agregar_gerente(usuario.username.upper(), "Clave-segura-2026", self.uno)
                usuario.refresh_from_db()
                self.assertFalse(UsuarioEmpresa.objects.filter(usuario=usuario).exists())
                self.assertEqual(rol_usuario(usuario), {"contador": Rol.CONTADOR, "jefe": Rol.SUPERADMIN,
                                                        "inactivo": Rol.GERENTE, "sin_perfil": None}[usuario.username])
        self.assertFalse(get_user_model().objects.get(username="inactivo").is_active)

    def test_usuario_nuevo_sin_contrasena_da_error(self):
        with self.assertRaises(ValidationError):
            agregar_gerente("nuevo", "", self.uno)
        self.assertFalse(get_user_model().objects.filter(username="nuevo").exists())


class PruebaGenerarClaveTemporal(SimpleTestCase):
    """F-A16 (TI-00.6): la contraseña temporal que sugiere "Crear gerente"."""

    def test_clave_segura_y_sin_caracteres_que_se_confunden(self):
        claves = {generar_clave_temporal() for _ in range(200)}
        self.assertEqual(len(claves), 200)  # Distinta cada vez.
        for clave in claves:
            self.assertRegex(clave, r"^(?=.*[A-Za-z])(?=.*[0-9])[A-Za-z0-9]{12}$")
            self.assertNotRegex(clave, "[0O1lI]")
            validate_password(clave)

    def test_si_una_no_pasa_las_validaciones_se_genera_otra(self):
        # Solo letras, solo números y una que Django rechaza; la cuarta es la buena.
        intentos = ["a" * 12, "2" * 12, "abcdefghjk23", "Kp7mWx4RtB9q"]
        with patch("core.servicios.secrets.choice", side_effect=list("".join(intentos))), patch(
            "core.servicios.validate_password", side_effect=[ValidationError("no"), None]
        ):
            self.assertEqual(generar_clave_temporal(), "Kp7mWx4RtB9q")


class PruebaEmpresasDelGerente(TestCase):
    """F-A16 (TI-00.6): crear un gerente y editar sus empresas, sin tocar las de otro contador (CP-25)."""

    CLAVE = "Clave-segura-2026"

    def setUp(self):
        self.contador = _usuario("contador", Rol.CONTADOR)
        self.otro = _usuario("otro", Rol.CONTADOR)
        self.uno, self.dos, self.tres = (
            crear_empresa(nombre, "unidades", TipoPeriodo.MENSUAL, usuario=self.contador)
            for nombre in ("Empresa Uno", "Empresa Dos", "Empresa Tres")
        )
        self.ajena = crear_empresa("Empresa Ajena", "unidades", TipoPeriodo.MENSUAL, usuario=self.otro)
        self.gerente = _usuario("pedro", Rol.GERENTE)
        for empresa in (self.uno, self.ajena):
            asignar_empresa(self.gerente, empresa)

    def desactivar(self):
        self.gerente.is_active = False
        self.gerente.save()

    def comprobar(self, *empresas):
        """Las empresas asignadas al gerente, también si está desactivado."""
        self.assertEqual(
            set(UsuarioEmpresa.objects.filter(usuario=self.gerente).values_list("empresa__nombre", flat=True)),
            {empresa.nombre for empresa in empresas},
        )

    def test_gerentes_visibles(self):
        # Con dos empresas del mismo contador sale una sola vez; el desactivado también sale.
        asignar_empresa(self.gerente, self.dos)
        inactivo = _usuario("inactivo", Rol.GERENTE, is_active=False)
        asignar_empresa(inactivo, self.uno)
        ajeno = _usuario("ajeno", Rol.GERENTE)
        asignar_empresa(ajeno, self.ajena)
        _usuario("sin_empresas", Rol.GERENTE)
        self.assertCountEqual(gerentes_visibles(self.contador), [self.gerente, inactivo])
        self.assertCountEqual(gerentes_visibles(self.otro), [self.gerente, ajeno])
        self.assertCountEqual(
            gerentes_visibles(_usuario("jefe", Rol.SUPERADMIN)), [self.gerente, inactivo, ajeno]
        )

    def test_agrega_y_quita_sin_tocar_la_ajena(self):
        guardar_empresas_gerente(self.contador, self.gerente, [self.dos, self.tres])
        self.comprobar(self.dos, self.tres, self.ajena)

    def test_sin_ninguna_conserva_la_cuenta_y_la_ajena(self):
        guardar_empresas_gerente(self.contador, self.gerente, [])
        self.comprobar(self.ajena)
        self.assertFalse(gerentes_visibles(self.contador).exists())
        self.gerente.refresh_from_db()
        self.assertTrue(self.gerente.is_active)

    def test_empresa_ajena_no_guarda_nada(self):
        with self.assertRaisesMessage(ValidationError, MENSAJE_EMPRESA_AJENA):
            guardar_empresas_gerente(self.contador, self.gerente, [self.dos, self.ajena])
        self.comprobar(self.uno, self.ajena)
        with self.assertRaisesMessage(ValidationError, MENSAJE_EMPRESA_AJENA):
            crear_gerente(self.contador, "nuevo", self.CLAVE, [self.dos, self.ajena])
        self.assertIsNone(buscar_usuario("nuevo"))

    def test_no_edita_a_un_gerente_ajeno_ni_a_otro_rol(self):
        ajeno = _usuario("ajeno", Rol.GERENTE)
        asignar_empresa(ajeno, self.ajena)
        for usuario in (ajeno, self.contador):
            with self.subTest(usuario=usuario.username):
                antes = set(empresas_visibles(usuario))
                with self.assertRaises(ValidationError):
                    guardar_empresas_gerente(self.contador, usuario, [self.uno])
                self.assertEqual(set(empresas_visibles(usuario)), antes)

    def test_desactivado_se_le_puede_quitar_pero_no_dar(self):
        asignar_empresa(self.gerente, self.dos)
        self.desactivar()
        with self.assertRaisesMessage(ValidationError, MENSAJE_GERENTE_DESACTIVADO):
            guardar_empresas_gerente(self.contador, self.gerente, [self.uno, self.tres])
        self.comprobar(self.uno, self.dos, self.ajena)
        guardar_empresas_gerente(self.contador, self.gerente, [self.uno])
        self.comprobar(self.uno, self.ajena)

    def test_un_error_a_mitad_no_deja_cambios(self):
        original = servicios.asignar_empresa

        def falla_en_tres(usuario, empresa):
            if empresa == self.tres:
                raise RuntimeError("falla simulada")
            return original(usuario, empresa)

        with patch("core.servicios.asignar_empresa", side_effect=falla_en_tres):
            with self.assertRaises(RuntimeError):
                guardar_empresas_gerente(self.contador, self.gerente, [self.dos, self.tres])
            with self.assertRaises(RuntimeError):
                crear_gerente(self.contador, "nuevo", self.CLAVE, [self.uno, self.dos, self.tres])
        self.comprobar(self.uno, self.ajena)
        self.assertIsNone(buscar_usuario("nuevo"))

    def test_crea_con_varias_empresas_y_clave_temporal(self):
        nuevo, creado = crear_gerente(self.contador, "nuevo", self.CLAVE, [self.uno, self.tres])
        self.assertTrue(creado)
        self.assertEqual(set(empresas_visibles(nuevo)), {self.uno, self.tres})
        self.assertTrue(tiene_clave_temporal(nuevo))

    def test_crear_sin_empresas_se_rechaza(self):
        with self.assertRaisesMessage(ValidationError, MENSAJE_FALTA_EMPRESA):
            crear_gerente(self.contador, "nuevo", self.CLAVE, [])
        self.assertIsNone(buscar_usuario("nuevo"))

    def test_existente_solo_recibe_empresas_si_se_confirma(self):
        clave = self.gerente.password
        with self.assertRaises(GerenteExistente):
            crear_gerente(self.contador, "PEDRO", self.CLAVE, [self.dos])
        self.comprobar(self.uno, self.ajena)
        gerente, creado = crear_gerente(self.contador, "PEDRO", "", [self.dos], confirmado=True)
        self.assertFalse(creado)
        self.assertEqual(gerente, self.gerente)
        # Solo agrega: conserva la que ya tenía, aunque no se haya marcado.
        self.comprobar(self.uno, self.dos, self.ajena)
        self.gerente.refresh_from_db()
        self.assertEqual(self.gerente.password, clave)

    def test_dh7_ni_confirmando(self):
        self.desactivar()
        for nombre in ("pedro", "otro"):
            for confirmado in (False, True):
                with self.subTest(nombre=nombre, confirmado=confirmado):
                    with self.assertRaisesMessage(ValidationError, MENSAJE_NO_ES_GERENTE):
                        crear_gerente(self.contador, nombre, self.CLAVE, [self.dos], confirmado=confirmado)
        self.comprobar(self.uno, self.ajena)
        self.assertEqual(list(empresas_visibles(self.otro)), [self.ajena])


class PruebaClaveTemporalAdmin(TestCase):
    def setUp(self):
        self.admin = _usuario("admin", Rol.SUPERADMIN, is_staff=True, is_superuser=True)
        self.client.force_login(self.admin)

    def _cambiar_clave(self, usuario):
        return self.client.post(
            reverse("admin:auth_user_password_change", args=[usuario.pk]),
            {"password1": "Nueva-clave-2026", "password2": "Nueva-clave-2026", "usable_password": "true"},
        )

    def test_crear_usuario_en_el_admin_deja_clave_temporal(self):
        datos = PruebaAdminUsuarios._datos_nuevo(None, "gerente", Rol.GERENTE, [])
        self.client.post(reverse("admin:auth_user_add"), datos)
        self.assertTrue(tiene_clave_temporal(get_user_model().objects.get(username="gerente")))

    def test_cambiar_la_clave_de_otro_la_deja_temporal(self):
        contador = _usuario("contador", Rol.CONTADOR)
        respuesta = self._cambiar_clave(contador)
        self.assertEqual(respuesta.status_code, 302)
        contador.refresh_from_db()
        self.assertTrue(contador.check_password("Nueva-clave-2026"))
        self.assertTrue(tiene_clave_temporal(contador))

    def test_cambiar_la_propia_no_la_deja_temporal(self):
        self._cambiar_clave(self.admin)
        self.admin.refresh_from_db()
        self.assertFalse(tiene_clave_temporal(self.admin))

    def test_con_clave_temporal_no_entra_al_admin(self):
        self.admin.perfil.debe_cambiar_clave = True
        self.admin.perfil.save()
        respuesta = self.client.get(reverse("admin:auth_user_changelist"))
        self.assertEqual(respuesta.status_code, 302)

    def test_el_admin_muestra_la_marca(self):
        contador = _usuario("contador", Rol.CONTADOR)
        respuesta = self.client.get(reverse("admin:auth_user_change", args=[contador.pk]))
        self.assertContains(respuesta, "Debe cambiar la contraseña")


class PruebaResumenPresupuesto(_BaseDistribucion):
    """HU-15 (TI-15.2): resumen de la proyección guardada (paso 13, CP-11 y CP-12)."""

    MONTOS = ("ventas_brutas", "descuento", "ventas_netas", "contado", "credito")

    def completar(self, presupuesto, precios, descuentos, contado):
        """Guarda precios, descuentos y % de contado con los servicios de cada historia."""
        from core.servicios import guardar_descuentos, guardar_porcentaje_contado

        guardar_precios(
            presupuesto,
            {self.claves[n]: (None if v is None else Decimal(v)) for n, v in precios.items()},
        )
        guardar_descuentos(
            presupuesto,
            {(*self.claves[n], numero): Decimal(v) for (n, numero), v in descuentos.items()},
        )
        guardar_porcentaje_contado(presupuesto, None if contado is None else Decimal(contado))

    def resumen_caso_1(self, contado="60", ninos="28", h=3):
        presupuesto = self.caso_1()
        self.proyeccion = self.proyectar(presupuesto, self.CASO_1_SERIE, h)
        self.completar(
            presupuesto,
            {"Damas": "38", "Caballeros": "45", "Niños": ninos},
            {("Damas", 7): "5", ("Caballeros", 8): "4", ("Niños", 8): "3"},
            contado,
        )
        return self.resumen()

    def resumen(self):
        from core.servicios import resumen_presupuesto

        return resumen_presupuesto(self.proyeccion)

    def comprobar_totales(self, resumen, unidades, *montos):
        esperado = {campo: monto and Decimal(monto) for campo, monto in zip(self.MONTOS, montos)}
        self.assertEqual(resumen["totales"], {"unidades": unidades, **esperado})

    def test_caso_1(self):
        resumen = self.resumen_caso_1()
        self.assertEqual(set(resumen), {"periodos", "totales", "indicadores", "cuadre"})
        self.comprobar_totales(
            resumen, 3960, "152262.00", "2245.80", "150016.20", "90009.72", "60006.48"
        )
        self.assertEqual(
            resumen["indicadores"],
            {
                "precio_promedio": Decimal("38.45"),
                "crecimiento_ventas_netas": Decimal("10.56"),
                "porcentaje_descuento": Decimal("1.47"),
                "categoria_lider": "Damas",
            },
        )
        self.assertEqual(
            resumen["cuadre"], {"unidades": True, "descuentos": True, "contado_credito": True}
        )
        self.assertEqual([p["numero"] for p in resumen["periodos"]], [6, 7, 8])
        self.assertEqual(resumen["periodos"][1]["total"].ventas_netas, Decimal("49625.40"))

    def test_caso_2_la_categoria_suma_sus_productos(self):
        presupuesto = self.caso_2()
        self.proyeccion = self.proyectar(presupuesto, self.CASO_2_SERIE, 4)
        precios = {"Bebidas / Jugo": "1.25", "Bebidas / Agua": "0.80", "Snacks": "2.10"}
        self.completar(presupuesto, precios, {("Snacks", 8): "10"}, "70")
        resumen = self.resumen()
        self.comprobar_totales(resumen, 1270, "1903.70", "26.04", "1877.66", "1314.36", "563.30")
        self.assertEqual(
            resumen["indicadores"],
            {
                "precio_promedio": Decimal("1.50"),
                "crecimiento_ventas_netas": Decimal("14.57"),
                "porcentaje_descuento": Decimal("1.37"),
                "categoria_lider": "Snacks",
            },
        )
        self.assertEqual(set(resumen["cuadre"].values()), {True})
        # Con Snacks a 1,50 vende 760,50: más que Jugo (635,00), pero menos que
        # Bebidas completa (839,00). El líder es la categoría, no la línea.
        self.completar(presupuesto, {**precios, "Snacks": "1.50"}, {}, "70")
        self.assertEqual(self.resumen()["indicadores"]["categoria_lider"], "Bebidas")

    def test_sin_un_precio_solo_quedan_las_unidades(self):
        resumen = self.resumen_caso_1(ninos=None)
        self.comprobar_totales(resumen, 3960, None, None, None, None, None)
        self.assertEqual(set(resumen["indicadores"].values()), {None})
        self.assertEqual(set(resumen["cuadre"].values()), {None})

    def test_sin_porcentaje_de_contado(self):
        resumen = self.resumen_caso_1(contado=None)
        self.comprobar_totales(resumen, 3960, "152262.00", "2245.80", "150016.20", None, None)
        self.assertNotIn(None, resumen["indicadores"].values())
        self.assertEqual(
            resumen["cuadre"], {"unidades": True, "descuentos": True, "contado_credito": None}
        )

    def test_sin_reparto(self):
        presupuesto = self.cinco_iguales()
        self.proyeccion = self.proyectar(presupuesto, [3] * 5, 1)
        self.completar(presupuesto, {n: "1" for n in "ABCDE"}, {}, "60")
        resumen = self.resumen()
        self.comprobar_totales(resumen, 3, None, None, None, None, None)
        self.assertEqual(set(resumen["indicadores"].values()), {None})
        self.assertEqual(set(resumen["cuadre"].values()), {None})

    def test_un_dato_alterado_no_cuadra(self):
        self.resumen_caso_1()
        linea = self.proyeccion.detalles.filter(categoria__isnull=False, numero_periodo=7).first()
        total = self.proyeccion.detalles.get(categoria__isnull=True, numero_periodo=7)
        for fila, campo, control in (
            (linea, "unidades", "unidades"),
            (total, "descuento", "descuentos"),
            (total, "credito", "contado_credito"),
        ):
            with self.subTest(control=control):
                original = getattr(fila, campo)
                cambio = 1 if campo == "unidades" else Decimal("0.01")
                consulta = self.proyeccion.detalles.filter(pk=fila.pk)
                consulta.update(**{campo: original + cambio})
                cuadre = self.resumen()["cuadre"]
                self.assertEqual([n for n, cumple in cuadre.items() if not cumple], [control])
                consulta.update(**{campo: original})

    def test_solo_lee(self):
        self.resumen_caso_1()
        antes = list(self.proyeccion.detalles.order_by("id").values())
        self.resumen()
        self.assertEqual(list(self.proyeccion.detalles.order_by("id").values()), antes)


# TI-19.1: lo que la web y la API comparten para mostrar la proyección.


class PruebaPresupuestoPrincipalYEcuacion(TestCase):
    def test_encuentra_el_presupuesto_principal(self):
        empresa = crear_empresa("Empresa de prueba", "unidades", TipoPeriodo.MENSUAL)
        Presupuesto.objects.create(empresa=empresa, nombre="Alternativo")
        self.assertEqual(PRESUPUESTO_PRINCIPAL, "Presupuesto principal")
        self.assertEqual(
            presupuesto_principal(empresa),
            empresa.presupuestos.get(nombre="Presupuesto principal"),
        )

    def test_sin_presupuesto_principal_devuelve_none(self):
        empresa = Empresa.objects.create(nombre="Empresa sin presupuesto")
        Presupuesto.objects.create(empresa=empresa, nombre="Alternativo")
        self.assertIsNone(presupuesto_principal(empresa))

    def test_cuatro_decimales_con_redondeo_aritmetico_y_coma(self):
        self.assertEqual(cuatro_decimales(Decimal("760")), "760,0000")
        self.assertEqual(cuatro_decimales(Decimal("0.00005")), "0,0001")

    def test_ecuacion_con_pendiente_positiva_y_negativa(self):
        casos = (
            (Decimal("760"), Decimal("80"), "Y = 760,0000 + 80,0000X"),
            (Decimal("195.46666667"), Decimal("14.34285714"), "Y = 195,4667 + 14,3429X"),
            (Decimal("600"), Decimal("-100"), "Y = 600,0000 − 100,0000X"),
        )
        for a, b, esperado in casos:
            with self.subTest(b=b):
                self.assertEqual(texto_ecuacion(Proyeccion(a=a, b=b)), esperado)


# TI-19.2: qué dato falta en el resumen, el aviso que comparten la web y la API.


class PruebaAvisoResumen(_BaseDistribucion):
    """aviso_resumen da un solo aviso: el primer dato que hay que resolver."""

    def preparar(self, sin_precio=(), contado="60"):
        """Caso 1 proyectado, sin el precio de esas líneas y con ese % de contado."""
        self.presupuesto = self.caso_1()
        precios = {"Damas": "38", "Caballeros": "45", "Niños": "28"}
        guardar_precios(
            self.presupuesto,
            {self.claves[n]: Decimal(v) for n, v in precios.items() if n not in sin_precio},
        )
        guardar_porcentaje_contado(self.presupuesto, contado and Decimal(contado))
        self.proyeccion = self.proyectar(self.presupuesto, self.CASO_1_SERIE)

    def quitar_reparto(self):
        """Una categoría nueva sin porcentaje manual: al proyectar otra vez no se reparte."""
        crear_categoria(self.presupuesto.empresa, "Gorras")
        self.proyeccion = self.proyectar(self.presupuesto, self.CASO_1_SERIE)

    def aviso(self):
        return aviso_resumen(
            self.proyeccion,
            resumen_presupuesto(self.proyeccion)["totales"],
            self.presupuesto.porcentaje_contado is None,
        )

    def test_no_falta_nada(self):
        self.preparar()
        self.assertEqual(self.aviso(), (None, None))

    def test_cero_por_ciento_de_contado_no_es_un_faltante(self):
        self.preparar(contado="0")
        self.assertEqual(self.aviso(), (None, None))

    def test_sin_porcentaje_de_contado(self):
        self.preparar(contado=None)
        self.assertEqual(self.aviso(), ("sin_porcentaje", None))

    def test_montos_sin_calcular(self):
        """Una proyección guardada antes de que existieran esos montos."""
        self.preparar()
        for faltan in (("contado", "credito"), ("ventas_brutas", "descuento", "ventas_netas")):
            self.proyeccion.detalles.update(**dict.fromkeys(faltan))
            with self.subTest(faltan=faltan):
                self.assertEqual(self.aviso(), ("sin_actualizar", None))

    def test_sin_precio_dice_que_lineas(self):
        self.preparar(sin_precio=("Damas", "Niños"))
        self.assertEqual(self.aviso(), ("sin_precio", "Damas, Niños"))

    def test_sin_reparto_dice_el_motivo(self):
        self.preparar()
        self.quitar_reparto()
        self.assertEqual(
            self.aviso(), ("sin_reparto", "Falta el porcentaje manual de «Gorras».")
        )

    def test_si_faltan_varios_datos_gana_el_primero(self):
        self.preparar(sin_precio=("Niños",), contado=None)
        self.assertEqual(self.aviso(), ("sin_precio", "Niños"))
        self.quitar_reparto()
        self.assertEqual(self.aviso()[0], "sin_reparto")


# Disponibilidad (HU-28, TI-28.1).


class PruebaDisponibilidadModelo(TestCase):
    def setUp(self):
        self.presupuesto = crear_empresa(
            "Empresa de prueba", "unidades", TipoPeriodo.MENSUAL
        ).presupuestos.get()

    def fila(self, numero=6, unidades=100):
        return Disponibilidad(
            presupuesto=self.presupuesto, numero_periodo=numero, unidades=unidades
        )

    def test_una_por_presupuesto_y_periodo(self):
        self.fila().save()
        self.fila(numero=7).save()
        with self.assertRaises(IntegrityError), transaction.atomic():
            self.fila(unidades=5).save()

    def test_limites(self):
        self.fila(numero=1, unidades=0).full_clean()
        for fila in (self.fila(numero=0), self.fila(unidades=-1)):
            with self.subTest(fila=str(fila)), self.assertRaises(ValidationError):
                fila.full_clean()


class PruebaDisponibilidadGuardada(_BaseDistribucion):
    """CP-13 y criterios 1 y 3, con proyecciones guardadas."""

    def faltan(self, presupuesto):
        """faltante_disponibilidad de cada fila del total de la proyección vigente."""
        vigente = presupuesto.proyecciones.get(vigente=True)
        return list(
            vigente.detalles.filter(categoria__isnull=True)
            .order_by("numero_periodo")
            .values_list("faltante_disponibilidad", flat=True)
        )

    def caso_1_con_montos(self):
        presupuesto = self.caso_1()
        precios = {"Damas": "38.00", "Caballeros": "45.00", "Niños": "28.00"}
        guardar_precios(presupuesto, {self.claves[n]: Decimal(v) for n, v in precios.items()})
        guardar_descuentos(presupuesto, {(*self.claves["Damas"], 7): Decimal("5")})
        guardar_porcentaje_contado(presupuesto, Decimal("60"))
        return presupuesto

    def test_cp_13_caso_1(self):
        presupuesto = self.caso_1()
        proyeccion = self.proyectar(presupuesto, self.CASO_1_SERIE)
        self.assertEqual(self.faltan(presupuesto), [None, None, None])
        guardar_disponibilidad(presupuesto, {6: 1300, 7: 1300, 8: 1300})
        self.assertEqual(self.faltan(presupuesto), [0, 20, 100])
        por_linea = proyeccion.detalles.filter(categoria__isnull=False)
        self.assertEqual(por_linea.count(), 9)
        self.assertFalse(por_linea.filter(faltante_disponibilidad__isnull=False).exists())

    def test_cp_13_caso_2(self):
        presupuesto = self.caso_2()
        self.proyectar(presupuesto, self.CASO_2_SERIE, 4)
        guardar_disponibilidad(presupuesto, dict.fromkeys(range(7, 11), 320))
        self.assertEqual(self.faltan(presupuesto), [0, 0, 5, 19])

    def test_vacio_quita_el_dato_y_un_cero_se_compara(self):
        presupuesto = self.caso_1()
        self.proyectar(presupuesto, self.CASO_1_SERIE)
        guardar_disponibilidad(presupuesto, {6: 1300, 7: 0, 8: None})
        self.assertEqual(obtener_disponibilidad(presupuesto), {6: 1300, 7: 0})
        self.assertEqual(self.faltan(presupuesto), [0, 1320, None])
        guardar_disponibilidad(presupuesto, {7: None})
        self.assertEqual(obtener_disponibilidad(presupuesto), {6: 1300})
        self.assertEqual(self.faltan(presupuesto), [0, None, None])

    def test_cambiar_un_periodo_conserva_los_demas(self):
        presupuesto = self.caso_1()
        self.proyectar(presupuesto, self.CASO_1_SERIE)
        guardar_disponibilidad(presupuesto, {6: 1300, 8: 1300})
        guardar_disponibilidad(presupuesto, {8: 1200})
        self.assertEqual(obtener_disponibilidad(presupuesto), {6: 1300, 8: 1200})
        self.assertEqual(self.faltan(presupuesto), [0, None, 200])

    def test_si_un_dato_es_invalido_no_guarda_ninguno(self):
        presupuesto = self.caso_1()
        self.proyectar(presupuesto, self.CASO_1_SERIE)
        guardar_disponibilidad(presupuesto, {6: 1000})
        malos = [{7: -1}, {0: 5}, {-1: 5}, {0: None}, {7: 1.5}, {7: "5"}, {7: True}, {"7": 5}, {7: 2147483648}]
        for malo in malos:
            with self.subTest(malo=malo):
                with self.assertRaises(ValidationError):
                    guardar_disponibilidad(presupuesto, {6: 1, **malo})
                self.assertEqual(obtener_disponibilidad(presupuesto), {6: 1000})
                self.assertEqual(self.faltan(presupuesto), [240, None, None])

    def test_sin_proyeccion_se_guarda_y_se_compara_al_proyectar(self):
        presupuesto = self.caso_1()
        guardar_disponibilidad(presupuesto, {6: 1300, 7: 1300, 8: 1300})
        self.proyectar(presupuesto, self.CASO_1_SERIE)
        self.assertEqual(self.faltan(presupuesto), [0, 20, 100])

    def test_no_cambia_unidades_ni_montos(self):
        presupuesto = self.caso_1_con_montos()
        proyeccion = self.proyectar(presupuesto, self.CASO_1_SERIE)

        def filas():
            return [
                {campo: valor for campo, valor in fila.items() if campo != "faltante_disponibilidad"}
                for fila in proyeccion.detalles.order_by("id").values()
            ]

        antes = filas()
        self.assertTrue(all(fila["ventas_netas"] is not None for fila in antes))
        guardar_disponibilidad(presupuesto, {6: 500, 7: 500, 8: 500})
        self.assertEqual(self.faltan(presupuesto), [740, 820, 900])
        self.assertEqual(filas(), antes)
        self.assertEqual(presupuesto.proyecciones.get(vigente=True), proyeccion)

    def test_guardar_un_precio_no_cambia_lo_que_falta(self):
        presupuesto = self.caso_1_con_montos()
        self.proyectar(presupuesto, self.CASO_1_SERIE)
        guardar_disponibilidad(presupuesto, {8: 1300})
        guardar_precios(presupuesto, {self.claves["Damas"]: Decimal("40.00")})
        self.assertEqual(self.faltan(presupuesto), [None, None, 100])

    def test_los_periodos_fuera_de_la_proyeccion_se_conservan(self):
        presupuesto = self.caso_1()
        anterior = self.proyectar(presupuesto, self.CASO_1_SERIE)
        guardar_disponibilidad(presupuesto, {6: 1200, 8: 1300})
        self.proyectar(presupuesto, self.CASO_1_SERIE, 1)
        self.assertEqual(self.faltan(presupuesto), [40])
        self.assertEqual(obtener_disponibilidad(presupuesto), {6: 1200, 8: 1300})
        # La proyección que ya no es la vigente no cambia.
        guardar_disponibilidad(presupuesto, {6: 0})
        self.assertEqual(
            anterior.detalles.get(numero_periodo=6, categoria=None).faltante_disponibilidad, 40
        )
        self.proyectar(presupuesto, self.CASO_1_SERIE)
        self.assertEqual(self.faltan(presupuesto), [1240, None, 100])

    def test_se_compara_aunque_no_se_pueda_repartir(self):
        presupuesto = self.cinco_iguales()
        self.manual(presupuesto, self.VEINTE_CADA_UNA)
        guardar_disponibilidad(presupuesto, {6: 2})
        proyeccion = self.proyectar(presupuesto, [3] * 5)
        self.assertEqual(self.reparto(proyeccion), [[], [], []])
        self.assertEqual(self.faltan(presupuesto), [1, None, None])
        guardar_disponibilidad(presupuesto, {7: 3, 8: 0})
        self.assertEqual(self.faltan(presupuesto), [1, 0, 3])

    def test_no_mezcla_dos_empresas(self):
        presupuesto = self.caso_1()
        self.proyectar(presupuesto, self.CASO_1_SERIE)
        otro = crear_empresa("Otra empresa", "cajas", TipoPeriodo.MENSUAL).presupuestos.get()
        guardar_disponibilidad(otro, {6: 1})
        self.assertEqual(obtener_disponibilidad(presupuesto), {})
        self.assertEqual(self.faltan(presupuesto), [None, None, None])


# HU-35 (TI-35.1): el usuario cambia su contraseña temporal por la suya.


class PruebaClaveNueva(TestCase):
    TEMPORAL = "Temporal-segura-2026"
    PROPIA = "Mi-propia-clave-2026"

    def setUp(self):
        empresa = Empresa.objects.create(nombre="Empresa Uno", tipo_periodo=TipoPeriodo.MENSUAL)
        self.gerente, _ = agregar_gerente("pedro", self.TEMPORAL, empresa)

    def guardado(self):
        """El gerente como está en la base."""
        return get_user_model().objects.get(pk=self.gerente.pk)

    def comprobar_que_no_cambio_nada(self):
        self.assertEqual(self.guardado().password, self.gerente.password)
        self.assertTrue(tiene_clave_temporal(self.guardado()))

    def test_cada_regla_dice_su_motivo(self):
        corta = "La contraseña es demasiado corta. Debe contener por lo menos 8 caracteres."
        comun = "Esta contraseña es demasiado común."
        numeros = "Esta contraseña es completamente numérica."
        for nueva, motivos in (
            (self.TEMPORAL, ["La contraseña nueva no puede ser igual a la temporal."]),
            ("abc12", [corta]),
            ("password1", [comun]),
            ("8462059173", [numeros]),
            ("pedro-99", ["La contraseña es demasiado similar a la de nombre de usuario."]),
            ("12345", [corta, comun, numeros]),
        ):
            with self.subTest(nueva=nueva):
                with self.assertRaises(ValidationError) as contexto:
                    validar_clave_nueva(self.gerente, self.TEMPORAL, nueva)
                self.assertEqual(contexto.exception.messages, motivos)

    def test_validar_no_guarda_nada(self):
        validar_clave_nueva(self.gerente, self.TEMPORAL, self.PROPIA)
        self.comprobar_que_no_cambio_nada()

    def test_una_propia_si_se_puede_repetir(self):
        marcar_clave_temporal(self.gerente, False)
        validar_clave_nueva(self.guardado(), self.TEMPORAL, self.TEMPORAL)

    def test_cambia_la_contrasena_y_la_marca(self):
        cambiar_clave_temporal(self.gerente, self.TEMPORAL, self.PROPIA)
        guardado = self.guardado()
        self.assertTrue(guardado.check_password(self.PROPIA))
        self.assertFalse(guardado.check_password(self.TEMPORAL))
        self.assertFalse(tiene_clave_temporal(guardado))

    def test_si_no_cumple_las_reglas_no_cambia_nada(self):
        for nueva in ("abc12", self.TEMPORAL):
            with self.subTest(nueva=nueva):
                with self.assertRaises(ValidationError):
                    cambiar_clave_temporal(self.gerente, self.TEMPORAL, nueva)
                self.comprobar_que_no_cambio_nada()

    def test_si_falla_la_marca_tampoco_cambia_la_contrasena(self):
        antes = self.guardado().password
        with patch("core.servicios.marcar_clave_temporal", side_effect=RuntimeError):
            with self.assertRaises(RuntimeError):
                cambiar_clave_temporal(self.gerente, self.TEMPORAL, self.PROPIA)
        self.assertEqual(self.guardado().password, antes)
        self.assertTrue(tiene_clave_temporal(self.guardado()))


# Proyección pendiente de recalcular (HU-31, TI-31.1).


class PruebaPendienteRecalculo(_BaseDistribucion):
    """La marca pendiente_recalculo (CP-27), con el historial y las líneas del Caso 1."""

    VENTAS = {
        "Damas": [383, 414, 441, 486, 527],
        "Caballeros": [298, 322, 343, 378, 410],
        "Niños": [169, 184, 196, 216, 233],
    }

    def setUp(self):
        self.presupuesto = self.crear({nombre: [] for nombre in self.VENTAS}, self.VENTAS)
        self.empresa = self.presupuesto.empresa

    def pendiente(self, presupuesto=None):
        """La marca que está en la base: los servicios no actualizan el objeto que reciben."""
        return Presupuesto.objects.get(pk=(presupuesto or self.presupuesto).pk).pendiente_recalculo

    def proyectar_historial(self):
        """Proyecta 3 periodos con el historial guardado, como la web."""
        return self.proyectar(
            self.presupuesto, serie_total(obtener_historial(self.presupuesto)["lineas"])
        )

    def mayo(self):
        return self.presupuesto.periodos_historicos.get(numero=5)

    def cambiar_mayo(self, damas=527, caballeros=410, ninos=233, etiqueta="P5"):
        """Edita mayo. Sin argumentos lo deja con sus datos originales."""
        editar_periodo(self.mayo(), etiqueta, {
            self.claves["Damas"]: damas,
            self.claves["Caballeros"]: caballeros,
            self.claves["Niños"]: ninos,
        })

    def ultimo_resultado(self):
        """Todo lo guardado de la proyección vigente y de sus filas."""
        vigente = self.presupuesto.proyecciones.get(vigente=True)
        return (
            list(Proyeccion.objects.filter(pk=vigente.pk).values()),
            list(vigente.detalles.order_by("id").values()),
        )

    def test_cp_27(self):
        proyeccion = self.proyectar_historial()
        self.assertEqual(self.totales(proyeccion), [1240, 1320, 1400])
        self.assertFalse(self.pendiente())
        antes = self.ultimo_resultado()

        self.cambiar_mayo(540, 420, 240)
        self.assertTrue(self.pendiente())
        self.assertEqual(self.ultimo_resultado(), antes)

        nueva = self.proyectar_historial()
        nueva.refresh_from_db()
        self.assertEqual((nueva.b, nueva.a), (Decimal("86"), Decimal("748")))
        self.assertEqual(self.totales(nueva), [1264, 1350, 1436])
        self.assertEqual(sum(self.totales(nueva)), 4050)
        self.assertFalse(self.pendiente())

    # Qué marca y qué no

    def test_marca_al_agregar_y_al_eliminar_un_periodo(self):
        self.proyectar_historial()
        agregar_periodo(self.presupuesto, "P6", dict.fromkeys(self.claves.values(), 400))
        self.assertTrue(self.pendiente())
        self.proyectar_historial()
        self.assertFalse(self.pendiente())
        eliminar_ultimo_periodo(self.presupuesto)
        self.assertTrue(self.pendiente())

    def test_editar_marca_solo_si_cambia_alguna_unidad(self):
        casos = (
            ("sin cambios", {}, False),
            ("solo la etiqueta", {"etiqueta": "Mayo"}, False),
            ("una unidad", {"damas": 528}, True),
            ("de una línea a otra, con el mismo total", {"damas": 537, "caballeros": 400}, True),
        )
        for que, cambios, esperado in casos:
            with self.subTest(que):
                self.cambiar_mayo()
                self.proyectar_historial()
                self.cambiar_mayo(**cambios)
                self.assertEqual(self.pendiente(), esperado)

    def test_un_cero_donde_no_habia_dato_no_marca(self):
        """El cálculo ya cuenta como 0 la línea que no tiene dato en ese periodo."""
        gorras = (crear_categoria(self.empresa, "Gorras").id, None)
        self.proyectar_historial()
        guardadas = unidades_de_periodo(self.mayo())
        self.assertNotIn(gorras, guardadas)
        editar_periodo(self.mayo(), "P5", {**guardadas, gorras: 0})
        self.assertFalse(self.pendiente())
        editar_periodo(self.mayo(), "P5", {**guardadas, gorras: 1})
        self.assertTrue(self.pendiente())

    def test_una_linea_nueva_marca_los_presupuestos_de_la_empresa_con_proyeccion(self):
        otro = Presupuesto.objects.create(empresa=self.empresa, nombre="Otro")
        sin_proyeccion = Presupuesto.objects.create(empresa=self.empresa, nombre="Nuevo")
        ajeno = crear_empresa("Otra empresa", "unidades", TipoPeriodo.MENSUAL).presupuestos.get()
        lineas = (
            ("categoría", lambda: crear_categoria(self.empresa, "Gorras")),
            ("producto", lambda: crear_producto(self.empresa.categorias.get(nombre="Gorras"), "Visera")),
        )
        for que, crear_linea in lineas:
            with self.subTest(que):
                for presupuesto in (self.presupuesto, otro, ajeno):
                    self.proyectar(presupuesto, self.CASO_1_SERIE)
                crear_linea()
                self.assertEqual(
                    [self.pendiente(p) for p in (self.presupuesto, otro, sin_proyeccion, ajeno)],
                    [True, True, False, False],
                )

    def test_sin_proyeccion_vigente_no_marca(self):
        """Ni antes de proyectar por primera vez, ni si la que hay ya no es la vigente."""
        self.cambiar_mayo(damas=540)
        agregar_periodo(self.presupuesto, "P6", dict.fromkeys(self.claves.values(), 400))
        eliminar_ultimo_periodo(self.presupuesto)
        crear_producto(crear_categoria(self.empresa, "Gorras"), "Visera")
        self.assertFalse(self.pendiente())

        self.proyectar_historial()
        self.presupuesto.proyecciones.update(vigente=False)
        eliminar_ultimo_periodo(self.presupuesto)
        self.assertFalse(self.pendiente())

    def test_un_cambio_rechazado_no_marca(self):
        self.proyectar_historial()
        damas = Categoria.objects.get(pk=self.claves["Damas"][0])
        rechazados = (
            ("agregar sin todas las líneas", lambda: agregar_periodo(self.presupuesto, "P6", {})),
            ("editar sin todas las líneas", lambda: editar_periodo(self.mayo(), "P5", {})),
            ("producto en una categoría con ventas (D-H5)", lambda: crear_producto(damas, "Botas")),
        )
        for que, cambio in rechazados:
            with self.subTest(que):
                with self.assertRaises(ValidationError):
                    cambio()
                self.assertFalse(self.pendiente())

    # Qué la quita: solo guardar una proyección

    def test_guardar_otros_datos_no_la_quita(self):
        self.proyectar_historial()
        self.cambiar_mayo(damas=540)
        participacion = {"Damas": "0.45", "Caballeros": "0.35", "Niños": "0.20"}
        datos = (
            ("precios", lambda: guardar_precios(
                self.presupuesto, dict.fromkeys(self.claves.values(), Decimal("10")))),
            ("descuentos", lambda: guardar_descuentos(
                self.presupuesto, {(*self.claves["Damas"], 6): Decimal("5")})),
            ("contado", lambda: guardar_porcentaje_contado(self.presupuesto, Decimal("60"))),
            ("participación manual", lambda: self.manual(self.presupuesto, participacion)),
            ("participación calculada", lambda: cambiar_modo_participacion(
                self.presupuesto, Presupuesto.ModoParticipacion.CALCULADA)),
            ("disponibilidad", lambda: guardar_disponibilidad(self.presupuesto, {6: 1000})),
        )
        for que, guardar_dato in datos:
            with self.subTest(que):
                guardar_dato()
                self.assertTrue(self.pendiente())
        # Ninguno proyectó otra vez.
        self.assertEqual(self.totales(self.presupuesto.proyecciones.get()), [1240, 1320, 1400])

    def test_con_negativos_queda_como_estaba(self):
        """CP-05: una proyección con negativos no se guarda."""
        self.proyectar_historial()
        for cambiar, esperado in ((lambda: None, False), (lambda: self.cambiar_mayo(damas=540), True)):
            with self.subTest(pendiente=esperado):
                cambiar()
                with self.assertRaises(ValueError):
                    self.proyectar(self.presupuesto, [500, 400, 300, 200, 100])
                self.assertEqual(self.pendiente(), esperado)

    # Todo o nada

    def test_si_falla_la_marca_tampoco_queda_el_cambio(self):
        gorras = crear_categoria(self.empresa, "Gorras")
        self.proyectar_historial()
        todas = {**unidades_de_periodo(self.mayo()), (gorras.id, None): 7}
        tablas = (Categoria, Producto, PeriodoHistorico, VentaHistorica)

        def datos():
            return [list(tabla.objects.order_by("id").values()) for tabla in tablas]

        cambios = (
            ("agregar", lambda: agregar_periodo(self.presupuesto, "P6", todas)),
            ("editar", lambda: editar_periodo(self.mayo(), "Otra", todas)),
            ("eliminar", lambda: eliminar_ultimo_periodo(self.presupuesto)),
            ("categoría", lambda: crear_categoria(self.empresa, "Bolsos")),
            ("producto", lambda: crear_producto(gorras, "Visera")),
        )
        antes = datos()
        with patch("core.servicios._marcar_pendiente", side_effect=RuntimeError):
            for que, cambio in cambios:
                with self.subTest(que):
                    with self.assertRaises(RuntimeError):
                        cambio()
                    self.assertEqual(datos(), antes)

    def test_si_falla_al_guardar_la_proyeccion_todo_queda_como_estaba(self):
        self.proyectar_historial()
        self.cambiar_mayo(damas=540)
        antes = self.ultimo_resultado()
        fallas = (
            ("a la mitad", patch("core.servicios._actualizar_faltante", side_effect=RuntimeError)),
            ("al quitar la marca", patch.object(Presupuesto, "save", side_effect=RuntimeError)),
        )
        for que, falla in fallas:
            with self.subTest(que):
                with falla, self.assertRaises(RuntimeError):
                    self.proyectar_historial()
                self.assertTrue(self.pendiente())
                self.assertEqual(self.ultimo_resultado(), antes)


# F-A15 (TI-00.6): números de Inicio y tarjetas de las empresas.


class PruebaNumerosPanel(TestCase):
    def setUp(self):
        self.ana = _usuario("ana", Rol.CONTADOR)
        self.luis = _usuario("luis", Rol.CONTADOR)
        self.admin = _usuario("admin", Rol.SUPERADMIN)
        self.empresas = {}
        for nombre, contador in (("Uno", self.ana), ("Dos", self.ana), ("Tres", self.luis)):
            self.empresas[nombre] = crear_empresa(nombre, "cajas", TipoPeriodo.MENSUAL, contador)

    def proyeccion(self, nombre, vigente=True, presupuesto=None):
        return Proyeccion.objects.create(
            presupuesto=presupuesto or self.empresas[nombre].presupuestos.get(),
            n=5, suma_x=15, suma_y=5, suma_x2=55, suma_xy=15, a=1, b=0, horizonte=3, vigente=vigente,
        )

    def gerente(self, nombre, empresas, activo=True):
        usuario = _usuario(nombre, Rol.GERENTE, is_active=activo)
        for empresa in empresas:
            asignar_empresa(usuario, self.empresas[empresa])

    def comprobar(self, usuario, *esperado):
        campos = ("empresas", "con_proyeccion", "sin_proyeccion", "gerentes", "contadores")
        self.assertEqual(numeros_panel(usuario), dict(zip(campos, esperado)))

    def test_sin_datos(self):
        self.comprobar(_usuario("nuevo", Rol.CONTADOR), 0, 0, 0, 0, None)

    def test_el_contador_solo_cuenta_lo_suyo(self):
        self.proyeccion("Uno")
        self.proyeccion("Tres")
        self.gerente("comun", ["Uno", "Dos", "Tres"])  # Con dos empresas de Ana, cuenta una vez.
        self.gerente("de_luis", ["Tres"])
        self.comprobar(self.ana, 2, 1, 1, 1, None)
        self.comprobar(self.luis, 1, 1, 0, 2, None)

    def test_el_superadministrador_cuenta_todas_y_solo_usuarios_activos(self):
        self.proyeccion("Uno")
        self.gerente("activo", ["Uno"])
        self.gerente("sin_empresas", [])
        self.gerente("desactivado", ["Uno"], activo=False)
        _usuario("contador_desactivado", Rol.CONTADOR, is_active=False)
        self.comprobar(self.admin, 3, 1, 2, 2, 2)

    def test_solo_cuenta_la_proyeccion_vigente_del_presupuesto_principal(self):
        self.proyeccion("Uno", vigente=False)
        otro = Presupuesto.objects.create(empresa=self.empresas["Dos"], nombre="Otro escenario")
        self.proyeccion("Dos", presupuesto=otro)
        self.comprobar(self.ana, 2, 0, 2, 0, None)
        self.assertEqual(
            [tarjeta["con_proyeccion"] for tarjeta in tarjetas_empresas(empresas_visibles(self.ana))],
            [False, False],
        )


class PruebaTarjetasEmpresas(_BaseDistribucion):
    def empresa(self, nombre, *datos):
        """Como crear, con otro nombre: así puede haber varias a la vez."""
        presupuesto = self.crear(*datos)
        presupuesto.empresa.nombre = nombre
        presupuesto.empresa.save()
        return presupuesto

    def tarjeta(self, presupuesto):
        """La de esa empresa, leída junto con todas las demás."""
        tarjetas = tarjetas_empresas(Empresa.objects.order_by("nombre"))
        self.assertEqual(
            [tarjeta["empresa"].nombre for tarjeta in tarjetas],
            list(Empresa.objects.order_by("nombre").values_list("nombre", flat=True)),
        )
        return next(t for t in tarjetas if t["empresa"].pk == presupuesto.empresa_id)

    def barras(self, presupuesto):
        return [(b["unidades"], b["proyectado"]) for b in self.tarjeta(presupuesto)["barras"]]

    def test_sin_empresas(self):
        self.assertEqual(tarjetas_empresas(Empresa.objects.none()), [])

    def test_sin_historial(self):
        """Tampoco falla una empresa creada en el admin, sin presupuesto principal."""
        sin_historial = self.empresa("Sin historial", {"General": []})
        Empresa.objects.create(nombre="Sin presupuesto", tipo_periodo=TipoPeriodo.MENSUAL)
        self.tarjeta(sin_historial)
        for tarjeta in tarjetas_empresas(Empresa.objects.all()):
            with self.subTest(empresa=tarjeta["empresa"].nombre):
                self.assertEqual(
                    (tarjeta["con_proyeccion"], tarjeta["barras"], tarjeta["ultimo"]), (False, [], None)
                )

    def test_con_historial_y_sin_proyeccion_suma_como_obtener_historial(self):
        con_productos = self.empresa(
            "Con productos",
            {"Una": ["A", "B"], "Otra": []},
            {"Una / A": [1, 2], "Una / B": [10, 20], "Otra": [100, 200]},
        )
        # Una venta de la categoría, que tiene productos, no se cuenta (obtener_historial).
        VentaHistorica.objects.create(
            periodo=con_productos.periodos_historicos.get(numero=2),
            categoria_id=self.claves["Una"][0], unidades=5000,
        )
        self.empresa("Vecina", {"General": []}, {"General": [7, 8, 9]})
        self.assertEqual(self.barras(con_productos), [(111, False), (222, False)])
        self.assertEqual(self.tarjeta(con_productos)["ultimo"], 222)
        self.assertEqual(
            [unidades for unidades, _ in self.barras(con_productos)],
            serie_total(obtener_historial(con_productos)["lineas"]),
        )

    def test_ventas_en_cero(self):
        presupuesto = self.empresa("En cero", {"General": []}, {"General": [0] * 5})
        self.assertEqual(self.barras(presupuesto), [(0, False)] * 5)
        self.assertEqual(self.tarjeta(presupuesto)["ultimo"], 0)

    def test_periodos_sin_categorias_valen_cero(self):
        presupuesto = self.empresa("Sin categorias", {})
        PeriodoHistorico.objects.create(presupuesto=presupuesto, numero=1, etiqueta="P1")
        self.assertEqual(self.barras(presupuesto), [(0, False)])
        self.assertEqual(self.tarjeta(presupuesto)["ultimo"], 0)

    def test_con_proyeccion_las_barras_son_las_de_obtener_grafico(self):
        """También si el historial cambió después de proyectar."""
        serie = [10, 20, 30, 40, 50]
        presupuesto = self.empresa("Proyectada", {"General": []}, {"General": serie})
        general = self.claves["General"]
        self.proyectar(presupuesto, serie, 12)
        vecina = self.empresa("Vecina", {"General": []}, {"General": [5] * 6})
        self.proyectar(vecina, [5] * 6, 2)

        def comprobar(que, vendidos, ultimo):
            with self.subTest(que):
                proyectados = [(10 * numero, True) for numero in range(6, 18)]
                self.assertEqual(self.barras(presupuesto), vendidos + proyectados)
                grafico = servicios.obtener_grafico(servicios.proyeccion_vigente(presupuesto))
                self.assertEqual(
                    self.barras(presupuesto),
                    [(f["real"], False) if f["proyectado"] is None else (f["proyectado"], True)
                     for f in grafico],
                )
                self.assertEqual(self.tarjeta(presupuesto)["ultimo"], ultimo)
                self.assertTrue(self.tarjeta(presupuesto)["con_proyeccion"])

        vendidos = [(unidades, False) for unidades in serie]
        comprobar("recién proyectada", vendidos, 50)
        agregar_periodo(presupuesto, "P6", {general: 99})
        comprobar("con un periodo nuevo, que sigue como proyectado", vendidos, 99)
        eliminar_ultimo_periodo(presupuesto)
        eliminar_ultimo_periodo(presupuesto)
        comprobar("sin el quinto, que conserva su lugar", vendidos[:4] + [(None, False)], 40)
        presupuesto.periodos_historicos.all().delete()
        tarjeta = self.tarjeta(presupuesto)
        self.assertEqual(
            (tarjeta["con_proyeccion"], tarjeta["barras"], tarjeta["ultimo"]), (True, [], None)
        )

    def test_usa_la_ultima_proyeccion(self):
        serie = [10, 20, 30, 40, 50]
        presupuesto = self.empresa("Proyectada", {"General": []}, {"General": serie})
        for horizonte in (3, 1):
            self.proyectar(presupuesto, serie, horizonte)
        self.assertEqual(self.barras(presupuesto)[5:], [(60, True)])

    def test_las_consultas_no_dependen_de_cuantas_empresas_hay(self):
        def consultas():
            with CaptureQueriesContext(connection) as capturadas:
                tarjetas = tarjetas_empresas(Empresa.objects.all())
            return len(tarjetas), len(capturadas)

        def agregar(desde, hasta):
            for numero in range(desde, hasta):
                serie = [numero + 1] * 5
                presupuesto = self.empresa(f"E{numero}", {"General": ["A"]}, {"General / A": serie})
                self.proyectar(presupuesto, serie)

        agregar(0, 2)
        self.assertEqual(consultas(), (2, 8))
        agregar(2, 10)
        self.assertEqual(consultas(), (10, 8))


class PruebaSuperadminInicial(TestCase):
    """TI-02.4: el superadministrador que crea build.sh en Render."""

    CLAVE = "Lluvia-Verde-48"

    def correr(self, **variables):
        """Corre el comando solo con esas variables. Devuelve (salida, error)."""
        salida, error = StringIO(), None
        limpio = {k: v for k, v in os.environ.items() if not k.startswith("SUPERADMIN_")}
        with patch.dict(os.environ, {**limpio, **variables}, clear=True):
            try:
                call_command("crear_superadmin", stdout=salida, stderr=salida)
            except CommandError as fallo:
                error = str(fallo)
        return salida.getvalue(), error

    def test_lo_crea_con_su_perfil_y_puede_entrar(self):
        _, error = self.correr(SUPERADMIN_USUARIO=" jefe ", SUPERADMIN_CLAVE=self.CLAVE)
        self.assertIsNone(error)
        usuario = get_user_model().objects.get()
        self.assertEqual(usuario.username, "jefe")
        self.assertTrue(usuario.is_staff and usuario.is_superuser)
        self.assertEqual(usuario.perfil.rol, Rol.SUPERADMIN)
        self.assertFalse(tiene_clave_temporal(usuario))
        self.assertTrue(self.client.login(username="jefe", password=self.CLAVE))

    def test_repetir_no_crea_otro_ni_cambia_la_clave(self):
        crear_superadmin_inicial("jefe", self.CLAVE)
        for variables in (
            {"SUPERADMIN_USUARIO": "jefe", "SUPERADMIN_CLAVE": "Otra-Distinta-73"},
            {"SUPERADMIN_USUARIO": "otro", "SUPERADMIN_CLAVE": "Otra-Distinta-73"},
            {},
        ):
            with self.subTest(usuario=variables.get("SUPERADMIN_USUARIO")):
                _, error = self.correr(**variables)
                self.assertIsNone(error)
                self.assertTrue(get_user_model().objects.get().check_password(self.CLAVE))

    def test_si_algo_falta_o_no_sirve_no_crea_nada(self):
        get_user_model().objects.create_user("ocupado", password=self.CLAVE)
        for usuario, clave in (
            ("", self.CLAVE), ("jefe", ""), ("jefe", "12345678"), ("Ocupado", self.CLAVE),
        ):
            with self.subTest(usuario=usuario, clave=bool(clave)):
                _, error = self.correr(SUPERADMIN_USUARIO=usuario, SUPERADMIN_CLAVE=clave)
                self.assertTrue(error)
                self.assertEqual(get_user_model().objects.count(), 1)
                self.assertFalse(get_user_model().objects.get().is_superuser)

    def test_la_clave_nunca_se_muestra(self):
        for usuario, clave in (("", self.CLAVE), ("jefe", "12345678"), ("jefe", self.CLAVE), ("jefe", self.CLAVE)):
            with self.subTest(usuario=usuario):
                salida, error = self.correr(SUPERADMIN_USUARIO=usuario, SUPERADMIN_CLAVE=clave)
                self.assertTrue(salida or error)
                self.assertNotIn(clave, salida + (error or ""))


class PruebaAjustesProduccion(TestCase):
    """TI-02.4: Render atiende por HTTPS y le pasa la petición a Django por HTTP."""

    def entrar_detras_del_proxy(self):
        get_user_model().objects.create_user("ana", password="Lluvia-Verde-48")
        cliente = Client(enforce_csrf_checks=True)
        proxy = {"HTTP_HOST": "predicont.example", "HTTP_X_FORWARDED_PROTO": "https"}
        cliente.get(reverse("login"), **proxy)
        return cliente.post(
            reverse("login"),
            {
                "username": "ana",
                "password": "Lluvia-Verde-48",
                "csrfmiddlewaretoken": cliente.cookies["csrftoken"].value,
            },
            HTTP_ORIGIN="https://predicont.example",
            **proxy,
        )

    @override_settings(
        ALLOWED_HOSTS=["predicont.example"],
        SECURE_PROXY_SSL_HEADER=("HTTP_X_FORWARDED_PROTO", "https"),
    )
    def test_reconociendo_el_proxy_el_formulario_entra(self):
        self.assertEqual(self.entrar_detras_del_proxy().status_code, 302)

    @override_settings(ALLOWED_HOSTS=["predicont.example"], SECURE_PROXY_SSL_HEADER=None)
    def test_sin_reconocerlo_da_403(self):
        self.assertEqual(self.entrar_detras_del_proxy().status_code, 403)

    def test_los_ajustes_de_https_dependen_de_debug(self):
        # Los ajustes se leen al arrancar: hace falta otro proceso para cada valor de DEBUG.
        codigo = (
            "import json; from config import settings as s; print(json.dumps(["
            "getattr(s, 'SESSION_COOKIE_SECURE', False), getattr(s, 'CSRF_COOKIE_SECURE', False), "
            "getattr(s, 'SECURE_PROXY_SSL_HEADER', None), getattr(s, 'SECURE_SSL_REDIRECT', False), "
            "any('whitenoise' in m for m in s.MIDDLEWARE)]))"
        )
        for debug, esperado in (
            ("False", [True, True, ["HTTP_X_FORWARDED_PROTO", "https"], False, True]),
            ("True", [False, False, None, False, False]),
        ):
            with self.subTest(debug=debug):
                proceso = subprocess.run(
                    [sys.executable, "-c", codigo],
                    cwd=settings.BASE_DIR,
                    env={**os.environ, "DEBUG": debug},
                    capture_output=True,
                    text=True,
                    check=True,
                )
                self.assertEqual(json.loads(proceso.stdout), esperado)
