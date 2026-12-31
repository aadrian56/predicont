import re
from decimal import ROUND_HALF_UP, Decimal
from functools import wraps
from itertools import count, groupby
from math import ceil, cos, floor, pi, sin
from types import SimpleNamespace

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.contrib.auth.views import PasswordChangeView
from django.core.exceptions import ValidationError
from django.db.models import Max, Prefetch, Q
from django.http import Http404, HttpResponse, HttpResponseRedirect
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse, reverse_lazy
from django.utils import timezone
from django.utils.http import url_has_allowed_host_and_scheme
from django.utils.text import slugify
from django.views.decorators.cache import never_cache
from django.views.decorators.debug import sensitive_post_parameters, sensitive_variables
from django.views.decorators.http import require_POST, require_safe

from calculos.servicios import (
    AVISO_INCERTIDUMBRE,
    MESES,
    MINIMO_PERIODOS,
    R2_MINIMO_ALTA,
    R2_MINIMO_MEDIA,
    HistorialInvalido,
    HorizonteInvalido,
    ParticipacionInvalida,
    calcular_r2,
    calcular_recta,
    indicadores,
    interpretar_recta,
    proyectar,
    proyeccion_valida,
    redondear_unidades,
    serie_total,
    ultima_con_ventas,
    validar_historial,
    validar_participacion_manual,
    valores_tendencia,
)
from core.models import (
    Categoria,
    DescuentoLinea,
    DetalleProyeccion,
    PrecioLinea,
    Presupuesto,
    Proyeccion,
    Rol,
    TipoPeriodo,
    UsuarioEmpresa,
)
from core.servicios import (
    PRESUPUESTO_PRINCIPAL,
    CifrasDemasiadoGrandes,
    GerenteExistente,
    agregar_periodo,
    aviso_historial,
    aviso_resumen,
    cambiar_modo_participacion,
    categorias_con_datos_como_linea,
    categorias_por_empresa,
    confiabilidad_guardada,
    crear_categoria,
    crear_empresa,
    crear_gerente,
    crear_producto,
    cuatro_decimales,
    editar_periodo,
    eliminar_ultimo_periodo,
    empresas_visibles,
    gerentes_visibles,
    guardar_descuentos,
    guardar_disponibilidad,
    guardar_empresas_gerente,
    guardar_participacion_manual,
    guardar_porcentaje_contado,
    guardar_precios,
    guardar_proyeccion,
    guardar_valores_referencia,
    historial_por_empresa,
    lineas_sin_precio,
    lineas_venta,
    marcar_clave_temporal,
    motivo_sin_reparto,
    numeros_panel,
    obtener_descuentos,
    obtener_disponibilidad,
    obtener_distribucion,
    obtener_grafico,
    obtener_historial,
    obtener_participacion,
    obtener_precios,
    obtener_proyeccion_referencia,
    periodo_anterior,
    periodos_con_ventas,
    precios_faltantes,
    precios_por_empresa,
    presupuesto_principal,
    proyeccion_vigente,
    resumen_historial,
    resumen_presupuesto,
    rol_usuario,
    sugerir_etiqueta,
    tarjetas_empresas,
    texto_ecuacion,
    texto_r2,
    tiene_clave_temporal,
    unidades_de_periodo,
)

from .forms import (
    CambiarClaveForm,
    CategoriaForm,
    ContadoForm,
    DescuentosForm,
    DisponibilidadForm,
    EmpresaForm,
    EmpresasGerenteForm,
    GerenteForm,
    HorizonteForm,
    ParticipacionForm,
    PeriodoHistoricoForm,
    PreciosForm,
    ProductoForm,
    ReferenciaForm,
    escribir_porcentaje,
)
from .reporte import generar_reporte


# HU-01 (TI-01.5): las pantallas de empresas son solo del contador y del superadministrador.

MENSAJE_SOLO_CONTADOR = 'Tu usuario no tiene acceso a esa pantalla. El gerente consulta sus empresas desde la app.'
MENSAJE_SIN_ROL = 'Tu usuario todavía no tiene un rol. Pide al superadministrador que te lo asigne.'
MENSAJE_CLAVE_TEMPORAL = 'Tu contraseña es temporal: cámbiala para poder usar el sistema.'


def _pedir_cambio_de_clave(request):
    """Mientras la contraseña sea temporal, solo se abre "Cambiar contraseña" (TI-01.6)."""
    messages.warning(request, MENSAJE_CLAVE_TEMPORAL)
    return redirect('cambiar_clave')


# Empresa fijada (F-A18, TI-00.6): la que abren las opciones del menú. En la sesión va solo su id.
CLAVE_EMPRESA_FIJADA = 'empresa_fijada'


def _cargar_empresa_fijada(request):
    """Deja en request.empresa_fijada la empresa fijada, o None; la leen el menú y las vistas.

    Se comprueba en cada página: si el usuario ya no la ve, se suelta sin dar error.
    Nunca decide qué se muestra ni qué se guarda: eso lo decide la dirección.
    """
    request.empresa_fijada = None
    pk = request.session.get(CLAVE_EMPRESA_FIJADA)
    if pk is None:
        return
    if rol_usuario(request.user) in (Rol.CONTADOR, Rol.SUPERADMIN):
        request.empresa_fijada = empresas_visibles(request.user).filter(pk=pk).first()
    if request.empresa_fijada is None:
        del request.session[CLAVE_EMPRESA_FIJADA]


def _abrir_empresa(nombre, empresa):
    """Redirige a la pantalla `nombre` con la empresa en la dirección (?empresa=<id>)."""
    return redirect(f'{reverse(nombre)}?empresa={empresa.pk}')


def acceso_contador(vista):
    """Exige sesión y rol CONTADOR o SUPERADMIN; a los demás los manda a inicio.

    El filtro por empresa lo hace cada vista con empresas_visibles. También
    carga la empresa fijada (F-A18).
    """
    @login_required
    @wraps(vista)
    def envoltura(request, *args, **kwargs):
        if tiene_clave_temporal(request.user):
            return _pedir_cambio_de_clave(request)
        rol = rol_usuario(request.user)
        if rol in (Rol.CONTADOR, Rol.SUPERADMIN):
            _cargar_empresa_fijada(request)
            return vista(request, *args, **kwargs)
        messages.error(request, MENSAJE_SIN_ROL if rol is None else MENSAJE_SOLO_CONTADOR)
        return redirect('inicio')

    return envoltura


# Inicio y tarjetas de "Empresas" (F-A15, TI-00.6).

# Medidas del dibujo de barras de una tarjeta, en píxeles.
BARRAS_ALTO = 56
BARRA_ANCHO = 18
BARRA_PASO = 22  # La barra y su separación.

ULTIMAS_EMPRESAS = 3


def _datos_barras(barras):
    """Las barras de una tarjeta listas para dibujar; None si la empresa no tiene historial.

    La más alta ocupa casi todo el alto y las demás van en proporción, desde 0.
    El dibujo mide lo que ocupan las barras; si no entra en la tarjeta, los
    estilos lo estrechan. Hay un solo trazo por color, para que una lista larga
    de empresas no pese de más.
    """
    if not barras:
        return None
    mayor = max(barra['unidades'] or 0 for barra in barras) or 1
    trazos = {False: [], True: []}
    for posicion, barra in enumerate(barras):
        if barra['unidades'] is None:
            continue  # Un periodo eliminado después de proyectar: queda su lugar vacío.
        alto = Decimal(BARRAS_ALTO - 2) * barra['unidades'] / mayor
        # Sube por la izquierda, redondea las dos esquinas de arriba y baja por la derecha.
        # El medio píxel es la mitad del borde: con 0 unidades no asoma nada.
        trazos[barra['proyectado']].append(
            f'M{posicion * BARRA_PASO}.5 {BARRAS_ALTO + 1}V{BARRAS_ALTO - alto + Decimal('3.5'):.1f}'
            f'q0-3 3-3h{BARRA_ANCHO - 7}q3 0 3 3V{BARRAS_ALTO + 1}'
        )
    return {
        'ancho': BARRA_PASO * len(barras) - (BARRA_PASO - BARRA_ANCHO),
        'alto': BARRAS_ALTO,
        'vendido': ''.join(trazos[False]),
        'proyectado': ''.join(trazos[True]),
        'periodos_vendidos': len(trazos[False]),
        'periodos_proyectados': len(trazos[True]),
    }


def _datos_tarjetas(empresas):
    """tarjetas_empresas con las barras y el último periodo listos para la plantilla."""
    tarjetas = tarjetas_empresas(empresas)
    for tarjeta in tarjetas:
        tarjeta['barras'] = _datos_barras(tarjeta['barras'])
        if tarjeta['ultimo'] is not None:
            tarjeta['ultimo'] = _sin_decimales(tarjeta['ultimo'])
    return tarjetas


@login_required
def inicio(request):
    if tiene_clave_temporal(request.user):
        return _pedir_cambio_de_clave(request)
    _cargar_empresa_fijada(request)
    rol = rol_usuario(request.user)
    if rol not in (Rol.CONTADOR, Rol.SUPERADMIN):
        return render(request, 'web/inicio.html')
    ultimas = empresas_visibles(request.user).order_by('-creado_en', '-id')[:ULTIMAS_EMPRESAS]
    return render(request, 'web/inicio.html', {
        'numeros': numeros_panel(request.user),
        'tarjetas': _datos_tarjetas(ultimas),
        'es_superadmin': rol == Rol.SUPERADMIN,
    })


class CambiarClaveView(PasswordChangeView):
    """Vista de Django para cambiar la propia contraseña; al cambiarla deja de ser temporal."""

    form_class = CambiarClaveForm
    template_name = 'web/cambiar_clave.html'
    success_url = reverse_lazy('inicio')

    def dispatch(self, request, *args, **kwargs):
        _cargar_empresa_fijada(request)  # Para el menú.
        return super().dispatch(request, *args, **kwargs)

    def form_valid(self, form):
        respuesta = super().form_valid(form)
        marcar_clave_temporal(self.request.user, False)
        messages.success(self.request, 'Contraseña cambiada.')
        return respuesta


# HU-01 (TI-01.6) y F-A16 (TI-00.6): el contador crea gerentes y elige qué empresas suyas ven.


@acceso_contador
def gerente_lista(request):
    mis_empresas = empresas_visibles(request.user)
    # Solo se muestran las empresas del usuario conectado, no las demás del gerente (CP-25).
    asignaciones = (
        UsuarioEmpresa.objects.filter(empresa__in=mis_empresas)
        .select_related('empresa').order_by('empresa__nombre')
    )
    gerentes = gerentes_visibles(request.user).order_by('username').prefetch_related(
        Prefetch('empresas_asignadas', queryset=asignaciones, to_attr='asignaciones_visibles')
    )
    return render(request, 'web/gerentes/lista.html', {
        'gerentes': gerentes,
        'total_empresas': mis_empresas.count(),
        'es_superadmin': rol_usuario(request.user) == Rol.SUPERADMIN,
    })


@never_cache  # La página muestra la contraseña temporal: no queda en el navegador.
@acceso_contador
@sensitive_post_parameters('clave')  # Ni en el informe de un error 500.
@sensitive_variables()
def gerente_crear(request):
    mis_empresas = empresas_visibles(request.user).order_by('nombre')
    form = GerenteForm(mis_empresas, request.POST or None)
    if request.method == 'POST' and form.is_valid():
        datos = form.cleaned_data
        # La confirmación vale solo para el usuario del que se avisó.
        confirmado = request.POST.get('confirmar', '').lower() == datos['usuario'].lower()
        try:
            gerente, creado = crear_gerente(
                request.user, datos['usuario'], datos['clave'], datos['empresas'], confirmado=confirmado
            )
        except GerenteExistente:
            pass  # La página avisa, con form.gerente_existente, y conserva lo marcado.
        except ValidationError as error:
            form.add_error(None, error)
        else:
            messages.success(
                request,
                'Gerente creado.' if creado else f'Se guardaron las empresas de {gerente.username}.',
            )
            return redirect('gerente_lista')
    return render(request, 'web/gerentes/nuevo.html', {
        'form': form, 'hay_empresas': mis_empresas.exists(),
    })


@acceso_contador
def gerente_editar(request, usuario_pk):
    gerente = get_object_or_404(gerentes_visibles(request.user), pk=usuario_pk)
    mis_empresas = empresas_visibles(request.user).order_by('nombre')
    form = EmpresasGerenteForm(mis_empresas, gerente, request.POST if request.method == 'POST' else None)
    avisar = False
    if request.method == 'POST' and form.is_valid():
        empresas = form.cleaned_data['empresas']
        # Sin JavaScript, el aviso de quedarse sin empresas sale aquí, antes de guardar.
        avisar = not empresas and 'confirmar_sin_empresas' not in request.POST
        if not avisar:
            try:
                guardar_empresas_gerente(request.user, gerente, empresas)
            except ValidationError as error:
                form.add_error(None, error)
            else:
                messages.success(request, f'Se guardaron las empresas de {gerente.username}.')
                return redirect('gerente_lista')
    return render(request, 'web/gerentes/editar.html', {
        'form': form, 'gerente': gerente, 'avisar_sin_empresas': avisar,
    })


@acceso_contador
def empresa_lista(request):
    tarjetas = _datos_tarjetas(empresas_visibles(request.user).order_by('nombre'))
    # La fijada va primera; las demás siguen por nombre.
    tarjetas.sort(key=lambda tarjeta: tarjeta['empresa'] != request.empresa_fijada)
    con_proyeccion = sum(tarjeta['con_proyeccion'] for tarjeta in tarjetas)
    return render(request, 'web/empresas/lista.html', {
        'tarjetas': tarjetas,
        'con_proyeccion': con_proyeccion,
        'sin_proyeccion': len(tarjetas) - con_proyeccion,
        'es_superadmin': rol_usuario(request.user) == Rol.SUPERADMIN,
    })


@acceso_contador
def empresa_crear(request):
    if request.method == 'POST':
        form = EmpresaForm(request.POST)
        if form.is_valid():
            # El servicio crea tambien el "Presupuesto principal".
            crear_empresa(**form.cleaned_data, usuario=request.user)
            messages.success(request, 'Empresa registrada.')
            return redirect('empresa_lista')
    else:
        form = EmpresaForm()
    return render(request, 'web/empresas/formulario.html', {'form': form, 'empresa': None})


@acceso_contador
def empresa_editar(request, pk):
    empresa = get_object_or_404(empresas_visibles(request.user), pk=pk)
    if request.method == 'POST':
        form = EmpresaForm(request.POST, instance=empresa)
        if form.is_valid():
            form.save()
            messages.success(request, 'Empresa actualizada.')
            return redirect('empresa_lista')
    else:
        form = EmpresaForm(instance=empresa)
    return render(request, 'web/empresas/formulario.html', {'form': form, 'empresa': empresa})


