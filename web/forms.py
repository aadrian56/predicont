from django import forms

from core.models import Empresa
from core.servicios import empresa_tiene_datos

MENSAJE_NOMBRE_REPETIDO = "Ya existe una empresa con ese nombre."
MENSAJE_PERIODO_BLOQUEADO = (
    "No se puede cambiar porque la empresa ya tiene historial de ventas o proyecciones."
)


class EmpresaForm(forms.ModelForm):
    """Datos de la empresa que elige el usuario. La moneda es USD y no se edita."""

    class Meta:
        model = Empresa
        fields = ["nombre", "unidad_medida", "tipo_periodo"]
        labels = {
            "nombre": "Nombre",
            "unidad_medida": "Unidad de medida",
            "tipo_periodo": "Tipo de periodo",
        }
        help_texts = {
            "unidad_medida": "Cómo se cuentan las ventas, por ejemplo unidades, cajas o pares.",
            "tipo_periodo": "Se usa en todos los cálculos de la empresa.",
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
