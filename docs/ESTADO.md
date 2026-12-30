# Predicont: estado del proyecto

Este archivo lo editan los tres integrantes, y también las skills. Para que no haya conflictos al unir ramas, cada persona cambia solo las filas de sus historias y escribe solo en su propia subsección de dudas y de faltas. Nadie agrega filas al final de las tablas de avance: las historias ya están listadas y solo se actualizan sus columnas.

Las historias de la reserva sin responsable aparecen "Por asignar": su responsable y sus tareas se reparten entre los tres en la Sprint Planning de cada sprint.

Estados de una historia: Pendiente, Especificada, Planificada, En progreso, En revisión, Hecha y "Pasa al Sprint n". Una historia solo está Hecha cuando cumple la Definición de Hecho (sección 3.7 del PLAN).

## 1. Sprint 1 (15/12 al 21/12/2026), 34 puntos

| Historia | Nombre | Responsable | Puntos | Estado | Ficha | Pull requests | Fecha de cierre |
|---|---|---|---|---|---|---|---|
| IT-01 | Arquitectura, repositorio y base de datos | Anthony | 3 | Hecha | [IT-01](historias/IT-01.md) | #1, #3, #4, #5 | 21/12/2026 |
| HU-02 | Registrar empresa | Heidy | 3 | Hecha | [HU-02](historias/HU-02.md) | #10 (y el pull request de cierre) | 21/12/2026 |
| HU-03 | Registrar categorías y productos | Heidy | 5 | Hecha | [HU-03](historias/HU-03.md) | #12, #22, #23 | 21/12/2026 |
| HU-04 | Registrar historial de ventas | Rosa | 5 | Hecha | [HU-04](historias/HU-04.md) | #24 | 21/12/2026 |
| HU-05 | Registrar precios | Heidy | 2 | Hecha | [HU-05](historias/HU-05.md) | #13 | 21/12/2026 |
| HU-08 | Calcular la recta por mínimos cuadrados | Anthony | 8 | Hecha | [HU-08](historias/HU-08.md) | #6, #15, #17, #18 | 21/12/2026 |
| HU-09 | Proyectar los periodos siguientes | Anthony | 3 | Hecha | [HU-09](historias/HU-09.md) | #9, #19, #25 | 22/12/2026 |
| HU-12 | Calcular la participación | Anthony | 5 | Hecha | [HU-12](historias/HU-12.md) | #8, #16, #21 | 21/12/2026 |

Tareas comunes del sprint (no tienen ficha; se registran aquí):

| Tarea | Nombre | Responsable | Estado | Resultado y evidencia |
|---|---|---|---|---|
| TI-00.1 | Prueba completa con los datos del Excel y correcciones | Anthony | Hecha | Hecha por Anthony y aprobada por Heidy y Rosa |
| TI-00.2 | Actualizar el tablero y el documento, y preparar la Sprint Review | Anthony | Hecha | Tablero y acta actualizados; Sprint Review 1 realizada el 22/12/2026 |
| TI-00.3 | Script con los casos de prueba comunes | Anthony | Hecha | `fixtures/cargar_casos_prueba.py`, pull request #26 |

## 2. Sprint 2 (22/12 al 29/12/2026), 40 puntos

| Historia | Nombre | Responsable | Puntos | Estado | Ficha | Pull requests | Fecha de cierre |
|---|---|---|---|---|---|---|---|
| HU-13 | Distribuir las unidades proyectadas | Anthony | 5 | Hecha | [HU-13](historias/HU-13.md) | #30 | 24/12/2026 |
| HU-14 | Calcular las ventas brutas | Rosa | 3 | Hecha | [HU-14](historias/HU-14.md) | #35 | 24/12/2026 |
| HU-29 | Descuentos y ventas netas | Rosa | 5 | Hecha | [HU-29](historias/HU-29.md) | #37 | 24/12/2026 |
| HU-30 | Ventas al contado y a crédito | Anthony | 2 | Hecha | [HU-30](historias/HU-30.md) | #33 (parte 1), #38 (parte 2, revisión y cierre) | 24/12/2026 |
| HU-15 | Resumen del presupuesto en la web | Heidy | 8 | Hecha | [HU-15](historias/HU-15.md) | #40 (TI-15.1), #41 (TI-15.2, revisión y cierre) | 25/12/2026 |
| HU-01 | Gestionar usuarios y roles | Heidy | 3 | Hecha | [HU-01](historias/HU-01.md) | #32 (TI-01.4), #34 (TI-01.5), #36 (TI-01.6, revisión y cierre) | 24/12/2026 |
| HU-18 | Autenticación por token | Rosa | 3 | Hecha | [HU-18](historias/HU-18.md) | #39 | 24/12/2026 |
| HU-19 | Endpoints de consulta | Anthony | 8 | Hecha | [HU-19](historias/HU-19.md) | #43 (especificación y plan), #44 (TI-19.1), #45 (TI-19.2), #46 (TI-19.3), #48 (corrección de F-A4, revisión y cierre) | 25/12/2026 |
| HU-33 | Ajustes de la Sprint Review 1 | Heidy | 3 | Hecha | [HU-33](historias/HU-33.md) | #47 (TI-33.1), #49 (TI-33.2), #50 (revisión y cierre) | 26/12/2026 |

Tareas comunes del sprint (no tienen ficha; se registran aquí). Responsable del cierre: Anthony.

| Tarea | Nombre | Responsable | Estado | Resultado y evidencia |
|---|---|---|---|---|
| TI-00.4 | Prueba completa en la web y en la API con los Casos 1, 2 y 3, y correcciones | Heidy | Hecha | Hecha por Heidy el 26/12/2026 con los Casos 1, 2 y 3 (empresas 4, 5 y 11 de su base). Web: los tres casos, y `gerente_prueba` queda bloqueado. API: `/api/sesion/`, `/api/empresas/` y, en las tres empresas, `/datos/`, `/proyeccion/`, `/presupuesto/` y `/resumen/` responden 200. Los cálculos salieron bien. Al revisar la prueba se encontraron dos faltas de textos en la web (F-A5 y F-A6), que corrigió Anthony el mismo día. Pull requests #51 (prueba) y #53 (correcciones). Pruebas automáticas: 636 OK en la prueba y 642 OK después de las correcciones |
| TI-00.5 | Cierre del Sprint 2: tablero, documento, burndown, Sprint Review 2 (conjunta con la del Sprint 3), Retrospectiva 2 y pull request a `main` | Anthony | Pendiente | — |

