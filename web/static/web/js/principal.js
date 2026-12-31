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

    // Copiar la contraseña temporal sugerida (F-A16). Sin JavaScript el botón no sale.
    document.querySelectorAll('[data-copiar]').forEach(function (boton) {
        var campo = document.getElementById(boton.dataset.copiar);
        if (!campo) return;

        function avisar(copiada) {
            boton.textContent = copiada ? 'Copiada' : 'Cópiala a mano';
            setTimeout(function () { boton.textContent = 'Copiar'; }, 2000);
        }

        // Para cuando el navegador no da permiso o la página no va por https.
        function copiarSeleccion() {
            campo.select();
            avisar(document.execCommand('copy'));
        }

        boton.addEventListener('click', function () {
            if (!navigator.clipboard) return copiarSeleccion();
            navigator.clipboard.writeText(campo.value).then(function () { avisar(true); }, copiarSeleccion);
        });
        boton.hidden = false;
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
        var resultado = salida.querySelector('strong');
        var titulo = document.getElementById(grupo.getAttribute('aria-labelledby'));

        function sumar() {
            return campos.reduce(function (total, campo) {
                return total + centesimos(campo.value);
            }, 0);
        }

        // Suma 100 % y ninguna casilla está vacía ni tiene error.
        function completo() { return sumar() === 10000 && !campos.some(errorDe); }

        return {
            campos: campos,
            nombre: titulo.textContent.trim(),
            completo: completo,
            actualizar: function () {
                var suma = sumar();
                var texto;
                if (isNaN(suma)) {
                    texto = 'Revisa los números escritos';
                } else if (suma === 10000) {
                    texto = completo() ? '✓ 100,00 %' : '100,00 % · revisa las casillas';
                } else {
                    var diferencia = Math.abs(10000 - suma);
                    texto = comoPorcentaje(suma) + ' · ' + (suma < 10000 ? 'falta' : 'sobra') +
                        (diferencia === 100 ? ' ' : 'n ') + comoPorcentaje(diferencia);
                }
                resultado.textContent = texto;
                salida.classList.toggle('suma-correcta', completo());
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
            var nombres = grupos.filter(function (grupo) { return !grupo.completo(); })
                .map(function (grupo) { return grupo.nombre; });
            var texto = nombres.length ? 'Falta completar: ' + nombres.join(', ') + '.' : '';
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
            // El primer error que se ve: en el primer cuadro sin completar, su casilla con
            // error o, si lo que falla es la suma, la primera. Sin cuadros, la casilla con error.
            var grupo = grupos.find(function (uno) { return !uno.completo(); });
            var revisar = (grupo ? grupo.campos : campos).find(errorDe) || (grupo && grupo.campos[0]);
            if (revisar) {
                evento.preventDefault();
                revisar.focus();
            }
        });

        actualizar();
        // Al volver con «Atrás», el navegador puede reponer lo escrito después de cargar.
        window.addEventListener('pageshow', actualizar);
    });

    // Cambios sin guardar (F-A23): lo escrito se compara con lo guardado, que viene en
    // data-guardado. Con data-cambios="vacio-es-cero", vacío y 0 valen lo mismo. Con "enteros"
    // ("Disponibilidad", F-A24) no, y "1 200" es igual a "1200", como lo lee el servidor.
    document.querySelectorAll('form[data-cambios]').forEach(function (formulario) {
        var campos = Array.from(formulario.querySelectorAll('[data-guardado]'));
        var avisos = Array.from(document.querySelectorAll('[data-sin-guardar]'));
        var vacio = formulario.dataset.cambios === 'vacio-es-cero' ? 0 : '';
        var enteros = formulario.dataset.cambios === 'enteros';
        var hayCambios = false;
        var guardando = false;

        // El número escrito, o el mismo texto si no es un número.
        function valor(texto) {
            if (enteros) {
                var junto = texto.replace(/\s/g, '');
                return /^\d+$/.test(junto) ? Number(junto) : junto;
            }
            var limpio = texto.trim().replace(',', '.');
            if (limpio === '') return vacio;
            return /^-?(\d+\.?\d*|\.\d+)$/.test(limpio) ? Number(limpio) : limpio;
        }

        function revisar() {
            hayCambios = campos.some(function (campo) {
                return valor(campo.value) !== valor(campo.dataset.guardado);
            });
            formulario.classList.toggle('con-cambios', hayCambios);
            avisos.forEach(function (aviso) { aviso.hidden = !hayCambios; });
        }

        campos.forEach(function (campo) {
            campo.addEventListener('input', function () {
                var antes = hayCambios;
                campo.parentElement.classList.toggle('con-descuento', valor(campo.value) > 0);
                revisar();
                // "Guardar" acaba de quedar fijo abajo: que no tape esta casilla.
                if (hayCambios && !antes) campo.scrollIntoView({ block: 'nearest', inline: 'nearest' });
            });
        });

        // Si hay errores no se envía, y al salir se sigue preguntando.
        formulario.addEventListener('submit', function () { guardando = true; });
        window.addEventListener('beforeunload', function (evento) {
            if (!hayCambios || guardando) return;
            evento.preventDefault();
            evento.returnValue = '';
        });

        revisar();
        // Al volver con «Atrás», el navegador puede reponer lo escrito después de cargar.
        window.addEventListener('pageshow', function () {
            guardando = false;
            revisar();
        });
    });

    // Subtotal de cada categoría y total del periodo, al agregar o editar uno (F-A19).
    // Son solo una ayuda: sin JavaScript no se ven, y el servidor valida cada número.
    function unidades(campo) {
        var limpio = campo.value.replace(/\s/g, '');
        if (limpio === '') return 0;
        return /^\d+$/.test(limpio) ? Number(limpio) : NaN;
    }

    document.querySelectorAll('[data-suma-unidades]').forEach(function (formulario) {
        var medida = formulario.dataset.sumaUnidades;
        var total = formulario.querySelector('[data-total]');
        var cuadros = Array.from(formulario.querySelectorAll('.cuadro-categoria'));

        function mostrar(salida, suma) {
            // Con un número mal escrito no hay suma: se pone "—", no un total equivocado.
            salida.textContent = isNaN(suma)
                ? '—'
                : String(suma).replace(/\B(?=(\d{3})+$)/g, ' ') + ' ' + medida;
        }

        function actualizar() {
            var sumaTotal = cuadros.reduce(function (acumulado, cuadro) {
                var suma = Array.from(cuadro.querySelectorAll('input')).reduce(function (parcial, campo) {
                    return parcial + unidades(campo);
                }, 0);
                var salida = cuadro.querySelector('[data-subtotal]');
                mostrar(salida, suma);
                salida.hidden = false;
                return acumulado + suma;
            }, 0);
            mostrar(total.querySelector('strong'), sumaTotal);
            total.hidden = false;
        }

        formulario.addEventListener('input', actualizar);
        actualizar();
        // Al volver con «Atrás», el navegador puede reponer lo escrito después de cargar.
        window.addEventListener('pageshow', actualizar);
    });

    // La gráfica del historial empieza en lo más reciente, que está a la derecha.
    document.querySelectorAll('[data-al-final]').forEach(function (cuadro) {
        cuadro.scrollLeft = cuadro.scrollWidth;
    });

    // "Por categoría y producto" (F-A21): se ve solo la tabla elegida. El botón ya dice
    // cuál es, por eso se oculta su título. Sin JavaScript se ven las dos.
    document.querySelectorAll('[data-elegir-tabla]').forEach(function (grupo) {
        var botones = Array.from(grupo.querySelectorAll('button'));

        function parte(boton) {
            return document.getElementById(boton.getAttribute('aria-controls'));
        }

        function elegir(elegido) {
            botones.forEach(function (boton) {
                boton.setAttribute('aria-pressed', String(boton === elegido));
                parte(boton).hidden = boton !== elegido;
            });
        }

        botones.forEach(function (boton) {
            parte(boton).querySelector('h3').hidden = true;
            boton.addEventListener('click', function () { elegir(boton); });
        });
        elegir(botones[0]);
        grupo.hidden = false;
    });

    // El gráfico de "Proyección" empieza en lo proyectado; si entra completo, no se mueve.
    document.querySelectorAll('[data-desde]').forEach(function (cuadro) {
        cuadro.scrollLeft = cuadro.scrollWidth * Number(cuadro.dataset.desde);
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

    // Lista de sugerencias de una casilla con datalist (F-A15). La del navegador no se
    // puede diseñar: se leen sus opciones y se muestran en una lista propia. Sin
    // JavaScript sigue la del navegador. Solo sugiere: se puede escribir otro texto.
    function sinTildes(texto) {
        return texto.trim().toLowerCase().normalize('NFD').replace(/[\u0300-\u036f]/g, '');
    }

    document.querySelectorAll('input[list]').forEach(function (campo) {
        if (!campo.list) return;
        var sugeridas = Array.from(campo.list.options, function (opcion) { return opcion.value; });
        campo.removeAttribute('list');  // Para que no salgan las dos listas.

        var marco = document.createElement('div');
        var cuadro = document.createElement('div');
        var lista = document.createElement('ul');
        var nota = document.createElement('p');
        marco.className = 'sugerencias';
        cuadro.className = 'sugerencias-lista';
        cuadro.hidden = true;
        lista.id = campo.id + '_sugerencias';
        lista.setAttribute('role', 'listbox');
        lista.setAttribute('aria-label', campo.labels.length ? campo.labels[0].textContent : 'Sugerencias');
        nota.setAttribute('role', 'status');
        campo.before(marco);
        cuadro.append(lista, nota);
        marco.append(campo, cuadro);

        campo.setAttribute('role', 'combobox');
        campo.setAttribute('aria-autocomplete', 'list');
        campo.setAttribute('aria-controls', lista.id);
        campo.setAttribute('aria-expanded', 'false');

        var marcada = -1;            // Posición de la opción marcada con las flechas; -1 si ninguna.
        var recienEntro = false;     // El clic con el que se entra quita la selección: se repone.
        var cambioVentana = false;   // Al volver de otra ventana no se selecciona de nuevo.

        function marcar(posicion) {
            var opciones = lista.children;
            if (marcada >= 0) opciones[marcada].setAttribute('aria-selected', 'false');
            marcada = posicion;
            if (marcada < 0) {
                campo.removeAttribute('aria-activedescendant');
                return;
            }
            opciones[marcada].setAttribute('aria-selected', 'true');
            campo.setAttribute('aria-activedescendant', opciones[marcada].id);
            opciones[marcada].scrollIntoView({ block: 'nearest' });
        }

        // Abre la lista con lo que coincide: primero lo que empieza con el texto y
        // después lo que lo contiene. Con el texto vacío salen todas.
        function abrir(texto) {
            var buscado = sinTildes(texto);
            var empiezan = sugeridas.filter(function (s) { return sinTildes(s).startsWith(buscado); });
            var contienen = sugeridas.filter(function (s) { return sinTildes(s).indexOf(buscado) > 0; });
            var visibles = buscado ? empiezan.concat(contienen) : sugeridas;
            marcar(-1);
            lista.replaceChildren.apply(lista, visibles.map(function (sugerida, posicion) {
                var opcion = document.createElement('li');
                opcion.id = lista.id + '_' + posicion;
                opcion.setAttribute('role', 'option');
                opcion.setAttribute('aria-selected', 'false');
                opcion.textContent = sugerida;
                return opcion;
            }));
            nota.textContent = visibles.length ? '' : 'Se usará "' + texto.trim() + '"';
            cuadro.hidden = false;
            cuadro.scrollTop = 0;
            campo.setAttribute('aria-expanded', String(visibles.length > 0));
        }

        function cerrar() {
            marcar(-1);
            cuadro.hidden = true;
            campo.setAttribute('aria-expanded', 'false');
        }

        function elegir(opcion) {
            campo.value = opcion.textContent;
            cerrar();
        }

        campo.addEventListener('focus', function () {
            if (cambioVentana) {
                cambioVentana = false;
                return;
            }
            recienEntro = true;
            campo.select();
            abrir('');
        });

        campo.addEventListener('click', function () {
            if (recienEntro) campo.select();
            else if (cuadro.hidden) abrir('');
            recienEntro = false;
        });

        campo.addEventListener('input', function () {
            recienEntro = false;
            abrir(campo.value);
        });

        // Cubre Tab y el clic fuera. Si solo se cambió de ventana, la casilla sigue activa.
        campo.addEventListener('blur', function () {
            cambioVentana = document.activeElement === campo;
            recienEntro = false;
            cerrar();
        });

        campo.addEventListener('keydown', function (evento) {
            if (evento.isComposing) return;
            recienEntro = false;
            var total = lista.children.length;
            if (evento.key === 'ArrowDown' || evento.key === 'ArrowUp') {
                evento.preventDefault();
                if (cuadro.hidden) {
                    abrir('');
                    total = lista.children.length;
                }
                if (!total) return;
                if (evento.key === 'ArrowDown') marcar((marcada + 1) % total);
                else marcar(marcada > 0 ? marcada - 1 : total - 1);
            } else if (evento.key === 'Enter' && marcada >= 0) {
                evento.preventDefault();  // Elige la opción; no envía el formulario.
                elegir(lista.children[marcada]);
            } else if (evento.key === 'Escape' && !cuadro.hidden) {
                evento.preventDefault();
                cerrar();
            }
        });

        // Al presionar en la lista, la casilla no pierde el foco.
        cuadro.addEventListener('mousedown', function (evento) { evento.preventDefault(); });
        lista.addEventListener('click', function (evento) {
            var opcion = evento.target.closest('[role="option"]');
            if (opcion) elegir(opcion);
        });
    });

    // Casillas de las empresas de un gerente (F-A16): el contador, «Marcar todas» y el
    // aviso de quedarse sin ninguna. Las casillas bloqueadas no se tocan.
    document.querySelectorAll('[data-casillas]').forEach(function (grupo) {
        var casillas = Array.from(grupo.querySelectorAll('input[type="checkbox"]'));
        var libres = casillas.filter(function (casilla) { return !casilla.disabled; });
        var conteo = grupo.querySelector('[data-casillas-conteo]');
        var todas = grupo.querySelector('[data-casillas-todas]');
        var aviso = grupo.closest('form').querySelector('[data-aviso-sin-empresas]');

        function marcada(casilla) { return casilla.checked; }

        function actualizar() {
            var cantidad = casillas.filter(marcada).length;
            conteo.textContent = cantidad + ' de ' + casillas.length;
            todas.textContent = libres.every(marcada) ? 'Quitar todas' : 'Marcar todas';
            if (aviso) {
                aviso.hidden = cantidad > 0;
                // Ya se vio el aviso: con este campo, el servidor guarda a la primera.
                aviso.querySelector('input').disabled = cantidad > 0;
            }
        }

        todas.addEventListener('click', function () {
            var marcar = !libres.every(marcada);
            libres.forEach(function (casilla) { casilla.checked = marcar; });
            actualizar();
        });
        grupo.addEventListener('change', actualizar);

        grupo.querySelector('[data-casillas-ayuda]').hidden = false;
        actualizar();
        // Al volver con «Atrás», el navegador puede reponer lo marcado después de cargar.
        window.addEventListener('pageshow', actualizar);
    });
});
