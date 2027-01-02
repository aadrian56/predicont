import re
from decimal import Decimal, InvalidOperation

from django import forms
from django.contrib.auth import get_user_model
from django.contrib.auth.forms import PasswordChangeForm
from django.contrib.auth.password_validation import validate_password
from django.core.exceptions import ValidationError

from calculos.servicios import HORIZONTE_MAXIMO, HORIZONTE_MINIMO
from core.models import Empresa
from core.servicios import (
    MENSAJE_EMPRESA_AJENA,
    MENSAJE_FALTA_CLAVE,
    MENSAJE_FALTA_EMPRESA,
    MENSAJE_PRIMER_PRODUCTO,
    buscar_usuario,
    categoria_tiene_datos_como_linea,
    empresa_tiene_datos,
    es_gerente_activo,
    generar_clave_temporal,
    validar_clave_nueva,
)

MENSAJE_NOMBRE_REPETIDO = "Ya existe una empresa con ese nombre."
MENSAJE_PERIODO_BLOQUEADO = (
    "No se puede cambiar porque la empresa ya tiene historial de ventas o proyecciones."
)

# HU-33 (TI-33.1): son sugerencias; se puede escribir y guardar cualquier otra unidad.
UNIDADES_SUGERIDAS = (
    "unidades",
    "pares",
    "docenas",
    "cajas",
    "paquetes",
    "bolsas",
    "botellas",
    "kilogramos",
    "libras",
    "litros",
    "galones",
    "metros",
    "horas",
    "servicios",
)


