from decimal import ROUND_HALF_UP, Decimal

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.exceptions import ValidationError
from django.http import Http404
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse

from calculos.servicios import ParticipacionInvalida

from core.models import Empresa, Presupuesto
from core.servicios import (
    crear_empresa,
    guardar_participacion_manual,
    guardar_precios,
    lineas_sin_precio,
    obtener_participacion,
    obtener_precios,
)

from .forms import EmpresaForm, ParticipacionForm, PreciosForm


@login_required
def inicio(request):
    return render(request, 'web/inicio.html')


@login_required
def empresa_lista(request):
    empresas = Empresa.objects.order_by('nombre')
    return render(request, 'web/empresas/lista.html', {'empresas': empresas})


@login_required
def empresa_crear(request):
    if request.method == 'POST':
        form = EmpresaForm(request.POST)
        if form.is_valid():
            # El servicio crea tambien el "Presupuesto principal".
            crear_empresa(**form.cleaned_data)
            messages.success(request, 'Empresa registrada.')
            return redirect('empresa_lista')
    else:
        form = EmpresaForm()
    return render(request, 'web/empresas/formulario.html', {'form': form, 'empresa': None})


@login_required
def empresa_editar(request, pk):
    empresa = get_object_or_404(Empresa, pk=pk)
    if request.method == 'POST':
        form = EmpresaForm(request.POST, instance=empresa)
        if form.is_valid():
            form.save()
            messages.success(request, 'Empresa actualizada.')
            return redirect('empresa_lista')
    else:
        form = EmpresaForm(instance=empresa)
    return render(request, 'web/empresas/formulario.html', {'form': form, 'empresa': empresa})


# HU-05: precios


@login_required
def precio_empresas(request):
    empresas = Empresa.objects.order_by('nombre')
    return render(request, 'web/precios/empresas.html', {'empresas': empresas})


@login_required
def precio_lista(request, empresa_pk):
    empresa = get_object_or_404(Empresa, pk=empresa_pk)
    presupuesto = empresa.presupuestos.get(nombre='Presupuesto principal')
    if request.method == 'POST':
        form = PreciosForm(obtener_precios(presupuesto), request.POST)
        if form.is_valid():
            try:
                guardar_precios(presupuesto, form.precios())
            except ValidationError as error:
                form.add_error(None, error)
            else:
                messages.success(request, 'Precios guardados.')
                return redirect('precio_lista', empresa_pk=empresa.pk)
    else:
        form = PreciosForm(obtener_precios(presupuesto))
    contexto = {
        'empresa': empresa,
        'form': form,
        'faltantes': lineas_sin_precio(presupuesto),
    }
    return render(request, 'web/precios/lista.html', contexto)


# HU-12: participacion

CIEN = Decimal('100')
DOS_DECIMALES = Decimal('0.01')


def _fila_participacion(nombre, dato, ultima, es_producto):
    """Una fila del procedimiento, con el porcentaje listo para mostrar."""
    return {
        'nombre': nombre,
        'unidades': dato['unidades'],
        'unidades_grupo': dato['unidades_grupo'],
        'porcentaje': (dato['participacion'] * CIEN).quantize(DOS_DECIMALES, rounding=ROUND_HALF_UP),
        'manual': dato['origen'] == Presupuesto.ModoParticipacion.MANUAL,
        'ultima': ultima,
        'es_producto': es_producto,
    }


def _filas_participacion(resultado):
    filas = []
    for i, dato in enumerate(resultado):
        filas.append(
            _fila_participacion(dato['categoria'].nombre, dato, i == len(resultado) - 1, False)
        )
        productos = dato['productos']
        for j, producto in enumerate(productos):
            filas.append(
                _fila_participacion(producto['producto'].nombre, producto, j == len(productos) - 1, True)
            )
    return filas


def _iniciales_participacion(resultado):
    iniciales = {}
    for dato in resultado:
        categoria = dato['categoria']
        iniciales[f'porcentaje_{categoria.id}_0'] = dato['participacion'] * CIEN
        for producto in dato['productos']:
            iniciales[f"porcentaje_{categoria.id}_{producto['producto'].id}"] = (
                producto['participacion'] * CIEN
            )
    return {campo: valor.quantize(DOS_DECIMALES, rounding=ROUND_HALF_UP) for campo, valor in iniciales.items()}


@login_required
def participacion(request):
    empresa_id = request.GET.get('empresa')
    if empresa_id is None:
        empresas = Empresa.objects.order_by('nombre')
        return render(
            request, 'web/participacion/participacion.html', {'empresa': None, 'empresas': empresas}
        )
    if not empresa_id.isdigit():
        raise Http404('Empresa no válida.')
    empresa = get_object_or_404(Empresa, pk=int(empresa_id))
    presupuesto = empresa.presupuestos.get(nombre='Presupuesto principal')
    categorias = empresa.categorias.prefetch_related('productos')
    url = f"{reverse('participacion')}?empresa={empresa.pk}"
    form = None

    if request.method == 'POST':
        accion = request.POST.get('accion')
        if accion == 'usar_calculada':
            presupuesto.modo_participacion = Presupuesto.ModoParticipacion.CALCULADA
            presupuesto.save(update_fields=['modo_participacion', 'actualizado_en'])
            messages.success(request, 'Se usa la participación calculada.')
            return redirect(url)
        if accion == 'usar_manual' and presupuesto.participaciones_manuales.exists():
            presupuesto.modo_participacion = Presupuesto.ModoParticipacion.MANUAL
            presupuesto.save(update_fields=['modo_participacion', 'actualizado_en'])
            messages.success(request, 'Se usa la participación manual guardada.')
            return redirect(url)
        if accion == 'guardar_manual':
            form = ParticipacionForm(categorias, request.POST)
            if form.is_valid():
                try:
                    guardar_participacion_manual(presupuesto, form.fracciones())
                except ParticipacionInvalida as error:
                    form.add_error(None, str(error))
                else:
                    messages.success(request, 'Participación manual guardada.')
                    return redirect(url)

    try:
        resultado = obtener_participacion(presupuesto)
        error_lectura = None
    except ParticipacionInvalida as error:
        resultado = []
        error_lectura = str(error)

    if form is None:
        form = ParticipacionForm(categorias, initial=_iniciales_participacion(resultado))

    contexto = {
        'empresa': empresa,
        'manual': presupuesto.modo_participacion == Presupuesto.ModoParticipacion.MANUAL,
        'filas': _filas_participacion(resultado),
        'error_lectura': error_lectura,
        'form': form,
        'hay_manual_guardada': presupuesto.participaciones_manuales.exists(),
    }
    return render(request, 'web/participacion/participacion.html', contexto)
