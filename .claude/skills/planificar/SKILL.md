---
name: planificar
description: Planifica en Predicont una historia (plan general y acuerdos entre tareas, lo hace la responsable de la historia) o una tarea de ingeniería (plan propio, lo hace quien la programa). Se usa antes de escribir código.
argument-hint: HU-xx o TI-xx.n
disable-model-invocation: true
---

# Planificar $ARGUMENTS

Objetivo: decidir cómo se construye antes de escribir código. Hay dos niveles y cada uno lo hace quien corresponde, porque en el equipo nadie planifica el trabajo de otra persona:

- `/planificar HU-xx` lo usa la responsable de la historia. Escribe solo lo que afecta a todas las tareas: el enfoque y los acuerdos entre tareas.
- `/planificar TI-xx.n` lo usa la programadora de esa tarea. Escribe cómo hará su propia tarea, respetando los acuerdos.

En este paso no se escribe código.

## Pasos comunes

1. **Identificar el uso.** Si `$ARGUMENTS` es una historia (HU-xx o IT-xx), sigue la parte A. Si es una tarea (TI-xx.n), sigue la parte B. Si no se indicó, pregunta y detente.

2. **Comprobar la ficha.** Abre `docs/historias/<historia>.md`. Si no existe, indica que primero la responsable corre `/especificar <historia>`; si la historia es de otra persona, que hay que esperar a que la ficha llegue a `develop` y actualizar la rama con `git pull origin develop`. Detente. Si en la sección 4 hay dudas que bloquean sin respuesta, muéstralas y detente.

3. **Comprobar que la especificación no cambió.** Compara la versión del PLAN guardada en la ficha con la actual usando `git diff <commit-de-la-ficha> HEAD -- docs/PLAN.md`. Si cambió la sección de esta historia, sus casos de prueba o las reglas de cálculo que usa, detente y pide correr `/especificar` otra vez.

4. **Estudiar el código actual.** Revisa la estructura del repositorio y lo que la ficha menciona en "Lo que ya existe", para reutilizar lo construido y respetar la organización por apps (`core`, `calculos`, `web`, `api`) y la de `android/`.

## Parte A: plan general de la historia (HU-xx)

A1. **Comprobar quién planifica.** Confirma con la persona que es la responsable de la historia según el PLAN. Si no lo es, indícale que este plan lo hace la responsable y que ella debe usar `/planificar TI-xx.n` para su propia tarea. Detente.

A2. **Escribir el plan general.** En la sección 5 de la ficha escribe el enfoque de la historia y los **acuerdos entre tareas**: todo lo que una tarea crea y otra usa (nombres de modelos, campos, funciones de cálculo, plantillas, URLs, endpoints o formatos de datos), quién crea cada archivo compartido y si hay un orden obligatorio entre tareas. Si la historia necesita una migración, indica qué tarea la crea. No escribas cómo hará cada persona su tarea: eso lo decide ella.

A3. **Revisar que alcanza.** Comprueba que cada criterio de aceptación queda cubierto por al menos una tarea y una prueba de aceptación. Si algo no queda cubierto, dilo.

A4. **Pedir aprobación.** Muestra el plan general de forma breve y pregunta si se aprueba. No sigas sin un sí. Cuando se apruebe, escribe en la sección 5 la fecha y quién lo aprobó, y cambia el estado de la historia a "Planificada" en la ficha y en el ESTADO.

A5. **Compartir el plan.** Revisa en el PLAN quiénes tienen tareas en la historia.

Si hay tareas de **más de una persona**, propone el commit `HU-xx: especificacion y plan` con la ficha y el ESTADO, e indica que se sube en un pull request corto a `develop` (solo documentos). Ese pull request lo aprueba **una integrante que tenga tareas en esta historia**, para que pueda objetar un acuerdo antes de que se una. Después, cada persona actualiza su rama desde `develop` y planifica su tarea con `/planificar TI-xx.n`.

Si **todas las tareas son de la misma persona**, no hace falta un pull request aparte: la ficha viaja en el pull request del código. Pregunta si quiere planificar ahora sus tareas con `/planificar TI-xx.n`.

No hagas commit.

## Parte B: plan de una tarea (TI-xx.n)

B1. **Comprobar el plan general y la dueña.** Si es una tarea TI-00.n, no tiene ficha: indica que se registra en el ESTADO y detente. La sección 5 de la ficha debe tener el plan general aprobado; si no, indica que primero la responsable de la historia corre `/planificar HU-xx` y detente. Confirma con `git branch --show-current` que la rama es la de la programadora de la tarea según su bloque. Si no coincide, pregunta antes de seguir.

B2. **Escribir el plan de la tarea.** En el bloque de la tarea (sección 6) escribe solo lo de esta tarea: qué archivos toca, qué funciones, vistas, endpoints o pantallas crea, qué pruebas automáticas escribirá (para el cálculo, con los CP de la sección 1) y una lista de pasos marcables de no más de 30 a 60 minutos cada uno. Las tareas de tipo "Otra" (diagramas, documentación, tablero) llevan solo la descripción del entregable y su evidencia.

B3. **Respetar los acuerdos.** Usa exactamente los nombres y archivos acordados en la sección 5. Si para hacer bien la tarea hay que cambiar un acuerdo, no lo cambies: anótalo como duda técnica en el ESTADO para que la decida el equipo, avisa a la responsable de la historia y detente.

B4. **Revisar el tamaño.** Si el plan supera claramente las horas estimadas de la tarea, dilo y sugiere qué dejar fuera o dividir.

B5. **Aprobación de la programadora.** Muestra el plan de forma breve y pregunta si lo aprueba. No sigas sin un sí. Escribe en el bloque la fecha y quién lo aprobó. Este plan no necesita un pull request aparte: viaja en el pull request del código de la tarea. Indica que el siguiente paso es `/implementar $ARGUMENTS`. No hagas commit.
