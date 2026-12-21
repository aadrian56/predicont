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
    # HU-02: empresas
    path('empresas/', views.empresa_lista, name='empresa_lista'),
    path('empresas/nueva/', views.empresa_crear, name='empresa_crear'),
    path('empresas/<int:pk>/editar/', views.empresa_editar, name='empresa_editar'),
    # HU-08, TI-08.3: procedimiento de la recta.
    path('proyeccion/', views.proyeccion, name='proyeccion'),
    # HU-09, TI-09.2: proyeccion de unidades.
    path('proyeccion/unidades/', views.proyeccion_unidades, name='proyeccion_unidades'),
    # HU-05: precios
    path('precios/', views.precio_empresas, name='precio_empresas'),
    path('empresas/<int:empresa_pk>/precios/', views.precio_lista, name='precio_lista'),
    # HU-12: participacion
    path('participacion/', views.participacion, name='participacion'),
]