## 3. Sprint 3 (30/12/2026 al 07/01/2027), 47 puntos

| Historia | Nombre | Responsable | Puntos | Estado | Ficha | Pull requests | Fecha de cierre |
|---|---|---|---|---|---|---|---|
| HU-11 | Indicador R² y confiabilidad | Anthony | 2 | Hecha | [HU-11](historias/HU-11.md) | #58 (especificación, plan, TI-11.1 a TI-11.3, revisión y cierre) | 27/12/2026 |
| HU-34 | Proyección con valores de referencia | Anthony | 3 | Hecha | [HU-34](historias/HU-34.md) | #83 (especificación, plan, TI-34.1, TI-34.2, revisión y cierre) | 30/12/2026 |
| HU-28 | Registrar la disponibilidad | Heidy | 3 | Hecha | [HU-28](historias/HU-28.md) | #60 (TI-28.1), #62 (TI-28.2, revisión y cierre) | 28/12/2026 |
| HU-31 | Aviso de recálculo | Heidy | 3 | Hecha | [HU-31](historias/HU-31.md) | #66 (TI-31.1), #67 (TI-31.2, revisión y cierre) | 28/12/2026 |
| HU-10 | Gráfico de tendencia | Heidy | 3 | Hecha | [HU-10](historias/HU-10.md) | #69 (especificación, plan, TI-10.1, TI-10.2, revisión y cierre) | 28/12/2026 |
| HU-20 | Iniciar y cerrar sesión en la app | Rosa | 3 | Hecha | [HU-20](historias/HU-20.md) | #61 (especificación, plan y TI-20.1), #64 (corrección de F-R3 y TI-20.2), #68 (pruebas de aceptación, revisión y cierre) | 28/12/2026 |
| HU-35 | Crear la contraseña en la app | Rosa | 3 | Hecha | [HU-35](historias/HU-35.md) | #59 (especificación y plan), #65 (TI-35.1), #85 (plan de TI-35.2), #86 (TI-35.2, pruebas de aceptación, revisión y cierre) | 30/12/2026 |
| HU-21 | Resumen en la app | Rosa | 5 | Hecha | [HU-21](historias/HU-21.md) | #72 (especificación, plan, TI-21.1 y corrección de F-R5), #73 (corrección de F-R6, TI-21.2, pruebas de aceptación, revisión y cierre) | 29/12/2026 |
| IT-02 | Despliegue y APK | Anthony | 8 | Pendiente | — | — | — |
| HU-22 | Detalle por categoría y producto en la app | Rosa | 3 | Hecha | [HU-22](historias/HU-22.md) | #76 (especificación, plan, TI-22.1, corrección de F-R7, pruebas de aceptación, revisión y cierre) | 29/12/2026 |
| HU-23 | Gráficos en la app | Heidy | 5 | Hecha | [HU-23](historias/HU-23.md) | #74 (especificación, plan y TI-23.1), #75 (TI-23.2 y corrección de F-H6), #77 (resultados de tres pruebas de aceptación) y #82 (el plegable, las otras dos pruebas de aceptación, revisión y cierre) | 30/12/2026 |
| HU-24 | Confiabilidad y cálculo en la app | Anthony | 3 | Hecha | [HU-24](historias/HU-24.md) | #78 (especificación y plan general), #79 (plan de la tarea y el plegable) y #80 (la pestaña, corrección de F-A17, pruebas de aceptación, revisión y cierre) | 29/12/2026 |
| HU-25 | Manejo de errores y falta de conexión | Rosa | 3 | Hecha | [HU-25](historias/HU-25.md) | #85 (especificación, plan, TI-25.1, pruebas de aceptación, revisión y cierre) | 30/12/2026 |

Tareas comunes del sprint (no tienen ficha; se registran aquí). Responsable del cierre: Anthony.

| Tarea | Nombre | Responsable | Estado | Resultado y evidencia |
|---|---|---|---|---|
| TI-00.6 | Prueba completa en la web publicada y en la app, tiempos de respuesta y correcciones | Heidy | Pendiente | — |
| TI-00.7 | Manual técnico: arquitectura, API, instalación y despliegue, y unión del documento | Anthony | Pendiente | — |
| TI-00.11 | Manual técnico: clases y modelo de datos, pantallas y desarrollo de los sprints | Heidy | Pendiente | — |
| TI-00.8 | Manual de usuario de la web y de la app | Rosa | Pendiente | — |
| TI-00.9 | Informe de cierre | Anthony | Pendiente | — |
| TI-00.10 | Cierre del Sprint 3: tablero, documento, burndown, Sprint Review 3, Retrospectiva 3 y pull request a `main` | Anthony | Pendiente | — |

## 4. Reserva, 29 puntos

HU-17 y HU-16 las adelanta Heidy durante el Sprint 3. No pertenecen a ese sprint ni suman a sus puntos.

| Historia | Nombre | Responsable | Puntos | Estado | Ficha | Pull requests | Fecha de cierre |
|---|---|---|---|---|---|---|---|
| HU-17 | Exportar el resumen | Heidy | 3 | Pendiente | — | — | — |
| HU-16 | Gráfico de participación en la web | Heidy | 3 | Pendiente | — | — | — |
| HU-26 | Desbloqueo con PIN o huella | Por asignar | 5 | Pendiente | — | — | — |
| HU-07 | Importar historial con plantilla | Por asignar | 5 | Pendiente | — | — | — |
| HU-27 | Historial de proyecciones y comparación con lo real | Por asignar | 5 | Pendiente | — | — | — |
| HU-32 | Duplicar escenario | Por asignar | 8 | Pendiente | — | — | — |

