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
]
