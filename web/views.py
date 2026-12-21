from decimal import ROUND_HALF_UP, Decimal

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.exceptions import ValidationError
from django.http import Http404
from django.shortcuts import get_object_or_404, redirect, render

from calculos.servicios import (
    HistorialInvalido,
    calcular_recta,
    interpretar_recta,
    serie_total,
    validar_historial,
)
from core.models import Empresa, Presupuesto
from core.servicios import (
    crear_empresa,
    guardar_precios,
    lineas_sin_precio,
    obtener_historial,
    obtener_precios,
)

from .forms import EmpresaForm, PreciosForm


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


# Pantalla de la recta (HU-08, TI-08.3).

CUATRO_DECIMALES = Decimal('0.0001')
PRESUPUESTO_PRINCIPAL = Presupuesto._meta.get_field('nombre').default


def _cuatro_decimales(valor):
    """Solo presentación: 4 decimales, redondeo aritmético y coma decimal."""
    return str(Decimal(valor).quantize(CUATRO_DECIMALES, rounding=ROUND_HALF_UP)).replace('.', ',')


def _sin_decimales(valor):
    """Solo presentación: entero con espacio como separador de miles (5 000)."""
    return f'{int(valor):,}'.replace(',', ' ')


def _ecuacion(recta):
    signo = '−' if recta.b < 0 else '+'
    return f'Y = {_cuatro_decimales(recta.a)} {signo} {_cuatro_decimales(abs(recta.b))}X'


@login_required
def proyeccion(request):
    """Procedimiento de la recta del "Presupuesto principal" de una empresa.

    Sin ?empresa= muestra la lista de empresas. El cálculo lo hacen las
    funciones de calculos; aquí solo se leen los datos y se da formato.
    """
    contexto = {'empresa': None, 'recta': None, 'filas': [], 'error': None}
    id_empresa = request.GET.get('empresa')

    if not id_empresa:
        contexto['empresas'] = Empresa.objects.all()
        return render(request, 'web/proyeccion/recta.html', contexto)

    if not id_empresa.isdigit():
        raise Http404('Empresa no encontrada.')
    empresa = get_object_or_404(Empresa, pk=id_empresa)
    contexto['empresa'] = empresa

    presupuesto = empresa.presupuestos.filter(nombre=PRESUPUESTO_PRINCIPAL).first()
    contexto['presupuesto'] = presupuesto
    if presupuesto is None:
        return render(request, 'web/proyeccion/recta.html', contexto)

    historial = obtener_historial(presupuesto)
    try:
        # calcular_recta asigna X = 1 ... n; antes se comprueba que los
        # periodos guardados sean esos mismos, sin huecos.
        validar_historial(historial['numeros'])
        y = serie_total(historial['lineas'])
        recta = calcular_recta(y)
    except HistorialInvalido as error:
        contexto['error'] = str(error)
        return render(request, 'web/proyeccion/recta.html', contexto)

    contexto.update(
        recta=recta,
        # X² y X·Y de cada fila solo se muestran; las sumatorias salen de calcular_recta.
        filas=[
            {'x': x, 'etiqueta': etiqueta, 'y': valor,
             'y_texto': _sin_decimales(valor),
             'x2_texto': _sin_decimales(x * x), 'xy_texto': _sin_decimales(x * valor)}
            for x, etiqueta, valor in zip(historial['numeros'], historial['etiquetas'], y)
        ],
        sumas={
            'x': _sin_decimales(recta.suma_x),
            'y': _sin_decimales(recta.suma_y),
            'x2': _sin_decimales(recta.suma_x2),
            'xy': _sin_decimales(recta.suma_xy),
        },
        a_texto=_cuatro_decimales(recta.a),
        b_texto=_cuatro_decimales(recta.b),
        ecuacion=_ecuacion(recta),
        interpretacion=interpretar_recta(recta.b),
        a_referencia=(
            _cuatro_decimales(presupuesto.a_referencia)
            if presupuesto.a_referencia is not None else None
        ),
        b_referencia=(
            _cuatro_decimales(presupuesto.b_referencia)
            if presupuesto.b_referencia is not None else None
        ),
    )
    return render(request, 'web/proyeccion/recta.html', contexto)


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