@acceso_contador
@require_POST
def empresa_fijar(request, pk):
    empresa = get_object_or_404(empresas_visibles(request.user), pk=pk)
    request.session[CLAVE_EMPRESA_FIJADA] = empresa.pk
    # "Fijar esta" envía la página en la que estaba; solo se acepta una de este sitio.
    volver = request.POST.get('volver', '')
    if url_has_allowed_host_and_scheme(
        volver, allowed_hosts={request.get_host()}, require_https=request.is_secure()
    ):
        return HttpResponseRedirect(volver)
    return redirect('empresa_lista')


@acceso_contador
@require_POST
def empresa_soltar(request, pk):
    empresa = get_object_or_404(empresas_visibles(request.user), pk=pk)
    # Una página vieja puede pedir soltar una empresa que ya no es la fijada.
    if empresa == request.empresa_fijada:
        del request.session[CLAVE_EMPRESA_FIJADA]
    return redirect('empresa_lista')


# Pantalla de la recta (HU-08, TI-08.3).


def _sin_decimales(valor):
    """Solo presentación: entero con espacio como separador de miles (5 000)."""
    return f'{int(valor):,}'.replace(',', ' ')


# R² y confiabilidad (HU-11, TI-11.2): los usan "Cómo se calculó" y "Resumen".


def _suma_de_cuadrados(valor):
    """Solo presentación: 4 decimales, espacio de miles y coma decimal (12 345,6789)."""
    entero, decimales = cuatro_decimales(valor).split(',')
    return f'{_sin_decimales(entero)},{decimales}'


def _datos_confiabilidad(r2, nivel):
    """Lo que muestran "Resumen" y las dos pestañas de "Proyección": el R² con 4 decimales, el nivel y sus límites.

    r2 es None si no aplica. nivel es None si la proyección se guardó antes de
    HU-11 (confiabilidad_guardada). Los límites son los de calculos.
    """
    return {
        'r2': None if r2 is None else texto_r2(r2),
        'nivel': nivel,
        'nombre': Proyeccion.Confiabilidad(nivel).label if nivel else None,
        'minimo_alta': str(R2_MINIMO_ALTA).replace('.', ','),
        'minimo_media': str(R2_MINIMO_MEDIA).replace('.', ','),
    }


def _sin_cero_negativo(valor):
    """El mismo valor, o 0 si con 4 decimales se vería 0,0000: así nunca sale "−0,0000".

    Al dividir, un 0 puede quedar como −0,00…01 por la precisión de Decimal.
    """
    return Decimal(0) if Decimal(cuatro_decimales(valor).replace(',', '.')) == 0 else valor


def _coeficiente(valor):
    """Solo presentación: a o b con 4 decimales, como en la ecuación, y el signo "−"."""
    return cuatro_decimales(_sin_cero_negativo(valor)).replace('-', '−')


def _ecuacion(recta):
    """texto_ecuacion con el signo "−" y sin ceros negativos. Recibe la recta o la proyección guardada."""
    return texto_ecuacion(SimpleNamespace(
        a=_sin_cero_negativo(recta.a), b=_sin_cero_negativo(recta.b)
    )).replace('-', '−')


def _ejemplo_proyeccion(recta, etiquetas):
    """El primer periodo por proyectar, paso a paso (F-A21).

    El resultado y su redondeo salen de calculos, con la a y la b completas; los 4
    decimales son solo para mostrarlas. Un resultado negativo se muestra tal cual.
    """
    (proyectado,) = proyectar(recta.a, recta.b, recta.n, 1, etiquetas)
    exacto = _sin_cero_negativo(valores_tendencia(recta.a, recta.b, proyectado.numero)[-1])
    b = _sin_cero_negativo(recta.b)
    # El signo va aparte: entre −1 y 0 la parte entera es 0 y no lo lleva.
    signo = '−' if exacto < 0 else ''
    return {
        'periodo': _en_frase(proyectado.etiqueta),
        'x': proyectado.numero,
        'cuenta': (
            f"{_coeficiente(recta.a)} {'−' if b < 0 else '+'} "
            f"{cuatro_decimales(abs(b))} × {proyectado.numero}"
        ),
        'exacto': f'{signo}{_suma_de_cuadrados(abs(exacto))}',
        'unidades': _con_menos(proyectado.unidades),
    }


@acceso_contador
def proyeccion(request):
    """Procedimiento de la recta del "Presupuesto principal" de una empresa.

    Es la pestaña "Cómo se calculó" (F-A21); sin ?empresa= se elige una en
    "Proyección". El cálculo lo hacen las funciones de calculos; aquí solo se
    leen los datos y se da formato.
    """
    id_empresa = request.GET.get('empresa')
    if not id_empresa:
        return redirect('proyeccion_unidades')
    if not id_empresa.isdigit():
        raise Http404('Empresa no encontrada.')
    empresa = get_object_or_404(empresas_visibles(request.user), pk=id_empresa)
    presupuesto = presupuesto_principal(empresa)
    contexto = {
        'empresa': empresa,
        'presupuesto': presupuesto,
        'palabras': PALABRAS_PERIODO[empresa.tipo_periodo],
        'recta': None,
        'filas': [],
        'error': None,
    }
    if presupuesto is None:
        return render(request, 'web/proyeccion/recta.html', contexto)
    contexto['pendiente_recalculo'] = presupuesto.pendiente_recalculo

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

    # Siempre el del historial de hoy; el guardado al proyectar se ve en el resumen.
    resultado_r2 = calcular_r2(y, recta.a, recta.b)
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
        a_texto=_coeficiente(recta.a),
        b_texto=_coeficiente(recta.b),
        ecuacion=_ecuacion(recta),
        ejemplo=_ejemplo_proyeccion(recta, historial['etiquetas']),
        interpretacion=interpretar_recta(_sin_cero_negativo(recta.b)),
        confiabilidad={
            **_datos_confiabilidad(resultado_r2.r2, resultado_r2.confiabilidad),
            'suma_residuos': _suma_de_cuadrados(resultado_r2.suma_residuos),
            'suma_total': _suma_de_cuadrados(resultado_r2.suma_total),
        },
        a_referencia=(
            _coeficiente(presupuesto.a_referencia)
            if presupuesto.a_referencia is not None else None
        ),
        b_referencia=(
            _coeficiente(presupuesto.b_referencia)
            if presupuesto.b_referencia is not None else None
        ),
    )
    return render(request, 'web/proyeccion/recta.html', contexto)


# HU-09, TI-09.2: proyeccion de unidades


def _filas_por_linea_y_periodo(periodos, campo):
    """Filas de una tabla por linea: un valor de `campo` por periodo y el total de la fila.

    Una categoria con productos lleva primero su subtotal. periodos es lo que
    devuelve obtener_distribucion; todos tienen las mismas lineas. La usan la
    tabla de unidades (HU-13) y la de ventas brutas (HU-14).
    """
    filas = []
    subtotal = None
    for lineas in zip(*(periodo['lineas'] for periodo in periodos)):
        valores = [getattr(linea, campo) for linea in lineas]
        categoria, producto = lineas[0].categoria, lineas[0].producto
        if producto is None:
            nombre = categoria.nombre
        else:
            nombre = producto.nombre
            if subtotal is None or subtotal['categoria'] != categoria:
                subtotal = {
                    'categoria': categoria,
                    'nombre': categoria.nombre,
                    'es_producto': False,
                    'valores': [0] * len(valores),
                }
                filas.append(subtotal)
            subtotal['valores'] = [a + b for a, b in zip(subtotal['valores'], valores)]
        filas.append(
            {
                'categoria': categoria,
                'nombre': nombre,
                'es_producto': producto is not None,
                'valores': valores,
            }
        )
    for fila in filas:
        fila['total'] = sum(fila['valores'])
    return filas


def _filas_distribucion(periodos):
    """Filas de la tabla de distribucion: una por linea y sus unidades, ya con formato."""
    filas = _filas_por_linea_y_periodo(periodos, 'unidades')
    for fila in filas:
        fila['unidades'] = [_sin_decimales(valor) for valor in fila.pop('valores')]
        fila['total'] = _sin_decimales(fila['total'])
    return filas


def _monto(valor):
    """Solo presentación: 2 decimales, espacio de miles y coma decimal (12 345,60)."""
    entero, decimales = f'{Decimal(valor):,.2f}'.split('.')
    return f"{entero.replace(',', ' ')},{decimales}"


def _filas_montos(periodos, campo):
    """Filas de una tabla de montos por linea y periodo, ya formateados con _monto.

    La usan las ventas brutas (HU-14) y las pestañas de "Descuentos" (F-A23).
    """
    filas = _filas_por_linea_y_periodo(periodos, campo)
    for fila in filas:
        fila['montos'] = [_monto(valor) for valor in fila.pop('valores')]
        fila['total'] = _monto(fila['total'])
    return filas


def _filas_ventas_brutas(periodos):
    """Filas de la tabla de ventas brutas (HU-14), con los montos ya formateados."""
    return _filas_montos(periodos, 'ventas_brutas')


# Gráfico de tendencia (HU-10, TI-10.2). Las medidas son las del dibujo: la pantalla lo estira.

# Con el angosto, la lista por periodo va al lado; con el ancho, va debajo (F-A21).
GRAFICO_ANGOSTO, GRAFICO_ANCHO, GRAFICO_ALTO = 600, 900, 300
# Con más periodos proyectados, la lista va debajo, en filas cortas, y las tablas se compactan.
PERIODOS_AL_LADO = 6
GRAFICO_ARRIBA, GRAFICO_ABAJO = 44, 52  # Márgenes para los títulos de los ejes y los nombres.
ANCHO_LETRA = Decimal('7.5')  # Aproximado, para la letra de 13 del dibujo.
LETRAS_NOMBRE = 16  # Un nombre más largo se corta en el eje.


def _marcas_eje(valores):
    """Valores redondos del eje de ventas: de 1 en 1, de 2 en 2, de 5 en 5, de 10 en 10...

    Abarcan todos los puntos y no siempre empiezan en 0, para que se note cuánto
    se aleja cada venta de la recta. Si todo es igual, empiezan en 0.
    """
    menor, mayor = min(valores), max(valores)
    if menor == mayor:
        menor, mayor = 0, max(2 * mayor, 1)
    pasos = (veces * 10 ** ceros for ceros in count() for veces in (1, 2, 5))
    paso = next(paso for paso in pasos if mayor - menor <= 5 * paso)
    primera, ultima = floor(Decimal(menor) / paso), ceil(Decimal(mayor) / paso)
    return [paso * numero for numero in range(primera, ultima + 1)]


def _unidades_o_vacio(valor):
    """Solo presentación: las unidades con _sin_decimales, o "—" si no hay (un 0 sí es un dato)."""
    return '—' if valor is None else _sin_decimales(valor)


def _partes_mes(etiqueta):
    """("Septiembre", " 2026") si el nombre es un mes, solo o con su año; None si no lo es."""
    partes = re.fullmatch(r'([A-Za-z]+)( [0-9]{4})?', etiqueta)
    if partes and partes[1].lower() in (*MESES, *(mes[:3] for mes in MESES)):
        return partes[1], partes[2] or ''
    return None


def _abreviar_mes(etiqueta):
    """Para donde falta espacio: "Sep 2026". Un nombre que no es un mes queda igual (F-A21)."""
    partes = _partes_mes(etiqueta)
    return partes[0][:3] + partes[1] if partes else etiqueta


def _datos_grafico(proyeccion):
    """El gráfico de tendencia listo para dibujar: posiciones y textos (HU-10).

    Las posiciones van como texto con punto decimal, porque la plantilla
    escribiría un número con coma y el dibujo no lo entendería.
    """
    puntos = obtener_grafico(proyeccion)
    nombres = [punto['etiqueta'] or '—' for punto in puntos]
    cortos = [
        nombre if len(nombre) <= LETRAS_NOMBRE else f'{nombre[:LETRAS_NOMBRE - 1].rstrip()}…'
        for nombre in map(_abreviar_mes, nombres)
    ]
    marcas = _marcas_eje([
        punto[campo] for punto in puntos for campo in ('real', 'recta', 'proyectado')
        if punto[campo] is not None
    ])

    def ancho(textos):
        return ANCHO_LETRA * max(map(len, textos))

    # El texto más largo decide los márgenes, para que ninguno se salga del dibujo.
    ancho_nombre = ancho(cortos) + 6
    ancho_valor = ancho(
        _sin_decimales(punto['proyectado']) for punto in puntos if punto['proyectado'] is not None
    ) + 6

    def repartir(total):
        """Márgenes y ancho de cada periodo en un dibujo de ese ancho."""
        izquierda, derecha = ancho(map(_sin_decimales, marcas)) + 14, 12
        columna = (total - izquierda - derecha) / len(puntos)
        sobra = (max(ancho_nombre, ancho_valor) - columna) / 2
        izquierda, derecha = max(izquierda, sobra), max(derecha, sobra)
        return izquierda, derecha, (total - izquierda - derecha) / len(puntos)

    # El angosto, solo si se proyectan pocos periodos y entran todos sus números.
    total = GRAFICO_ANGOSTO
    izquierda, derecha, columna = repartir(total)
    if len(puntos) - proyeccion.n > PERIODOS_AL_LADO or ancho_valor > columna:
        total = GRAFICO_ANCHO
        izquierda, derecha, columna = repartir(total)
    cada = ceil(ancho_nombre / columna)  # Cada cuántos periodos se escribe un nombre.

    def x(numero):
        return f"{izquierda + columna * (numero - Decimal('0.5')):.1f}"

    def y(valor):
        alto = Decimal(GRAFICO_ALTO - GRAFICO_ARRIBA - GRAFICO_ABAJO)
        return f'{GRAFICO_ARRIBA + alto * (marcas[-1] - valor) / (marcas[-1] - marcas[0]):.1f}'

    def dibujar(campo):
        return [
            {'x': x(punto['numero']), 'y': y(punto[campo]),
             'nombre': nombre, 'valor': _sin_decimales(punto[campo]),
             # Si los números no entran, se escribe solo el último.
             'con_valor': ancho_valor <= columna or punto is puntos[-1]}
            for punto, nombre in zip(puntos, nombres) if punto[campo] is not None
        ]

    base = GRAFICO_ALTO - GRAFICO_ABAJO
    futuro = izquierda + columna * proyeccion.n
    return {
        'ancho': total,
        'al_lado': total == GRAFICO_ANGOSTO,
        'alto': GRAFICO_ALTO,
        'izquierda': f'{izquierda:.1f}',
        'derecha': f'{total - derecha:.1f}',
        'centro': f'{(total + izquierda - derecha) / 2:.1f}',
        'base': base,
        # El fondo de los periodos proyectados sube un poco más, por el número del último.
        'futuro': {'x': f'{futuro:.1f}', 'y': GRAFICO_ARRIBA - 24,
                   'ancho': f'{total - derecha - futuro:.1f}', 'alto': base - GRAFICO_ARRIBA + 24},
        # La línea más marcada es la de abajo, o la de 0 si la recta baja de 0.
        'marcas': [
            {'y': y(marca), 'texto': _sin_decimales(marca), 'principal': marca == max(marcas[0], 0)}
            for marca in marcas
        ],
        'nombres': [
            {'x': x(punto['numero']), 'texto': corto}
            for punto, corto in zip(puntos, cortos) if (len(puntos) - punto['numero']) % cada == 0
        ],
        'recta': {'x1': x(1), 'y1': y(puntos[0]['recta']),
                  'x2': x(len(puntos)), 'y2': y(puntos[-1]['recta'])},
        'reales': dibujar('real'),
        'proyectados': dibujar('proyectado'),
        'escala': '1' if columna > 14 else '0.6',  # Con muchos periodos, puntos más pequeños.
        # En una pantalla angosta se empieza a ver desde aquí (principal.js).
        'desde': f'{futuro / total:.3f}',
        'filas': [
            {'nombre': nombre, 'x': punto['numero'], 'real': _unidades_o_vacio(punto['real']),
             # En un periodo proyectado, lo que marca la recta es lo proyectado: redondearla
             # otra vez, con la a y la b de 8 decimales, podría dar 1 menos.
             'recta': _sin_decimales(
                 redondear_unidades(punto['recta']) if punto['proyectado'] is None
                 else punto['proyectado']
             ),
             'proyectado': _unidades_o_vacio(punto['proyectado'])}
            for punto, nombre in zip(puntos, nombres)
        ],
    }


