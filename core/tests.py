from decimal import Decimal

from django.core.exceptions import ValidationError
from django.db import IntegrityError, transaction
from django.test import TestCase

from .models import (
    Categoria,
    DetalleProyeccion,
    Empresa,
    ParticipacionManual,
    PeriodoHistorico,
    PrecioLinea,
    Presupuesto,
    Producto,
    Proyeccion,
    TipoPeriodo,
    VentaHistorica,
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