## 5. Burndown y velocidad

No se lleva una tabla aparte: el burndown sale de las tablas de avance. Los puntos de una historia cuentan como terminados en su "Fecha de cierre", y solo si su estado es Hecha. Al cierre de cada sprint, Anthony arma el gráfico de puntos restantes por día y registra la velocidad aquí.

| Sprint | Puntos planificados | Puntos terminados | Cumplimiento |
|---|---|---|---|
| Sprint 1 | 34 | 34 | 100 % |
| Sprint 2 | 40 | — | — |
| Sprint 3 | 47 | — | — |

## 6. Dudas

Cada persona escribe solo en su subsección. Código: D-A, D-H o D-R (inicial de quien pregunta) más un número. Las respuestas oficiales que cambian la especificación las pasa Anthony al registro de decisiones del PLAN.

### Dudas de Anthony

| Código | Fecha | Historia | Pregunta | Para quién | Respuesta | Estado |
|---|---|---|---|---|---|---|
| D-A1 | 21/12/2026 | HU-08 | El paso 4 de la sección 5 del PLAN dice: "cada periodo se venden en promedio b unidades más (o menos si b es negativa)". (1) ¿Qué texto se muestra cuando b = 0 (historial constante, CP-14)? (2) ¿Se usa la unidad de medida de la empresa (por ejemplo "pares") en lugar de la palabra "unidades"? No bloquea: mientras tanto se usa el texto del PLAN | Product Owner (duda de negocio) | PO, 22/12/2026: el caso b = 0 no se presenta en la práctica; no se agrega un texto especial. Sobre "pares" o "unidades" no hubo respuesta; se mantiene "unidades" | Respondida |
| D-A2 | 21/12/2026 | HU-09 | ¿Cómo se nombran los periodos proyectados? El PLAN muestra "Junio (X = 6)" en el Caso 1, pero no dice cómo se genera la etiqueta de un periodo futuro a partir de las etiquetas del historial (que el usuario escribe libremente, por ejemplo "Enero 2026"). No bloquea: mientras tanto se usa "Periodo X" (por ejemplo "Periodo 6") | Product Owner (duda de negocio) | PO, 22/12/2026: se nombran por periodo ("Periodo 6"), como funciona hoy | Respondida |
| D-A3 | 21/12/2026 | HU-12 | Si un grupo suma 0 unidades en todo el historial (toda la empresa, o una categoría con productos que no vendieron nada), la participación calculada (unidades de la línea ÷ unidades del grupo) divide entre 0. ¿Qué debe pasar? Por ejemplo, rechazar el cálculo, repartir en partes iguales o dejar todas en 0. No bloquea: mientras tanto se muestra un error con el motivo y se pide usar la participación manual | Product Owner (duda de negocio) | PO, 22/12/2026: la participación queda en 0. Requiere un ajuste, que se estima en la Sprint Planning 2 | Respondida |
| D-A4 | 24/12/2026 | HU-13 | El paso 8 rechaza el reparto si el remanente de la última línea sale negativo. Al guardar una participación no se guarda ningún cambio, pero el PLAN no dice qué pasa si ocurre al proyectar, con una participación ya guardada (por ejemplo, 3 unidades al 50 %, 50 % y 0 %). (1) ¿Se guarda la proyección solo con sus totales, sin reparto y con un aviso, o no se guarda? (2) Si la participación es calculada, no hay porcentajes que corregir: ¿se pide pasar a la participación manual? Bloquea solo esa parte de TI-13.2; TI-13.1 no queda bloqueada | Product Owner (duda de negocio) | Decisión del equipo, 24/12/2026; se informará al PO en la Sprint Review conjunta de los Sprints 2 y 3: (1) la proyección se guarda solo con el total de cada periodo; las unidades por línea y los montos quedan vacíos, y se muestra un aviso con el motivo. (2) Si la participación es calculada, el aviso recomienda usar la manual; el sistema no cambia de modo solo | Respondida (decisión del equipo) |
| D-A5 | 26/12/2026 | HU-09 y las pantallas de la app | El 22/12 se respondió que los periodos proyectados se llamen "Periodo 6" (D-A2). En las maquetas de la app, el gerente ve los periodos vendidos con el nombre que usa su empresa (Mayo, T6) y los proyectados con otro ("Periodo 6"). ¿Se acepta que los proyectados sigan el mismo nombre: después de Mayo, Junio; después de T6, T7? Si el nombre no se reconoce, seguiría "Periodo 6". No bloquea: mientras tanto se usa "Periodo 6" | Product Owner (duda de negocio) | Anthony, 26/12/2026: el PO ya respondió que van por periodo (D-A2), así que siguen el nombre que usa cada empresa: después de T6, T7; después de Mayo, Junio. Si los nombres no siguen un orden, "Periodo 6". Lo hace TI-11.3 y se informa al PO en la Sprint Review conjunta de los Sprints 2 y 3 | Respondida |

### Dudas de Heidy

