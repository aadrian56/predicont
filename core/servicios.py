"""Servicios de core: operaciones sobre los modelos que usan la web y la API."""

from django.db import transaction

from .models import Empresa, Presupuesto


def crear_empresa(nombre, unidad_medida, tipo_periodo):
    """Crea la empresa (moneda USD) y su "Presupuesto principal" en una sola transaccion.

    Si algo falla, no se guarda ni la empresa ni el presupuesto.
    """
    with transaction.atomic():
        empresa = Empresa.objects.create(
            nombre=nombre.strip(),
            unidad_medida=unidad_medida,
            moneda="USD",
            tipo_periodo=tipo_periodo,
        )
        # El nombre por defecto del modelo es "Presupuesto principal".
        Presupuesto.objects.create(empresa=empresa)
    return empresa
