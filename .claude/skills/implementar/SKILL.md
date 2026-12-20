---
name: implementar
description: Programa una sola tarea de ingeniería de Predicont (TI-xx.n) siguiendo el plan aprobado en la ficha, con pruebas primero en el cálculo, y registra el avance en la bitácora.
argument-hint: TI-xx.n
disable-model-invocation: true
---

# Implementar la tarea $ARGUMENTS

Objetivo: construir solo esta tarea, tal como dice el plan aprobado, y dejar registro de lo hecho.

## Pasos

1. **Ubicar la tarea.** De `$ARGUMENTS` (por ejemplo TI-08.1) obtén la historia (HU-08) y abre `docs/historias/HU-08.md`. Si la tarea es TI-00.n (tarea común del sprint), no tiene ficha: indica que se registra directamente en `docs/ESTADO.md` y detente. Si no existe la ficha, el plan general aprobado en la sección 5 o el plan aprobado de esta tarea en su bloque, indica qué paso falta (`/especificar`, `/planificar HU-xx` o `/planificar $ARGUMENTS`) y detente. Si la tarea es de tipo "Otra" (diagrama, documentación, tablero), no se programa: registra en su bloque el resultado, dónde quedó la evidencia y la entrada de bitácora, y salta al paso 8.

2. **Comprobar responsable y rama.** Confirma con `git branch --show-current` que la rama corresponde al programador responsable de la tarea. Si no coincide, pregunta antes de seguir. Si la rama está atrás de `develop`, sugiere actualizarla primero, porque la ficha con el plan aprobado llega a cada integrante a través de `develop`.

3. **Comprobar que la especificación no cambió.** Compara la versión del PLAN de la ficha con la actual (`git diff <commit-de-la-ficha> HEAD -- docs/PLAN.md`). Si cambió algo de esta historia, detente y pide correr `/especificar` otra vez.

4. **Revisar si es una vuelta por cambios pedidos.** Si la bitácora tiene comentarios de revisión de un pull request sin resolver, trabaja solo sobre esos puntos y anótalo así en la bitácora.

5. **Decir qué se va a tocar.** Lista los archivos del plan de esta tarea. Respeta los acuerdos entre tareas de la sección 5. Si para terminar hace falta tocar un archivo que no está en el plan, detente, explica por qué y pide aprobación; si hace falta cambiar un acuerdo, anótalo como duda técnica en el ESTADO y avisa a la responsable de la historia.

6. **Programar.** Sigue los pasos marcables del plan en orden y marca cada uno al terminarlo. Respeta todas las reglas de `CLAUDE.md`.

   En el cálculo (`calculos/`): primero escribe las pruebas con los valores exactos de los CP de la ficha, ejecútalas para ver que fallan, y luego escribe el código hasta que pasen.

   En Django: usa siempre el Python del entorno virtual del proyecto (`.venv/Scripts/python`, porque en Windows Claude Code ejecuta los comandos en Git Bash). Ejecuta `.venv/Scripts/python manage.py test <app>` de la app tocada. Si cambiaste modelos, crea la migración con `.venv/Scripts/python manage.py makemigrations` y revisa que solo contenga lo esperado.

   En Android (`android/`): ejecuta `cd android && ./gradlew test` y `./gradlew assembleDebug`.

   Si una prueba falla y no se resuelve en dos intentos razonables, detente, explica el problema y anótalo en la bitácora.

7. **Actualizar la ficha.** En el bloque de la tarea agrega una entrada en la bitácora con la fecha, el nombre del programador, lo que se hizo, los problemas y cómo se resolvieron. Actualiza las horas reales y la fecha de fin si terminó. Si al programar descubriste un error en algo ya cerrado, regístralo en la subsección de faltas de quien lo encontró en `docs/ESTADO.md`, con su código F-A, F-H o F-R y propón una tarea de tipo "Corrección".

8. **Proponer el commit.** Muestra los archivos cambiados (`git status`) y propone el mensaje `$ARGUMENTS: descripción corta`. No hagas commit ni push: la persona lo hace desde su cuenta. Si quedan tareas de la historia, indícalas. Si era la última, el siguiente paso es `/revisar HU-xx`.