| Código | Fecha | Historia | Pregunta | Para quién | Respuesta | Estado |
|---|---|---|---|---|---|---|
| D-H1 | 20/12/2026 | IT-01 (TI-01.2) | ¿`DetalleProyeccion.participacion` debe aceptar vacío o debe ser obligatoria y llevar 1.0000 en la fila del total? La sección 4 del PLAN dice "`participacion` (4 decimales)" y no dice que sea opcional; hoy el modelo la acepta vacía (`null=True, blank=True`). Si se decide que sea obligatoria, cambia el modelo y `0001_initial`, que todavía no está en `develop` | Equipo (duda técnica); aviso a Anthony, responsable de IT-01 | Anthony, 20/12/2026 (lo comunicó Heidy): `participacion` es obligatoria, sin `null` ni `blank`, y la fila del total lleva 1.0000. Aplicado en TI-01.2 | Respondida |
| D-H2 | 20/12/2026 | HU-02 | ¿Se puede cambiar el tipo de periodo de una empresa después de crearla, aunque ya tenga historial de ventas o proyecciones? El PLAN dice que se edita una empresa y que tiene un solo tipo de periodo para todos sus cálculos, pero no dice si ese dato se puede cambiar cuando ya hay datos. Bloquea la parte de editar de TI-02.1 y la validación del tipo de periodo de TI-02.2 | Product Owner | Respuesta provisional del equipo, 20/12/2026, pendiente de ratificar con el PO en la Sprint Review: no se permite cambiar `tipo_periodo` si la empresa ya tiene periodos históricos o proyecciones registradas; si todavía no tiene datos, sí se puede editar. PO, 22/12/2026: ratificada, el tipo de periodo no se cambia si ya hay datos | Respondida |
| D-H3 | 20/12/2026 | HU-02 | Para "no se permiten nombres duplicados", ¿cuentan como el mismo nombre los que solo se diferencian en mayúsculas o en espacios al inicio o al final (por ejemplo "Ferretería Sol" y "ferretería sol ")? Bloquea el plan de TI-02.2 | Product Owner | Respuesta provisional del equipo, 20/12/2026, pendiente de ratificar con el PO en la Sprint Review: sí cuentan como duplicado; se quitan los espacios al inicio y al final y se compara sin distinguir mayúsculas de minúsculas. PO, 22/12/2026: ratificada | Respondida |
| D-H4 | 21/12/2026 | HU-03 | "No se permiten nombres repetidos dentro de la misma empresa o categoría": ¿cuentan como repetidos los nombres de categorías y productos que solo se diferencian en mayúsculas o en espacios al inicio o al final (por ejemplo "Bebidas" y "bebidas ")? Para empresas, el equipo respondió que sí de forma provisional (D-H3). Bloquea la validación de nombres de TI-03.1 | Product Owner | Respuesta provisional del equipo, 21/12/2026, pendiente de ratificar con el PO en la Sprint Review: sí cuentan como repetidos; se quitan los espacios al inicio y al final y se compara sin distinguir mayúsculas de minúsculas, igual que D-H3 en `Empresa`. PO, 22/12/2026: ratificada | Respondida |
| D-H5 | 21/12/2026 | HU-03 | El criterio 2 dice que en cualquier momento se agregan productos a una categoría existente. Si la categoría no tenía productos y ya tiene datos como línea (historial de ventas, precio o participación manual), ¿qué pasa con esos datos al agregarle el primer producto: no se permite, se borran o se conservan hasta reemplazarlos por los de los productos? Bloquea solo esa regla de TI-03.1; crear categorías y productos sin datos no queda bloqueado | Product Owner | Respuesta provisional del equipo, 21/12/2026, pendiente de ratificar con el PO en la Sprint Review: si la categoría sin productos ya tiene ventas históricas, precio o participación manual registrados, no se permite agregarle su primer producto y se muestra un mensaje que explica el motivo, para no mezclar ni duplicar líneas en los cálculos. 22/12/2026: no quedó clara en la Sprint Review; el equipo mantiene la regla provisional | Respondida (provisional) |
| D-H6 | 21/12/2026 | HU-05 | El criterio 3 dice "No se calcula el presupuesto si falta algún precio". En el Sprint 1 el cálculo que existe es la proyección de unidades (HU-08 y HU-09), que no usa precios; el precio se usa recién en las ventas brutas (paso 9, HU-14, Sprint 2). ¿Qué cálculo se bloquea si falta un precio: solo el cálculo en dinero (ventas brutas en adelante), dejando proyectar unidades sin precios, o también la proyección de unidades? Bloquea solo la parte del criterio 3 de TI-05.1 | Product Owner (con aviso a Anthony, responsable de HU-09) | Respuesta provisional del equipo, 21/12/2026, pendiente de ratificar con el PO en la Sprint Review: se bloquea solo el cálculo en dinero (ventas brutas, HU-14, Sprint 2); la proyección de unidades (HU-08 y HU-09) no usa precios y sigue funcionando sin ellos. HU-05 deja lista la función que detecta las líneas sin precio y un aviso visible en la pantalla de precios, para que HU-14 la reutilice. PO, 22/12/2026: ratificada | Respondida |
| D-H7 | 24/12/2026 | HU-01 (TI-01.6) | El PLAN dice que si el gerente ya existe, el contador escribe su usuario y le agrega la empresa, sin crear otra cuenta. ¿Qué pasa si el usuario escrito existe pero no es gerente (es contador o superadministrador) o está desactivado: se rechaza con un mensaje, o se le agrega la empresa igual? No bloquea TI-01.4 ni TI-01.5; bloquea solo esa regla de TI-01.6 | Equipo (duda técnica, regla decidida por el equipo el 22/12/2026) | Respuesta provisional de Heidy, 24/12/2026, pendiente de ratificar por Anthony y Rosa en la revisión del pull request de TI-01.6: se rechaza con un mensaje explícito y no se cambia nada: no se le agrega la empresa, no se cambia su rol y no se reactiva. Así se evitan escaladas de permisos (un contador dándole su empresa a otro contador) y cuentas inactivas activadas por error. Anthony la ratificó el 24/12/2026 (se rechaza con un mensaje y no se cambia nada); Rosa la ratificó el 26/12/2026 | Respondida (decisión del equipo) |

### Dudas de Rosa

