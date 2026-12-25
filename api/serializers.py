"""Serializadores de la API."""

from rest_framework import serializers
from rest_framework.exceptions import PermissionDenied
from rest_framework_simplejwt.serializers import TokenObtainPairSerializer

from core.models import Empresa
from core.servicios import tiene_clave_temporal

AVISO_CLAVE_TEMPORAL = "Cambia tu contraseña en la web antes de usar la app."


class IniciarSesionSerializer(TokenObtainPairSerializer):
    """El de la librería, pero sin entregar tokens si la contraseña es temporal (HU-18)."""

    def validate(self, attrs):
        # Primero valida usuario y contraseña: si están mal, sigue siendo 401.
        tokens = super().validate(attrs)
        if tiene_clave_temporal(self.user):
            raise PermissionDenied(AVISO_CLAVE_TEMPORAL)
        return tokens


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