def _filas_periodos(valores):
    """La lista por periodo (F-A21), con lo proyectado, esté guardado o no."""
    return [
        {'etiqueta': valor.etiqueta, 'corta': _abreviar_mes(valor.etiqueta),
         'unidades': _con_menos(valor.unidades), 'negativo': valor.unidades < 0}
        for valor in valores
    ]


def _unir_nombres(nombres):
    """"T2", "T2 y T3" o "T2, T3 y T4"."""
    return ' y '.join(filter(None, [', '.join(nombres[:-1]), *nombres[-1:]]))


def _frase_negativos(valores):
    """El aviso de los periodos que dan negativo, en una sola frase (CP-05)."""
    nombres = [_en_frase(valor.etiqueta) for valor in valores if valor.unidades < 0]
    if len(nombres) == 1:
        return f'Sale negativo: {nombres[0]}. No se reemplaza por 0.'
    return f'Salen negativos: {_unir_nombres(nombres)}. No se reemplazan por 0.'


# Comparar con otros valores (HU-34, TI-34.2).


def _con_menos(valor):
    """Solo presentación: unidades con espacio de miles y el signo "−" (−2 350)."""
    return _sin_decimales(valor).replace('-', '−')


def _diferencia(valor):
    """Solo presentación: con su signo, +7 o −7; un 0 va sin signo."""
    return f"{'+' if valor > 0 else ''}{_con_menos(valor)}"


def _hay_referencia(presupuesto):
    """Si hay algo guardado, aunque sea un solo valor (el admin lo permite). Un 0 cuenta."""
    return presupuesto.a_referencia is not None or presupuesto.b_referencia is not None


def _datos_referencia(vigente, form=None):
    """Lo que muestra _referencia.html: lo oficial, el formulario y, si hay valores guardados, la tabla.

    La a y la b oficiales son las de la proyección guardada, no las del historial
    de hoy. form es el que se envió con errores; sin él, sale uno con lo guardado.
    """
    datos = {
        'form': form or ReferenciaForm(vigente.presupuesto),
        'a_oficial': _coeficiente(vigente.a),
        'b_oficial': _coeficiente(vigente.b),
        'hay_guardados': _hay_referencia(vigente.presupuesto),
    }
    referencia = obtener_proyeccion_referencia(vigente)
    if referencia is None:
        return datos
    nombres = [fila['etiqueta'] for fila in referencia['filas'] if fila['referencia'] < 0]
    datos.update(
        filas=[
            {'etiqueta': fila['etiqueta'], 'oficial': _con_menos(fila['oficial']),
             'referencia': _con_menos(fila['referencia']), 'diferencia': _diferencia(fila['diferencia'])}
            for fila in referencia['filas']
        ],
        total_oficial=_con_menos(referencia['total_oficial']),
        total_referencia=_con_menos(referencia['total_referencia']),
        total_diferencia=_diferencia(referencia['total_diferencia']),
        negativos=_unir_nombres(nombres),
    )
    return datos


# El texto que sale una vez en la sección después de guardar. Va en la sesión y no en los
# mensajes de Django, porque esos salen arriba de la pantalla (base.html).
SESION_REFERENCIA = 'referencia_guardada'


def _aviso_referencia(request, empresa):
    """El texto pendiente de mostrar en esta empresa, o None. Al leerlo se borra."""
    pendiente = request.session.get(SESION_REFERENCIA)
    if not pendiente or pendiente['empresa'] != empresa.pk:
        return None
    del request.session[SESION_REFERENCIA]
    return pendiente['texto']


def _guardar_referencia(presupuesto, form):
    """Guarda los dos valores, o los quita. Si algo está mal, deja el error en su casilla y da False.

    Quitar pide que haya algo guardado: si no, falta escribir los dos valores.
    """
    if form.is_valid():
        a, b = form.cleaned_data['a_referencia'], form.cleaned_data['b_referencia']
        if a is None and b is None and not _hay_referencia(presupuesto):
            form.pedir_los_dos()
            return False
        try:
            guardar_valores_referencia(presupuesto, a, b)
            return True
        except ValidationError as error:
            form.add_error(None, error)
    _cursor_en_error(form)
    return False


def _pendiente_corta(b):
    """Solo presentación: b con su signo y 1 decimal (+7,3). Un 0 va sin signo ni decimales.

    Con una b tan pequeña que se vería 0,0 van 4 decimales, para no decir que no cambia.
    """
    if _sin_cero_negativo(b) == 0:
        return '0'
    corta = abs(b).quantize(Decimal('0.1'), rounding=ROUND_HALF_UP)
    if corta:
        entero, decimal = str(corta).split('.')
        texto = f'{_sin_decimales(entero)},{decimal}'
    else:
        texto = cuatro_decimales(abs(b))
    return f"{'−' if b < 0 else '+'}{texto}"


def _tarjetas_resultado(vigente, detalles, confiabilidad):
    """Las tres tarjetas de arriba: total, cambio por periodo y confiabilidad (F-A21).

    Todo sale de la proyección guardada, no del historial de hoy.
    """
    empresa = vigente.presupuesto.empresa
    primero, ultimo = _en_frase(detalles[0].etiqueta), _en_frase(detalles[-1].etiqueta)
    r2 = confiabilidad['r2']
    return [
        {
            'valor': f'{_sin_decimales(sum(d.unidades for d in detalles))} {empresa.unidad_medida}',
            'detalle': f'en total, en {primero}' if len(detalles) == 1
            else f'en total, de {primero} a {ultimo}',
        },
        {
            'valor': f'{_pendiente_corta(vigente.b)} {empresa.unidad_medida}',
            'detalle': f"cada {PALABRAS_PERIODO[empresa.tipo_periodo]['uno']}, en promedio",
        },
        {
            'valor': confiabilidad['nombre'] or 'Sin calcular',
            'detalle': f'confiabilidad (R² = {r2})' if r2 else 'confiabilidad',
        },
    ]


def _datos_vigente(presupuesto, form_referencia=None):
    """Lo que "Proyección de unidades" muestra de la proyección vigente; {} si no hay ninguna.

    Solo lee lo guardado: sirve también cuando no se puede proyectar (HU-31).
    form_referencia es el formulario de comparar que se envió con errores (HU-34).
    """
    vigente = proyeccion_vigente(presupuesto)
    if vigente is None:
        return {}
    periodos = obtener_distribucion(vigente)
    detalles = [periodo['total'] for periodo in periodos]
    confiabilidad = _datos_confiabilidad(vigente.r2, confiabilidad_guardada(vigente))
    grafico = _datos_grafico(vigente)
    datos = {
        'tarjetas': _tarjetas_resultado(vigente, detalles, confiabilidad),
        'confiabilidad': confiabilidad,
        'filas': _filas_periodos(detalles),
        'filas_cortas': not grafico['al_lado'],
        'muchos_periodos': len(detalles) > PERIODOS_AL_LADO,
        'total': _sin_decimales(sum(d.unidades for d in detalles)),
        'vigente': vigente,
        'distribucion': _filas_distribucion(periodos),
        'unidades_periodos': [_sin_decimales(d.unidades) for d in detalles],
        'motivo_sin_reparto': motivo_sin_reparto(vigente),
        'grafico': grafico,
        'referencia': _datos_referencia(vigente, form_referencia),
    }
    # HU-14 (TI-14.2): ventas brutas guardadas; la vista solo las lee.
    faltan = precios_faltantes(vigente)
    calculadas = all(d.ventas_brutas is not None for d in detalles)
    datos['faltan_precios'] = faltan
    datos['brutas_sin_calcular'] = not faltan and not calculadas
    if not faltan and calculadas:
        datos.update(
            ventas_brutas=_filas_ventas_brutas(periodos),
            brutas_periodos=[_monto(d.ventas_brutas) for d in detalles],
            brutas_total=_monto(sum(d.ventas_brutas for d in detalles)),
        )
    return datos


def _elegir_empresa_proyeccion(request):
    """Las tarjetas para elegir la empresa que se va a proyectar (F-A21).

    Los periodos registrados son los del historial de hoy. Los de tarjetas_empresas
    no sirven para contarlos: siguen a la proyección guardada, que puede ser anterior.
    """
    empresas = list(empresas_visibles(request.user).order_by('nombre'))
    tarjetas = _tarjetas_historial(empresas)
    for tarjeta, estado in zip(tarjetas, tarjetas_empresas(empresas)):
        tarjeta['con_proyeccion'] = estado['con_proyeccion']
        tarjeta['faltan'] = _periodos_que_faltan(tarjeta['empresa'], tarjeta['cantidad'])
    return render(request, 'web/proyeccion/empresas.html', {'tarjetas': tarjetas})


@acceso_contador
def proyeccion_unidades(request):
    """Proyecta las unidades de 1 a 12 periodos y guarda la proyeccion si es valida.

    El calculo lo hacen calculos (proyectar) y el guardado core
    (guardar_proyeccion); aqui solo se leen los datos y se da formato.

    La pantalla tiene dos formularios: el del horizonte y el de comparar con
    otros valores (HU-34), que llega con accion=guardar_referencia.

    Sin ?empresa= abre la empresa fijada o muestra las tarjetas para elegir una.
    """
    id_empresa = request.GET.get('empresa')
    if not id_empresa:
        if request.empresa_fijada:
            return _abrir_empresa('proyeccion_unidades', request.empresa_fijada)
        return _elegir_empresa_proyeccion(request)
    if not id_empresa.isdigit():
        raise Http404('Empresa no encontrada.')
    empresa = get_object_or_404(empresas_visibles(request.user), pk=id_empresa)
    presupuesto = presupuesto_principal(empresa)
    url = f"{reverse('proyeccion_unidades')}?empresa={empresa.pk}"
    contexto = {
        'empresa': empresa,
        'presupuesto': presupuesto,
        'palabras': PALABRAS_PERIODO[empresa.tipo_periodo],
        'error': None,
        'filas': [],
        'total': None,
        'negativos': None,
        'aviso_incertidumbre': AVISO_INCERTIDUMBRE,
    }
    if presupuesto is None:
        return render(request, 'web/proyeccion/unidades.html', contexto)
    contexto['pendiente_recalculo'] = presupuesto.pendiente_recalculo

    # HU-34: va antes de validar el historial, porque solo necesita la proyeccion vigente.
    form_referencia = None
    if request.method == 'POST' and request.POST.get('accion') == 'guardar_referencia':
        if proyeccion_vigente(presupuesto) is None:
            messages.warning(request, 'Primero proyecta las unidades para poder comparar.')
            return redirect(url)
        form_referencia = ReferenciaForm(presupuesto, request.POST)
        if _guardar_referencia(presupuesto, form_referencia):
            quitados = form_referencia.cleaned_data['a_referencia'] is None
            request.session[SESION_REFERENCIA] = {
                'empresa': empresa.pk,
                'texto': 'Comparación quitada.' if quitados else 'Comparación actualizada.',
            }
            return redirect(f'{url}#comparar')
    if request.method == 'GET':
        contexto['referencia_guardada'] = _aviso_referencia(request, empresa)

    # La recta se calcula igual que en la vista proyeccion (TI-08.3).
    historial = obtener_historial(presupuesto)
    try:
        validar_historial(historial['numeros'])
        y = serie_total(historial['lineas'])
        recta = calcular_recta(y)
    except HistorialInvalido as error:
        # No se puede proyectar, pero el ultimo resultado se sigue viendo (HU-31).
        contexto.update(_datos_vigente(presupuesto, form_referencia), error=str(error))
        return render(request, 'web/proyeccion/unidades.html', contexto)

    contexto['registradas'] = {
        'cantidad': len(y),
        'desde': _en_frase(historial['etiquetas'][0]),
        'hasta': _en_frase(historial['etiquetas'][-1]),
    }
    if request.method == 'POST' and form_referencia is None:
        form = HorizonteForm(request.POST)
        if form.is_valid():
            horizonte = form.cleaned_data['horizonte']
            presupuesto.horizonte = horizonte
            presupuesto.save(update_fields=['horizonte', 'actualizado_en'])
            try:
                valores = proyectar(recta.a, recta.b, recta.n, horizonte, historial['etiquetas'])
            except HorizonteInvalido as error:
                form.add_error('horizonte', str(error))
            else:
                if proyeccion_valida(valores):
                    resultado_r2 = calcular_r2(y, recta.a, recta.b)
                    try:
                        guardar_proyeccion(presupuesto, recta, resultado_r2, valores, request.user)
                    except CifrasDemasiadoGrandes:
                        # No se guardo nada: se sigue viendo la proyeccion anterior, si hay (F-H4).
                        contexto.update(_datos_vigente(presupuesto), cifras_grandes=True)
                    else:
                        messages.success(request, 'Proyección guardada.')
                        return redirect(url)
                else:
                    # Con negativos no se guarda: se muestran los valores tal cual.
                    contexto.update(
                        filas=_filas_periodos(valores),
                        filas_cortas=len(valores) > PERIODOS_AL_LADO,
                        total=_con_menos(sum(v.unidades for v in valores)),
                        total_negativo=sum(v.unidades for v in valores) < 0,
                        negativos=_frase_negativos(valores),
                        hay_guardada=proyeccion_vigente(presupuesto) is not None,
                    )
        if form.errors:
            # El ultimo resultado se sigue viendo, y la casilla conserva lo que se escribio (F-A21).
            contexto.update(_datos_vigente(presupuesto))
            _cursor_en_error(form)
    else:
        form = HorizonteForm(initial={'horizonte': presupuesto.horizonte})
        contexto.update(_datos_vigente(presupuesto, form_referencia))

    contexto['form'] = form
    return render(request, 'web/proyeccion/unidades.html', contexto)