| Código | Fecha | Historia | Pregunta | Para quién | Respuesta | Estado |
|---|---|---|---|---|---|---|
| D-R1 | 21/12/2026 | HU-04 | El criterio 1 permite eliminar periodos y el criterio 2 exige periodos consecutivos y sin huecos. Si se elimina un periodo que no es el último (por ejemplo, X = 3 de 6), ¿qué debe pasar: solo se permite eliminar el último periodo, o se elimina y los siguientes se renumeran (X = 4 pasa a ser 3)? Bloquea solo la parte de eliminar de TI-04.1 | Product Owner | Respuesta provisional del equipo, 21/12/2026, pendiente de ratificar con el PO en la Sprint Review: solo se permite eliminar el último periodo; así los periodos siguen siendo consecutivos desde 1 sin renumerar. Para corregir un periodo del medio se edita. PO, 22/12/2026: ratificada | Respondida |
| D-R2 | 21/12/2026 | HU-04 | "Se exigen al menos 5 periodos consecutivos": ¿se puede guardar un historial incompleto (por ejemplo, 3 periodos mientras se cargan los datos) y solo se bloquea el cálculo, como ya hace HU-08 con CP-04, o no se guarda nada hasta tener 5 periodos? Bloquea la regla de TI-04.2 sobre cuándo se exige el mínimo | Product Owner | Respuesta provisional del equipo, 21/12/2026, pendiente de ratificar con el PO en la Sprint Review: sí se puede guardar un historial con menos de 5 periodos; solo se bloquea el cálculo, como ya hace HU-08 (CP-04). La pantalla del historial muestra un aviso con cuántos periodos faltan para poder calcular. PO, 22/12/2026: ratificada | Respondida |
| D-R3 | 21/12/2026 | HU-04 | Rosa pide que TI-04.2 (Validar 5 periodos consecutivos y unidades no negativas) pase a Anthony. En la sección 10 del PLAN la tarea es de Rosa, y el reparto de tareas solo lo cambia Anthony en el PLAN. ¿Se reasigna? Si se reasigna, la ficha de HU-04 se sube a `develop` en un pull request corto de documentos antes de programar, porque la historia tendría tareas de dos personas. No bloquea el plan general: los acuerdos no cambian según quién haga cada tarea | Anthony (reparto de tareas, PLAN) | Anthony, 21/12/2026: TI-04.2 sigue siendo de Rosa; no se reasigna y el PLAN no cambia | Respondida |
| D-R4 | 27/12/2026 | HU-20 (TI-20.1) | ¿Se acepta `ec.edu.espoch.predicont` como identificador de la app? El PLAN no lo define. No se puede cambiar después de repartir el APK, que firma Anthony en TI-02.5, porque el teléfono la tomaría por otra app. Bloquea crear el proyecto de TI-20.1 | Anthony (duda técnica) | Anthony, 27/12/2026 (lo comunicó Rosa): el identificador es `predicont.espoch`. Se usa igual en `applicationId` y en `namespace` | Respondida |
| D-R5 | 27/12/2026 | HU-20 (TI-20.1) | ¿Qué versión de Android Studio tiene cada uno? Se ve en Help > About. Los tres abren el mismo proyecto, y con las herramientas del plan de HU-20 hace falta la 2025.1.3 o una más nueva. Rosa tiene la 2026.2.2. Bloquea crear el proyecto de TI-20.1 | Anthony y Heidy (duda técnica) | Anthony y Heidy, 27/12/2026 (lo comunicó Rosa): los tres tienen Android Studio 2026.2.2 (Rabbit 2, Patch 2) | Respondida |

## 7. Registro de faltas

Errores encontrados en código ya entregado o durante la revisión, para el análisis de faltas del informe de cierre. Cada persona escribe en la subsección de quien encontró la falta. Código: F-A, F-H o F-R más un número. La corrección se hace con una tarea de tipo "Corrección" en la historia en curso.

### Faltas encontradas por Anthony

