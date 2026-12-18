# HU-xx Nombre de la historia

## 0. Control

| Campo | Valor |
|---|---|
| Responsable de la historia | Nombre |
| Sprint | Sprint n |
| Puntos | n |
| Estado | Especificada / Planificada / En progreso / En revisión / Hecha / Pasa al Sprint n |
| Versión del PLAN usada | commit abc1234 (fecha) |
| Pull requests | #n (TI-xx.1), #n (TI-xx.2) |

## 1. Especificación

Historia (copiada del PLAN): Como …, quiero …, para …

Criterios de aceptación (copiados del PLAN):

1. …
2. …
3. …

Reglas y casos de prueba que aplican: pasos del modelo de cálculo y CP del PLAN que menciona esta historia, con sus valores esperados.

## 2. Lo que ya existe

Qué hay en el inventario, en `develop` o en otras ramas relacionado con esta historia, y si se reutiliza tal cual o hay que corregirlo. Si no hay nada, escribir "Nada relacionado".

## 3. Dependencias

Historias de las que depende, su estado y qué partes de esta historia quedan bloqueadas mientras tanto.

## 4. Aclaraciones

Dudas que surgieron, a quién se preguntaron, la respuesta y la fecha. Las que bloquean también van en `docs/ESTADO.md`.

## 5. Plan general y acuerdos entre tareas

Lo llena la responsable de la historia con `/planificar HU-xx`: enfoque de la historia y acuerdos entre tareas (nombres de modelos, funciones, plantillas, URLs o endpoints que una tarea crea y otra usa, quién crea cada archivo compartido y orden entre tareas). No incluye cómo hará cada persona su tarea. Fecha y nombre de quien aprobó.

## 6. Tareas de ingeniería

Un bloque por tarea. Cada integrante escribe solo en el bloque de su tarea.

### TI-xx.1 Nombre de la tarea

| Campo | Contenido |
|---|---|
| Historia de usuario | HU-xx |
| Número de tarea | TI-xx.1 |
| Nombre | … |
| Tipo | Desarrollo / Corrección / Mejora / Otra |
| Esfuerzo | n horas (estimado) / n horas (real) |
| Fechas de inicio y fin | dd/mm/aaaa / dd/mm/aaaa |
| Programador responsable | Nombre |
| Rama | anthony / heidy / rosa |
| Pruebas de aceptación relacionadas | PA-xx.1, PA-xx.2 |

Plan de la tarea (lo llena su programadora con `/planificar TI-xx.n`): archivos, funciones o pantallas, y pruebas automáticas que se escribirán. Aprobado por: nombre, dd/mm/aaaa.

Lista de pasos (la marca `/implementar`):

- [ ] …

Bitácora (una entrada por sesión de trabajo):

- dd/mm/aaaa, Nombre: qué se hizo, qué problema apareció y cómo se resolvió.

Commits: `TI-xx.1: …`

## 7. Pruebas de aceptación

### PA-xx.1 Nombre de la prueba

| Campo | Contenido |
|---|---|
| Código | PA-xx.1 |
| Historia de usuario | HU-xx |
| Nombre | … |
| Responsable y fecha | Nombre / dd/mm/aaaa |
| Condiciones de ejecución | Datos y estado inicial (por ejemplo, Caso 1 cargado desde fixtures) |
| Pasos | 1. … 2. … 3. … |
| Resultado esperado | … |
| Resultado obtenido | … |
| Evaluación | Exitosa / Fallida |

## 8. Revisión antes del pull request

La llena `/revisar`: resultado de cada punto de la Definición de Hecho, salida de las pruebas y faltas encontradas.

## 9. Cierre

Lo llena `/cerrar`: fecha, pull request que cerró la historia, resumen de lo construido (modelos, funciones, endpoints, plantillas o pantallas), lo que quedó pendiente y puntos terminados.
