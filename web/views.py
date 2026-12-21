from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.exceptions import ValidationError
from django.shortcuts import get_object_or_404, redirect, render

from core.models import Empresa
from core.servicios import (
    crear_empresa,
    guardar_precios,
    lineas_sin_precio,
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