class EmpresaForm(forms.ModelForm):
    """Datos de la empresa que elige el usuario. La moneda es USD y no se edita."""

    # La plantilla las pone en el datalist al que apunta la casilla unidad_medida;
    # de ahí las lee principal.js para mostrar la lista con el diseño de la web (F-A15).
    unidades_sugeridas = UNIDADES_SUGERIDAS

    class Meta:
        model = Empresa
        fields = ["nombre", "unidad_medida", "tipo_periodo"]
        labels = {
            "nombre": "Nombre",
            "unidad_medida": "Unidad de medida",
            "tipo_periodo": "Tipo de periodo",
        }
        help_texts = {
            "unidad_medida": "Cómo se cuentan las ventas. Elige una sugerencia o escribe otra.",
            "tipo_periodo": (
                "Se usa en todos los cálculos. Ya no se puede cambiar cuando la empresa "
                "tiene historial de ventas o proyecciones."
            ),
        }
        widgets = {
            # autocomplete="off": que no se mezclen con lo que recuerda el navegador.
            "unidad_medida": forms.TextInput(
                attrs={"list": "unidades-sugeridas", "autocomplete": "off"}
            ),
            "tipo_periodo": forms.RadioSelect,
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        # D-H2: con historial o proyecciones, el tipo de periodo ya no se cambia.
        # Con disabled, Django ignora lo que llegue por POST y conserva el valor guardado.
        if self.instance.pk and empresa_tiene_datos(self.instance):
            campo = self.fields["tipo_periodo"]
            campo.disabled = True
            campo.help_text = MENSAJE_PERIODO_BLOQUEADO

    def clean_nombre(self):
        # D-H3: el CharField ya quita los espacios; aqui se compara sin mayusculas.
        # La restriccion de la base de datos es la garantia; esto pone el error junto al campo.
        nombre = self.cleaned_data["nombre"]
        otras = Empresa.objects.filter(nombre__iexact=nombre)
        if self.instance.pk:
            otras = otras.exclude(pk=self.instance.pk)
        if otras.exists():
            raise forms.ValidationError(MENSAJE_NOMBRE_REPETIDO)
        return nombre


MENSAJE_CATEGORIA_REPETIDA = "Ya existe una categoría con ese nombre en esta empresa."
MENSAJE_PRODUCTO_REPETIDO = "Ya existe un producto con ese nombre en esta categoría."


class CategoriaForm(forms.Form):
    """Nombre de una categoria nueva de la empresa (HU-03).

    No guarda: la vista llama a crear_categoria con cleaned_data["nombre"].
    """

    nombre = forms.CharField(max_length=120, label="Nombre de la categoría")

    def __init__(self, empresa, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.empresa = empresa

    def clean_nombre(self):
        # D-H4: el CharField ya quita los espacios; aqui se compara sin mayusculas.
        nombre = self.cleaned_data["nombre"]
        if self.empresa.categorias.filter(nombre__iexact=nombre).exists():
            raise forms.ValidationError(MENSAJE_CATEGORIA_REPETIDA)
        return nombre


class ProductoForm(forms.Form):
    """Nombre de un producto nuevo de la categoria (HU-03).

    No guarda: la vista llama a crear_producto con cleaned_data["nombre"].
    """

    nombre = forms.CharField(max_length=120, label="Nombre del producto")

    def __init__(self, categoria, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.categoria = categoria

    def clean_nombre(self):
        nombre = self.cleaned_data["nombre"]
        if self.categoria.productos.filter(nombre__iexact=nombre).exists():
            raise forms.ValidationError(MENSAJE_PRODUCTO_REPETIDO)
        return nombre

    def clean(self):
        # D-H5: una categoria con datos como linea no acepta su primer producto.
        datos = super().clean()
        if not self.categoria.productos.exists() and categoria_tiene_datos_como_linea(self.categoria):
            raise forms.ValidationError(
                MENSAJE_PRIMER_PRODUCTO.format(categoria=self.categoria.nombre)
            )
        return datos


def agrupar_casillas(form, lineas_campos):
    """Las casillas de un formulario por línea, agrupadas por categoría, en su orden (F-A19).

    lineas_campos va del nombre del campo a su línea (como las de lineas_venta).
    Devuelve una lista de diccionarios con categoria, id_titulo (para unir el
    título del cuadro con sus casillas) y casillas; cada casilla
    lleva campo y producto, que es None si la línea es la categoría.
    """
    grupos = []
    for nombre_campo, linea in lineas_campos.items():
        if not grupos or grupos[-1]["categoria"] != linea["categoria"]:
            categoria = linea["categoria"]
            grupos.append(
                {"categoria": categoria, "id_titulo": f"categoria-{categoria.pk}", "casillas": []}
            )
        grupos[-1]["casillas"].append({"campo": form[nombre_campo], "producto": linea["producto"]})
    return grupos


class PreciosForm(forms.Form):
    """Un campo de precio por linea (HU-05). Vacio = la linea queda sin precio."""

    def __init__(self, lineas, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self._claves = {}
        self.lineas_campos = {}
        for linea in lineas:
            categoria = linea["categoria"]
            producto = linea["producto"]
            nombre_campo = f"precio_{categoria.id}_{producto.id if producto else 0}"
            self.fields[nombre_campo] = forms.DecimalField(
                label=linea["nombre"],
                required=False,
                max_digits=12,
                decimal_places=2,
                min_value=Decimal("0.01"),
                localize=True,
                widget=forms.TextInput(attrs={"inputmode": "decimal", "autocomplete": "off"}),
                initial=linea["precio"],
                error_messages={
                    "min_value": "El precio debe ser mayor que 0.",
                    "max_decimal_places": "El precio admite como máximo 2 decimales.",
                    "max_digits": "El precio es demasiado grande.",
                    "max_whole_digits": "El precio es demasiado grande.",
                    "invalid": "Escribe un número, por ejemplo 2,75.",
                },
            )
            self._claves[nombre_campo] = (categoria.id, producto.id if producto else None)
            self.lineas_campos[nombre_campo] = linea

    def grupos(self):
        """Para la plantilla: las casillas de cada categoría (agrupar_casillas)."""
        return agrupar_casillas(self, self.lineas_campos)

    def precios(self):
        """Precios listos para guardar_precios: (categoria_id, producto_id o None) -> Decimal o None."""
        return {clave: self.cleaned_data.get(campo) for campo, clave in self._claves.items()}


CIEN = Decimal("100")


def _campo_porcentaje(etiqueta, obligatorio=True):
    """Casilla de 0 a 100 con 2 decimales, para la participacion y el contado.

    principal.js avisa antes de guardar con estos mismos textos y limites, que
    lee de los atributos data-. Si es opcional no lleva el texto de obligatorio,
    asi que vacia no da error.
    """
    campo = forms.DecimalField(
        label=etiqueta,
        required=obligatorio,
        max_digits=5,
        decimal_places=2,
        min_value=Decimal("0"),
        max_value=CIEN,
        localize=True,
        error_messages={
            "required": "Escribe el porcentaje.",
            "min_value": "El porcentaje debe estar entre 0 y 100.",
            "max_value": "El porcentaje debe estar entre 0 y 100.",
            "max_digits": "El porcentaje debe estar entre 0 y 100.",
            "max_whole_digits": "El porcentaje debe estar entre 0 y 100.",
            "max_decimal_places": "El porcentaje admite como máximo 2 decimales.",
            "invalid": "Escribe un número, por ejemplo 45,50.",
        },
    )
    campo.widget.attrs.update(
        {
            "data-error-invalido": campo.error_messages["invalid"],
            "data-error-rango": campo.error_messages["max_value"],
            "data-error-decimales": campo.error_messages["max_decimal_places"],
            "data-minimo": campo.min_value,
            "data-maximo": campo.max_value,
            "data-decimales": campo.decimal_places,
        }
    )
    if obligatorio:
        campo.widget.attrs["data-error-requerido"] = campo.error_messages["required"]
    return campo


def escribir_porcentaje(porcentaje):
    """El porcentaje como se escribe: "5", "45,50", "0"; vacio si no hay (F-A23)."""
    if porcentaje is None:
        return ""
    if porcentaje == porcentaje.to_integral_value():
        return f"{porcentaje:.0f}"
    return f"{porcentaje:.2f}".replace(".", ",")


def _mayor_que_cero(texto):
    """Si lo escrito en una casilla es un numero mayor que 0; con letras o vacio, no."""
    try:
        return Decimal((texto or "").strip().replace(",", ".")) > 0
    except InvalidOperation:
        return False


class ParticipacionForm(forms.Form):
    """Porcentajes manuales (HU-12): uno por categoria y uno por producto.

    El contador escribe porcentajes (45,50); fracciones() los pasa a la
    fraccion que guarda guardar_participacion_manual (0,4550).
    """

    def __init__(self, categorias, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self._claves = {}
        self._campos_categorias = []
        self._campos_productos = []
        for categoria in categorias:
            self._campos_categorias.append(self._agregar(categoria, None))
            campos = [self._agregar(categoria, producto) for producto in categoria.productos.all()]
            if campos:
                self._campos_productos.append((categoria.nombre, campos))
        # El mismo orden de la pantalla: primero todas las categorias y despues los productos.
        self.order_fields([*self._campos_categorias, *(c for _, campos in self._campos_productos for c in campos)])

    def _agregar(self, categoria, producto):
        nombre_campo = f"porcentaje_{categoria.id}_{producto.id if producto else 0}"
        self.fields[nombre_campo] = _campo_porcentaje(
            producto.nombre if producto else categoria.nombre
        )
        self._claves[nombre_campo] = (categoria.id, producto.id if producto else None)
        return nombre_campo

    def grupo_categorias(self):
        """Campos de las categorias, que deben sumar 100 %."""
        return [self[campo] for campo in self._campos_categorias]

    def grupos_productos(self):
        """Un grupo por categoria con productos: su nombre y los campos de sus productos."""
        return [
            {"nombre": nombre, "campos": [self[campo] for campo in campos]}
            for nombre, campos in self._campos_productos
        ]

    def campo_por_corregir(self):
        """Con las casillas validas, la primera del primer cuadro que no suma 100 %; si todos suman, la primera."""
        grupos = [self._campos_categorias, *(campos for _, campos in self._campos_productos)]
        no_suma = (g for g in grupos if sum(self.cleaned_data[campo] for campo in g) != CIEN)
        return next(no_suma, grupos[0])[0]

    def fracciones(self):
        """(categoria_id, producto_id o None) -> fraccion con 4 decimales."""
        return {
            clave: (self.cleaned_data[campo] / CIEN).quantize(Decimal("0.0001"))
            for campo, clave in self._claves.items()
        }


class ContadoForm(forms.Form):
    """Porcentaje de las ventas netas que se cobra al contado (HU-30).

    guardado es el porcentaje de la empresa, o None. Vacio = la empresa queda
    sin porcentaje; un 0 si es un dato. No guarda: la vista llama a
    guardar_porcentaje_contado con cleaned_data["porcentaje"].
    """

    porcentaje = _campo_porcentaje("¿Qué parte se cobra al contado?", obligatorio=False)

    def __init__(self, guardado, *args, **kwargs):
        super().__init__(*args, **kwargs)
        campo = self.fields["porcentaje"]
        campo.initial = escribir_porcentaje(guardado)
        # principal.js compara lo escrito con data-guardado para avisar de los cambios sin guardar.
        campo.widget.attrs["data-guardado"] = campo.initial


class DescuentosForm(forms.Form):
    """Descuentos por linea y periodo (HU-29): una casilla de 0 a 100 por cada par.

    lineas es lo que devuelve lineas_venta; periodos, lo que devuelve
    obtener_distribucion (numero y etiqueta); guardados, lo que devuelve
    obtener_descuentos. Vacio cuenta como 0 %, y un 0 guardado se ve vacio
    (F-A23). No guarda: la vista llama a guardar_descuentos con cambios().
    """

    def __init__(self, lineas, periodos, guardados, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self._guardados = guardados
        self._claves = {}
        self._categorias = []
        for linea in lineas:
            categoria_id = linea["categoria"].id
            producto_id = linea["producto"].id if linea["producto"] else None
            nombres = []
            for periodo in periodos:
                numero = periodo["numero"]
                nombre_campo = f"descuento_{categoria_id}_{producto_id or 0}_{numero}"
                campo = _campo_porcentaje(f"{linea['nombre']}, {periodo['etiqueta']}", obligatorio=False)
                # Sin descuento, y tambien con un 0 guardado, la casilla se ve vacia.
                campo.initial = escribir_porcentaje(guardados.get((categoria_id, producto_id, numero)) or None)
                # principal.js compara lo escrito con data-guardado para avisar de los cambios sin guardar.
                campo.widget.attrs.update({"placeholder": "0", "data-guardado": campo.initial})
                # La tabla muestra la linea y el periodo en sus encabezados; el lector de pantalla los lee aqui.
                campo.widget.attrs["aria-label"] = campo.label
                self.fields[nombre_campo] = campo
                self._claves[nombre_campo] = (categoria_id, producto_id, numero)
                nombres.append(nombre_campo)
            if not self._categorias or self._categorias[-1][0] != linea["categoria"]:
                self._categorias.append((linea["categoria"], []))
            self._categorias[-1][1].append((linea["producto"], nombres))

    def categorias(self):
        """Para la plantilla: cada categoria con sus filas de casillas.

        Una categoria sin productos tiene una sola fila, la suya (es_producto falso).
        """
        return [
            {
                "nombre": categoria.nombre,
                "filas": [
                    {
                        "nombre": (producto or categoria).nombre,
                        "es_producto": producto is not None,
                        "casillas": [
                            {"campo": self[campo], "con_descuento": _mayor_que_cero(self[campo].value())}
                            for campo in campos
                        ],
                    }
                    for producto, campos in filas
                ],
            }
            for categoria, filas in self._categorias
        ]

    def cambios(self):
        """Listo para guardar_descuentos: solo lo que vale distinto de lo guardado.

        (categoria_id, producto_id o None, numero) -> Decimal o None. Vacio y 0
        valen lo mismo. guardar_descuentos consulta la base por cada casilla.
        """
        return {
            clave: self.cleaned_data[campo]
            for campo, clave in self._claves.items()
            if (self.cleaned_data[campo] or 0) != self._guardados.get(clave, 0)
        }


MENSAJE_HORIZONTE = f"Escribe un número entero de {HORIZONTE_MINIMO} a {HORIZONTE_MAXIMO}."


class HorizonteForm(forms.Form):
    """Cuantos periodos se proyectan (HU-09). El texto de la casilla lo pone la plantilla: "Meses a proyectar".

    Es una casilla de texto con teclado de numeros: en una de tipo number el
    navegador borra lo que no es un numero, y con un error debe seguir a la vista.
    """

    horizonte = forms.IntegerField(
        widget=forms.TextInput(attrs={"inputmode": "numeric", "autocomplete": "off"}),
        min_value=HORIZONTE_MINIMO,
        max_value=HORIZONTE_MAXIMO,
        help_text=f"De {HORIZONTE_MINIMO} a {HORIZONTE_MAXIMO}",
        error_messages={
            "required": MENSAJE_HORIZONTE,
            "invalid": MENSAJE_HORIZONTE,
            "min_value": MENSAJE_HORIZONTE,
            "max_value": MENSAJE_HORIZONTE,
        },
    )


# Valores de referencia (HU-34, TI-34.2).


class CampoReferencia(forms.DecimalField):
    """Casilla de un número con coma decimal: acepta "80,5", "1 000" y "−15".

    Rechaza el punto: DecimalField leería "1.000" como 1, sin avisar. El
    tamaño y los decimales los comprueba guardar_valores_referencia.
    """

    # Sin inputmode: el teclado numérico del iPhone no tiene el signo menos.
    widget = forms.TextInput(attrs={"autocomplete": "off"})

    def to_python(self, value):
        texto = "" if value is None else "".join(str(value).split()).replace("−", "-")
        if "." in texto:
            raise ValidationError("Usa coma para los decimales, por ejemplo 80,5.", code="punto")
        if texto and not re.fullmatch(r"-?[0-9]*,?[0-9]+", texto):
            raise ValidationError("Escribe un número, por ejemplo 80,5.", code="invalid")
        return super().to_python(texto.replace(",", "."))


class ReferenciaForm(forms.Form):
    """Los valores de a y b con los que se compara la proyección oficial.

    presupuesto es el de la empresa: de él sale lo ya guardado. No guarda: la
    vista llama a guardar_valores_referencia, que exige los dos valores o ninguno.
    """

    a_referencia = CampoReferencia(label="Valor de a", required=False)
    b_referencia = CampoReferencia(label="Valor de b", required=False)

    # El error que es de las dos casillas a la vez (id en _referencia.html).
    ID_ERROR_COMUN = "comparar-error"

    def __init__(self, presupuesto, *args, **kwargs):
        super().__init__(*args, **kwargs)
        for nombre, campo in self.fields.items():
            # La tabla muestra el nombre en su encabezado; el lector de pantalla lo lee aquí.
            campo.widget.attrs["aria-label"] = f"Tu {campo.label[0].lower()}{campo.label[1:]}"
            guardado = getattr(presupuesto, nombre)
            if guardado is not None:
                # normalize quita los ceros de sobra; "f" evita que 50 salga como 5E+1.
                campo.initial = f"{guardado.normalize():f}".replace(".", ",")

    def pedir_los_dos(self):
        """Error de las dos casillas: están vacías y no hay nada guardado que quitar."""
        self.add_error(None, "Escribe los dos valores para comparar.")
        for campo in self.fields.values():
            campo.widget.attrs.update(
                {"aria-invalid": "true", "aria-describedby": self.ID_ERROR_COMUN}
            )
        self.fields["a_referencia"].widget.attrs["autofocus"] = True


# Historial de ventas (HU-04, TI-04.2).

# Límite de PositiveIntegerField en PostgreSQL: un número mayor daría error del servidor.
UNIDADES_MAXIMAS = 2147483647


class PeriodoHistoricoForm(forms.Form):
    """Un periodo del historial: su etiqueta y las unidades de cada línea.

    lineas viene de lineas_venta(empresa) (TI-04.1): diccionarios con
    categoria, producto (None si la línea es la categoría) y nombre. Cada
    línea tiene un campo obligatorio de unidades enteras mayores o iguales a 0
    (criterio 3); si la línea no vendió se escribe 0 (criterio 4). No guarda.
    """

    etiqueta = forms.CharField(
        max_length=60,
        label="Nombre del periodo",
        error_messages={"required": "Escribe el nombre del periodo."},
    )

    def __init__(self, lineas, *args, **kwargs):
        super().__init__(*args, **kwargs)
        # Nombre del campo -> línea, en el orden de lineas (para la plantilla).
        self.lineas_campos = {}
        self._claves = {}
        for linea in lineas:
            categoria = linea["categoria"]
            producto = linea["producto"]
            nombre_campo = f"unidades_{categoria.id}_{producto.id if producto else 0}"
            # Con IntegerField, "1.000" se guardaba como 1, sin avisar (F-H1).
            self.fields[nombre_campo] = CampoEntero(
                label=linea["nombre"],
                min_value=0,
                max_value=UNIDADES_MAXIMAS,
                error_messages={
                    "required": "Escribe las unidades; si no vendió, escribe 0.",
                    "min_value": "Las unidades no pueden ser negativas.",
                    "max_value": "El número de unidades es demasiado grande.",
                    "invalid": "Escribe un número entero, sin puntos ni comas, por ejemplo 120.",
                },
            )
            self.lineas_campos[nombre_campo] = linea
            self._claves[nombre_campo] = (categoria.id, producto.id if producto else None)

    def unidades(self):
        """Unidades listas para los servicios: (categoria_id, producto_id o None) -> int."""
        return {clave: self.cleaned_data[campo] for campo, clave in self._claves.items()}

    def grupos(self):
        """Para la plantilla: las casillas de cada categoría (agrupar_casillas)."""
        return agrupar_casillas(self, self.lineas_campos)


# HU-35 (TI-35.1): cambiar la contraseña, con las mismas reglas que la API.


class CambiarClaveForm(PasswordChangeForm):
    """El formulario de Django, pero las reglas de la nueva son las de validar_clave_nueva."""

    def validate_password_for_user(self, user, password_field_name="password2"):
        nueva = self.cleaned_data.get(password_field_name)
        if nueva:
            try:
                # Si la actual es incorrecta, Django ya puso su error y aquí llega None.
                validar_clave_nueva(user, self.cleaned_data.get("old_password"), nueva)
            except ValidationError as error:
                self.add_error(password_field_name, error)


# HU-01 (TI-01.6) y F-A16 (TI-00.6): el contador crea gerentes y elige qué empresas suyas ven.

MENSAJE_CLAVE_SUGERIDA = "Es un gerente nuevo: copia esta contraseña y vuelve a enviar."


class CasillasEmpresas(forms.CheckboxSelectMultiple):
    """Una casilla por empresa. Las de "bloqueadas" (sus pk) no se pueden marcar."""

    bloqueadas = frozenset()

    def create_option(self, name, value, *args, **kwargs):
        opcion = super().create_option(name, value, *args, **kwargs)
        if getattr(value, "value", value) in self.bloqueadas:
            opcion["attrs"]["disabled"] = True
        return opcion


class CampoEmpresas(forms.ModelMultipleChoiceField):
    """Las empresas que verá el gerente. Una ajena se rechaza sin decir cuál es."""

    widget = CasillasEmpresas
    default_error_messages = {
        "required": MENSAJE_FALTA_EMPRESA,
        "invalid_choice": MENSAJE_EMPRESA_AJENA,
        "invalid_pk_value": MENSAJE_EMPRESA_AJENA,
    }

    def __init__(self, **kwargs):
        # Las opciones las pone cada formulario, según el usuario conectado.
        super().__init__(queryset=Empresa.objects.none(), label="Empresas que verá en la app", **kwargs)


class EmpresasGerenteForm(forms.Form):
    """Las empresas de un gerente que ya existe. Puede quedarse sin ninguna."""

    empresas = CampoEmpresas(required=False)

    def __init__(self, empresas, gerente, *args, **kwargs):
        super().__init__(*args, **kwargs)
        campo = self.fields["empresas"]
        campo.queryset = empresas
        campo.initial = set(
            empresas.filter(pk__in=gerente.empresas_asignadas.values("empresa")).values_list("pk", flat=True)
        )
        if not gerente.is_active:
            # D-H7: a un gerente desactivado no se le dan empresas nuevas.
            campo.widget.bloqueadas = set(empresas.values_list("pk", flat=True)) - campo.initial


class GerenteForm(forms.Form):
    """Un gerente nuevo. Si el usuario ya es un gerente activo, queda en gerente_existente
    y no se le muestra ninguna contraseña: la pantalla pregunta si se le da acceso."""

    gerente_existente = None

    usuario = forms.CharField(
        label="Usuario", max_length=150, widget=forms.TextInput(attrs={"autocomplete": "off"}),
    )
    # Se ve a propósito, solo antes de crear: el contador la copia y se la da al gerente.
    # Al abrir la pantalla trae una sugerida; si hay un error, sigue la que se envió.
    clave = forms.CharField(
        label="Contraseña temporal", required=False, strip=False, initial=generar_clave_temporal,
        widget=forms.TextInput(attrs={
            "autocomplete": "off", "autocapitalize": "none", "spellcheck": "false",
        }),
        help_text=(
            "Cópiala y dásela al gerente: después de crearlo no se vuelve a mostrar. "
            "La cambiará la primera vez que entre."
        ),
    )
    empresas = CampoEmpresas()

    def __init__(self, empresas, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["empresas"].queryset = empresas

    def clean(self):
        datos = super().clean()
        nombre = datos.get("usuario")
        existente = buscar_usuario(nombre)
        if existente is not None and es_gerente_activo(existente):
            self.gerente_existente = existente
        if not nombre or existente is not None:
            # Gerente existente: no se le cambia la contraseña (solo el superadministrador puede).
            datos["clave"] = ""
            return datos
        Usuario = get_user_model()
        try:
            for validador in Usuario._meta.get_field("username").validators:
                validador(nombre)
        except ValidationError as error:
            self.add_error("usuario", error)
        clave = datos.get("clave")
        if "clave" not in self.data:
            # Viene del aviso de un gerente existente, que no trae contraseña, con otro
            # usuario. Se sugiere una y no se crea nada hasta que el contador la vea.
            self.data = self.data.copy()
            self.data["clave"] = generar_clave_temporal()
            self.add_error("clave", MENSAJE_CLAVE_SUGERIDA)
        elif not clave:
            self.add_error("clave", MENSAJE_FALTA_CLAVE)
        else:
            try:
                validate_password(clave, user=Usuario(username=nombre))
            except ValidationError as error:
                self.add_error("clave", error)
        return datos


# HU-28 (TI-28.2): disponibilidad por periodo proyectado.


class CampoEntero(forms.IntegerField):
    """Casilla de un número entero: acepta "2 500" y rechaza los puntos y las comas.

    IntegerField quita el ".000" antes de convertir: guardaría "1.000" como 1,
    sin avisar. El espacio sí vale, porque así escribe los miles la web.
    """

    widget = forms.TextInput(attrs={"inputmode": "numeric"})

    def to_python(self, value):
        texto = "" if value is None else "".join(str(value).split())
        if "." in texto:
            raise ValidationError(self.error_messages["invalid"], code="invalid")
        return super().to_python(texto)


class DisponibilidadForm(forms.Form):
    """Cuántas unidades puede ofrecer la empresa: una casilla por periodo proyectado.

    periodos es lo que devuelve obtener_distribucion (numero y etiqueta);
    guardada, lo que devuelve obtener_disponibilidad. Una casilla vacía quita
    el dato; un 0 sí cuenta. No guarda: la vista llama a guardar_disponibilidad
    con disponibilidad().
    """

    def __init__(self, periodos, guardada, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self._campos = {}
        for periodo in periodos:
            numero = periodo["numero"]
            campo = CampoEntero(
                label=periodo["etiqueta"],
                required=False,
                initial=guardada.get(numero),
                min_value=0,
                max_value=UNIDADES_MAXIMAS,
                error_messages={
                    "min_value": "La disponibilidad no puede ser negativa.",
                    "max_value": "El número es demasiado grande.",
                    "invalid": "Escribe un número entero, sin puntos ni comas, por ejemplo 120.",
                },
            )
            # principal.js compara lo escrito con data-guardado para avisar de los cambios sin guardar.
            campo.widget.attrs["data-guardado"] = "" if campo.initial is None else str(campo.initial)
            self._campos[numero] = f"disponibilidad_{numero}"
            self.fields[self._campos[numero]] = campo

    def casilla(self, numero):
        """Para la plantilla: la casilla de un periodo."""
        return self[self._campos[numero]]

    def disponibilidad(self):
        """Lista para guardar_disponibilidad: numero de periodo -> unidades, o None si está vacía."""
        return {numero: self.cleaned_data[campo] for numero, campo in self._campos.items()}
