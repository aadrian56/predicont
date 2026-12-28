from decimal import Decimal

from django.conf import settings
from django.core.validators import MaxValueValidator, MinValueValidator
from django.db import models
from django.db.models import Q
from django.db.models.functions import Lower


class Rol(models.TextChoices):
    SUPERADMIN = "SUPERADMIN", "Superadministrador"
    CONTADOR = "CONTADOR", "Contador"
    GERENTE = "GERENTE", "Gerente"


class TipoPeriodo(models.TextChoices):
    SEMANAL = "SEMANAL", "Semanal"
    MENSUAL = "MENSUAL", "Mensual"
    TRIMESTRAL = "TRIMESTRAL", "Trimestral"
    ANUAL = "ANUAL", "Anual"


class Empresa(models.Model):
    nombre = models.CharField(max_length=150, unique=True)
    unidad_medida = models.CharField(max_length=50, default="unidades")
    moneda = models.CharField(max_length=10, default="USD")
    tipo_periodo = models.CharField(
        max_length=20,
        choices=TipoPeriodo.choices,
        default=TipoPeriodo.MENSUAL,
    )
    creado_en = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["nombre"]
        verbose_name = "Empresa"
        verbose_name_plural = "Empresas"
        constraints = [
            # HU-02 (D-H3): el nombre no se repite aunque cambien las mayusculas.
            models.UniqueConstraint(
                Lower("nombre"),
                name="uniq_empresa_nombre_sin_mayusculas",
                violation_error_message="Ya existe una empresa con ese nombre.",
            ),
        ]

    def __str__(self):
        return self.nombre


class Categoria(models.Model):
    empresa = models.ForeignKey(
        Empresa,
        on_delete=models.CASCADE,
        related_name="categorias",
    )
    nombre = models.CharField(max_length=120)
    orden = models.PositiveIntegerField(default=0)

    class Meta:
        ordering = ["orden", "id"]
        verbose_name = "Categoría"
        verbose_name_plural = "Categorías"
        constraints = [
            models.UniqueConstraint(
                fields=["empresa", "nombre"],
                name="uniq_categoria_empresa_nombre",
            ),
            # HU-03 (D-H4): el nombre no se repite en la empresa aunque cambien las mayusculas.
            models.UniqueConstraint(
                Lower("nombre"),
                "empresa",
                name="uniq_categoria_empresa_nombre_sin_mayusculas",
                violation_error_message="Ya existe una categoría con ese nombre en esta empresa.",
            ),
        ]

    def __str__(self):
        return f"{self.empresa.nombre} - {self.nombre}"


class Producto(models.Model):
    categoria = models.ForeignKey(
        Categoria,
        on_delete=models.CASCADE,
        related_name="productos",
    )
    nombre = models.CharField(max_length=120)
    orden = models.PositiveIntegerField(default=0)

    class Meta:
        ordering = ["orden", "id"]
        verbose_name = "Producto"
        verbose_name_plural = "Productos"
        constraints = [
            models.UniqueConstraint(
                fields=["categoria", "nombre"],
                name="uniq_producto_categoria_nombre",
            ),
            # HU-03 (D-H4): el nombre no se repite en la categoria aunque cambien las mayusculas.
            models.UniqueConstraint(
                Lower("nombre"),
                "categoria",
                name="uniq_producto_categoria_nombre_sin_mayusculas",
                violation_error_message="Ya existe un producto con ese nombre en esta categoría.",
            ),
        ]

    def __str__(self):
        return f"{self.categoria.nombre} - {self.nombre}"


class Presupuesto(models.Model):
    class ModoParticipacion(models.TextChoices):
        CALCULADA = "CALCULADA", "Calculada"
        MANUAL = "MANUAL", "Manual"

    empresa = models.ForeignKey(
        Empresa,
        on_delete=models.CASCADE,
        related_name="presupuestos",
    )
    nombre = models.CharField(max_length=150, default="Presupuesto principal")
    horizonte = models.PositiveSmallIntegerField(
        default=3,
        validators=[MinValueValidator(1), MaxValueValidator(12)],
    )
    modo_participacion = models.CharField(
        max_length=15,
        choices=ModoParticipacion.choices,
        default=ModoParticipacion.CALCULADA,
    )
    porcentaje_contado = models.DecimalField(
        max_digits=5,
        decimal_places=2,
        null=True,
        blank=True,
        validators=[MinValueValidator(Decimal("0.00")), MaxValueValidator(Decimal("100.00"))],
    )
    a_referencia = models.DecimalField(
        max_digits=18,
        decimal_places=8,
        null=True,
        blank=True,
    )
    b_referencia = models.DecimalField(
        max_digits=18,
        decimal_places=8,
        null=True,
        blank=True,
    )
    pendiente_recalculo = models.BooleanField(default=False)
    creado_en = models.DateTimeField(auto_now_add=True)
    actualizado_en = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["empresa", "nombre"]
        verbose_name = "Presupuesto"
        verbose_name_plural = "Presupuestos"
        constraints = [
            models.UniqueConstraint(
                fields=["empresa", "nombre"],
                name="uniq_presupuesto_empresa_nombre",
            ),
        ]

    def __str__(self):
        return f"{self.empresa.nombre} - {self.nombre}"


