---
name: cerrar
description: Cierra una historia de Predicont dentro del pull request de su última tarea, antes de la aprobación: completa la ficha y actualiza en docs/PLAN.md la subsección "Implementado" y el inventario, y el avance en docs/ESTADO.md.
argument-hint: HU-xx
disable-model-invocation: true
---

# Cerrar la historia $ARGUMENTS

Objetivo: que la especificación refleje lo que ya está construido, para que nadie lo vuelva a hacer, y que quede el registro completo de la historia. Los cambios de este paso viajan en el mismo pull request que la última tarea, por eso el PLAN y el código nunca quedan desfasados.

## Cuándo se usa

Cuando todas las tareas de la historia están terminadas y `/revisar $ARGUMENTS` dio todo conforme, con el pull request de la última tarea ya abierto pero todavía sin aprobar. Así los revisores aprueban de una sola vez el código y la actualización del PLAN, y no hace falta pedir una segunda aprobación. Si la historia está compartida, la cierra el responsable de la historia con el pull request de la última tarea pendiente; los pull request anteriores solo actualizan su bloque en la ficha.

## Pasos

1. **Comprobar que se puede cerrar.** En la ficha `docs/historias/$ARGUMENTS.md`, confirma que todas las tareas tienen fecha de fin, que la sección 8 dice que todo cumple y que todas las PA están como "Exitosa". Pregunta el número del pull request abierto. Si algo falta, dilo y detente.

2. **Historia que no se terminó en el sprint.** Si el sprint terminó y la historia no cumple el paso 1, no la cierres: cambia su estado a "Pasa al Sprint n" en la ficha y en el ESTADO, anota qué falta y deja claro que sus puntos no cuentan para la velocidad. Termina aquí.

3. **Completar el cierre de la ficha.** En la sección 9 escribe la fecha, el pull request, un resumen de lo construido (modelos, campos, funciones de cálculo, vistas, plantillas, endpoints o pantallas, con su archivo), lo que quedó pendiente y los puntos terminados. Cambia el estado a "Hecha".

4. **Actualizar el PLAN.** En `docs/PLAN.md`, solo en estos dos lugares:

   En la subsección "Implementado" de la historia escribe la fecha, el pull request, los archivos y componentes construidos, las decisiones que se tomaron al construir y el enlace a la ficha. No cambies la especificación de la historia; si al construir se descubrió que la especificación debe cambiar, anótalo como duda para Anthony en el ESTADO.

   En la tabla "Inventario de lo construido" agrega una fila por cada componente nuevo (componente, tipo, archivo, historia) y actualiza las filas de componentes que se modificaron.

5. **Actualizar el ESTADO.** En la fila de la historia en `docs/ESTADO.md` pon el estado "Hecha", el enlace a la ficha, los pull requests y la fecha de cierre (de esa fecha sale el burndown). Cambia a "Corregida" las faltas de esta historia que ya estén corregidas.

6. **Mostrar el resultado.** Muestra los cambios hechos en la ficha, el PLAN y el ESTADO, y propone el mensaje de commit `$ARGUMENTS: cierre de la historia y actualización del PLAN`. No hagas commit ni push. Recuerda tres cosas: que este commit se sube al mismo pull request abierto; que ese pull request ahora toca `docs/PLAN.md`, así que lo aprueba Anthony (si el autor es Anthony, lo aprueba Heidy o Rosa y él lo une como administrador); y que después de unirlo hay que mover la tarjeta a "Hecho" en Trello con el enlace al pull request.