# HU-05: precios

# Final del mensaje cuando un monto no entra en la base (F-H5). Lo usan precios y participacion.
CIFRAS_GRANDES = (
    'hay cifras demasiado grandes. '
    'Revisa si hay un número mal escrito en el historial o en los precios.'
)


@acceso_contador
def precio_empresas(request):
    if request.empresa_fijada:
        return redirect('precio_lista', empresa_pk=request.empresa_fijada.pk)
    tarjetas = precios_por_empresa(empresas_visibles(request.user).order_by('nombre'))
    for tarjeta in tarjetas:
        tarjeta['faltan'] = tarjeta['lineas'] - tarjeta['con_precio']
    return render(request, 'web/precios/empresas.html', {
        'tarjetas': tarjetas, 'destino': 'precio_lista',
    })


def _cantidad_productos(cantidad):
    """Lo que dice el cuadro de una categoría: sus productos, o que se vende sola (F-A19)."""
    if not cantidad:
        return 'Se vende sola'
    return f"{cantidad} producto{'' if cantidad == 1 else 's'}"


def _cursor_en_error(form, campo_sin_error=None):
    """Con errores, el cursor queda en la primera casilla por corregir: la página baja hasta ahí.

    campo_sin_error es la casilla que lo recibe si el error es de todo el formulario.
    """
    con_error = next((campo for campo in form.fields if campo in form.errors), campo_sin_error)
    if con_error:
        form.fields[con_error].widget.attrs['autofocus'] = True


@acceso_contador
def precio_lista(request, empresa_pk):
    empresa = get_object_or_404(empresas_visibles(request.user), pk=empresa_pk)
    presupuesto = empresa.presupuestos.get(nombre='Presupuesto principal')
    lineas = obtener_precios(presupuesto)
    if request.method == 'POST':
        form = PreciosForm(lineas, request.POST)
        if form.is_valid():
            try:
                guardar_precios(presupuesto, form.precios())
            except ValidationError as error:
                form.add_error(None, error)
            except CifrasDemasiadoGrandes:
                form.add_error(None, f'Los precios no se guardaron: {CIFRAS_GRANDES}')
            else:
                messages.success(request, 'Precios guardados.')
                return redirect('precio_lista', empresa_pk=empresa.pk)
    else:
        form = PreciosForm(lineas)
    _cursor_en_error(form)
    for campo in form:
        # Va en la ayuda de la casilla, y así la lee también un lector de pantalla.
        if campo.value() in (None, ''):
            campo.help_text = 'Falta el precio'
    grupos = form.grupos()
    for grupo in grupos:
        grupo['detalle'] = _cantidad_productos(
            sum(casilla['producto'] is not None for casilla in grupo['casillas'])
        )
    # Se cuenta lo guardado, no lo que se está escribiendo.
    faltan = len(lineas_sin_precio(presupuesto))
    return render(request, 'web/precios/lista.html', {
        'empresa': empresa,
        'form': form,
        'grupos': grupos,
        'total': len(lineas),
        'con_precio': len(lineas) - faltan,
        'faltan': faltan,
        'con_proyeccion': proyeccion_vigente(presupuesto) is not None,
    })


# HU-12: participacion

CIEN = Decimal('100')
DOS_DECIMALES = Decimal('0.01')


def _porcentaje(fraccion):
    """De la fraccion guardada (0,4550) al porcentaje que se muestra (45,50)."""
    return (fraccion * CIEN).quantize(DOS_DECIMALES, rounding=ROUND_HALF_UP)


def _fila_participacion(nombre, dato, ultima, es_producto):
    """Una fila de la tabla y del procedimiento, con las unidades y el porcentaje listos para mostrar."""
    porcentaje = _porcentaje(dato['participacion'])
    return {
        'nombre': nombre,
        'unidades': _sin_decimales(dato['unidades']),
        'unidades_grupo': _sin_decimales(dato['unidades_grupo']),
        # Se decide con el número: en la plantilla, el texto '0' no cuenta como vacío.
        'sin_ventas': not dato['unidades_grupo'],
        'porcentaje': porcentaje,
        # El ancho de la barra va en el CSS, que solo entiende el punto decimal.
        'ancho': str(porcentaje),
        'ultima': ultima,
        'es_producto': es_producto,
    }


def _filas_participacion(resultado):
    """Filas de la tabla y del procedimiento. ultima marca la que recibe el remanente de su grupo (HU-33)."""
    filas = []
    ultima = ultima_con_ventas([dato['unidades'] for dato in resultado])
    for i, dato in enumerate(resultado):
        filas.append(_fila_participacion(dato['categoria'].nombre, dato, i == ultima, False))
        productos = dato['productos']
        ultimo = ultima_con_ventas([producto['unidades'] for producto in productos])
        for j, producto in enumerate(productos):
            filas.append(
                _fila_participacion(producto['producto'].nombre, producto, j == ultimo, True)
            )
    return filas


COLORES_CIRCULO = 10  # Los .circulo-color-n de estilos.css. Desde la línea siguiente se repiten.
RADIO_CIRCULO, RADIO_TEXTO = 100, 68
PARTE_CON_TEXTO = Decimal('0.1')  # En una parte menor no entra su porcentaje.


def _punto_circulo(fraccion, radio):
    """El punto que queda a esa fracción de vuelta, desde arriba y hacia la derecha: 'x y'."""
    angulo = 2 * pi * float(fraccion)
    return f'{radio * sin(angulo):.3f} {-radio * cos(angulo):.3f}'


def _datos_circulo(resultado, categoria):
    """El gráfico circular de la participación, listo para dibujar (HU-16).

    resultado es lo que da obtener_participacion, y categoria, el número que
    viene en la dirección: si es el de una con productos, se ven ellos; si no,
    todas las categorías. El centro del dibujo es el punto 0 0. Las posiciones
    van como texto con punto decimal, por lo mismo que en _datos_grafico.
    """
    abierta = next(
        (dato for dato in resultado if dato['productos'] and str(dato['categoria'].pk) == categoria),
        None,
    )
    if abierta:
        lineas = [(dato['producto'].nombre, dato, None) for dato in abierta['productos']]
    else:
        lineas = [
            (dato['categoria'].nombre, dato, dato['categoria'].pk if dato['productos'] else None)
            for dato in resultado
        ]
    filas, partes, desde = [], [], Decimal('0')
    for i, (nombre, dato, abrir) in enumerate(lineas):
        parte = dato['participacion']
        fila = {
            'nombre': nombre,
            'porcentaje': _porcentaje(parte),
            'color': i % COLORES_CIRCULO + 1,
            'abrir': abrir,  # La categoría que abre su enlace, si tiene productos.
        }
        filas.append(fila)
        if not parte:
            continue  # Un 0 % va en la lista, pero no se puede dibujar.
        hasta = desde + parte
        x, y = _punto_circulo(desde + parte / 2, RADIO_TEXTO).split()
        partes.append({
            **fila,
            # Una porción de vuelta entera empieza y termina en el mismo punto y no se vería:
            # sin trazo, la plantilla dibuja un círculo.
            'trazo': None if parte == 1 else (
                f'M0 0L{_punto_circulo(desde, RADIO_CIRCULO)}'
                f'A{RADIO_CIRCULO} {RADIO_CIRCULO} 0 {int(parte * 2 > 1)} 1 '
                f'{_punto_circulo(hasta, RADIO_CIRCULO)}Z'
            ),
            'con_texto': parte >= PARTE_CON_TEXTO,
            'x': '0' if parte == 1 else x,
            'y': '0' if parte == 1 else y,
        })
        desde = hasta
    return {
        'abierta': abierta['categoria'].nombre if abierta else None,
        'filas': filas,
        'partes': partes,
        'se_puede_abrir': any(fila['abrir'] for fila in filas),
    }


def _nombre_campo(categoria, producto=None):
    """El nombre de la casilla de una linea en ParticipacionForm."""
    return f'porcentaje_{categoria.id}_{producto.id if producto else 0}'


def _iniciales_calculados(resultado):
    """Las casillas con lo calculado. Un grupo sin ventas queda vacio: su 0 % no sale de ninguna venta."""
    iniciales = {}
    for dato in resultado:
        lineas = [(dato['categoria'], None, dato)]
        lineas += [(dato['categoria'], producto['producto'], producto) for producto in dato['productos']]
        for categoria, producto, linea in lineas:
            if linea['unidades_grupo']:
                iniciales[_nombre_campo(categoria, producto)] = _porcentaje(linea['participacion'])
    return iniciales


def _iniciales_guardados(categorias, guardados):
    """Las casillas con los manuales guardados; queda vacia la linea que no tiene el suyo."""
    return {
        _nombre_campo(categoria, producto): _porcentaje(guardados[clave])
        for categoria in categorias
        for producto in [None, *categoria.productos.all()]
        if (clave := (categoria.id, producto.id if producto else None)) in guardados
    }


def _motivo_para_corregir(categorias, guardados):
    """Por que los manuales guardados ya no sirven, o None si sirven (F-A22).

    Pasa al agregar o borrar una categoria o un producto despues de guardarlos.
    Se revisa aqui porque cambiar_modo_participacion solo lo nota si hay una
    proyeccion que repartir. guardados va de (categoria_id, producto_id o None) a la fraccion.
    """
    grupos = [('', [(categoria.nombre, (categoria.id, None)) for categoria in categorias])]
    for categoria in categorias:
        productos = [(p.nombre, (categoria.id, p.id)) for p in categoria.productos.all()]
        if productos:
            grupos.append((f'Productos de «{categoria.nombre}»: ', productos))
    faltan = [
        f'«{nombre}»' for _, lineas in grupos for nombre, clave in lineas if clave not in guardados
    ]
    if faltan:
        return f"Falta el porcentaje de {', '.join(faltan)}."
    for inicio, lineas in grupos:
        try:
            validar_participacion_manual([guardados[clave] for _, clave in lineas])
        except ParticipacionInvalida as error:
            return f'{inicio}{error}'
    return None


def _mensaje_modo(presupuesto, texto):
    """Dice que participacion se usa ahora y, si hay proyeccion vigente, que se repartio."""
    if proyeccion_vigente(presupuesto) is not None:
        texto += ' Se actualizó el reparto.'
    return texto


def _elegir_empresa_participacion(request):
    """Las tarjetas para elegir empresa: que porcentajes usa, o que le falta el historial (F-A22)."""
    empresas = list(empresas_visibles(request.user).order_by('nombre'))
    manuales = set(
        Presupuesto.objects.filter(
            empresa__in=empresas,
            nombre=PRESUPUESTO_PRINCIPAL,
            modo_participacion=Presupuesto.ModoParticipacion.MANUAL,
        ).values_list('empresa_id', flat=True)
    )
    tarjetas = _tarjetas_historial(empresas)
    for tarjeta in tarjetas:
        tarjeta['manual'] = tarjeta['empresa'].pk in manuales
    return render(request, 'web/participacion/empresas.html', {'tarjetas': tarjetas})


@acceso_contador
def participacion(request):
    """Los porcentajes que usa el presupuesto, calculados o manuales (HU-12 y F-A22).

    Con &editar=1 abre el formulario de los manuales; un envio con errores tambien
    vuelve a el. Editar no cambia nada hasta guardar. Con &categoria=<id>, el
    grafico muestra los productos de esa categoria (HU-16).
    """
    empresa_id = request.GET.get('empresa')
    if empresa_id is None:
        if request.empresa_fijada:
            return _abrir_empresa('participacion', request.empresa_fijada)
        return _elegir_empresa_participacion(request)
    if not empresa_id.isdigit():
        raise Http404('Empresa no válida.')
    empresa = get_object_or_404(empresas_visibles(request.user), pk=int(empresa_id))
    presupuesto = empresa.presupuestos.get(nombre='Presupuesto principal')
    categorias = empresa.categorias.prefetch_related('productos')
    url = f"{reverse('participacion')}?empresa={empresa.pk}"
    url_editar = f'{url}&editar=1'
    guardados = {
        (fila.categoria_id, fila.producto_id): fila.porcentaje
        for fila in presupuesto.participaciones_manuales.all()
    }
    form = None

    if request.method == 'POST':
        accion = request.POST.get('accion')
        if accion == 'usar_calculada':
            try:
                cambiar_modo_participacion(presupuesto, Presupuesto.ModoParticipacion.CALCULADA)
            except ParticipacionInvalida as error:
                messages.error(request, f'No se cambió la participación. {error}')
            except CifrasDemasiadoGrandes:
                messages.error(request, f'No se cambió la participación: {CIFRAS_GRANDES}')
            else:
                messages.success(
                    request, _mensaje_modo(presupuesto, 'Ahora usas la participación calculada.')
                )
            return redirect(url)
        if accion == 'usar_manual':
            if not guardados or _motivo_para_corregir(categorias, guardados):
                # No hay con que cambiar: se abre la edicion, que dice el motivo, y el modo sigue igual.
                return redirect(url_editar)
            try:
                cambiar_modo_participacion(presupuesto, Presupuesto.ModoParticipacion.MANUAL)
            except ParticipacionInvalida as error:
                messages.error(request, f'No se cambió la participación. {error}')
                return redirect(url_editar)
            except CifrasDemasiadoGrandes:
                messages.error(request, f'No se cambió la participación: {CIFRAS_GRANDES}')
            else:
                messages.success(
                    request,
                    _mensaje_modo(
                        presupuesto, 'Ahora usas la participación manual que ya habías guardado.'
                    ),
                )
            return redirect(url)
        if accion == 'guardar_manual':
            form = ParticipacionForm(categorias, request.POST)
            if form.is_valid():
                try:
                    guardar_participacion_manual(presupuesto, form.fracciones())
                except ParticipacionInvalida as error:
                    por_corregir = form.campo_por_corregir()
                    form.add_error(None, str(error))
                    _cursor_en_error(form, por_corregir)
                except CifrasDemasiadoGrandes:
                    form.add_error(None, f'La participación no se guardó: {CIFRAS_GRANDES}')
                else:
                    messages.success(
                        request,
                        _mensaje_modo(
                            presupuesto,
                            'Participación manual guardada. Ahora usas la participación manual.',
                        ),
                    )
                    return redirect(url)
            else:
                _cursor_en_error(form)

    manual = presupuesto.modo_participacion == Presupuesto.ModoParticipacion.MANUAL
    motivo = _motivo_para_corregir(categorias, guardados) if manual or guardados else None
    try:
        resultado = obtener_participacion(presupuesto)
        error_lectura = None
    except ParticipacionInvalida as error:
        resultado = []
        error_lectura = str(error)
    contexto = {'empresa': empresa, 'url': url, 'url_editar': url_editar, 'manual': manual, 'motivo': motivo}

    if categorias and (form is not None or request.GET.get('editar') == '1'):
        if form is None:
            form = ParticipacionForm(categorias, initial=(
                _iniciales_guardados(categorias, guardados) if guardados else _iniciales_calculados(resultado)
            ))
        return render(request, 'web/participacion/editar.html', {**contexto, 'form': form})

    contexto.update(
        sin_categorias=not categorias,
        hay_guardados=bool(guardados),
        # Con los manuales incompletos no hay tabla: su suma no seria 100 %.
        filas=[] if manual and motivo else _filas_participacion(resultado),
        grafico=_datos_circulo(resultado, request.GET.get('categoria')),
        error_lectura=error_lectura,
        sin_ventas=not any(dato['unidades'] for dato in resultado),
        total_unidades=_sin_decimales(sum(dato['unidades'] for dato in resultado)),
        total=_porcentaje(sum((dato['participacion'] for dato in resultado), Decimal('0'))),
    )
    return render(request, 'web/participacion/participacion.html', contexto)