class PeriodoHistorico(models.Model):
    presupuesto = models.ForeignKey(
        Presupuesto,
        on_delete=models.CASCADE,
        related_name="periodos_historicos",
    )
    numero = models.PositiveIntegerField(validators=[MinValueValidator(1)])
    etiqueta = models.CharField(max_length=60)

    class Meta:
        ordering = ["numero"]
        verbose_name = "Periodo histórico"
        verbose_name_plural = "Periodos históricos"
        constraints = [
            models.UniqueConstraint(
                fields=["presupuesto", "numero"],
                name="uniq_periodo_presupuesto_numero",
            ),
        ]

    def __str__(self):
        return f"{self.presupuesto.nombre} | X={self.numero} ({self.etiqueta})"


class VentaHistorica(models.Model):
    periodo = models.ForeignKey(
        PeriodoHistorico,
        on_delete=models.CASCADE,
        related_name="ventas",
    )
    categoria = models.ForeignKey(
        Categoria,
        on_delete=models.CASCADE,
        related_name="ventas_historicas",
    )
    producto = models.ForeignKey(
        Producto,
        on_delete=models.CASCADE,
        null=True,
        blank=True,
        related_name="ventas_historicas",
    )
    unidades = models.PositiveIntegerField(default=0)

    class Meta:
        ordering = ["periodo__numero", "categoria", "producto"]
        verbose_name = "Venta histórica"
        verbose_name_plural = "Ventas históricas"
        constraints = [
            models.UniqueConstraint(
                fields=["periodo", "producto"],
                condition=Q(producto__isnull=False),
                name="uniq_venta_periodo_producto",
            ),
            models.UniqueConstraint(
                fields=["periodo", "categoria"],
                condition=Q(producto__isnull=True),
                name="uniq_venta_periodo_categoria_sin_producto",
            ),
        ]

    def __str__(self):
        destino = self.producto.nombre if self.producto else self.categoria.nombre
        return f"{destino} | X={self.periodo.numero}: {self.unidades}"


class PrecioLinea(models.Model):
    presupuesto = models.ForeignKey(
        Presupuesto,
        on_delete=models.CASCADE,
        related_name="precios",
    )
    categoria = models.ForeignKey(
        Categoria,
        on_delete=models.CASCADE,
        related_name="precios",
    )
    producto = models.ForeignKey(
        Producto,
        on_delete=models.CASCADE,
        null=True,
        blank=True,
        related_name="precios",
    )
    precio = models.DecimalField(
        max_digits=12,
        decimal_places=2,
        validators=[MinValueValidator(Decimal("0.01"))],
    )

    class Meta:
        verbose_name = "Precio de línea"
        verbose_name_plural = "Precios de líneas"
        constraints = [
            models.UniqueConstraint(
                fields=["presupuesto", "producto"],
                condition=Q(producto__isnull=False),
                name="uniq_precio_presupuesto_producto",
            ),
            models.UniqueConstraint(
                fields=["presupuesto", "categoria"],
                condition=Q(producto__isnull=True),
                name="uniq_precio_presupuesto_categoria_sin_producto",
            ),
            # HU-05: la base de datos tampoco acepta precios de 0 o negativos.
            models.CheckConstraint(
                condition=Q(precio__gt=0),
                name="precio_linea_mayor_que_cero",
                violation_error_message="El precio debe ser mayor que 0.",
            ),
        ]

    def __str__(self):
        destino = self.producto.nombre if self.producto else self.categoria.nombre
        return f"{destino}: {self.precio}"


