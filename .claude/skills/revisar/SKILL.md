---
name: revisar
description: Verifica una historia o tarea de Predicont contra la Definición de Hecho antes de abrir el pull request, registra las faltas encontradas y prepara la descripción del PR.
argument-hint: HU-xx o TI-xx.n
disable-model-invocation: true
---

# Revisar $ARGUMENTS antes del pull request

Objetivo: que los problemas aparezcan antes del pull request y no en la Sprint Review. Esta skill revisa y reporta; solo corrige si la persona lo pide.

## Pasos

1. **Ubicar qué se revisa.** Si `$ARGUMENTS` es una tarea (TI-xx.n), revisa solo esa tarea dentro de su historia. Si es una historia (HU-xx), revisa todas sus tareas. Abre la ficha en `docs/historias/`.

2. **Recorrer la lista.** Revisa cada punto de `checklist-dod.md` de esta skill y anota para cada uno si cumple, no cumple o no aplica, con la evidencia (salida del comando, archivo y línea).

3. **Ejecutar las pruebas.** Ejecuta `.venv/Scripts/python manage.py test` completo (no solo la app tocada, para detectar si se rompió algo de otra historia). Si la historia toca `android/`, ejecuta también `cd android && ./gradlew test` y `./gradlew assembleDebug`. Copia el resumen de la salida en la ficha.

4. **Comparar con los casos de prueba.** Para cada CP de la ficha, confirma que alguna prueba automática lo verifica con el valor exacto. Si falta alguno, es un incumplimiento.

5. **Buscar datos fijos del Excel.** Busca en el código, excluyendo pruebas y `fixtures/`, valores del caso de referencia como `850`, `920`, `980`, `1080`, `1170`, `1240`, `1320`, `1400`, `760`, `Damas`, `Caballeros`, `Ninos`, `Niños` y `Calzados`. Cada coincidencia se revisa: si es un dato del Excel escrito en el código, es un incumplimiento.

6. **Registrar el resultado.** Escribe en la sección 8 de la ficha la fecha, la lista con el resultado de cada punto y la salida de las pruebas. Por cada error encontrado agrega una fila en la subsección de faltas de quien lo encontró en `docs/ESTADO.md`, con el siguiente código libre (F-A, F-H o F-R más un número), la fecha, dónde se encontró, la historia de origen, la descripción y el estado "Abierta".

7. **Decidir.** Si todo cumple, cambia el estado a "En revisión" en la ficha y en el ESTADO, y escribe la descripción del pull request con este formato: título `HU-xx (o TI-xx.n): nombre`, qué se hizo, criterios de aceptación cubiertos, pruebas y resultado, cambios de modelo o migraciones, y enlace a la ficha. Si algo no cumple, muestra la lista de lo que falta y sugiere volver a `/implementar` con la tarea correspondiente.

8. **Cerrar la revisión.** No hagas commit ni push. Si se corrigieron faltas durante la revisión, actualiza su estado a "Corregida" en el ESTADO.
