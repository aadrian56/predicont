---
name: planificar
description: Escribe el plan técnico de una historia de Predicont y el plan de cada una de sus tareas de ingeniería en la ficha, y espera la aprobación antes de programar.
argument-hint: HU-xx
disable-model-invocation: true
---

# Planificar la historia $ARGUMENTS

Objetivo: decidir cómo se construye la historia, tarea por tarea, y que una persona lo apruebe antes de escribir código. En este paso no se escribe código.

## Pasos

1. **Comprobar la ficha.** Abre `docs/historias/$ARGUMENTS.md`. Si no existe, indica que primero se corre `/especificar $ARGUMENTS` y detente. Si en la sección 4 hay dudas que bloquean sin respuesta, muéstralas y detente.

2. **Comprobar que la especificación no cambió.** Compara la versión del PLAN guardada en la ficha con la actual usando `git diff <commit-de-la-ficha> HEAD -- docs/PLAN.md`. Si cambió la sección de esta historia, sus casos de prueba o las reglas de cálculo que usa, detente y pide correr `/especificar $ARGUMENTS` otra vez.

3. **Estudiar el código actual.** Revisa la estructura del repositorio y los archivos relacionados que la ficha menciona en "Lo que ya existe", para que el plan reutilice lo construido y respete la organización por apps (`core`, `calculos`, `web`, `api`) y la de `android/`.

4. **Escribir el plan general.** En la sección 5 de la ficha describe el enfoque, los archivos que se crean o modifican y cada decisión con su motivo. Si hay más de una forma razonable de hacerlo, menciona la alternativa y por qué no se eligió. Si el plan necesita una migración, dilo explícitamente.

5. **Escribir el plan de cada tarea.** En el bloque de cada TI de la sección 6, escribe qué archivos toca, qué funciones, vistas, endpoints o pantallas crea, qué pruebas automáticas se escribirán (para el cálculo, con los CP de la sección 1) y una lista de pasos marcables de no más de 30 a 60 minutos cada uno. Las tareas de tipo "Otra" (diagramas, documentación, tablero) solo llevan la descripción del entregable y su evidencia.

6. **Revisar que el plan alcanza.** Comprueba que cada criterio de aceptación queda cubierto por al menos una tarea y una prueba de aceptación, y que el esfuerzo de cada tarea no supera mucho lo estimado. Si algo no queda cubierto o se sale del tamaño, dilo.

7. **Mostrar y esperar aprobación.** Muestra el plan de forma breve: archivos por tarea, pruebas y decisiones. Pregunta explícitamente si se aprueba. No sigas sin un sí.

8. **Registrar la aprobación.** Cuando la persona apruebe, escribe en la sección 5 la fecha y quién aprobó, cambia el estado de la ficha y del ESTADO.md a "Planificada" y propone el commit `HU-xx: especificación y plan` con la ficha y el ESTADO. No hagas commit.

9. **Compartir el plan antes de programar.** Indica que ese commit se sube en un pull request corto a `develop` (solo documentos) y que, una vez unido, cada integrante con tareas en la historia actualiza su rama desde `develop`. Así todos tienen la misma ficha y el mismo plan aprobado antes de empezar, y queda evidencia de la planificación. Después, el siguiente paso es `/implementar TI-xx.n` con la primera tarea.