# HU-30 (TI-30.1): ventas al contado y a credito


def _vigentes_por_empresa(empresas):
    """De empresa_id a su Proyeccion vigente, con su presupuesto; sin las que no tienen (F-A23)."""
    # Si hubiera mas de una, queda la ultima, como en proyeccion_vigente.
    return {
        proyeccion.presupuesto.empresa_id: proyeccion
        for proyeccion in Proyeccion.objects.filter(
            presupuesto__empresa__in=empresas,
            presupuesto__nombre=PRESUPUESTO_PRINCIPAL,
            vigente=True,
        ).select_related('presupuesto').order_by('fecha_calculo', 'id')
    }


def _elegir_empresa_contado(request):
    """Las tarjetas para elegir empresa: su porcentaje, o si falta proyectar o registrarlo (F-A23)."""
    empresas = list(empresas_visibles(request.user).order_by('nombre'))
    vigentes = _vigentes_por_empresa(empresas)
    tarjetas = _tarjetas_historial(empresas)
    for tarjeta in tarjetas:
        vigente = vigentes.get(tarjeta['empresa'].pk)
        tarjeta['con_proyeccion'] = vigente is not None
        tarjeta['porcentaje'] = vigente and escribir_porcentaje(vigente.presupuesto.porcentaje_contado)
    return render(request, 'web/contado/empresas.html', {'tarjetas': tarjetas})


def _monto_o_vacio(valor):
    """Solo presentación: el monto con _monto, o "—" si está vacío (un 0 sí es un monto)."""
    return '—' if valor is None else _monto(valor)


def _tabla_contado(totales):
    """Filas de la tabla por periodo y su fila del total, ya con formato.

    totales son las filas del total de cada periodo. El total de una columna es
    la suma de los periodos, y queda vacío si falta el monto de alguno.
    """
    campos = ('ventas_netas', 'contado', 'credito')
    filas = [
        {'etiqueta': total.etiqueta, 'montos': [_monto_o_vacio(getattr(total, c)) for c in campos]}
        for total in totales
    ]
    sumas = []
    for campo in campos:
        valores = [getattr(total, campo) for total in totales]
        sumas.append(_monto_o_vacio(None if None in valores else sum(valores)))
    return filas, sumas


def _reparto_contado(porcentaje):
    """Los dos porcentajes ya escritos y el ancho de la barra, con punto decimal; vacio si es 0 (F-A23)."""
    return {
        'contado': escribir_porcentaje(porcentaje),
        'credito': escribir_porcentaje(100 - porcentaje),
        'ancho': f'{porcentaje:.2f}' if porcentaje else '',
        'con_credito': porcentaje < 100,
    }


@acceso_contador
def contado_credito(request):
    """Porcentaje de contado de una empresa y su tabla por periodo.

    Sin ?empresa= muestra las tarjetas para elegir una. La vista solo lee los montos
    que guarda recalcular_presupuesto; no recalcula en un GET. Lo que falta se
    muestra como "—", con un aviso que dice que es.
    """
    id_empresa = request.GET.get('empresa')
    if not id_empresa:
        if request.empresa_fijada:
            return _abrir_empresa('contado_credito', request.empresa_fijada)
        return _elegir_empresa_contado(request)
    if not id_empresa.isdecimal():
        raise Http404('Empresa no encontrada.')
    empresa, presupuesto = _presupuesto_principal(request.user, id_empresa)

    if request.method == 'POST':
        form = ContadoForm(presupuesto.porcentaje_contado, request.POST)
        if form.is_valid():
            porcentaje = form.cleaned_data['porcentaje']
            guardar_porcentaje_contado(presupuesto, porcentaje)
            if porcentaje is None:
                messages.success(request, 'Porcentaje de contado quitado.')
            else:
                messages.success(request, 'Porcentaje de contado guardado.')
            return redirect(f"{reverse('contado_credito')}?empresa={empresa.pk}")
        _cursor_en_error(form)
    else:
        form = ContadoForm(presupuesto.porcentaje_contado)

    vigente = proyeccion_vigente(presupuesto)
    # Un 0 % es un dato: solo falta si esta vacio.
    falta_porcentaje = presupuesto.porcentaje_contado is None
    contexto = {
        'empresa': empresa,
        'form': form,
        'vigente': vigente,
        'palabras': PALABRAS_PERIODO[empresa.tipo_periodo],
        'pendiente_recalculo': presupuesto.pendiente_recalculo,
        'falta_porcentaje': falta_porcentaje,
        'falta_algo': vigente is None or falta_porcentaje,
    }
    if vigente is not None:
        totales = [periodo['total'] for periodo in obtener_distribucion(vigente)]
        faltan = precios_faltantes(vigente)
        motivo = motivo_sin_reparto(vigente)
        # No falta ningun dato, pero la proyeccion se guardo sin alguno de sus montos.
        sin_actualizar = not faltan and not motivo and any(
            total.ventas_netas is None or (total.contado is None and not falta_porcentaje)
            for total in totales
        )
        filas, sumas = _tabla_contado(totales)
        falta_algo = bool(faltan or motivo or sin_actualizar or falta_porcentaje)
        contexto.update(
            filas=filas,
            sumas=sumas,
            hay_netas=all(total.ventas_netas is not None for total in totales),
            reparto=None if falta_algo else _reparto_contado(presupuesto.porcentaje_contado),
            faltan_precios=faltan,
            motivo_sin_reparto=motivo,
            sin_actualizar=sin_actualizar,
            falta_algo=falta_algo,
        )
    return render(request, 'web/contado/contado_credito.html', contexto)


# HU-29 (TI-29.2): descuentos por linea y periodo, y ventas netas. Diseño de F-A23.


def _empresas_con_descuentos(vigentes):
    """Las empresas con algun descuento que se usa en su proyeccion vigente (F-A23).

    vigentes va de empresa_id a su Proyeccion. No cuentan los descuentos
    guardados de periodos, categorias o productos que esa proyeccion no tiene.
    Sin reparto no hay lineas que comparar: cuentan los de sus periodos.
    """
    lineas, periodos = {}, set()
    for proyeccion_id, numero, categoria_id, producto_id in DetalleProyeccion.objects.filter(
        proyeccion__in=vigentes.values()
    ).values_list('proyeccion_id', 'numero_periodo', 'categoria_id', 'producto_id'):
        if categoria_id is None:
            periodos.add((proyeccion_id, numero))
        else:
            lineas.setdefault(proyeccion_id, set()).add((numero, categoria_id, producto_id))

    empresas = set()
    for empresa_id, numero, *linea in DescuentoLinea.objects.filter(
        presupuesto__in=[proyeccion.presupuesto_id for proyeccion in vigentes.values()],
        porcentaje__gt=0,
    ).values_list('presupuesto__empresa_id', 'numero_periodo', 'categoria_id', 'producto_id'):
        proyeccion_id = vigentes[empresa_id].pk
        if proyeccion_id in lineas:
            if (numero, *linea) in lineas[proyeccion_id]:
                empresas.add(empresa_id)
        elif (proyeccion_id, numero) in periodos:
            empresas.add(empresa_id)
    return empresas


def _elegir_empresa_descuentos(request):
    """Las tarjetas para elegir empresa: si tiene descuentos o si falta proyectar (F-A23)."""
    empresas = list(empresas_visibles(request.user).order_by('nombre'))
    vigentes = _vigentes_por_empresa(empresas)
    con_descuentos = _empresas_con_descuentos(vigentes)
    tarjetas = _tarjetas_historial(empresas)
    for tarjeta in tarjetas:
        tarjeta['con_proyeccion'] = tarjeta['empresa'].pk in vigentes
        tarjeta['con_descuentos'] = tarjeta['empresa'].pk in con_descuentos
    return render(request, 'web/descuentos/empresas.html', {'tarjetas': tarjetas})


def _lineas_por_proyectar(lineas, periodos):
    """Los nombres de las lineas que no estan en la proyeccion guardada (F-A23).

    Se agregaron despues de proyectar. Sin reparto la proyeccion no tiene
    ninguna linea, y eso ya lo dice otro aviso.
    """
    proyectadas = {(linea.categoria_id, linea.producto_id) for linea in periodos[0]['lineas']}
    if not proyectadas:
        return []
    return [
        linea['nombre'] for linea in lineas
        if (linea['categoria'].id, linea['producto'].id if linea['producto'] else None) not in proyectadas
    ]


# Los montos de "Descuentos": valor de ?monto=, campo de DetalleProyeccion y nombre (F-A23).
MONTOS_DESCUENTOS = (
    ('brutas', 'ventas_brutas', 'Ventas brutas'),
    ('descuento', 'descuento', 'Descuento'),
    ('netas', 'ventas_netas', 'Ventas netas'),
)


def _agrupar_por_categoria(filas):
    """Las filas de _filas_montos, en un grupo por categoria: sus productos y su total (F-A23).

    Una categoria sin productos queda como un grupo de una sola fila.
    """
    grupos = []
    for fila in filas:
        if fila['es_producto']:
            grupos[-1]['productos'].append(fila)
        else:
            grupos.append({**fila, 'productos': []})
    return grupos


def _detalle_descuentos(periodos, elegido):
    """Pestaña "Detalle": los tres montos por linea, en el periodo elegido o en todos juntos."""
    usados = [elegido] if elegido else periodos
    # Las tres tablas tienen las mismas filas: de cada una se toma el total de la fila.
    tablas = [_filas_montos(usados, campo) for _, campo, _ in MONTOS_DESCUENTOS]
    return {
        'elegido': elegido and {**elegido, 'en_frase': _en_frase(elegido['etiqueta'])},
        'columnas': [{'etiqueta': nombre, 'corta': nombre} for _, _, nombre in MONTOS_DESCUENTOS],
        'grupos': _agrupar_por_categoria(
            {**filas[0], 'montos': [fila['total'] for fila in filas]} for filas in zip(*tablas)
        ),
        'totales': [
            _monto(sum(getattr(periodo['total'], campo) for periodo in usados))
            for _, campo, _ in MONTOS_DESCUENTOS
        ],
    }


def _comparar_descuentos(periodos, monto, url):
    """Pestaña "Comparar": un solo monto por linea, con los periodos en columnas y el total."""
    campo, elegido = next(
        ((campo, nombre) for clave, campo, nombre in MONTOS_DESCUENTOS if clave == monto),
        ('descuento', 'Descuento'),
    )
    valores = [getattr(periodo['total'], campo) for periodo in periodos]
    return {
        'monto_elegido': elegido,
        'opciones_monto': [
            {'nombre': nombre, 'url': f'{url}&vista=comparar&monto={clave}'}
            for clave, _, nombre in MONTOS_DESCUENTOS
        ],
        'columnas': [*periodos, {'etiqueta': 'Total', 'corta': 'Total'}],
        'grupos': _agrupar_por_categoria(
            {**fila, 'montos': [*fila['montos'], fila['total']]} for fila in _filas_montos(periodos, campo)
        ),
        'totales': [_monto(valor) for valor in (*valores, sum(valores))],
    }


@acceso_contador
def descuentos(request):
    """Descuentos de una empresa por linea y periodo proyectado, y sus ventas netas.

    Sin ?empresa= muestra las tarjetas para elegir una. Los periodos son los de la
    proyeccion vigente: sin ella no hay formulario. La vista solo lee los
    montos que guarda recalcular_presupuesto; no recalcula en un GET.

    Con montos, ?vista=detalle (&periodo=) y ?vista=comparar (&monto=) abren las
    otras pestañas (F-A23). Un valor desconocido abre lo normal.
    """
    id_empresa = request.GET.get('empresa')
    if not id_empresa:
        if request.empresa_fijada:
            return _abrir_empresa('descuentos', request.empresa_fijada)
        return _elegir_empresa_descuentos(request)
    if not id_empresa.isdecimal():
        raise Http404('Empresa no encontrada.')
    empresa, presupuesto = _presupuesto_principal(request.user, id_empresa)

    vigente = proyeccion_vigente(presupuesto)
    url = f"{reverse('descuentos')}?empresa={empresa.pk}"
    contexto = {
        'empresa': empresa,
        'vigente': vigente,
        'url': url,
        'palabras': PALABRAS_PERIODO[empresa.tipo_periodo],
    }
    if vigente is None:
        return render(request, 'web/descuentos/descuentos.html', contexto)

    periodos = obtener_distribucion(vigente)
    for periodo in periodos:
        periodo['corta'] = _abreviar_mes(periodo['etiqueta'])
    lineas = lineas_venta(empresa)
    guardados = obtener_descuentos(presupuesto)
    if request.method == 'POST':
        form = DescuentosForm(lineas, periodos, guardados, request.POST)
        if form.is_valid():
            try:
                # Se llama aunque no cambie nada: tambien recalcula los montos de una proyeccion antigua.
                guardar_descuentos(presupuesto, form.cambios())
            except ValidationError as error:
                form.add_error(None, error)
            else:
                messages.success(request, 'Descuentos guardados.')
                return redirect(url)
        else:
            _cursor_en_error(form)
    else:
        form = DescuentosForm(lineas, periodos, guardados)

    totales = [periodo['total'] for periodo in periodos]
    faltan = precios_faltantes(vigente)
    motivo = motivo_sin_reparto(vigente)
    calculadas = all(total.ventas_netas is not None for total in totales)
    lineas_nuevas = _lineas_por_proyectar(lineas, periodos)
    contexto.update(
        form=form,
        periodos=periodos,
        lineas_nuevas=lineas_nuevas,
        # Lo agregado en el admin no deja la marca, pero tampoco entra en los montos.
        pendiente_recalculo=presupuesto.pendiente_recalculo or bool(lineas_nuevas),
        faltan_precios=faltan,
        motivo_sin_reparto=motivo,
        netas_sin_calcular=not faltan and not motivo and not calculadas,
    )
    if not faltan and not motivo and calculadas:
        contexto.update(
            resumen=[
                {
                    'etiqueta': total.etiqueta,
                    'brutas': _monto(total.ventas_brutas),
                    'descuento': _monto(total.descuento),
                    'netas': _monto(total.ventas_netas),
                }
                for total in totales
            ],
            resumen_total={
                'brutas': _monto(sum(total.ventas_brutas for total in totales)),
                'descuento': _monto(sum(total.descuento for total in totales)),
                'netas': _monto(sum(total.ventas_netas for total in totales)),
            },
        )
        # Con errores al guardar se queda en la primera pestaña.
        vista = request.GET.get('vista') if request.method == 'GET' else None
        if vista == 'detalle':
            elegido = periodos[0] if len(periodos) == 1 else next(
                (periodo for periodo in periodos if str(periodo['numero']) == request.GET.get('periodo')), None
            )
            contexto.update(vista=vista, **_detalle_descuentos(periodos, elegido))
        elif vista == 'comparar' and len(periodos) > 1:
            contexto.update(vista=vista, **_comparar_descuentos(periodos, request.GET.get('monto'), url))
    return render(request, 'web/descuentos/descuentos.html', contexto)


