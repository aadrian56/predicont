from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.shortcuts import get_object_or_404, redirect, render

from core.models import Empresa
from core.servicios import crear_empresa

from .forms import EmpresaForm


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
