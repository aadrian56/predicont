from django import forms
from django.contrib import admin
from django.contrib.auth import get_user_model
from django.contrib.auth.admin import UserAdmin
from django.contrib.auth.forms import AdminUserCreationForm, UserChangeForm

from .models import (
    Categoria,
    DescuentoLinea,
    DetalleProyeccion,
    Disponibilidad,
    Empresa,
    ParticipacionManual,
    PerfilUsuario,
    PeriodoHistorico,
    PrecioLinea,
    Presupuesto,
    Producto,
    Proyeccion,
    Rol,
    UsuarioEmpresa,
    VentaHistorica,
)
from .servicios import buscar_usuario, marcar_clave_temporal, rol_usuario, tiene_clave_temporal

admin.site.register([
    Empresa,
    Categoria,
    Producto,
    Presupuesto,
    PeriodoHistorico,
    VentaHistorica,
    PrecioLinea,
    ParticipacionManual,
    Proyeccion,
    DetalleProyeccion,
    DescuentoLinea,
    Disponibilidad,
])


# HU-01 (TI-01.5): el superadministrador administra los usuarios desde aquí.

MENSAJE_USUARIO_REPETIDO = "Ya existe un usuario con ese nombre."


class _NombreSinRepetir:
    """"Pedro" y "pedro" son el mismo usuario; Django no lo revisa al editar."""

    def clean_username(self):
        nombre = self.cleaned_data.get("username")
        otro = buscar_usuario(nombre)
        if otro is not None and otro.pk != self.instance.pk:
            raise forms.ValidationError(MENSAJE_USUARIO_REPETIDO)
        return nombre


class UsuarioCrearForm(_NombreSinRepetir, AdminUserCreationForm):
    pass


class UsuarioCambiarForm(_NombreSinRepetir, UserChangeForm):
    pass


class PerfilUsuarioInline(admin.StackedInline):
    model = PerfilUsuario
    fields = ["rol", "clave_temporal"]
    readonly_fields = ["clave_temporal"]
    can_delete = False
    min_num = 1
    max_num = 1
    verbose_name = "Rol"
    verbose_name_plural = "Rol"

    @admin.display(description="Debe cambiar la contraseña", boolean=True)
    def clave_temporal(self, perfil):
        return perfil.debe_cambiar_clave


class UsuarioEmpresaInline(admin.TabularInline):
    model = UsuarioEmpresa
    extra = 1
    verbose_name = "Empresa asignada"
    verbose_name_plural = "Empresas asignadas"


class UsuarioAdmin(UserAdmin):
    form = UsuarioCambiarForm
    add_form = UsuarioCrearForm
    inlines = [PerfilUsuarioInline, UsuarioEmpresaInline]
    list_display = ("username", "first_name", "last_name", "rol", "is_active")
    list_filter = ("perfil__rol", "is_active")
    # Los permisos de Django no se editan: los decide el rol al guardar.
    fieldsets = (
        (None, {"fields": ("username", "password")}),
        ("Datos personales", {"fields": ("first_name", "last_name", "email")}),
        ("Estado", {"fields": ("is_active",)}),
        ("Fechas", {"fields": ("last_login", "date_joined")}),
    )
    readonly_fields = ("last_login", "date_joined")

    @admin.display(description="Rol")
    def rol(self, usuario):
        rol = rol_usuario(usuario)
        return rol.label if rol else "Sin rol"

    def save_related(self, request, form, formsets, change):
        """Al crear un usuario, su contraseña la puso otra persona: queda temporal (TI-01.6)."""
        super().save_related(request, form, formsets, change)
        usuario = form.instance
        # Se lee el rol recién guardado, no el que pudo quedar en memoria antes de guardar.
        es_superadmin = PerfilUsuario.objects.filter(usuario=usuario, rol=Rol.SUPERADMIN).exists()
        if usuario.is_staff != es_superadmin or usuario.is_superuser != es_superadmin:
            usuario.is_staff = usuario.is_superuser = es_superadmin
            usuario.save(update_fields=["is_staff", "is_superuser"])
        if not change:
            marcar_clave_temporal(usuario, True)

    def user_change_password(self, request, id, form_url=""):
        """Si el superadministrador le cambia la contraseña a otro, queda temporal (TI-01.6)."""
        respuesta = super().user_change_password(request, id, form_url)
        if request.method == "POST" and respuesta.status_code == 302:
            usuario = Usuario.objects.get(pk=id)
            # Si la cambió para sí mismo, no es temporal.
            marcar_clave_temporal(usuario, usuario.pk != request.user.pk)
        return respuesta


Usuario = get_user_model()
admin.site.unregister(Usuario)
admin.site.register(Usuario, UsuarioAdmin)


# Mientras tenga contraseña temporal, solo puede abrir "Cambiar contraseña" en la web (TI-01.6).
_permiso_admin = admin.site.has_permission


def _permiso_sin_clave_temporal(request):
    return _permiso_admin(request) and not tiene_clave_temporal(request.user)


admin.site.has_permission = _permiso_sin_clave_temporal