# HU-28 (TI-28.2): disponibilidad por periodo proyectado.


def _texto_faltan(unidades):
    """Solo presentación: "faltan 2 500" o "falta 1"; vacío si alcanza (0) o no hay dato (None)."""
    if not unidades:
        return ''
    return f"{'falta' if unidades == 1 else 'faltan'} {_sin_decimales(unidades)}"


def _faltantes(periodos):
    """Los periodos en los que falta, para la alerta de "Disponibilidad" y de "Resumen"."""
    return [
        {
            'etiqueta': periodo['etiqueta'],
            'falta': _texto_faltan(periodo['total'].faltante_disponibilidad),
        }
        for periodo in periodos
        if periodo['total'].faltante_disponibilidad
    ]


def _elegir_empresa_disponibilidad(request):
    """Las tarjetas para elegir empresa: si alcanza, si no, o si falta proyectar o registrar (F-A24).

    Dice "Alcanza" solo si todos los periodos proyectados tienen su dato.
    """
    empresas = list(empresas_visibles(request.user).order_by('nombre'))
    vigentes = _vigentes_por_empresa(empresas)
    faltantes = {}
    for proyeccion_id, faltante in DetalleProyeccion.objects.filter(
        proyeccion__in=vigentes.values(), categoria__isnull=True
    ).values_list('proyeccion_id', 'faltante_disponibilidad'):
        faltantes.setdefault(proyeccion_id, []).append(faltante)
    tarjetas = _tarjetas_historial(empresas)
    for tarjeta in tarjetas:
        vigente = vigentes.get(tarjeta['empresa'].pk)
        valores = faltantes.get(vigente.pk, []) if vigente else []
        tarjeta['con_proyeccion'] = vigente is not None
        tarjeta['no_alcanza'] = any(valores)
        tarjeta['falta_registrar'] = None in valores
    return render(request, 'web/disponibilidad/empresas.html', {'tarjetas': tarjetas})


def _barra_disponibilidad(total):
    """La parte cubierta de lo proyectado, en porcentaje y con punto decimal; None sin dato (F-A24).

    total es la fila del total de un periodo. Lo que falta ocupa el resto de la barra.
    """
    falta = total.faltante_disponibilidad
    if falta is None:
        return None
    cubierto = 100 - Decimal(100) * falta / total.unidades if falta else Decimal(100)
    return {'cubierto': f'{cubierto:.2f}' if cubierto else '', 'falta': falta > 0}


@acceso_contador
def disponibilidad(request):
    """Unidades que puede ofrecer la empresa en cada periodo proyectado.

    Sin ?empresa= muestra las tarjetas para elegir una. Los periodos son los de la
    proyección vigente: sin ella no hay formulario. Lo que falta ya está en
    faltante_disponibilidad, que actualiza guardar_disponibilidad: aquí solo
    se lee.
    """
    id_empresa = request.GET.get('empresa')
    if not id_empresa:
        if request.empresa_fijada:
            return _abrir_empresa('disponibilidad', request.empresa_fijada)
        return _elegir_empresa_disponibilidad(request)
    if not id_empresa.isdecimal():
        raise Http404('Empresa no encontrada.')
    empresa, presupuesto = _presupuesto_principal(request.user, id_empresa)

    vigente = proyeccion_vigente(presupuesto)
    contexto = {
        'empresa': empresa,
        'vigente': vigente,
        'palabras': PALABRAS_PERIODO[empresa.tipo_periodo],
        'pendiente_recalculo': presupuesto.pendiente_recalculo,
    }
    if vigente is None:
        return render(request, 'web/disponibilidad/disponibilidad.html', contexto)

    periodos = obtener_distribucion(vigente)
    guardada = obtener_disponibilidad(presupuesto)
    if request.method == 'POST':
        form = DisponibilidadForm(periodos, guardada, request.POST)
        if form.is_valid():
            guardar_disponibilidad(presupuesto, form.disponibilidad())
            messages.success(request, 'Disponibilidad guardada.')
            return redirect(f"{reverse('disponibilidad')}?empresa={empresa.pk}")
        _cursor_en_error(form)
    else:
        form = DisponibilidadForm(periodos, guardada)

    contexto.update(
        form=form,
        filas=[
            {
                'etiqueta': periodo['etiqueta'],
                'proyectadas': _sin_decimales(periodo['total'].unidades),
                'casilla': form.casilla(periodo['numero']),
                'falta': _texto_faltan(periodo['total'].faltante_disponibilidad),
                'barra': _barra_disponibilidad(periodo['total']),
            }
            for periodo in periodos
        ],
        faltantes=_faltantes(periodos),
    )
    return render(request, 'web/disponibilidad/disponibilidad.html', contexto)


# HU-15 (TI-15.2): resumen del presupuesto.

CAMPOS_RESUMEN = ('ventas_brutas', 'descuento', 'ventas_netas', 'contado', 'credito')


def _con_unidad(valor, unidad):
    """Solo presentación: "25,40 USD" o "7,50 %"; "—" si el indicador está vacío."""
    return '—' if valor is None else f'{_monto(valor)} {unidad}'


def _datos_resumen(empresa, presupuesto, vigente):
    """Los datos y textos del resumen, ya con formato: los usan la pantalla y el reporte (HU-17).

    Salen de resumen_presupuesto (los mismos de la API) y aquí solo se les da
    formato. Lo que falta se muestra como "—"; aviso dice qué es.
    """
    datos = resumen_presupuesto(vigente)
    totales, valores, cuadre = datos['totales'], datos['indicadores'], datos['cuadre']
    # Un 0 % es un dato: solo falta si esta vacio.
    aviso, detalle = aviso_resumen(vigente, totales, presupuesto.porcentaje_contado is None)
    return dict(
        empresa=empresa,
        vigente=vigente,
        periodos=datos['periodos'],
        pendiente_recalculo=presupuesto.pendiente_recalculo,
        aviso=aviso,
        detalle_aviso=detalle,
        faltantes=_faltantes(datos['periodos']),
        ecuacion=_ecuacion(vigente),
        confiabilidad=_datos_confiabilidad(vigente.r2, confiabilidad_guardada(vigente)),
        filas=[
            {
                'etiqueta': periodo['etiqueta'],
                'unidades': _sin_decimales(periodo['total'].unidades),
                'montos': [_monto_o_vacio(getattr(periodo['total'], c)) for c in CAMPOS_RESUMEN],
            }
            for periodo in datos['periodos']
        ],
        total_unidades=_sin_decimales(totales['unidades']),
        total_montos=[_monto_o_vacio(totales[c]) for c in CAMPOS_RESUMEN],
        indicadores=[
            {
                'nombre': 'Precio promedio',
                'valor': _con_unidad(valores['precio_promedio'], empresa.moneda),
                'detalle': 'Ventas brutas ÷ unidades.',
            },
            {
                'nombre': 'Crecimiento',
                'valor': _con_unidad(valores['crecimiento_ventas_netas'], '%'),
                'detalle': 'Ventas netas del último periodo frente al primero.',
            },
            {
                'nombre': 'Descuento',
                'valor': _con_unidad(valores['porcentaje_descuento'], '%'),
                'detalle': 'Descuentos ÷ ventas brutas.',
            },
            {
                'nombre': 'Categoría líder',
                'valor': valores['categoria_lider'] or '—',
                'detalle': 'La de mayores ventas brutas.',
            },
        ],
        # cumple es True, False o None (no se puede comprobar).
        controles=[
            {'nombre': 'Unidades', 'regla': 'Suma de las líneas = total del periodo',
             'cumple': cuadre['unidades']},
            {'nombre': 'Descuentos', 'regla': 'Ventas brutas − descuentos = ventas netas',
             'cumple': cuadre['descuentos']},
            {'nombre': 'Contado y crédito', 'regla': 'Contado + crédito = ventas netas',
             'cumple': cuadre['contado_credito']},
        ],
    )


# Lo que "Resumen" muestra con su propio diseño (F-A24): panel, tarjetas y respaldo. El reporte no lo usa.

VENDIDOS_EN_RESUMEN = 6  # Los últimos periodos vendidos que entran en el gráfico.
BARRAS_CON_NUMERO = 12  # Con más barras, los números no van encima.
BARRAS_CATEGORIAS = 4  # Con más categorías salen las 3 mayores y "Otras", para que la tarjeta no crezca.
# Anchos del gráfico, en píxeles, desde los que entran sus números o todos sus nombres (estilos.css).
ANCHOS_GRAFICO_RESUMEN = (240, 280, 340, 400, 500, 600)
LETRA_GRAFICO_RESUMEN = 8  # Lo que ocupa una letra, aproximado.


def _elegir_empresa_resumen(request):
    """Las tarjetas para elegir empresa: si su resumen está completo, o si falta proyectar o un dato (F-A24).

    "Completo" es lo mismo que aviso_resumen sin ningún aviso, pero con los datos
    de todas las empresas leídos juntos.
    """
    empresas = list(empresas_visibles(request.user).order_by('nombre'))
    vigentes = _vigentes_por_empresa(empresas)
    detalles = DetalleProyeccion.objects.filter(proyeccion__in=vigentes.values())
    sin_montos = set(
        detalles.filter(categoria__isnull=True)
        .filter(Q(ventas_netas__isnull=True) | Q(contado__isnull=True))
        .values_list('proyeccion_id', flat=True)
    )
    lineas = {}
    for proyeccion_id, *linea in detalles.filter(categoria__isnull=False).order_by().values_list(
        'proyeccion_id', 'categoria_id', 'producto_id'
    ).distinct():
        lineas.setdefault(proyeccion_id, set()).add(tuple(linea))
    precios = {}
    for presupuesto_id, *linea in PrecioLinea.objects.filter(
        presupuesto__in=[vigente.presupuesto_id for vigente in vigentes.values()]
    ).values_list('presupuesto_id', 'categoria_id', 'producto_id'):
        precios.setdefault(presupuesto_id, set()).add(tuple(linea))
    tarjetas = _tarjetas_historial(empresas)
    for tarjeta in tarjetas:
        vigente = vigentes.get(tarjeta['empresa'].pk)
        tarjeta['con_proyeccion'] = vigente is not None
        tarjeta['completo'] = (
            vigente is not None
            and vigente.pk in lineas
            and lineas[vigente.pk] <= precios.get(vigente.presupuesto_id, set())
            and vigente.pk not in sin_montos
            and vigente.presupuesto.porcentaje_contado is not None
        )
    return render(request, 'web/resumen/empresas.html', {'tarjetas': tarjetas})


def _nombre_corto(etiqueta):
    """El nombre debajo de una barra: "Sep", o "S7" si es una palabra y un número. Los demás quedan igual."""
    if _partes_mes(etiqueta):
        return _abreviar_mes(etiqueta).replace(' ', '\n')  # El año va siempre debajo del mes.
    partes = re.fullmatch(r'([^\W\d_])[^\W\d_]* ([0-9]+)', etiqueta)
    return f'{partes[1].upper()}{partes[2]}' if partes else etiqueta


def _ancho_barra(valor, mayor):
    """El porcentaje de una barra, con punto decimal para el estilo; vacío si es 0 y no se dibuja."""
    return f'{Decimal(100) * valor / mayor:.2f}' if valor else ''


def _barras_resumen(vigente, elegido):
    """El gráfico del panel: los últimos periodos vendidos y todos los proyectados, en unidades.

    Los datos son los de obtener_grafico. Un periodo eliminado después de
    proyectar conserva su lugar, sin barra. texto es lo que oye un lector de pantalla.
    """
    empresa = vigente.presupuesto.empresa
    puntos = obtener_grafico(vigente)[max(vigente.n - VENDIDOS_EN_RESUMEN, 0):]
    valores = [p['real'] if p['proyectado'] is None else p['proyectado'] for p in puntos]
    mayor = max(valor or 0 for valor in valores)
    # Si no entran todos los nombres se ve uno sí y uno no: siempre el del elegido o el último.
    visible = puntos[-1]['numero'] if elegido is None else elegido['numero']
    barras, textos = [], {False: [], True: []}
    for punto, valor in zip(puntos, valores):
        proyectado = punto['proyectado'] is not None
        nombre = punto['etiqueta'] or '—'
        barras.append({
            'nombre': _nombre_corto(nombre),
            'valor': _unidades_o_vacio(valor),
            'alto': _ancho_barra(valor or 0, mayor),
            'proyectado': proyectado,
            'elegida': elegido is not None and punto['numero'] == elegido['numero'],
            'alterna': (visible - punto['numero']) % 2 == 1,
        })
        textos[proyectado].append(
            'un periodo sin datos' if valor is None else f'{nombre} {_sin_decimales(valor)}'
        )

    def desde(letras):
        """El menor de los anchos en el que entran; vacío si en ninguno."""
        necesario = len(puntos) * (letras * LETRA_GRAFICO_RESUMEN + 2)
        return next((ancho for ancho in ANCHOS_GRAFICO_RESUMEN if ancho >= necesario), '')

    titulo = f"{_en_mayuscula(empresa.unidad_medida)} por {PALABRAS_PERIODO[empresa.tipo_periodo]['uno']}"
    partes = [
        f"{nombre}: {', '.join(textos[proyectado])}."
        for nombre, proyectado in (('Ya vendido', False), ('Por vender', True)) if textos[proyectado]
    ]
    return {
        'titulo': titulo,
        'texto': ' '.join([f'{titulo}.', *partes]),
        'barras': barras,
        'con_numeros': len(puntos) <= BARRAS_CON_NUMERO,
        'numeros_desde': desde(max(len(barra['valor']) for barra in barras)),
        # Un nombre puede pasar a otra línea, pero sus palabras no se parten.
        'nombres_desde': desde(max(len(p) for barra in barras for p in barra['nombre'].split())),
    }


def _en_mayuscula(texto):
    """Con la primera letra en mayúscula y el resto como lo escribió el usuario."""
    return texto[:1].upper() + texto[1:]


