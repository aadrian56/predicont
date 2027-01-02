# Predicont: reglas para la IA

Este archivo lo lee Claude Code cada vez que se abre el repositorio. Sus reglas son obligatorias para todos los integrantes y para cualquier skill. Solo lo edita Anthony (Scrum Master). Las reglas completas, explicadas para las personas, están en `docs/PLAN.md`, sección 3.

## Qué es el proyecto

Predicont elabora el presupuesto de ventas de cualquier empresa: proyecta unidades por mínimos cuadrados, las reparte por participación y calcula ventas brutas, descuentos, ventas netas, contado y crédito. Tiene una web en Django con plantillas, una API con Django REST Framework, la lógica de cálculo en Python, PostgreSQL y una app Android en Kotlin dentro de `android/`. Grupo 3: Anthony (cálculo, integración y despliegue), Heidy (web y base de datos) y Rosa (API y app).

## Fuentes de verdad

`docs/PLAN.md` es la especificación: qué se construye, reglas de cálculo, casos de prueba (CP) y, por cada historia, la subsección "Implementado". Su sección "Inventario de lo construido" dice qué ya existe. Si algo no está en el PLAN, no se inventa.

`docs/ESTADO.md` guarda el avance por sprint, las dudas, el registro de faltas y los datos del burndown. Cada persona edita solo sus filas.

`docs/historias/HU-xx.md` es la ficha de cada historia: especificación, plan, tareas de ingeniería con su bitácora, pruebas de aceptación y cierre.

## Flujo obligatorio para una historia

Una historia se trabaja siempre con las skills, en este orden: `/especificar HU-xx` y `/planificar HU-xx` (los hace la responsable de la historia: ficha, enfoque y acuerdos entre tareas), `/planificar TI-xx.n` y `/implementar TI-xx.n` (los hace quien programa cada tarea: nadie planifica la tarea de otra persona), `/revisar` y `/cerrar HU-xx`. No se escribe código sin ficha, sin plan general aprobado y sin el plan aprobado de la tarea. Se trabaja una sola historia y una sola tarea a la vez, y solo se tocan los archivos que el plan aprobado indica.

## Qué archivos no se tocan

Nunca edites `CLAUDE.md` ni nada dentro de `.claude/`. En `docs/PLAN.md` solo la skill `/cerrar` puede escribir, y únicamente en la subsección "Implementado" de la historia que cierra y en la tabla "Inventario de lo construido". Nunca modifiques migraciones que ya estén en `develop`; si el modelo cambia, crea una migración nueva. En la ficha de una historia compartida, cada persona escribe solo en la sección de su tarea.

## Estructura del repositorio

La estructura no se cambia. Nunca renombres, muevas ni borres las carpetas y apps existentes (`config/`, `core/`, `calculos/`, `web/`, `api/`) ni crees apps nuevas de Django sin aprobación de Anthony. Están previstas y sí se pueden usar las carpetas `docs/`, `fixtures/`, `android/`, `.claude/` y `.github/`, y dentro de cada app lo normal de Django (`templates/`, `static/`, `tests/`, `urls.py`, `serializers.py`, `servicios.py`). También está previsto `build.sh` en la raíz, para Render (IT-02). Si una historia necesita algo fuera de esto, detente y anótalo como duda.

## Código

Todo lo propio va en español y sin tildes ni ñ: modelos, campos, funciones, variables, URLs y endpoints (`Empresa`, `calcular_recta`, `anio`). Lo que viene del framework queda en inglés. Los textos que ve el usuario sí llevan tildes.

El cálculo vive en la app `calculos`, en funciones puras que reciben números y devuelven resultados, sin consultar la base de datos. La web y la API lo usan, nunca lo copian. Se usa `Decimal` con redondeo `ROUND_HALF_UP` (aritmético, igual que Excel), nunca `float` para dinero ni para coeficientes.

El sistema sirve para cualquier empresa. Ningún dato del Excel de referencia (850, 1 240, 760, Damas, Calzados Andinos, etc.) puede aparecer fuera de las pruebas y de `fixtures/`.

En el cálculo se escriben primero las pruebas con los CP del PLAN y después el código. Una tarea no está lista si alguna prueba falla o si el resultado difiere en algo de un CP.

En Android: Kotlin, arquitectura MVVM, pantallas en XML con ViewBinding y fragments, Retrofit, Android 8.0 (API 26) como mínimo. Android Studio abre solo la carpeta `android/`.

## Git

Ninguna skill hace commit ni push. Al terminar una tarea, la skill propone el mensaje con el formato `TI-xx.n: descripción corta` y la persona hace el commit desde su propia cuenta, porque la nota individual cuenta los commits de cada uno. Cada integrante trabaja en su rama (`anthony`, `heidy`, `rosa`) y todo entra a `develop` por pull request, aprobado por una integrante distinta de la autora. Los pull request que tocan `calculos/` o `docs/PLAN.md` los aprueba Anthony; si el autor es Anthony, aprueba Heidy o Rosa.

`main` guarda la versión estable, que es la que publica Render. Solo llega ahí una entrega, por pull request y cuando Anthony lo decide; la aceptación del Product Owner se registra en la Sprint Review, y si pide cambios se corrigen en `develop` y se hace otra entrega. La entrega sale de una rama `entrega-sprint-n` creada desde `develop`, en la que se quitan los archivos internos de desarrollo (`.claude/`, `CLAUDE.md`, `docs/PLAN.md`, `docs/ESTADO.md` y `docs/historias/`). Nunca se une `main` ni una rama de entrega hacia `develop`, porque se borrarían esos archivos.

Nunca se suben `.env`, contraseñas, tokens ni claves de firma (`*.jks`). Nunca se pide ni se muestra el contenido del `.env`.

## Cuando hay una duda

Si la especificación no alcanza, si dos fuentes se contradicen o si el plan aprobado no cubre algo, la IA se detiene, anota la duda en `docs/ESTADO.md` con la historia, la fecha, quién pregunta y para quién es, y espera. Las dudas de negocio las responde el Product Owner y las técnicas las decide el equipo; Anthony solo registra la respuesta en el PLAN. La IA no toma esas decisiones por su cuenta.

## Cómo responder

Responde siempre en español, de forma breve y clara. Antes de cambiar archivos, di cuáles vas a tocar. Quien entrega una tarea debe poder explicar todo su código en la Sprint Review, así que explica las decisiones que tomes.
