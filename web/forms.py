from django import forms

from core.models import Empresa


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
