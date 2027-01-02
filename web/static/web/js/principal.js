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

    // Suma en vivo de un grupo de porcentajes (participación manual).
    // Es solo una ayuda: el servidor valida la suma al guardar.
    // Se suma en centésimos enteros para no arrastrar errores de decimales.
    function centesimos(texto) {
        var limpio = texto.trim().replace(',', '.');
        if (limpio === '') return 0;
        return /^(\d+\.?\d*|\.\d+)$/.test(limpio) ? Math.round(Number(limpio) * 100) : NaN;
    }

    function comoPorcentaje(valor) {
        return (valor / 100).toFixed(2).replace('.', ',') + ' %';
    }

    // Prepara la suma de una tarjeta. Devuelve cómo actualizarla y si está completa.
    function prepararGrupo(grupo) {
        var campos = Array.from(grupo.querySelectorAll('input'));
        var salida = grupo.querySelector('[data-suma-total]');
        var titulo = document.getElementById(grupo.getAttribute('aria-labelledby'));

        function sumar() {
            return campos.reduce(function (total, campo) {
                return total + centesimos(campo.value);
            }, 0);
        }

        return {
            campos: campos,
            nombre: titulo.textContent.trim(),
            suma100: function () { return sumar() === 10000; },
            actualizar: function () {
                var suma = sumar();
                var texto;
                if (isNaN(suma)) {
                    texto = 'No se puede sumar: revisa los números escritos';
                } else if (suma === 10000) {
                    texto = '✓ Suma: 100,00 %';
                } else {
                    texto = 'Suma: ' + comoPorcentaje(suma) + ', ' +
                        (suma < 10000 ? 'falta ' : 'sobra ') + comoPorcentaje(Math.abs(10000 - suma));
                }
                salida.textContent = texto;
                salida.classList.toggle('suma-correcta', suma === 10000);
                salida.hidden = false;
            }
        };
    }

    // Mensaje de error de una casilla, o '' si está bien. Los textos y los
    // límites vienen del formulario de Django en los atributos data- de la casilla.
    // Una casilla opcional no trae el texto de obligatorio: vacía está bien.
    function errorDe(campo) {
        var datos = campo.dataset;
        var limpio = campo.value.trim().replace(',', '.');
        if (limpio === '') return datos.errorRequerido || '';
        if (!/^-?(\d+\.?\d*|\.\d+)$/.test(limpio)) return datos.errorInvalido;
        if (Number(limpio) < Number(datos.minimo) || Number(limpio) > Number(datos.maximo)) {
            return datos.errorRango;
        }
        var decimales = (limpio.split('.')[1] || '').length;
        return decimales > Number(datos.decimales) ? datos.errorDecimales : '';
    }

    // Muestra o quita el error. Usa el mismo elemento que el servidor, para no repetirlo.
    function mostrarError(campo, mensaje) {
        var id = campo.id + '_error';
        var aviso = document.getElementById(id);
        if (!mensaje) {
            if (aviso) aviso.remove();
            campo.removeAttribute('aria-invalid');
            campo.removeAttribute('aria-describedby');
            return;
        }
        if (!aviso) {
            aviso = document.createElement('small');
            aviso.className = 'error-campo';
            aviso.id = id;
            campo.parentElement.appendChild(aviso);
        }
        aviso.textContent = mensaje;
        campo.setAttribute('aria-invalid', 'true');
        campo.setAttribute('aria-describedby', id);
    }

    // Avisos antes de guardar porcentajes: la participación manual, con grupos que
    // deben sumar 100 %, y el porcentaje de contado, sin grupos ni lista de pendientes.
    document.querySelectorAll('[data-porcentajes]').forEach(function (formulario) {
        var grupos = Array.from(formulario.querySelectorAll('[data-suma-grupo]')).map(prepararGrupo);
        var campos = Array.from(formulario.querySelectorAll('.campo-porcentaje input'));
        var pendientes = formulario.querySelector('[data-pendientes]');
        var pulsando = false;

        document.addEventListener('pointerdown', function () { pulsando = true; }, true);
        document.addEventListener('pointerup', function () { pulsando = false; }, true);
        document.addEventListener('pointercancel', function () { pulsando = false; }, true);

        function actualizar() {
            var nombres = grupos.filter(function (grupo) {
                return !grupo.suma100() || grupo.campos.some(errorDe);
            }).map(function (grupo) { return grupo.nombre; });
            var texto = nombres.length ? 'Antes de guardar, revisa: ' + nombres.join(', ') : '';
            // Solo se cambia si es distinto, para que el lector de pantalla no lo repita.
            if (pendientes && pendientes.textContent !== texto) pendientes.textContent = texto;
            grupos.forEach(function (grupo) { grupo.actualizar(); });
        }

        campos.forEach(function (campo) {
            campo.addEventListener('input', function () {
                // Una casilla vacía no se marca mientras se escribe, sino al salir de ella.
                mostrarError(campo, campo.value.trim() === '' ? '' : errorDe(campo));
                actualizar();
            });
            campo.addEventListener('blur', function () {
                function avisar() { mostrarError(campo, errorDe(campo)); }
                // Con el ratón se espera a que termine el clic: si el aviso saliera
                // antes, movería el botón que se está pulsando y el clic se perdería.
                if (pulsando) {
                    document.addEventListener('pointerup', function () { setTimeout(avisar); }, { once: true });
                } else {
                    avisar();
                }
            });
        });

        // El clic también cubre la tecla Enter. Los demás botones no pasan por aquí.
        formulario.querySelector('[data-guardar-porcentajes]').addEventListener('click', function (evento) {
            campos.forEach(function (campo) { mostrarError(campo, errorDe(campo)); });
            actualizar();
            var revisar = campos.find(errorDe);
            if (!revisar) {
                var grupo = grupos.find(function (uno) { return !uno.suma100(); });
                revisar = grupo && grupo.campos[0];
            }
            if (revisar) {
                evento.preventDefault();
                revisar.focus();
            }
        });

        actualizar();
        // Al volver con «Atrás», el navegador puede reponer lo escrito después de cargar.
        window.addEventListener('pageshow', actualizar);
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