def _cambio_resumen(crecimiento, palabras):
    """El crecimiento de las ventas netas, con el signo en la palabra: nunca "Crecen -3 %"."""
    if crecimiento is None:
        return {'texto': 'No hay con qué comparar'}
    rango = (
        f"de la primera a la última {palabras['uno']}" if palabras['femenino']
        else f"del primer al último {palabras['uno']}"
    )
    if crecimiento == 0:
        return {'texto': f'No cambian {rango}'}
    if crecimiento > 0:
        return {'texto': f'Crecen {_monto(crecimiento)} % {rango}', 'clase': 'cambio-sube', 'flecha': '↑'}
    return {'texto': f'Bajan {_monto(-crecimiento)} % {rango}', 'clase': 'cambio-baja', 'flecha': '↓'}


def _categorias_resumen(usados, campo):
    """Lo que vende cada categoría, de mayor a menor, con su barra (F-A24).

    El orden conserva el de las categorías si hay un empate, igual que la
    categoría líder. Si no entran todas, las menores se suman en "Otras".
    """
    formato = _sin_decimales if campo == 'unidades' else _monto
    filas = sorted(
        (
            (fila['nombre'], fila['total'])
            for fila in _filas_por_linea_y_periodo(usados, campo) if not fila['es_producto']
        ),
        key=lambda fila: fila[1], reverse=True,
    )
    if len(filas) > BARRAS_CATEGORIAS:
        mayores, resto = filas[:BARRAS_CATEGORIAS - 1], filas[BARRAS_CATEGORIAS - 1:]
        filas = [*mayores, (f'Otras ({len(resto)})', sum(valor for _, valor in resto))]
    # "Otras" puede sumar más que la primera: la escala es la de la mayor de todas.
    mayor = max(valor for _, valor in filas)
    return [
        {'nombre': nombre, 'valor': formato(valor), 'ancho': _ancho_barra(valor, mayor)}
        for nombre, valor in filas
    ]


def _tarjetas_resumen(presupuesto, usados, totales, con_montos, porcentaje_descuento):
    """Las tarjetas de "Resumen", con los mismos periodos que el panel (F-A24).

    Sin montos sale solo "Lo que más vendes", en unidades; sin reparto, ninguna.
    """
    tarjetas = {}
    if con_montos:
        porcentaje = presupuesto.porcentaje_contado
        tarjetas['cobras'] = {'falta_porcentaje': porcentaje is None}
        if porcentaje is not None and totales['contado'] is not None:
            tarjetas['cobras'].update(
                reparto=_reparto_contado(porcentaje),
                contado=_monto(totales['contado']),
                credito=_monto(totales['credito']),
            )
        brutas, netas = totales['ventas_brutas'], totales['ventas_netas']
        tarjetas['descuentos'] = {
            'monto': _monto(totales['descuento']),
            'porcentaje': _monto(porcentaje_descuento) if totales['descuento'] else None,
            'barras': [
                {'nombre': 'Ventas brutas', 'valor': _monto(brutas), 'ancho': _ancho_barra(brutas, brutas)},
                {'nombre': 'Ventas netas', 'valor': _monto(netas), 'ancho': _ancho_barra(netas, brutas)},
            ],
        }
    if usados[0]['lineas']:
        tarjetas['mas_vendes'] = {
            'medida': 'Ventas brutas' if con_montos else _en_mayuscula(presupuesto.empresa.unidad_medida),
            'barras': _categorias_resumen(usados, 'ventas_brutas' if con_montos else 'unidades'),
        }
    return tarjetas


def _panel_resumen(presupuesto, vigente, datos_resumen, numero):
    """El panel y las tarjetas de "Resumen", con todos los periodos o solo con el elegido (F-A24).

    datos_resumen es lo de _datos_resumen, que aquí solo se lee. numero es lo
    que llega en &periodo=; si no es de ningún periodo, van todos.
    Los totales y los indicadores salen de las mismas filas y de la misma
    función en los dos casos.
    """
    empresa, periodos = presupuesto.empresa, datos_resumen['periodos']
    palabras = PALABRAS_PERIODO[empresa.tipo_periodo]
    posicion = next(
        (i for i, periodo in enumerate(periodos) if str(periodo['numero']) == numero), None
    ) if len(periodos) > 1 else None
    elegido = None if posicion is None else periodos[posicion]
    usados = periodos if elegido is None else [elegido]

    datos = [
        {
            'unidades': periodo['total'].unidades,
            'unidades_lineas': [linea.unidades for linea in periodo['lineas']],
            **{campo: getattr(periodo['total'], campo) for campo in CAMPOS_RESUMEN},
        }
        for periodo in usados
    ]
    totales = {
        campo: None if any(dato[campo] is None for dato in datos) else sum(dato[campo] for dato in datos)
        for campo in ('unidades', *CAMPOS_RESUMEN)
    }
    # La categoría líder sale de _categorias_resumen, que además necesita el resto.
    valores = indicadores(datos, [])

    con_montos = None not in (totales[c] for c in ('ventas_brutas', 'descuento', 'ventas_netas'))
    unidades = _sin_decimales(totales['unidades'])
    primero, ultimo = _en_frase(usados[0]['etiqueta']), _en_frase(usados[-1]['etiqueta'])
    cambios = []
    if elegido:
        cambios.append(
            {'texto': f"{palabras['uno'].capitalize()} {posicion + 1} de {len(periodos)}"}
        )
    elif con_montos:
        cambios.append(_cambio_resumen(valores['crecimiento_ventas_netas'], palabras))
    if not con_montos and datos_resumen['aviso'] == 'sin_precio':
        cambios.append({'texto': 'Faltan precios para verlo en dinero', 'clase': 'cambio-baja'})
    return {
        'panel': {
            'titulo': (
                f'En {primero} esperas vender' if len(usados) == 1
                else f'De {primero} a {ultimo} esperas vender'
            ),
            'valor': _monto(totales['ventas_netas']) if con_montos else unidades,
            'detalle': f'{empresa.moneda}, ya con descuentos' if con_montos else empresa.unidad_medida,
            'cambios': cambios,
            'unidades': unidades if con_montos else None,
            'precio_promedio': (
                None if valores['precio_promedio'] is None else _monto(valores['precio_promedio'])
            ),
            'posicion': posicion,
            'periodos': [
                {
                    'numero': periodo['numero'],
                    'nombre': periodo['etiqueta'],
                    # Con pocos periodos entra el nombre completo.
                    'corto': periodo['etiqueta'] if len(periodos) <= 3 else _abreviar_mes(periodo['etiqueta']),
                }
                for periodo in periodos
            ],
            'grafico': _barras_resumen(vigente, elegido),
        },
        'tarjetas': _tarjetas_resumen(
            presupuesto, usados, totales, con_montos, valores['porcentaje_descuento']
        ),
    }


def _respaldo_resumen(datos, palabras):
    """Lo que se lee en "Respaldo del cálculo": la confiabilidad y si las cuentas cuadran (F-A24).

    datos es lo de _datos_resumen: aquí solo se eligen las palabras. Las reglas y
    su resultado son los de los controles de cuadre, de todos los periodos.
    """
    confiabilidad, controles, filas = datos['confiabilidad'], datos['controles'], datos['filas']
    nivel = confiabilidad['nivel']
    if nivel is None:
        titulo, marca = 'Confiabilidad sin calcular', 'falta'
    elif confiabilidad['r2'] is None:
        titulo, marca = 'Confiabilidad: no aplica', 'falta'
    else:
        titulo = f"Confiabilidad {confiabilidad['nombre'].lower()} · R² = {confiabilidad['r2']}"
        marca = 'atencion' if nivel == Proyeccion.Confiabilidad.BAJA else 'bien'

    resultados = [control['cumple'] for control in controles]
    if len(filas) == 1:
        donde = f"en {_en_frase(filas[0]['etiqueta'])}"
    else:
        donde = f"en {'las' if palabras['femenino'] else 'los'} {len(filas)} {palabras['varios']}"
    if False in resultados:
        cuentas = {'titulo': 'Las cuentas no cuadran', 'marca': 'error'}
    elif True in resultados:
        cuentas = {'titulo': 'Las cuentas cuadran', 'marca': 'bien'}
    else:
        cuentas = {'titulo': 'Cuentas sin revisar', 'marca': 'falta'}
    if cuentas['marca'] == 'falta':
        que_falta = 'precios' if datos['aviso'] == 'sin_precio' else 'montos'
        cuentas['detalle'] = f'Faltan {que_falta} para comprobarlas:'
        notas = {}
    else:
        cuentas['detalle'] = f'Se comprobó {donde}:'
        falta = 'el porcentaje de contado' if datos['aviso'] == 'sin_porcentaje' else 'un monto'
        notas = {False: 'no cuadra', None: f'sin revisar: falta {falta}'}
    cuentas['reglas'] = [
        {'texto': control['regla'], 'nota': notas.get(control['cumple']), 'falla': control['cumple'] is False}
        for control in controles
    ]
    return {'confiabilidad': {'titulo': titulo, 'marca': marca}, 'cuentas': cuentas}


@acceso_contador
@require_safe
def resumen(request):
    """Resumen de la proyección vigente: panel, tarjetas, tabla por periodo y respaldo del cálculo.

    Sin ?empresa= muestra las tarjetas para elegir una. Es de solo consulta: los
    datos salen de _datos_resumen, que también usa el reporte, y de _panel_resumen y
    _respaldo_resumen, que son solo de la pantalla. &periodo= elige un periodo (F-A24). Lo que falta
    se muestra como "—", con un aviso que dice que es.
    """
    id_empresa = request.GET.get('empresa')
    if not id_empresa:
        if request.empresa_fijada:
            return _abrir_empresa('resumen', request.empresa_fijada)
        return _elegir_empresa_resumen(request)
    if not id_empresa.isdecimal():
        raise Http404('Empresa no encontrada.')
    empresa, presupuesto = _presupuesto_principal(request.user, id_empresa)

    vigente = proyeccion_vigente(presupuesto)
    contexto = {'empresa': empresa, 'vigente': vigente, 'aviso': 'sin_proyeccion'}
    if vigente is None:
        return render(request, 'web/resumen/resumen.html', contexto)

    contexto.update(_datos_resumen(empresa, presupuesto, vigente))
    palabras = PALABRAS_PERIODO[empresa.tipo_periodo]
    contexto.update(
        _panel_resumen(presupuesto, vigente, contexto, request.GET.get('periodo')),
        respaldo=_respaldo_resumen(contexto, palabras),
        palabras=palabras,
    )
    return render(request, 'web/resumen/resumen.html', contexto)


# HU-17 (TI-17.1): reporte del resumen en PDF.

LETRAS_ARCHIVO = 60  # Hasta dónde llega el nombre de la empresa en el del archivo.


def _avisos_reporte(datos):
    """Los avisos de "Resumen", como (título, texto), en el mismo orden y sin los botones.

    Los textos son los de las plantillas; una prueba comprueba que sean iguales.
    """
    avisos = []
    if datos['pendiente_recalculo']:
        avisos.append((
            'La proyección está pendiente de recalcular.',
            'El historial, las categorías o los productos cambiaron después de guardarla. '
            'El presupuesto muestra el último resultado guardado hasta que proyectes otra vez.',
        ))
    detalle = datos['detalle_aviso']
    if datos['aviso']:
        avisos.append({
            'sin_reparto': ('No se pudieron repartir las unidades por línea.', detalle),
            'sin_precio': (
                f'Falta el precio de {detalle}.', 'Sin todos los precios no se calcula ningún monto.'
            ),
            'sin_actualizar': (
                'Esta proyección no tiene todos sus montos calculados.',
                'Se guardó con una versión anterior del sistema. Proyecta otra vez para verlos.',
            ),
            'sin_porcentaje': (
                'Falta registrar el porcentaje de contado.',
                'Sin él no se separan las ventas al contado y a crédito.',
            ),
        }[datos['aviso']])
    if datos['faltantes']:
        faltan = ' '.join(f"{p['etiqueta']}: {p['falta']}." for p in datos['faltantes'])
        avisos.append((
            'La disponibilidad no alcanza para lo proyectado.',
            f"{faltan} Cantidades en {datos['empresa'].unidad_medida}.",
        ))
    # Alta y Media no llevan aviso. Sin nivel, la proyección es anterior a HU-11.
    nivel = datos['confiabilidad']['nivel']
    if nivel == Proyeccion.Confiabilidad.BAJA:
        avisos.append((
            'La confiabilidad es baja.',
            'Las ventas se alejan mucho de la recta: revisa el historial antes de usar esta proyección.',
        ))
    elif nivel == Proyeccion.Confiabilidad.NO_APLICA:
        avisos.append((
            'El R² no aplica.',
            'Todas las ventas son iguales, así que no hay variación que medir.',
        ))
    elif nivel is None:
        avisos.append((
            'Esta proyección no tiene su confiabilidad calculada.',
            'Se guardó con una versión anterior del sistema. Proyecta otra vez para verla.',
        ))
    return avisos


def _datos_reporte(datos, usuario):
    """Lo de _datos_resumen y lo que solo lleva el reporte: fecha, usuario, avisos, gráfico y detalle.

    El detalle es el total de todos los periodos de cada categoría y producto
    (D-H8), con las mismas filas de "Proyección de unidades". Sin reparto queda
    vacío, y sin algún monto las ventas brutas van como "—".
    """
    periodos = datos['periodos']
    unidades = _filas_distribucion(periodos)
    if all(linea.ventas_brutas is not None for periodo in periodos for linea in periodo['lineas']):
        brutas = [fila['total'] for fila in _filas_ventas_brutas(periodos)]
    else:
        brutas = ['—'] * len(unidades)
    return {
        **datos,
        'fecha': timezone.localdate(),
        'usuario': usuario.get_username(),
        'avisos': _avisos_reporte(datos),
        'grafico': _datos_grafico(datos['vigente']),
        'nombre_periodo': PALABRAS_PERIODO[datos['empresa'].tipo_periodo]['uno'],
        'detalle': [
            {'nombre': fila['nombre'], 'es_producto': fila['es_producto'],
             'unidades': fila['total'], 'ventas_brutas': total}
            for fila, total in zip(unidades, brutas)
        ],
    }


def _nombre_reporte(empresa, fecha):
    """resumen-<empresa>-<aaaa-mm-dd>.pdf, solo con letras sin tilde, números y guiones."""
    nombre = slugify(empresa.nombre).replace('_', '-')[:LETRAS_ARCHIVO].strip('-')
    return f"resumen-{nombre or 'empresa'}-{fecha:%Y-%m-%d}.pdf"


@acceso_contador
@require_safe
@never_cache  # Son datos de la empresa: el navegador no guarda una copia.
def resumen_reporte(request):
    """Descarga el reporte en PDF de la proyección vigente. Se genera cada vez y no se guarda."""
    id_empresa = request.GET.get('empresa', '')
    if not id_empresa.isdecimal():
        raise Http404('Empresa no encontrada.')
    empresa, presupuesto = _presupuesto_principal(request.user, id_empresa)
    vigente = proyeccion_vigente(presupuesto)
    if vigente is None:
        return _abrir_empresa('resumen', empresa)  # Ahí se explica qué falta.
    datos = _datos_reporte(_datos_resumen(empresa, presupuesto, vigente), request.user)
    nombre = _nombre_reporte(empresa, datos['fecha'])
    return HttpResponse(
        generar_reporte(datos),
        content_type='application/pdf',
        headers={'Content-Disposition': f'attachment; filename="{nombre}"'},
    )


