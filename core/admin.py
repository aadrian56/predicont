from django.contrib import admin

from .models import (
    Categoria,
    DescuentoLinea,
    DetalleProyeccion,
    Empresa,
    ParticipacionManual,
    PeriodoHistorico,
    PrecioLinea,
    Presupuesto,
    Producto,
    Proyeccion,
    VentaHistorica,
)

admin.site.register([
    Empresa,
    Categoria,
    Producto,
    Presupuesto,
    PeriodoHistorico,
    VentaHistorica,
    PrecioLinea,
    ParticipacionManual,
    Proyeccion,
    DetalleProyeccion,
    DescuentoLinea,
])
