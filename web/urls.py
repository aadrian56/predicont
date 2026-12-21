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
]
