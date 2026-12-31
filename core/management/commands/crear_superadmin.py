import os

from django.core.exceptions import ValidationError
from django.core.management.base import BaseCommand, CommandError

from core.servicios import crear_superadmin_inicial


class Command(BaseCommand):
    """Lo llama build.sh en cada publicación. Nunca muestra la contraseña."""

    help = (
        "Crea el superadministrador inicial con SUPERADMIN_USUARIO y SUPERADMIN_CLAVE, "
        "solo si todavía no hay ninguno."
    )

    def handle(self, *args, **opciones):
        try:
            usuario = crear_superadmin_inicial(
                os.environ.get("SUPERADMIN_USUARIO"), os.environ.get("SUPERADMIN_CLAVE")
            )
        except ValidationError as error:
            raise CommandError(
                "No se creó el superadministrador. " + " ".join(error.messages)
                + " Revisa SUPERADMIN_USUARIO y SUPERADMIN_CLAVE."
            ) from None
        if usuario is None:
            self.stdout.write("Ya hay un superadministrador: no se cambió nada.")
        else:
            self.stdout.write("Superadministrador inicial creado.")
