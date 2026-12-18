from decimal import Decimal
from django.conf import settings
from django.core.validators import MinValueValidator
from django.db import models
from django.db.models import Q


class TipoPeriodo(models.TextChoices):
    SEMANAL = "SEMANAL", "Semanal"
    MENSUAL = "MENSUAL", "Mensual"
    TRIMESTRAL = "TRIMESTRAL", "Trimestral"


class PerfilUsuario(models.Model):
    class Rol(models.TextChoices):
        SUPERADMIN = "SUPERADMIN", "Superadministrador"
        CONTADOR = "CONTADOR", "Contador"
        GERENTE = "GERENTE", "Gerente"

    usuario = models.OneToOneField(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="perfil",
    )
    rol = models.CharField(max_length=20, choices=Rol.choices, default=Rol.CONTADOR)

    class Meta:
        verbose_name = "Perfil de usuario"
        verbose_name_plural = "Perfiles de usuario"

    def __str__(self):
        return f"{self.usuario.username} ({self.get_rol_display()})"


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

    def __str__(self):
        return self.nombre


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
        unique_together = ("usuario", "empresa")
        verbose_name = "Empresa asignada"
        verbose_name_plural = "Empresas asignadas"

    def __str__(self):
        return f"{self.usuario.username} -> {self.empresa.nombre}"


class Categoria(models.Model):
    empresa = models.ForeignKey(
        Empresa,
        on_delete=models.CASCADE,
        related_name="categorias",
    )
    nombre = models.CharField(max_length=120)
    precio_promedio = models.DecimalField(
        max_digits=10,
        decimal_places=2,
        null=True,
        blank=True,
        validators=[MinValueValidator(Decimal("0.01"))],
    )
    orden = models.PositiveIntegerField(default=0)

    class Meta:
        unique_together = ("empresa", "nombre")
        ordering = ["orden", "id"]

    def __str__(self):
        return f"{self.empresa.nombre} - {self.nombre}"


class Producto(models.Model):
    categoria = models.ForeignKey(
        Categoria,
        on_delete=models.CASCADE,
        related_name="productos",
    )
    nombre = models.CharField(max_length=120)
    precio = models.DecimalField(
        max_digits=10,
        decimal_places=2,
        validators=[MinValueValidator(Decimal("0.01"))],
    )
    tipo_periodo = models.CharField(
        max_length=20,
        choices=TipoPeriodo.choices,
        null=True,
        blank=True,
    )
    orden = models.PositiveIntegerField(default=0)

    class Meta:
        unique_together = ("categoria", "nombre")
        ordering = ["orden", "id"]

    def __str__(self):
        return f"{self.categoria.nombre} - {self.nombre}"


class VentaHistorica(models.Model):
    empresa = models.ForeignKey(
        Empresa,
        on_delete=models.CASCADE,
        related_name="ventas_historicas",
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
    numero_periodo = models.PositiveIntegerField()
    etiqueta_periodo = models.CharField(max_length=50)
    unidades = models.PositiveIntegerField()

    class Meta:
        ordering = ["numero_periodo"]
        verbose_name = "Venta histórica"
        verbose_name_plural = "Ventas históricas"
        constraints = [
            models.UniqueConstraint(
                fields=["producto", "numero_periodo"],
                condition=Q(producto__isnull=False),
                name="uniq_venta_producto_periodo",
            ),
            models.UniqueConstraint(
                fields=["categoria", "numero_periodo"],
                condition=Q(producto__isnull=True),
                name="uniq_venta_categoria_sin_producto_periodo",
            ),
        ]

    def __str__(self):
        destino = self.producto.nombre if self.producto else self.categoria.nombre
        return f"{destino} | P{self.numero_periodo} ({self.etiqueta_periodo}): {self.unidades}"


class Proyeccion(models.Model):
    class Confiabilidad(models.TextChoices):
        ALTA = "ALTA", "Alta"
        MEDIA = "MEDIA", "Media"
        BAJA = "BAJA", "Baja"

    class Metodo(models.TextChoices):
        IMPAR = "IMPAR", "Abreviado impar"
        PAR = "PAR", "Abreviado par"
        GENERAL = "GENERAL", "Fórmula general"

    empresa = models.ForeignKey(
        Empresa,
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
    n_periodos = models.PositiveIntegerField()
    suma_x = models.DecimalField(max_digits=18, decimal_places=6)
    suma_y = models.DecimalField(max_digits=18, decimal_places=6)
    suma_x2 = models.DecimalField(max_digits=18, decimal_places=6)
    suma_xy = models.DecimalField(max_digits=18, decimal_places=6)
    a = models.DecimalField(max_digits=18, decimal_places=8)
    b = models.DecimalField(max_digits=18, decimal_places=8)
    r2 = models.DecimalField(max_digits=7, decimal_places=6)
    confiabilidad = models.CharField(max_length=10, choices=Confiabilidad.choices)
    ecuacion = models.CharField(max_length=120)
    metodo_usado = models.CharField(max_length=10, choices=Metodo.choices)

    class Meta:
        ordering = ["-fecha_calculo"]
        verbose_name = "Proyección"
        verbose_name_plural = "Proyecciones"

    def __str__(self):
        return f"{self.empresa.nombre} - {self.ecuacion} ({self.fecha_calculo:%d/%m/%Y})"


class DetalleProyeccion(models.Model):
    proyeccion = models.ForeignKey(
        Proyeccion,
        on_delete=models.CASCADE,
        related_name="detalles",
    )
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
    numero_periodo = models.PositiveIntegerField()
    etiqueta_periodo = models.CharField(max_length=50)
    participacion = models.DecimalField(
        max_digits=7,
        decimal_places=4,
        null=True,
        blank=True,
    )
    unidades_proyectadas = models.PositiveIntegerField()
    ventas_brutas = models.DecimalField(max_digits=14, decimal_places=2, default=0)
    ventas_reales = models.PositiveIntegerField(null=True, blank=True)

    class Meta:
        ordering = ["numero_periodo", "id"]
        verbose_name = "Detalle de proyección"
        verbose_name_plural = "Detalles de proyección"

    def __str__(self):
        destino = self.producto.nombre if self.producto else (self.categoria.nombre if self.categoria else "Total")
        return f"{destino} | {self.etiqueta_periodo}: {self.unidades_proyectadas}"
