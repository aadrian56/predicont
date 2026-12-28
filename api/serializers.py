"""Serializadores de la API."""

from django.core.exceptions import ValidationError
from drf_spectacular.contrib.rest_framework_simplejwt import TokenObtainPairSerializerExtension
from rest_framework import serializers
from rest_framework.exceptions import PermissionDenied
from rest_framework_simplejwt.serializers import PasswordField, TokenObtainPairSerializer

from core.models import Empresa
from core.servicios import cambiar_clave_temporal, tiene_clave_temporal

AVISO_CLAVE_TEMPORAL = "Tu contraseña es temporal: crea la tuya para entrar."
AVISO_CLAVE_PROPIA = "Tu contraseña ya no es temporal: inicia sesión con ella."


class _SesionSerializer(TokenObtainPairSerializer):
    """El de la librería, sin recortar los espacios de la contraseña, como en la web (F-R1)."""

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["password"].trim_whitespace = False


class IniciarSesionSerializer(_SesionSerializer):
    """No entrega tokens si la contraseña es temporal (HU-18)."""

    def validate(self, attrs):
        # Primero valida usuario y contraseña: si están mal, sigue siendo 401.
        tokens = super().validate(attrs)
        if tiene_clave_temporal(self.user):
            raise PermissionDenied(AVISO_CLAVE_TEMPORAL)
        return tokens


class IniciarSesionDocumentacion(TokenObtainPairSerializerExtension):
    """Solo para /api/docs/: qué recibe y qué entrega IniciarSesionSerializer (F-A4).

    drf-spectacular reconoce el serializador de la librería, pero no una subclase:
    sin esto, la respuesta salía vacía. No cambia lo que hace el endpoint.
    """

    target_class = "api.serializers.IniciarSesionSerializer"


class CrearClaveSerializer(_SesionSerializer):
    """Cambia la contraseña temporal por la del usuario y entrega los tokens (HU-35, TI-35.1)."""

    nueva = PasswordField(trim_whitespace=False)
    # Lo que devuelve validate. Se declara para que salga en /api/docs/.
    access = serializers.CharField(read_only=True)
    refresh = serializers.CharField(read_only=True)

    def validate(self, attrs):
        # Primero valida usuario y temporal: si están mal, es 401 y no se revisa la nueva.
        super().validate(attrs)
        if not tiene_clave_temporal(self.user):
            raise PermissionDenied(AVISO_CLAVE_PROPIA)
        try:
            cambiar_clave_temporal(self.user, attrs["password"], attrs["nueva"])
        except ValidationError as error:
            raise serializers.ValidationError({"nueva": error.messages}) from error
        # Los tokens se piden después del cambio: los de la temporal quedan anulados.
        refresh = self.get_token(self.user)
        return {"refresh": str(refresh), "access": str(refresh.access_token)}


# HU-19 (TI-19.1): empresas, datos y proyección. Solo dan formato (sección 7.2):
# los decimales salen como texto y lo que falta, en null.


class EmpresaSerializer(serializers.ModelSerializer):
    class Meta:
        model = Empresa
        fields = ["id", "nombre", "unidad_medida", "moneda", "tipo_periodo"]


class EmpresaListaSerializer(EmpresaSerializer):
    tiene_proyeccion = serializers.BooleanField(read_only=True)

    class Meta(EmpresaSerializer.Meta):
        fields = [*EmpresaSerializer.Meta.fields, "tiene_proyeccion"]


class ProductoDatosSerializer(serializers.Serializer):
    id = serializers.IntegerField()
    nombre = serializers.CharField()
    precio = serializers.DecimalField(max_digits=12, decimal_places=2, allow_null=True)


class CategoriaDatosSerializer(ProductoDatosSerializer):
    """Con productos, el precio va en null y cada producto lleva el suyo."""

    productos = ProductoDatosSerializer(many=True)


class LineaHistorialSerializer(serializers.Serializer):
    categoria_id = serializers.IntegerField()
    producto_id = serializers.IntegerField(allow_null=True)
    nombre = serializers.CharField()
    unidades = serializers.IntegerField(allow_null=True)


class PeriodoHistorialSerializer(serializers.Serializer):
    numero = serializers.IntegerField()
    etiqueta = serializers.CharField()
    total_unidades = serializers.IntegerField()
    lineas = LineaHistorialSerializer(many=True)


class DatosEmpresaSerializer(serializers.Serializer):
    empresa = EmpresaSerializer()
    categorias = CategoriaDatosSerializer(many=True)
    historial = PeriodoHistorialSerializer(many=True)


class PeriodoProyectadoSerializer(serializers.Serializer):
    numero = serializers.IntegerField()
    etiqueta = serializers.CharField()
    unidades = serializers.IntegerField()


class PeriodoTendenciaSerializer(PeriodoProyectadoSerializer):
    """Un periodo vendido: sus unidades y lo que marca la recta, que puede ser negativo."""

    tendencia = serializers.IntegerField()