| Código | Fecha | Encontrada en | Historia de origen | Descripción | Tarea que la corrige | Estado |
|---|---|---|---|---|---|---|
| F-A1 | 24/12/2026 | Revisión de HU-13, `/proyeccion/unidades/` | HU-09 | La opción "Proyección" del menú no se marca como activa en la pantalla de proyección de unidades: `_menu.html` solo compara con la URL `proyeccion` | TI-13.2 | Corregida |
| F-A2 | 24/12/2026 | Revisión de HU-13, `/proyeccion/unidades/` | HU-13 (TI-13.2) | En el aviso de proyección sin reparto, el enlace "Ver la participación" no se distingue del texto, porque los enlaces sin clase no tienen estilo propio | TI-13.2 | Corregida |
| F-A3 | 24/12/2026 | PA-13.2, `/participacion/` | HU-12 | No queda claro si se usa la participación calculada o la manual, y el formulario manual siempre sale abierto y lleno. Además, el formulario mezcla en una sola lista los porcentajes de las categorías y los de sus productos, y no avisa de los errores hasta guardar | TI-13.2 | Corregida |
| F-A4 | 25/12/2026 | Revisión de HU-19, `/api/docs/` | HU-19 (TI-19.3) | En `POST /api/sesion/`, la documentación muestra una respuesta vacía (`{}`), pero el endpoint entrega `access` y `refresh`. `drf-spectacular` no reconoce `IniciarSesionSerializer`, que es una subclase del serializador de la librería | TI-19.3, corrección (Anthony) | Corregida |
| F-A5 | 26/12/2026 | Revisión de TI-00.4, `/` | IT-01 (TI-01.3) | La página de Inicio todavía muestra el aviso "Plantilla base de la web" y marca las cuatro etapas como "Próximamente", aunque todas las pantallas ya existen; esas partes no se actualizan desde el 21/12/2026. Además, el gerente ve las etapas aunque no puede abrirlas | TI-00.4, corrección (Anthony) | Corregida |
| F-A6 | 26/12/2026 | Revisión de TI-00.4, `/proyeccion/` y `/proyeccion/unidades/` | HU-08 (TI-08.3) y HU-09 (TI-09.2) | La pantalla de la recta dice "Paso 1" y la de proyección de unidades dice "Paso 2", pero ninguna otra pantalla lleva número y en Inicio las dos están en la etapa 2. Además, la de la recta escribe "período" con tilde, y el resto del sistema usa "periodo" | TI-00.4, corrección (Anthony) | Corregida |
| F-A7 | 26/12/2026 | Maquetas de la app | HU-09 (TI-09.1) | Los periodos proyectados se llaman "Periodo 6" en todas las empresas, aunque su historial use otros nombres (Mayo, T6) | TI-11.3 | Corregida |
| F-A8 | 26/12/2026 | Programación de TI-11.3, `/descuentos/` | HU-29 (TI-29.2) | En la tabla donde se escriben los descuentos, la casilla se encoge y no deja ver el número: pasa con 12 periodos, en la computadora y en el celular, y con 3 en el celular. Con 4 periodos, en una ventana de 1240 px, el número sale cortado ("100,0" en vez de "100,00"). El porcentaje sí se guarda. La clase `campo-porcentaje` reserva su primera columna para una etiqueta, y en esa tabla no hay | TI-00.6, corrección (Anthony) | Corregida |
| F-A9 | 26/12/2026 | Programación de TI-11.3, pantallas con montos | HU-14 (TI-14.2) | En las tablas, un monto puede partirse en dos líneas ("47" arriba y "678,00" abajo): pasa en el celular, y en la computadora con 12 periodos. El espacio de miles que pone `_monto` permite el salto de línea. También se ve en las pantallas de HU-15, HU-29 y HU-30 | TI-00.6, corrección (Anthony) | Corregida |
| F-A10 | 26/12/2026 | Revisión de F-A8 y F-A9, `/proyeccion/unidades/`, `/participacion/` y `/empresas/<id>/historial/` | HU-09 (TI-09.2), HU-13 (TI-13.2), HU-12 (TI-12.2) y HU-04 (TI-04.1) | En "Proyección de unidades", "Participación" e "Historial de ventas", las unidades salen sin espacio de miles ("1270"), y en "Resumen" sí lo llevan ("1 270") | TI-00.6, corrección (Anthony) | Corregida |
| F-A11 | 27/12/2026 | Revisión de F-A10, `/empresas/<id>/historial/` y otras cinco pantallas | HU-04 (TI-04.1), HU-09 (TI-09.2), HU-13 (TI-13.2), HU-14 (TI-14.2), HU-29 (TI-29.2), HU-05 (TI-05.1), HU-30 (TI-30.1) y HU-15 (TI-15.2) | En "Historial de ventas", "Proyección de unidades", "Descuentos", "Precios", "Contado y crédito" y "Resumen", los títulos, los avisos y los botones salen pegados al recuadro de al lado y, en el celular, los botones que pasan a otra línea quedan casi juntos. Los estilos no dejan separación entre bloques seguidos | TI-00.6, corrección (Anthony) | Corregida |
| F-A12 | 27/12/2026 | Revisión de F-A11, `/empresas/<id>/precios/` y `/empresas/<id>/historial/nuevo/` | HU-05 (TI-05.1) y HU-04 (TI-04.1) | Las casillas de "Precios" y las de agregar o editar un periodo del historial no llevan el diseño de las demás: salen más bajas y con el borde del navegador. Ese diseño solo se aplica dentro de `grupo-formulario`, y estas casillas están en una tabla | TI-00.6, corrección (Anthony) | Corregida |
| F-A13 | 27/12/2026 | Revisión de la web, `/proyeccion/`, `/proyeccion/unidades/`, `/descuentos/`, `/contado-credito/` y `/resumen/` | HU-09 (TI-09.2), HU-29 (TI-29.2), HU-30 (TI-30.1), HU-15 (TI-15.2) y HU-11 (TI-11.2) | Varios botones dicen "Proyectar", pero solo el de "Proyección de unidades" guarda la proyección; los demás solo abren esa pantalla. Además, la pantalla no dice cuándo se guardó la proyección vigente | TI-00.6, corrección (Anthony) | Corregida |
| F-A14 | 27/12/2026 | Revisión de HU-11, `/proyeccion/unidades/` | HU-09 (TI-09.1) | Si lo que marca la recta termina exactamente en ,5, las unidades proyectadas a veces bajan en lugar de subir y sale una unidad menos: con ventas de 100, 100, 100, 100, 95, 95 y 95, el noveno periodo es 92,5 y el sistema proyecta 92, no 93. `Decimal` trabaja con 28 cifras y deja 92,4999…96. En una prueba con 183 867 historiales al azar pasó en 203 proyecciones de 3 periodos. Los Casos 1, 2 y 3 dan bien | TI-11.1, corrección (Anthony) | Corregida |
| F-A15 | 29/12/2026 | Revisión de la web, `/`, `/empresas/`, `/empresas/nueva/` y el menú | IT-01 (TI-01.3) y HU-02 (TI-02.1) | Inicio solo explica cómo funciona el sistema: no dice cuántas empresas hay ni cuáles faltan proyectar, y "Empresas" es una tabla sin accesos a los datos de cada una. El menú usa letras en lugar de íconos y la barra superior repite, en la computadora, el nombre de la pantalla y el usuario. Mejora visual aprobada por Anthony: panel de control en Inicio, tarjetas en "Empresas", menú con íconos, tipo de periodo con botones de opción y lista propia de sugerencias en "Unidad de medida" | TI-00.6, corrección (Anthony) | Corregida |
| F-A16 | 29/12/2026 | Revisión de la web, `/gerentes/`, `/gerentes/nuevo/` y `/` | HU-01 (TI-01.6) | El botón "Agregar gerente" sirve para dos cosas distintas, crear un gerente y darle otra empresa a uno que ya existe, y solo de una en una: para dar otra empresa hay que volver a escribir su usuario. Mejora aprobada por Anthony: "Crear gerente" con varias empresas, pantalla "Editar empresas" con casillas y acceso "Administrar gerentes" en Inicio. Al crear, el sistema sugiere la contraseña temporal, visible y editable, con un botón "Copiar", y ya no se pide repetirla; después de crear no se vuelve a mostrar. La ruta `gerente_quitar_empresa` se reemplaza por `gerente_editar`; el PLAN todavía nombra la anterior en "Implementado" de HU-01 y en el Inventario, y lo actualiza Anthony a mano | TI-00.6, corrección (Anthony) | Corregida |
| F-A17 | 29/12/2026 | Revisión de HU-24, búsqueda de datos fijos | HU-24 (TI-24.1) | En `Formato.kt`, de la app, el comentario de `conCuatroDecimales` usa como ejemplo el R² del Caso 1. Los datos del caso de referencia solo pueden estar en las pruebas y en `fixtures/`. No cambia lo que hace la app | TI-24.1, corrección (Anthony) | Corregida |
| F-A18 | 29/12/2026 | Revisión de la web, `/empresas/` y las nueve opciones del menú que trabajan con una empresa | HU-02 (TI-02.1) y IT-01 (TI-01.3) | Para trabajar una empresa hay que volver a elegirla en cada opción del menú. Mejora aprobada por Anthony: en "Empresas" se fija una empresa y las opciones del menú la abren directo. Se guarda solo en la sesión. Manda siempre la dirección: al ver o guardar otra empresa se usa esa, y un aviso dice cuál es la fijada. Se quitan los botones "Cambiar de empresa", porque el menú ya tiene "Cambiar" | TI-00.6, corrección (Anthony) | Corregida |
| F-A19 | 29/12/2026 | Revisión de la web, `/categorias/`, `/historial/`, `/precios/` y las pantallas de cada empresa | HU-03 (TI-03.2), HU-04 (TI-04.1) y HU-05 (TI-05.1) | "Categorías y productos", "Historial de ventas" y "Precios" son tablas sin contraste: no se distingue una categoría de otra ni se ve qué falta registrar. Mejora aprobada por Anthony, en tres partes: A, Categorías y productos; B, Historial de ventas; y C, Precios. La empresa se elige con tarjetas que dicen qué falta registrar, y cada categoría va en su propio cuadro. El historial lleva una gráfica y los totales. No cambian las reglas, los permisos ni los cálculos | TI-00.6, corrección (Anthony) | Corregida |
| F-A20 | 30/12/2026 | Revisión de HU-34, `web/forms.py` y `web/views.py` | HU-34 (TI-34.2) | Cuatro comentarios del código usaban como ejemplo números de CP-23 y de las pruebas de negativos ("80", "−20", "−1 260" y "+6 o −6"). Los datos de los casos solo pueden estar en las pruebas y en `fixtures/`. No cambia lo que hace la web | TI-34.2, corrección (Anthony) | Corregida |
| F-A21 | 30/12/2026 | Revisión de la web, `/proyeccion/` y `/proyeccion/unidades/` | HU-08 (TI-08.3), HU-09 (TI-09.2), HU-10 y HU-34 (TI-34.2) | La pantalla "Proyección" es larga y difícil de leer: el menú abre primero el procedimiento y no el resultado, y lo importante queda repartido en varias tablas. Mejora aprobada por Anthony, en seis partes: 1, entrada y dos pestañas, "Proyección" y "Cómo se calculó"; 2, "Cómo se calculó"; 3, avisos, tarjetas y casilla para proyectar; 4, gráfico y lista por periodo; 5, tabla por categoría y comparación; y 6, revisión final. No cambian los cálculos, los permisos, las direcciones ni lo que se guarda | TI-00.6, corrección (Anthony) | Corregida |

