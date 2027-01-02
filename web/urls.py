from django.contrib.auth.views import LoginView, LogoutView
from django.urls import path

from . import views

urlpatterns = [
    path('', views.inicio, name='inicio'),
    path(
        'login/',
        LoginView.as_view(
            template_name='web/login.html',
            redirect_authenticated_user=True,
        ),
        name='login',
    ),
    # LogoutView de Django 5 solo acepta POST.
    path('logout/', LogoutView.as_view(), name='logout'),
    # HU-01, TI-01.6: cambiar la propia contraseña y gerentes del contador.
    path('cambiar-clave/', views.CambiarClaveView.as_view(), name='cambiar_clave'),
    path('gerentes/', views.gerente_lista, name='gerente_lista'),
    path('gerentes/nuevo/', views.gerente_crear, name='gerente_crear'),
    path('gerentes/<int:usuario_pk>/empresas/', views.gerente_editar, name='gerente_editar'),
    # HU-02: empresas
    path('empresas/', views.empresa_lista, name='empresa_lista'),
    path('empresas/nueva/', views.empresa_crear, name='empresa_crear'),
    path('empresas/<int:pk>/editar/', views.empresa_editar, name='empresa_editar'),
    # F-A18 (TI-00.6): empresa fijada
    path('empresas/<int:pk>/fijar/', views.empresa_fijar, name='empresa_fijar'),
    path('empresas/<int:pk>/soltar/', views.empresa_soltar, name='empresa_soltar'),
    # HU-03 (TI-03.2): categorias y productos
    path('categorias/', views.categoria_empresas, name='categoria_empresas'),
    path('empresas/<int:empresa_pk>/categorias/', views.categoria_lista, name='categoria_lista'),
    path('empresas/<int:empresa_pk>/categorias/nueva/', views.categoria_crear, name='categoria_crear'),
    path('categorias/<int:categoria_pk>/productos/nuevo/', views.producto_crear, name='producto_crear'),
    # HU-04 (TI-04.1): historial de ventas
    path('historial/', views.historial_empresas, name='historial_empresas'),
    path('empresas/<int:empresa_pk>/historial/', views.historial_lista, name='historial_lista'),
    path('empresas/<int:empresa_pk>/historial/nuevo/', views.historial_periodo_nuevo,
         name='historial_periodo_nuevo'),
    path('empresas/<int:empresa_pk>/historial/<int:numero>/editar/', views.historial_periodo_editar,
         name='historial_periodo_editar'),
    path('empresas/<int:empresa_pk>/historial/eliminar-ultimo/', views.historial_eliminar_ultimo,
         name='historial_eliminar_ultimo'),
    # HU-08, TI-08.3: procedimiento de la recta.
    path('proyeccion/', views.proyeccion, name='proyeccion'),
    # HU-09, TI-09.2: proyeccion de unidades.
    path('proyeccion/unidades/', views.proyeccion_unidades, name='proyeccion_unidades'),
    # HU-05: precios
    path('precios/', views.precio_empresas, name='precio_empresas'),
    path('empresas/<int:empresa_pk>/precios/', views.precio_lista, name='precio_lista'),
    # HU-12: participacion
    path('participacion/', views.participacion, name='participacion'),
    # HU-29: descuentos y ventas netas
    path('descuentos/', views.descuentos, name='descuentos'),
    # HU-30: contado y credito
    path('contado-credito/', views.contado_credito, name='contado_credito'),
    # HU-28: disponibilidad por periodo
    path('disponibilidad/', views.disponibilidad, name='disponibilidad'),
    # HU-15: resumen del presupuesto
    path('resumen/', views.resumen, name='resumen'),
    # HU-17: el resumen en PDF
    path('resumen/reporte/', views.resumen_reporte, name='resumen_reporte'),
]