class ParticipacionManual(models.Model):
    presupuesto = models.ForeignKey(
        Presupuesto,
        on_delete=models.CASCADE,
        related_name="participaciones_manuales",
    )
    categoria = models.ForeignKey(
        Categoria,
        on_delete=models.CASCADE,
        related_name="participaciones_manuales",
    )
    producto = models.ForeignKey(
        Producto,
        on_delete=models.CASCADE,
        null=True,
        blank=True,
        related_name="participaciones_manuales",
    )
    porcentaje = models.DecimalField(
        max_digits=5,
        decimal_places=4,
        validators=[MinValueValidator(Decimal("0.0000")), MaxValueValidator(Decimal("1.0000"))],
    )

    class Meta:
        verbose_name = "Participación manual"
        verbose_name_plural = "Participaciones manuales"
        constraints = [
            models.UniqueConstraint(
                fields=["presupuesto", "producto"],
                condition=Q(producto__isnull=False),
                name="uniq_participacion_presupuesto_producto",
            ),
            models.UniqueConstraint(
                fields=["presupuesto", "categoria"],
                condition=Q(producto__isnull=True),
                name="uniq_participacion_presupuesto_categoria_sin_producto",
            ),
        ]

    def __str__(self):
        destino = self.producto.nombre if self.producto else self.categoria.nombre
        return f"{destino}: {self.porcentaje}"


class Proyeccion(models.Model):
    class Confiabilidad(models.TextChoices):
        ALTA = "ALTA", "Alta"
        MEDIA = "MEDIA", "Media"
        BAJA = "BAJA", "Baja"
        NO_APLICA = "NO_APLICA", "No aplica"

    presupuesto = models.ForeignKey(
        Presupuesto,
        on_delete=models.CASCADE,
        related_name="proyecciones",
    )
    creado_por = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="proyecciones_creadas",
    )
    fecha_calculo = models.DateTimeField(auto_now_add=True)
    n = models.PositiveIntegerField()
    suma_x = models.DecimalField(max_digits=18, decimal_places=6)
    suma_y = models.DecimalField(max_digits=18, decimal_places=6)
    suma_x2 = models.DecimalField(max_digits=18, decimal_places=6)
    suma_xy = models.DecimalField(max_digits=18, decimal_places=6)
    a = models.DecimalField(max_digits=18, decimal_places=8)
    b = models.DecimalField(max_digits=18, decimal_places=8)
    r2 = models.DecimalField(max_digits=7, decimal_places=6, null=True, blank=True)
    confiabilidad = models.CharField(
        max_length=12,
        choices=Confiabilidad.choices,
        default=Confiabilidad.NO_APLICA,
    )
    horizonte = models.PositiveSmallIntegerField(
        validators=[MinValueValidator(1), MaxValueValidator(12)],
    )
    vigente = models.BooleanField(default=True)

    class Meta:
        ordering = ["-fecha_calculo"]
        verbose_name = "Proyección"
        verbose_name_plural = "Proyecciones"

    def __str__(self):
        return f"{self.presupuesto.nombre} | a={self.a}, b={self.b} ({self.fecha_calculo:%d/%m/%Y})"


class DetalleProyeccion(models.Model):
    proyeccion = models.ForeignKey(
        Proyeccion,
        on_delete=models.CASCADE,
        related_name="detalles",
    )
    numero_periodo = models.PositiveIntegerField()
    etiqueta = models.CharField(max_length=60)
    categoria = models.ForeignKey(
        Categoria,
        on_delete=models.CASCADE,
        null=True,
        blank=True,
        related_name="detalles_proyeccion",
    )
    producto = models.ForeignKey(
        Producto,
        on_delete=models.CASCADE,
        null=True,
        blank=True,
        related_name="detalles_proyeccion",
    )
    # Obligatoria; la fila del total lleva 1.0000 (respuesta a D-H1).
    participacion = models.DecimalField(
        max_digits=5,
        decimal_places=4,
    )
    unidades = models.PositiveIntegerField()
    # HU-01 (TI-01.4): montos del Sprint 2. Quedan vacíos, no en 0, si falta un dato (sección 4).
    ventas_brutas = models.DecimalField(max_digits=14, decimal_places=2, null=True, blank=True)
    descuento = models.DecimalField(max_digits=14, decimal_places=2, null=True, blank=True)
    ventas_netas = models.DecimalField(max_digits=14, decimal_places=2, null=True, blank=True)
    contado = models.DecimalField(max_digits=14, decimal_places=2, null=True, blank=True)
    credito = models.DecimalField(max_digits=14, decimal_places=2, null=True, blank=True)
    # HU-28 (TI-28.1): solo en la fila del total. Vacío si no hay disponibilidad registrada, 0 si alcanza.
    faltante_disponibilidad = models.PositiveIntegerField(null=True, blank=True)

    class Meta:
        ordering = ["numero_periodo", "id"]
        verbose_name = "Detalle de proyección"
        verbose_name_plural = "Detalles de proyección"
        constraints = [
            models.UniqueConstraint(
                fields=["proyeccion", "numero_periodo", "categoria", "producto"],
                nulls_distinct=False,
                name="uniq_detalle_proyeccion_periodo_linea",
            ),
        ]

    def __str__(self):
        destino = self.producto.nombre if self.producto else (self.categoria.nombre if self.categoria else "Total")
        return f"{destino} | X={self.numero_periodo}: {self.unidades}"