# HU-03 (TI-03.2): categorias con sus productos.

CATEGORIAS_VISIBLES = 5  # Nombres en la tarjeta de una empresa, al elegirla (F-A19).


@acceso_contador
def categoria_empresas(request):
    if request.empresa_fijada:
        return redirect('categoria_lista', empresa_pk=request.empresa_fijada.pk)
    tarjetas = categorias_por_empresa(empresas_visibles(request.user).order_by('nombre'))
    for tarjeta in tarjetas:
        nombres = tarjeta['categorias']
        # Cinco caben; con más salen cuatro y "y 5 más", para no decir nunca "y 1 más".
        cuantas = CATEGORIAS_VISIBLES if len(nombres) <= CATEGORIAS_VISIBLES else CATEGORIAS_VISIBLES - 1
        tarjeta.update(
            total=len(nombres), visibles=nombres[:cuantas], ocultas=len(nombres[cuantas:])
        )
    return render(request, 'web/categorias/empresas.html', {
        'tarjetas': tarjetas, 'destino': 'categoria_lista',
    })


def _prefijo_producto(categoria):
    # Un formulario de producto por categoria: cada uno con sus propios campos y errores.
    return f'producto-{categoria.pk}'


def _preparar_casilla(form, ejemplo):
    """El texto de ejemplo de la casilla y, si hay un error, el cursor en ella: la página baja hasta ahí."""
    form.fields['nombre'].widget.attrs.update({'placeholder': ejemplo, 'autocomplete': 'off'})
    if form.errors:
        form.fields['nombre'].widget.attrs['autofocus'] = True
    return form


def _mostrar_categorias(request, empresa, form_categoria=None, form_producto=None):
    """Arma la lista de categorias de la empresa; si un formulario tiene errores, lo muestra tal cual."""
    categorias = list(empresa.categorias.prefetch_related('productos'))
    con_datos = categorias_con_datos_como_linea(categorias)
    filas = []
    for categoria in categorias:
        if form_producto is not None and form_producto.categoria.pk == categoria.pk:
            formulario = form_producto
        else:
            formulario = ProductoForm(categoria, prefix=_prefijo_producto(categoria))
        productos = list(categoria.productos.all())
        filas.append({
            'categoria': categoria,
            'productos': productos,
            'detalle': _cantidad_productos(len(productos)),
            # D-H5: con datos a su nombre no acepta su primer producto. Se comprueba otra vez al enviar.
            'admite_productos': bool(productos) or categoria.pk not in con_datos,
            'form': _preparar_casilla(formulario, 'Nuevo producto'),
        })
    contexto = {
        'empresa': empresa,
        'form_categoria': _preparar_casilla(
            form_categoria or CategoriaForm(empresa), 'Por ejemplo, Riego'
        ),
        'categorias': filas,
        'total_productos': sum(len(fila['productos']) for fila in filas),
        # Al agregar, la dirección solo acepta POST: "Fijar esta" (base.html) vuelve a la lista.
        'volver': reverse('categoria_lista', args=[empresa.pk]),
    }
    return render(request, 'web/categorias/lista.html', contexto)


@acceso_contador
def categoria_lista(request, empresa_pk):
    empresa = get_object_or_404(empresas_visibles(request.user), pk=empresa_pk)
    return _mostrar_categorias(request, empresa)


@acceso_contador
@require_POST
def categoria_crear(request, empresa_pk):
    empresa = get_object_or_404(empresas_visibles(request.user), pk=empresa_pk)
    form = CategoriaForm(empresa, request.POST)
    if form.is_valid():
        crear_categoria(empresa, form.cleaned_data['nombre'])
        messages.success(request, 'Categoría registrada.')
        return redirect('categoria_lista', empresa_pk=empresa.pk)
    return _mostrar_categorias(request, empresa, form_categoria=form)


@acceso_contador
@require_POST
def producto_crear(request, categoria_pk):
    categoria = get_object_or_404(
        Categoria, pk=categoria_pk, empresa__in=empresas_visibles(request.user)
    )
    empresa = categoria.empresa
    form = ProductoForm(categoria, request.POST, prefix=_prefijo_producto(categoria))
    if form.is_valid():
        try:
            crear_producto(categoria, form.cleaned_data['nombre'])
        except ValidationError as error:
            # D-H5 tambien lo revisa crear_producto; si se cumpliera aqui, se muestra sin error del servidor.
            form.add_error(None, error)
        else:
            messages.success(request, 'Producto registrado.')
            return redirect('categoria_lista', empresa_pk=empresa.pk)
    return _mostrar_categorias(request, empresa, form_producto=form)


# HU-04 (TI-04.1): historial de ventas del "Presupuesto principal".


def _presupuesto_principal(usuario, empresa_pk):
    empresa = get_object_or_404(empresas_visibles(usuario), pk=empresa_pk)
    presupuesto = get_object_or_404(empresa.presupuestos, nombre=PRESUPUESTO_PRINCIPAL)
    return empresa, presupuesto


def _clave_campo(clave):
    # Del par (categoria_id, producto_id o None) al nombre del campo de PeriodoHistoricoForm.
    categoria_id, producto_id = clave
    return f'unidades_{categoria_id}_{producto_id or 0}'


# Cómo se nombra cada tipo de periodo en los textos de las pantallas (F-A19).
PALABRAS_PERIODO = {
    TipoPeriodo.SEMANAL: {'uno': 'semana', 'varios': 'semanas', 'ventas': 'semanales', 'femenino': True, 'ejemplo': 'Semana 1'},
    TipoPeriodo.MENSUAL: {'uno': 'mes', 'varios': 'meses', 'ventas': 'mensuales', 'femenino': False, 'ejemplo': 'Enero'},
    TipoPeriodo.TRIMESTRAL: {'uno': 'trimestre', 'varios': 'trimestres', 'ventas': 'trimestrales', 'femenino': False, 'ejemplo': 'T1'},
    TipoPeriodo.ANUAL: {'uno': 'año', 'varios': 'años', 'ventas': 'anuales', 'femenino': False, 'ejemplo': '2026'},
}


def _periodos_registrados(empresa, cantidad):
    """Lo que sigue a la cantidad: "mes registrado", "semanas registradas"."""
    palabras = PALABRAS_PERIODO[empresa.tipo_periodo]
    registrado = 'registrada' if palabras['femenino'] else 'registrado'
    return f"{palabras['uno']} {registrado}" if cantidad == 1 else f"{palabras['varios']} {registrado}s"


def _periodos_que_faltan(empresa, cantidad):
    """Lo que falta para poder proyectar: "Falta 1 mes", "Faltan 3 semanas"; None si ya alcanza."""
    faltan = MINIMO_PERIODOS - cantidad
    if faltan <= 0:
        return None
    palabras = PALABRAS_PERIODO[empresa.tipo_periodo]
    return f"Falta 1 {palabras['uno']}" if faltan == 1 else f"Faltan {faltan} {palabras['varios']}"


def _en_frase(etiqueta):
    """El nombre de un periodo dentro de una frase: los meses van en minúscula ("junio 2026").

    Los nombres los escribe el usuario: "T3" o "Feria" quedan como están.
    """
    return etiqueta.lower() if _partes_mes(etiqueta) else etiqueta


def _mostrar_periodo(request, empresa, form, numero, periodo=None):
    """Formulario para agregar un periodo o, si se pasa periodo, para editarlo."""
    presupuesto = periodo.presupuesto if periodo else presupuesto_principal(empresa)
    anterior = periodo_anterior(presupuesto, numero)
    if anterior:
        # La ayuda de cada casilla dice lo del periodo anterior; Django la une a la casilla.
        # Va en form[...] y no en form.fields: al validar, Django ya copió la ayuda del campo.
        nombre = _en_frase(anterior['etiqueta'])
        for clave, unidades in anterior['unidades'].items():
            campo = _clave_campo(clave)
            if campo in form.fields:
                form[campo].help_text = f'En {nombre}: {_sin_decimales(unidades)}'
    palabras = PALABRAS_PERIODO[empresa.tipo_periodo]
    if periodo is None:
        sugerida = sugerir_etiqueta(presupuesto)
        form.fields['etiqueta'].initial = sugerida
        form['etiqueta'].help_text = (
            f'Sigue después de {nombre}. Puedes cambiarlo.' if sugerida
            else f"Por ejemplo, {palabras['ejemplo']}."
        )
    _cursor_en_error(form)
    return render(request, 'web/historial/periodo.html', {
        'empresa': empresa,
        'form': form,
        'editando': periodo is not None,
        'titulo': f'Editar {_en_frase(periodo.etiqueta)}' if periodo else f"Agregar {palabras['uno']}",
        'palabras': palabras,
    })


def _tarjetas_historial(empresas):
    """historial_por_empresa con la cantidad de periodos y las barras listas para la plantilla."""
    tarjetas = historial_por_empresa(empresas)
    for tarjeta in tarjetas:
        vendido = tarjeta['vendido']
        tarjeta['cantidad'] = len(vendido)
        tarjeta['registrados'] = _periodos_registrados(tarjeta['empresa'], len(vendido))
        tarjeta['barras'] = _datos_barras(
            [{'unidades': unidades, 'proyectado': False} for unidades in vendido]
        )
    return tarjetas


@acceso_contador
def historial_empresas(request):
    if request.empresa_fijada:
        return redirect('historial_lista', empresa_pk=request.empresa_fijada.pk)
    return render(request, 'web/historial/empresas.html', {
        'tarjetas': _tarjetas_historial(empresas_visibles(request.user).order_by('nombre')),
        'destino': 'historial_lista',
    })


GRAFICA_ALTO = 150  # Lo que mide la barra más alta del historial, en píxeles.


def _datos_grafica_historial(filas):
    """Las barras de la gráfica del historial, una por periodo, y el texto que las describe.

    Un nombre largo se corta en el dibujo, así que aquí va siempre completo: el
    texto es lo que oye un lector de pantalla.
    """
    mayor = max((fila['total'] or 0 for fila in filas), default=0) or 1
    barras = [
        {
            'nombre': fila['periodo'].etiqueta,
            'total': _unidades_o_vacio(fila['total']),
            'alto': str((fila['total'] or 0) * GRAFICA_ALTO // mayor),
        }
        for fila in filas
    ]
    texto = ', '.join(
        f"{barra['nombre']} {barra['total'] if fila['total'] is not None else 'sin datos'}"
        for fila, barra in zip(filas, barras)
    )
    return {'barras': barras, 'texto': texto}


@acceso_contador
def historial_lista(request, empresa_pk):
    empresa, presupuesto = _presupuesto_principal(request.user, empresa_pk)
    lineas = lineas_venta(empresa)
    filas = periodos_con_ventas(presupuesto, lineas)
    resumen = resumen_historial(filas)
    mejor = resumen['mejor']
    contexto = {
        'empresa': empresa,
        'palabras': PALABRAS_PERIODO[empresa.tipo_periodo],
        'registrados': _periodos_registrados(empresa, len(filas)),
        'total': _unidades_o_vacio(resumen['total']),
        'mejor': mejor and {
            'nombre': mejor['periodo'].etiqueta, 'total': _sin_decimales(mejor['total']),
        },
        'grafica': _datos_grafica_historial(filas),
        'lineas': lineas,
        # Los títulos de arriba de la tabla: cada categoría y cuántas columnas ocupa.
        'grupos': [
            {'categoria': categoria, 'columnas': len(list(suyas))}
            for categoria, suyas in groupby(lineas, key=lambda linea: linea['categoria'])
        ],
        # El más reciente arriba. None es un dato vacío: la plantilla pone "—".
        'filas': [
            {
                'periodo': fila['periodo'],
                'valores': [None if v is None else _sin_decimales(v) for v in fila['valores']],
                'total': _unidades_o_vacio(fila['total']),
            }
            for fila in reversed(filas)
        ],
        'aviso': aviso_historial(presupuesto),
        'pendiente_recalculo': presupuesto.pendiente_recalculo,
        'ultimo': filas[-1]['periodo'] if filas else None,
    }
    return render(request, 'web/historial/lista.html', contexto)


@acceso_contador
def historial_periodo_nuevo(request, empresa_pk):
    empresa, presupuesto = _presupuesto_principal(request.user, empresa_pk)
    lineas = lineas_venta(empresa)
    if not lineas:
        messages.warning(request, 'Registra primero las categorías de la empresa.')
        return redirect('historial_lista', empresa_pk=empresa.pk)
    # Mismo numero que le dara agregar_periodo: el mayor + 1.
    numero = (presupuesto.periodos_historicos.aggregate(mayor=Max('numero'))['mayor'] or 0) + 1
    if request.method == 'POST':
        form = PeriodoHistoricoForm(lineas, request.POST)
        if form.is_valid():
            try:
                periodo = agregar_periodo(presupuesto, form.cleaned_data['etiqueta'], form.unidades())
            except ValidationError as error:
                # Las lineas cambiaron mientras se llenaba el formulario.
                form.add_error(None, error)
            else:
                messages.success(request, f'Periodo X = {periodo.numero} registrado.')
                return redirect('historial_lista', empresa_pk=empresa.pk)
    else:
        form = PeriodoHistoricoForm(lineas)
    return _mostrar_periodo(request, empresa, form, numero)


@acceso_contador
def historial_periodo_editar(request, empresa_pk, numero):
    empresa, presupuesto = _presupuesto_principal(request.user, empresa_pk)
    periodo = get_object_or_404(presupuesto.periodos_historicos, numero=numero)
    lineas = lineas_venta(empresa)
    if request.method == 'POST':
        form = PeriodoHistoricoForm(lineas, request.POST)
        if form.is_valid():
            try:
                editar_periodo(periodo, form.cleaned_data['etiqueta'], form.unidades())
            except ValidationError as error:
                form.add_error(None, error)
            else:
                messages.success(request, f'Periodo X = {periodo.numero} actualizado.')
                return redirect('historial_lista', empresa_pk=empresa.pk)
    else:
        inicial = {'etiqueta': periodo.etiqueta}
        for clave, unidades in unidades_de_periodo(periodo).items():
            inicial[_clave_campo(clave)] = unidades
        form = PeriodoHistoricoForm(lineas, initial=inicial)
    return _mostrar_periodo(request, empresa, form, periodo.numero, periodo)


@acceso_contador
@require_POST
def historial_eliminar_ultimo(request, empresa_pk):
    empresa, presupuesto = _presupuesto_principal(request.user, empresa_pk)
    try:
        numero = eliminar_ultimo_periodo(presupuesto)
    except ValidationError as error:
        messages.error(request, error.messages[0])
    else:
        messages.success(request, f'Se eliminó el periodo X = {numero}.')
    return redirect('historial_lista', empresa_pk=empresa.pk)