class ProyeccionSerializer(serializers.Serializer):
    empresa_id = serializers.IntegerField()
    fecha_calculo = serializers.DateTimeField()
    n = serializers.IntegerField()
    suma_x = serializers.DecimalField(max_digits=18, decimal_places=6)
    suma_y = serializers.DecimalField(max_digits=18, decimal_places=6)
    suma_x2 = serializers.DecimalField(max_digits=18, decimal_places=6)
    suma_xy = serializers.DecimalField(max_digits=18, decimal_places=6)
    a = serializers.DecimalField(max_digits=18, decimal_places=8)
    b = serializers.DecimalField(max_digits=18, decimal_places=8)
    ecuacion = serializers.CharField()
    r2 = serializers.DecimalField(max_digits=7, decimal_places=6, allow_null=True)
    confiabilidad = serializers.CharField(allow_null=True)
    pendiente_recalculo = serializers.BooleanField(allow_null=True)
    horizonte = serializers.IntegerField()
    periodos = PeriodoProyectadoSerializer(many=True)
    total_unidades = serializers.IntegerField()
    tendencia = PeriodoTendenciaSerializer(many=True)


# HU-19 (TI-19.2): presupuesto y resumen.


def _monto():
    """Un monto o un porcentaje: texto con 2 decimales, o null si falta un dato.

    Sin límite de dígitos: con el del modelo (14), la suma de varios periodos
    podría pasarse y el endpoint respondería 500.
    """
    return serializers.DecimalField(max_digits=None, decimal_places=2, allow_null=True)


class MontosSerializer(serializers.Serializer):
    """Unidades y montos de un periodo, o de todo el presupuesto."""

    unidades = serializers.IntegerField()
    ventas_brutas = _monto()
    descuento = _monto()
    ventas_netas = _monto()
    contado = _monto()
    credito = _monto()


class LineaPresupuestoSerializer(serializers.Serializer):
    """Una línea en un periodo: un producto, o la categoría si no tiene productos.

    La participación de un producto es dentro de su categoría. El contado y el
    crédito se calculan sobre el total del periodo, por eso no van aquí.
    """

    categoria_id = serializers.IntegerField()
    categoria = serializers.CharField(source="categoria.nombre")
    producto_id = serializers.IntegerField(allow_null=True)
    producto = serializers.CharField(source="producto.nombre", allow_null=True)
    participacion = serializers.DecimalField(max_digits=5, decimal_places=4)
    unidades = serializers.IntegerField()
    ventas_brutas = _monto()
    descuento = _monto()
    ventas_netas = _monto()


class PeriodoPresupuestoSerializer(serializers.Serializer):
    numero = serializers.IntegerField()
    etiqueta = serializers.CharField()
    lineas = LineaPresupuestoSerializer(many=True)
    total = MontosSerializer()


class PresupuestoSerializer(serializers.Serializer):
    empresa_id = serializers.IntegerField()
    fecha_calculo = serializers.DateTimeField()
    pendiente_recalculo = serializers.BooleanField(allow_null=True)
    porcentaje_contado = serializers.DecimalField(max_digits=5, decimal_places=2, allow_null=True)
    lineas_sin_precio = serializers.ListField(child=serializers.CharField())
    mensaje = serializers.CharField(allow_null=True)
    periodos = PeriodoPresupuestoSerializer(many=True)


class PeriodoResumenSerializer(PeriodoProyectadoSerializer, MontosSerializer):
    """Un periodo del resumen: los datos de la proyección más sus montos."""


class IndicadoresSerializer(serializers.Serializer):
    """El crecimiento y el descuento son porcentajes."""

    precio_promedio = _monto()
    crecimiento_ventas_netas = _monto()
    porcentaje_descuento = _monto()
    categoria_lider = serializers.CharField(allow_null=True)


class CuadreSerializer(serializers.Serializer):
    """true si cuadra en todos los periodos, false si no, null si no se puede comprobar."""

    unidades = serializers.BooleanField(allow_null=True)
    descuentos = serializers.BooleanField(allow_null=True)
    contado_credito = serializers.BooleanField(allow_null=True)


class ResumenSerializer(serializers.Serializer):
    empresa_id = serializers.IntegerField()
    fecha_calculo = serializers.DateTimeField()
    ecuacion = serializers.CharField()
    r2 = serializers.DecimalField(max_digits=7, decimal_places=6, allow_null=True)
    confiabilidad = serializers.CharField(allow_null=True)
    pendiente_recalculo = serializers.BooleanField(allow_null=True)
    lineas_sin_precio = serializers.ListField(child=serializers.CharField())
    mensaje = serializers.CharField(allow_null=True)
    periodos = PeriodoResumenSerializer(many=True)
    totales = MontosSerializer()
    indicadores = IndicadoresSerializer()
    cuadre = CuadreSerializer()