class DescuentoLinea(models.Model):
    presupuesto = models.ForeignKey(
        Presupuesto,
        on_delete=models.CASCADE,
        related_name="descuentos",
    )
    categoria = models.ForeignKey(
        Categoria,
        on_delete=models.CASCADE,
        related_name="descuentos",
    )
    producto = models.ForeignKey(
        Producto,
        on_delete=models.CASCADE,
        null=True,
        blank=True,
        related_name="descuentos",
    )
    numero_periodo = models.PositiveIntegerField(validators=[MinValueValidator(1)])
    porcentaje = models.DecimalField(
        max_digits=5,
        decimal_places=2,
        validators=[MinValueValidator(Decimal("0.00")), MaxValueValidator(Decimal("100.00"))],
    )

    class Meta:
        ordering = ["numero_periodo", "id"]
        verbose_name = "Descuento por línea"
        verbose_name_plural = "Descuentos por línea"
        constraints = [
            models.UniqueConstraint(
                fields=["presupuesto", "producto", "numero_periodo"],
                condition=Q(producto__isnull=False),
                name="uniq_descuento_presupuesto_producto_periodo",
            ),
            models.UniqueConstraint(
                fields=["presupuesto", "categoria", "numero_periodo"],
                condition=Q(producto__isnull=True),
                name="uniq_descuento_presupuesto_categoria_sin_producto_periodo",
            ),
        ]

    def __str__(self):
        destino = self.producto.nombre if self.producto else self.categoria.nombre
        return f"{destino} | X={self.numero_periodo}: {self.porcentaje} %"


class Disponibilidad(models.Model):
    """Unidades que puede ofrecer la empresa en un periodo proyectado (HU-28).

    Sin fila no hay dato y el periodo no se compara; un 0 sí es un dato.
    """

    presupuesto = models.ForeignKey(
        Presupuesto,
        on_delete=models.CASCADE,
        related_name="disponibilidades",
    )
    numero_periodo = models.PositiveIntegerField(validators=[MinValueValidator(1)])
    unidades = models.PositiveIntegerField()

    class Meta:
        ordering = ["numero_periodo"]
        verbose_name = "Disponibilidad"
        verbose_name_plural = "Disponibilidades"
        constraints = [
            models.UniqueConstraint(
                fields=["presupuesto", "numero_periodo"],
                name="uniq_disponibilidad_presupuesto_periodo",
            ),
        ]

    def __str__(self):
        return f"{self.presupuesto.nombre} | X={self.numero_periodo}: {self.unidades}"


class PerfilUsuario(models.Model):
    usuario = models.OneToOneField(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="perfil",
    )
    rol = models.CharField(max_length=20, choices=Rol.choices)
    # Se activa cuando otra persona le pone la contraseña y se apaga cuando él la cambia (TI-01.6).
    debe_cambiar_clave = models.BooleanField(default=False)

    class Meta:
        verbose_name = "Perfil de usuario"
        verbose_name_plural = "Perfiles de usuario"

    def __str__(self):
        return f"{self.usuario.username} ({self.get_rol_display()})"


class UsuarioEmpresa(models.Model):
    usuario = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="empresas_asignadas",
    )
    empresa = models.ForeignKey(
        Empresa,
        on_delete=models.CASCADE,
        related_name="usuarios_asignados",
    )

    class Meta:
        verbose_name = "Empresa asignada"
        verbose_name_plural = "Empresas asignadas"
        constraints = [
            models.UniqueConstraint(
                fields=["usuario", "empresa"],
                name="uniq_usuario_empresa",
            ),
        ]

    def __str__(self):
        return f"{self.usuario.username} - {self.empresa.nombre}"
