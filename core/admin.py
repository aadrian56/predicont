from django.contrib import admin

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
])
