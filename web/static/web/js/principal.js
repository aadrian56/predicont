/* ==========================================================
   PREDICONT · COMPORTAMIENTO DE LA PLANTILLA BASE (TI-01.3)
========================================================== */

document.addEventListener('DOMContentLoaded', function () {

    // Mostrar u ocultar la contraseña (botón «Ver» del inicio de sesión).
    document.querySelectorAll('[data-mostrar-contrasena]').forEach(function (boton) {
        var campo = document.getElementById(boton.dataset.mostrarContrasena);
        if (!campo) return;

        boton.addEventListener('click', function () {
            var visible = campo.type === 'text';
            campo.type = visible ? 'password' : 'text';
            boton.textContent = visible ? 'Ver' : 'Ocultar';
            boton.setAttribute('aria-pressed', String(!visible));
            campo.focus();
        });
    });

    // Abrir y cerrar el menú lateral en pantallas pequeñas.
    var botonMenu = document.querySelector('[data-abrir-menu]');

    function cambiarMenu(abrir) {
        document.body.classList.toggle('menu-abierto', abrir);
        if (botonMenu) botonMenu.setAttribute('aria-expanded', String(abrir));
    }

    if (botonMenu) {
        botonMenu.addEventListener('click', function () {
            cambiarMenu(!document.body.classList.contains('menu-abierto'));
        });
    }

    document.querySelectorAll('[data-cerrar-menu]').forEach(function (elemento) {
        elemento.addEventListener('click', function () {
            cambiarMenu(false);
        });
    });

    document.addEventListener('keydown', function (evento) {
        if (evento.key === 'Escape') cambiarMenu(false);
    });

});
