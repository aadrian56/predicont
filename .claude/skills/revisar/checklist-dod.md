# Lista de revisión de Predicont

Se basa en la Definición de Hecho del grupo (7 criterios) y en las reglas de `CLAUDE.md`. Los puntos 1 a 7 son la DoD; del 8 en adelante son reglas del equipo que la apoyan.

| N.º | Punto | Cómo se verifica |
|---|---|---|
| 1 | Cada criterio de aceptación de la ficha está cubierto por una prueba de aceptación (PA) con resultado esperado | Sección 7 de la ficha |
| 2 | El trabajo está en la rama del programador, actualizado con `develop` y sin conflictos, listo para el pull request | `git status`, `git log develop..HEAD` |
| 3 | Hay pruebas automáticas y todas pasan: unitarias para el cálculo y funcionales para pantallas y endpoints | `.venv/Scripts/python manage.py test`; en Android `./gradlew test` |
| 4 | Cada caso de prueba (CP) de la historia está verificado con su valor exacto, diferencia de 0 | Pruebas que usan los CP de la ficha |
| 5 | No hay datos fijos del Excel ni de un caso de prueba en el código | Búsqueda del paso 5 de la skill |
| 6 | La ficha tiene la bitácora de cada tarea, las horas reales y las PA con su resultado obtenido | Ficha |
| 7 | El estado está actualizado en `docs/ESTADO.md` | ESTADO |
| 8 | Nombres propios en español, sin tildes ni ñ | Revisión del diff |
| 9 | El cálculo está en `calculos/`, sin consultas a la base de datos, con `Decimal` y redondeo `ROUND_HALF_UP` | Revisión del diff |
| 10 | No se modificaron migraciones que ya estaban en `develop`; las nuevas solo contienen lo esperado | `git diff develop -- */migrations/` |
| 11 | Solo se tocaron archivos del plan aprobado | Comparar el diff con la sección 5 y 6 de la ficha |
| 12 | No se suben secretos (`.env`, tokens, contraseñas, `*.jks`) | `git status`, revisión del diff |
| 13 | No se editó `CLAUDE.md`, `.claude/` ni `docs/PLAN.md` (este último solo lo toca `/cerrar`) | `git diff develop --stat` |

El punto 7 de la DoD del documento (tarjeta en "Hecho" en Trello con el enlace al pull request) se hace después de unir, y lo recuerda `/cerrar`.
