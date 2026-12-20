---
name: especificar
description: Crea la ficha de una historia de usuario de Predicont (docs/historias/HU-xx.md) a partir de docs/PLAN.md, revisa qué ya existe y anota las dudas. Primer paso de toda historia.
argument-hint: HU-xx
disable-model-invocation: true
---

# Especificar la historia $ARGUMENTS

Objetivo: dejar escrita la ficha de la historia antes de planificar o programar, con lo que pide la especificación, lo que ya existe y lo que falta aclarar. En este paso no se escribe código.

## Pasos

1. **Identificar la historia.** Toma el código de `$ARGUMENTS` (por ejemplo HU-08). Si no se indicó o no tiene el formato HU-xx o IT-xx, pregunta cuál es y detente.

2. **Revisar si ya hay ficha.** Si `docs/historias/$ARGUMENTS.md` existe, no la sobrescribas. Muestra en qué estado está y pregunta si se quiere actualizar la especificación (porque cambió el PLAN) o seguir con `/planificar`.

3. **Leer la especificación.** En `docs/PLAN.md` lee la sección de la historia (historia, criterios de aceptación, puntos, sprint, responsable, dependencias y tareas de ingeniería), los pasos del modelo de cálculo y los casos de prueba que la mencionan, y las reglas de la sección 3. Si la sección de la historia no existe o le faltan criterios de aceptación o tareas de ingeniería, no inventes nada: anota la duda en `docs/ESTADO.md` y detente. Las tareas de cada historia las agrega Anthony al PLAN en la Sprint Planning de su sprint.

4. **Guardar la versión del PLAN.** Obtén el commit con `git log -1 --format=%h -- docs/PLAN.md`. Ese valor va en la ficha y sirve para detectar después si la especificación cambió.

5. **Revisar dependencias.** Para cada historia de la que depende, busca su estado en `docs/ESTADO.md`. Si alguna no está hecha, avísalo y anota en la ficha qué partes se pueden avanzar sin ella (por ejemplo pruebas o lógica pura) y cuáles quedan bloqueadas.

6. **Buscar lo que ya existe.** Revisa la tabla "Inventario de lo construido" del PLAN y busca en el código modelos, funciones, plantillas o endpoints relacionados. Ejecuta `git fetch origin` y revisa también las ramas de los compañeros con `git log origin/<rama> --oneline -10` y `git diff develop...origin/<rama> --stat`, porque puede haber trabajo sin unir. Si algo existe pero no coincide con la especificación actual (un campo que falta, una regla vieja), anótalo como "existe pero hay que corregir".

7. **Crear la ficha.** Copia la plantilla `plantilla-ficha.md` de esta skill en `docs/historias/$ARGUMENTS.md` y llena las secciones 0 a 4: control, especificación (copiada del PLAN, no resumida), lo que ya existe, dependencias y aclaraciones. En la sección 6 crea un bloque por cada tarea de ingeniería del PLAN, con sus datos de identificación, y deja vacíos el plan y la bitácora. En la sección 7 crea una prueba de aceptación (PA-xx.n) por cada criterio de aceptación, con el resultado esperado tomado del PLAN.

8. **Registrar en el ESTADO.** En `docs/ESTADO.md`, cambia el estado de la historia a "Especificada" en tu fila. Si hubo dudas que bloquean, agrégalas en la subsección de dudas de quien pregunta, con el siguiente código libre (D-A, D-H o D-R más un número) y para quién es: las de negocio (qué se calcula o qué espera el usuario) son para el Product Owner; las técnicas (cómo se organiza el código), para el equipo.

9. **Mostrar y detenerse.** Muestra un resumen corto: qué pide la historia, qué ya existe, qué depende de otras historias y qué dudas quedan. Si no hay dudas que bloqueen, indica que el siguiente paso es `/planificar $ARGUMENTS`. No hagas commit.