### Faltas encontradas por Heidy

| Código | Fecha | Encontrada en | Historia de origen | Descripción | Tarea que la corrige | Estado |
|---|---|---|---|---|---|---|
| F-H1 | 28/12/2026 | Programación de TI-28.2, `/empresas/<id>/historial/nuevo/` | HU-04 (TI-04.2) | En las casillas de unidades del historial, "1.000" se guarda como 1 y "12.000" como 12, sin avisar; "1.300" sí da error. El campo entero de Django quita el ".000" antes de convertir. Un historial mal guardado cambia la recta y toda la proyección. Se corrigió con `CampoEntero`, de TI-28.2, que rechaza los puntos | TI-00.6, corrección (Heidy) | Corregida |
| F-H2 | 28/12/2026 | Revisión de HU-28, `web/views.py` y `web/forms.py` | HU-28 (TI-28.2), HU-14 (TI-14.2) y HU-15 (TI-15.2) | Cuatro comentarios del código usan como ejemplo cifras del Caso 1 ("1 300", "1 320", "152 262,00", "38,45 USD" y "10,56 %"), y esos datos solo pueden estar en las pruebas y en `fixtures/`. No cambia ningún cálculo ni lo que se ve | TI-28.2 (Heidy) | Corregida |
| F-H3 | 28/12/2026 | Especificación de HU-10, `base.html` | IT-01 (TI-01.3) | Todas las páginas de la web piden la letra a Google, y el navegador no dibuja nada hasta que llega o falla. Con red pero sin internet, la página queda en blanco unos 24 segundos (medido con Edge); sin ninguna red sale al instante, con otra letra. El navegador guarda esa letra 24 horas, así que solo pasa si no abrió la web en ese tiempo. Se corrigió guardando la letra en el proyecto | TI-10.2 (Heidy) | Corregida |
| F-H4 | 28/12/2026 | Plan de TI-10.2, "Proyección de unidades" | HU-09 (TI-09.1) | Si una proyección supera 2 147 483 647 unidades, "Proyectar y guardar" da error 500 en lugar de un mensaje, porque la base no guarda un número mayor. Basta una cifra mal escrita en el historial, que acepta hasta ese número en cada línea. La proyección anterior sigue vigente. También pasaba con las sumatorias y los montos. Se corrigió en `guardar_proyeccion`: no guarda nada y la pantalla avisa que hay cifras demasiado grandes | TI-00.6, corrección (Heidy) | Corregida |
| F-H5 | 28/12/2026 | Corrección de F-H4, `/empresas/<id>/precios/` y `/participacion/` | HU-14 (TI-14.2) | Con una proyección de cifras enormes ya guardada, poner un precio alto da error 500 al guardar los precios, porque el monto recalculado no entra en la base (hasta 999 999 999 999,99). También pasa al guardar la participación manual con un porcentaje alto en una línea de precio alto, y al cambiar entre la participación calculada y la manual. Se corrigió como F-H4: no se guarda nada y la pantalla avisa que hay cifras demasiado grandes | TI-00.6, corrección (Heidy) | Corregida |
| F-H6 | 29/12/2026 | Revisión de HU-23, pruebas de la app | HU-23 (TI-23.1) | Faltaba la prueba automática de la segunda parte de CP-34: al proyectar otra vez, el sexto periodo sale como vendido, con 1 250. Las que había solo comprobaban que antes saliera por vender, con 1 240. La app ya lo hacía bien | TI-23.1, corrección (Heidy) | Corregida |

### Faltas encontradas por Rosa

| Código | Fecha | Encontrada en | Historia de origen | Descripción | Tarea que la corrige | Estado |
|---|---|---|---|---|---|---|
| F-R1 | 27/12/2026 | Plan de HU-35, `/api/sesion/` | HU-18 (TI-18.1) | La API recorta los espacios al inicio y al final de la contraseña y la web no. Una contraseña con un espacio en un extremo sirve en la web, pero al iniciar sesión en la app da 401. El campo de contraseña de la librería los recorta por defecto | TI-35.1 (Heidy) | Corregida |
| F-R2 | 28/12/2026 | Revisión de TI-20.1, `./gradlew test` | HU-20 (TI-20.1) | Las pruebas de la app pueden fallar sin que la app tenga un error. En `EmpresaRepositorioTest`, el cliente espera solo 500 ms por respuesta en todas las pruebas, y esa espera corta solo hace falta en la del servidor que tarda. Con la PC muy ocupada, el servidor simulado contesta más tarde y la prueba recibe `SinRespuesta`: con una carga alta a propósito, las 13 pruebas pasaron completas 2 de 8 veces | TI-20.1, corrección (Rosa) | Corregida |
| F-R3 | 28/12/2026 | TI-20.2, al ver la app en el teléfono | HU-20 (TI-20.1) | La app mostraba en grosor normal los textos que deben ir en negrita o seminegrita: la marca, los títulos y los botones. El tema (`themes.xml`) fijaba una letra con `fontFamily`, y esa tiene prioridad sobre el grosor que pide cada texto. TI-20.2 lo resolvió en sus pantallas. Para que no se repita en las de HU-21 a HU-24, ahora la letra va en los estilos de texto del tema | TI-20.1, corrección (Rosa) | Corregida |
| F-R4 | 28/12/2026 | TI-20.2, al probar la renovación del token | HU-18 (TI-18.1) | Si el usuario ya no existe, `/api/sesion/renovar/` responde 500 y debería responder 401. Solo pasa al borrarlo desde `/admin/`, porque la web los desactiva, y en ese caso sí responde 401. La app dice "El servidor tuvo un problema" cada vez que consulta y no cierra la sesión sola; hay que tocar "Salir". La librería, `djangorestframework-simplejwt` 5.5.1, busca al usuario sin prever que ya no exista | TI-18.1, corrección (Rosa) | Pendiente |
| F-R5 | 28/12/2026 | Revisión de TI-21.1, búsqueda de datos fijos | HU-21 (TI-21.1) | En `Decimales.kt`, de la app, un comentario usa como ejemplo un monto del Caso 1. Los datos del caso de referencia solo pueden estar en las pruebas y en `fixtures/`. No cambia lo que hace la app | TI-21.1, corrección (Rosa) | Corregida |
| F-R6 | 29/12/2026 | TI-21.2, al ver la app con la letra del teléfono más grande | HU-21 (TI-21.1) y HU-20 (TI-20.2) | En la cabecera de una empresa, el botón "Mis empresas" deja poco lugar al nombre. En 360 dp de ancho, una palabra larga como "Comercializadora" se parte en dos, aun con la letra normal. Con la letra en 1,3 también se corta el tipo de periodo y la unidad. Con la letra al doble casi no se lee el nombre, y los textos de "Mis empresas" y "Salir" salen cortados por abajo, porque esos botones tienen un alto fijo. La pestaña "Resumen" no tiene el problema | TI-21.1, corrección (Rosa) | Corregida |
| F-R7 | 29/12/2026 | Revisión de HU-22, búsqueda de datos fijos | HU-22 (TI-22.1) | En `item_categoria.xml`, `item_columna.xml`, `fragment_detalle.xml`, `textos_detalle.xml` y `Detalle.kt`, de la app, los textos de ejemplo y dos comentarios usan cifras de los casos de prueba: las unidades de T9 del Caso 2 y la disponibilidad del Caso 1. Esos datos solo pueden estar en las pruebas y en `fixtures/`. No cambia lo que hace la app | TI-22.1, corrección (Rosa) | Corregida |

## 8. Tiempos de respuesta de la API

Mediciones para el requisito RNF-03 (menos de 2 segundos en el 95 % de las peticiones). Se llenan desde el Sprint 2.

| Fecha | Endpoint | Peticiones | Promedio (ms) | Percentil 95 (ms) | Entorno | Medido por |
|---|---|---|---|---|---|---|
| 25/12/2026 | `/api/empresas/` | 40 | 93 | 135 | Local (servidor de desarrollo) | Anthony |
| 25/12/2026 | `/api/empresas/<id>/datos/` | 40 | 106 | 110 | Local (servidor de desarrollo) | Anthony |
| 25/12/2026 | `/api/empresas/<id>/proyeccion/` | 40 | 100 | 112 | Local (servidor de desarrollo) | Anthony |
| 25/12/2026 | `/api/empresas/<id>/presupuesto/` | 40 | 105 | 114 | Local (servidor de desarrollo) | Anthony |
| 25/12/2026 | `/api/empresas/<id>/resumen/` | 40 | 105 | 115 | Local (servidor de desarrollo) | Anthony |
