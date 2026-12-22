# Predicont: plan maestro del sistema

Grupo 3, Computación Móvil y Presupuestos, ESPOCH Sede Morona Santiago. Versión 1 (parte 1), 18/12/2026.

## 0. Cómo usar este plan

Este documento es la especificación de Predicont: dice qué se construye, con qué reglas y cómo se comprueba. Lo edita solo Anthony (Scrum Master). La única excepción es la skill `/cerrar`, que al cerrar una historia escribe en su subsección "Implementado" y en la sección 11, "Inventario de lo construido". Cualquier cambio a este archivo necesita la aprobación de Anthony en el pull request.

El avance diario, las dudas y las faltas no van aquí sino en `docs/ESTADO.md`. Lo que hizo cada persona en cada historia va en su ficha, en `docs/historias/`.

La fuente para el docente es el Word del entregable. Si cambia algo de la especificación, se actualizan los dos en la misma fecha.

Partes pendientes de este plan: las secciones 7 (API), 8 (pantallas) y 9 (despliegue), y las historias de los Sprints 2 y 3 y de la reserva (10.2 a 10.4), se escriben antes de la Sprint Review del 21/12/2026.

## 1. Resumen del proyecto

Predicont es un sistema para la carrera de Contabilidad y Auditoría que elabora el presupuesto de ventas de cualquier empresa a partir de su historial. Es un proyecto multidisciplinario: el Grupo 3 desarrolla el software y la asignatura de Presupuestos aporta el método y valida los resultados.

El contador registra en la web la empresa, sus categorías y productos, el historial de unidades vendidas, los precios y los datos del presupuesto. El sistema proyecta las unidades por mínimos cuadrados con el total de la empresa, las reparte por participación entre categorías y productos, y calcula ventas brutas, descuentos, ventas netas, ventas al contado y a crédito, con alertas de disponibilidad. El gerente consulta los resultados desde una app Android que consume la API y no modifica nada.

El Excel de Calzados Andinos es el caso de referencia, no el límite: el sistema debe servir para cualquier empresa que registre sus ventas en unidades.

Roles del proyecto: el Product Owner es el Ing. Guido Logroño (Presupuestos); el coach y evaluador es el Ing. Paúl Machado (Computación Móvil); Anthony Martínez es Scrum Master y desarrollador (cálculo, integración y despliegue); Heidy Bacacela desarrolla la web y la base de datos; Rosa Chimbolema desarrolla la API y la app. "Responsable" de una historia significa quien coordina y responde por ella, no quien la hace sola.

Roles del sistema: el superadministrador crea usuarios y empresas y asigna qué empresas ve cada uno; el contador registra datos, calcula y revisa en la web, y puede tener varias empresas; el gerente solo consulta sus empresas desde la app.

Fuera de alcance en esta versión: impuestos, presupuesto de cobros, otros métodos de pronóstico, conversión automática entre tipos de periodo, varias monedas, subcategorías, facturación e inventarios, iOS, notificaciones y edición desde el celular.

## 2. Arquitectura y estructura del repositorio

Predicont Web usa plantillas de Django; Predicont API usa Django REST Framework; el cálculo es Python puro en la app `calculos`; la base de datos es PostgreSQL (local en cada PC para desarrollar, en Render para producción); Predicont Móvil es una app Android en Kotlin con MVVM, Android 8.0 (API 26) o superior. Versiones del grupo: Python 3.13, Django 5.2, PostgreSQL 19.

```
predicont/
├── CLAUDE.md          reglas para la IA (solo Anthony)
├── .claude/           skills del flujo de trabajo y permisos (solo Anthony)
├── .github/           CODEOWNERS
├── docs/              PLAN.md, ESTADO.md e historias/
├── config/            settings y urls de Django
├── core/              modelos: usuarios, empresas, presupuestos y datos de entrada
├── calculos/          funciones puras de cálculo, sin base de datos
├── web/               vistas y plantillas de la web
├── api/               API REST
├── fixtures/          Caso 1 y Caso 2 para pruebas y demostraciones
├── android/           app Kotlin (Android Studio abre solo esta carpeta)
├── manage.py
└── requirements.txt
```

Flujo de datos: el contador ingresa los datos en `web`, que los guarda con los modelos de `core`; al calcular, `web` lee los datos, llama a las funciones de `calculos` y guarda el resultado; `api` entrega esos resultados ya calculados; la app solo muestra lo que entrega la API.

## 3. Reglas del equipo

### 3.1 Ramas y pull requests

Las ramas son `main` (versión estable), `develop` (integración) y una por integrante: `anthony`, `heidy` y `rosa`. Nadie sube directo a `main` ni a `develop`: todo entra a `develop` por pull request. Cada pull request lo aprueba una integrante distinta de la autora; nadie aprueba su propio código. Los que tocan `calculos/`, `docs/PLAN.md` o `CLAUDE.md` los aprueba Anthony; si el autor es Anthony, aprueba Heidy o Rosa, y él los une como administrador. El pull request con la ficha y el plan general de una historia lo aprueba una integrante que tenga tareas en esa historia.

Antes de empezar una tarea, cada uno actualiza su rama con `develop`, porque por ahí llegan las fichas y los planes aprobados.

### 3.2 Commits

Cada integrante hace commit de su propio trabajo desde su propia cuenta, porque la nota individual cuenta los commits de cada uno. Ninguna IA hace commit ni push. Formato del mensaje: `TI-08.1: servicio de minimos cuadrados con X consecutiva`. Para documentos de una historia: `HU-08: especificacion y plan` o `HU-08: cierre de la historia y actualizacion del PLAN`. Los commits son pequeños y de una sola tarea.

### 3.3 Código Python y Django

Todo lo propio va en español y sin tildes ni ñ: modelos, campos, funciones, variables, URLs, endpoints y nombres de archivos (`Empresa`, `calcular_recta`, `anio`, `categoria`). Lo que viene del framework queda en inglés (`models.Model`, `id`). Los textos que ve el usuario sí llevan tildes.

El cálculo va solo en `calculos`, en funciones puras que reciben números y devuelven resultados, sin consultar la base de datos; la web y la API las llaman, nunca las copian. Dinero, coeficientes y porcentajes usan `Decimal`, nunca `float`, y el redondeo es `ROUND_HALF_UP` (aritmético, igual que Excel).

El sistema sirve para cualquier empresa: ningún dato del Excel ni de los casos de prueba aparece en el código fuera de las pruebas y de `fixtures/`.

### 3.4 Código Android

Kotlin, arquitectura MVVM (pantallas, ViewModel, repositorio y fuente de datos remota), Retrofit para consumir la API, Android 8.0 (API 26) como mínimo. Android Studio abre solo la carpeta `android/`. El proyecto se crea con File > New > New Project dentro de `predicont/android`, sin activar la opción de crear un repositorio Git, porque el repositorio ya existe. La clave de firma del APK (`*.jks`) nunca se sube.

### 3.5 Base de datos, migraciones y secretos

Cada integrante usa PostgreSQL local con los datos de su `.env`, que nunca se sube; en el repositorio solo está `.env.example`. Las migraciones que ya están en `develop` no se modifican: si un modelo cambia, se crea una migración nueva. Cada historia crea solo las tablas que necesita, siguiendo el modelo de la sección 4.

### 3.6 Pruebas

En el cálculo se escriben primero las pruebas con los valores exactos de los casos de prueba (sección 6) y después el código. Las pantallas y los endpoints tienen pruebas funcionales. Antes de cada pull request se ejecutan todas las pruebas del proyecto (`.venv/Scripts/python manage.py test`) y en Android `./gradlew test`. Una tarea con una prueba fallando no se entrega.

### 3.7 Definición de Hecho

Una historia solo pasa a "Hecho" cuando cumple todo esto. Si falta algo, vuelve a "En progreso" y no suma puntos a la velocidad.

| N.º | Criterio | Verifica |
|---|---|---|
| 1 | Cumple todos sus criterios de aceptación (mínimo 3) y el Product Owner la acepta en la Sprint Review | Product Owner |
| 2 | El código está en `develop` mediante un pull request aprobado por una integrante distinta de la autora (Anthony si toca el cálculo o el PLAN), sin conflictos | Scrum Master |
| 3 | Tiene pruebas automáticas que pasan: unitarias para el cálculo y funcionales para pantallas y endpoints | Desarrollador |
| 4 | Los resultados coinciden con los casos de prueba de la sección 6 cuando aplica, con diferencia de 0 | Desarrollador |
| 5 | Funciona para cualquier empresa: no tiene datos fijos del Excel en el código | Revisor del pull request |
| 6 | La documentación está actualizada: ficha de la historia, `docs/ESTADO.md`, la subsección "Implementado" de este plan y el README cuando aplica | Scrum Master |
| 7 | La tarjeta está en "Hecho" en Trello, con el enlace al pull request | Scrum Master |

### 3.8 Trabajo con la IA y las skills

Los tres programan con la extensión de Claude Code en VS Code. Toda historia se trabaja con las skills, en este orden: `/especificar HU-xx` crea la ficha; `/planificar HU-xx` escribe el plan general y los acuerdos entre tareas (los dos los hace la responsable de la historia); si la historia tiene tareas de más de una persona, la ficha se une a `develop` en un pull request corto; `/planificar TI-xx.n` lo hace quien programa cada tarea, porque nadie planifica el trabajo de otra persona; `/implementar TI-xx.n` programa una tarea a la vez; `/revisar HU-xx` comprueba la Definición de Hecho antes del pull request; `/cerrar HU-xx` completa la ficha y actualiza este plan dentro del pull request de la última tarea.

La IA no inventa requisitos: si la especificación no alcanza, anota la duda en `docs/ESTADO.md` y se detiene. Las dudas de negocio (qué se calcula, qué espera el usuario) las responde el Product Owner; las técnicas (cómo se organiza el código) las decide el equipo. Anthony registra la respuesta en el PLAN con su origen, pero no decide solo. Quien entrega una tarea debe entender y poder explicar todo su código en la Sprint Review. Nunca se le pasa a la IA el contenido del `.env` ni contraseñas.

### 3.9 Quién edita cada archivo

`CLAUDE.md`, `.claude/` y `.github/` los edita solo Anthony. Este plan lo edita Anthony, salvo lo que escribe `/cerrar`. `docs/ESTADO.md` lo editan todos, cada uno solo en sus filas. Cada ficha de `docs/historias/` la crea el responsable de la historia, y cada integrante escribe solo en el bloque de su tarea. Cualquier cambio a la sección 3 de este plan se pasa también a `CLAUDE.md` en el mismo commit.

### 3.10 Estructura del repositorio

La estructura de la sección 2 no se cambia: no se renombran, mueven ni borran las carpetas y apps existentes (`config`, `core`, `calculos`, `web`, `api`), ni se crean apps nuevas de Django sin aprobación de Anthony. Sí se agregan las carpetas previstas (`docs/`, `fixtures/`, `android/`, `.claude/`, `.github/`) y, dentro de cada app, lo normal de Django: `templates/`, `static/`, `tests/`, `urls.py`, `forms.py`, `serializers.py`. Si una historia necesita algo distinto, se anota como duda para Anthony.

### 3.11 Sprint Planning

Al inicio de cada sprint, los tres eligen las historias, las dividen en tareas de ingeniería y se reparten las historias y las tareas. Anthony solo registra lo acordado: las tareas en la sección 10 de este plan y los responsables en `docs/ESTADO.md`.

## 4. Modelo de datos

La Empresa guarda lo que no cambia entre presupuestos: sus datos generales, sus categorías y sus productos. El Presupuesto guarda todo lo que se usa para calcular: historial, precios, participación, descuentos, contado, disponibilidad y horizonte, y de él cuelgan los cálculos. Al crear una empresa se crea automáticamente su "Presupuesto principal" y la web trabaja directamente con él; no hay pantallas para varios presupuestos hasta la HU-32 (duplicar escenario). "Escenario" en la guía equivale a Presupuesto aquí.

Una "línea" es lo que se vende y se reparte: un producto, o una categoría cuando no tiene productos. Las tablas que guardan datos por línea tienen `categoria` (obligatoria) y `producto` (vacío si la línea es la categoría).

Todos los modelos van en la app `core`. Los nombres de campo de esta tabla son los que se usan en el código.

| Modelo | Campos | Reglas |
|---|---|---|
| `PerfilUsuario` | `usuario` (1:1 con el usuario de Django), `rol` (SUPERADMIN, CONTADOR, GERENTE) | Contraseña con el hash de Django |
| `UsuarioEmpresa` | `usuario`, `empresa` | Único por usuario y empresa; un usuario ve solo sus empresas |
| `Empresa` | `nombre`, `unidad_medida` (por defecto "unidades"), `moneda` (USD), `tipo_periodo` (SEMANAL, MENSUAL, TRIMESTRAL, ANUAL), `creado_en` | Nombre único; un solo tipo de periodo para todos sus cálculos |
| `Categoria` | `empresa`, `nombre`, `orden` | Nombre único dentro de la empresa; puede tener o no productos |
| `Producto` | `categoria`, `nombre`, `orden` | Nombre único dentro de la categoría; no tiene tipo de periodo propio (HU-06 eliminada) |
| `Presupuesto` | `empresa`, `nombre` (por defecto "Presupuesto principal"), `horizonte` (1 a 12, por defecto 3), `modo_participacion` (CALCULADA o MANUAL), `porcentaje_contado` (0 a 100, 2 decimales, opcional), `a_referencia` y `b_referencia` (opcionales), `pendiente_recalculo` (sí o no), `creado_en`, `actualizado_en` | Nombre único dentro de la empresa |
| `PeriodoHistorico` | `presupuesto`, `numero` (X = 1, 2, … n), `etiqueta` (por ejemplo "Enero 2026") | Número único dentro del presupuesto; números consecutivos desde 1 |
| `VentaHistorica` | `periodo`, `categoria`, `producto` (opcional), `unidades` (entero ≥ 0) | Una sola fila por línea y periodo; si la línea no vendió, se registra 0 |
| `PrecioLinea` | `presupuesto`, `categoria`, `producto` (opcional), `precio` (2 decimales, mayor que 0) | Un precio por línea: por producto, o promedio de la categoría sin productos |
| `ParticipacionManual` | `presupuesto`, `categoria`, `producto` (opcional), `porcentaje` (fracción con 4 decimales, por ejemplo 0,4500) | Solo se usa en modo MANUAL; categorías suman 1, y los productos de cada categoría suman 1 |
| `DescuentoLinea` | `presupuesto`, `categoria`, `producto` (opcional), `numero_periodo` (X proyectado), `porcentaje` (0 a 100, 2 decimales) | Si no hay fila, el descuento es 0 |
| `Disponibilidad` | `presupuesto`, `numero_periodo` (X proyectado), `unidades` | Opcional; se compara con el total proyectado del periodo |
| `Proyeccion` | `presupuesto`, `creado_por`, `fecha_calculo`, `n`, `suma_x`, `suma_y`, `suma_x2`, `suma_xy`, `a`, `b` (8 decimales), `r2` (6 decimales, vacío si no aplica), `confiabilidad` (ALTA, MEDIA, BAJA, NO_APLICA), `horizonte`, `vigente` (sí o no) | Cada cálculo crea una fila; la última válida es la vigente |
| `DetalleProyeccion` | `proyeccion`, `numero_periodo`, `etiqueta`, `categoria` y `producto` (los dos vacíos en la fila del total), `participacion` (4 decimales), `unidades` (entero ≥ 0; una proyección con valores negativos no se guarda, ver paso 6 de la sección 5), `ventas_brutas`, `descuento`, `ventas_netas`, `contado`, `credito` (2 decimales), `faltante_disponibilidad` (opcional) | Una fila por línea y periodo, más la del total |

Cuándo se crea cada tabla: el Sprint 1 crea `Empresa`, `Categoria`, `Producto`, `Presupuesto`, `PeriodoHistorico`, `VentaHistorica`, `PrecioLinea`, `ParticipacionManual`, `Proyeccion` y `DetalleProyeccion` (solo con unidades y participación); el Sprint 2 agrega `DescuentoLinea`, los montos de `DetalleProyeccion`, `PerfilUsuario` y `UsuarioEmpresa`; el Sprint 3 agrega `Disponibilidad` y el uso de `pendiente_recalculo`.

## 5. Modelo de cálculo

Todos los datos de un cálculo usan el mismo tipo de periodo y todas las líneas tienen los mismos periodos. El redondeo es aritmético (0,5 sube), igual que Excel. Los coeficientes se calculan con todos sus decimales y se muestran con 4.

| Paso | Cálculo | Regla | Función prevista en `calculos` | Historia |
|---|---|---|---|---|
| 1 | Serie total | Y = unidades de la empresa en cada periodo (suma de todas sus líneas); X = 1, 2, … n, con n ≥ 5 y sin huecos | `validar_historial`, `serie_total` | HU-04, HU-08 |
| 2 | Sumatorias | n, ΣX, ΣY, ΣX², ΣXY | `calcular_recta` | HU-08 |
| 3 | Pendiente e intercepto | b = (n·ΣXY − ΣX·ΣY) / (n·ΣX² − (ΣX)²); a = (ΣY − b·ΣX) / n | `calcular_recta` | HU-08 |
| 4 | Ecuación | Y = a + b·X. Interpretación: "cada periodo se venden en promedio b unidades más (o menos si b es negativa)". Un valor de referencia (por ejemplo a = 766) se muestra aparte y no reemplaza al calculado | `calcular_recta` | HU-08 |
| 5 | Confiabilidad | R² = 1 − Σ(Y − Ŷ)² / Σ(Y − Ȳ)². Alta si R² ≥ 0,90; Media de 0,70 a menos de 0,90; Baja si es menor a 0,70, con advertencia. Si todas las ventas son iguales, b = 0 y R² "no aplica" con aviso | `calcular_r2`, `clasificar_confiabilidad` | HU-11 |
| 6 | Proyección | Para X = n+1 … n+h (h de 1 a 12, 3 por defecto): redondeo(a + b·X). 0 es válido. Un valor negativo muestra advertencia, no se reemplaza por 0 y la proyección no se guarda como válida | `proyectar` | HU-09 |
| 7 | Participación | Manual (categorías suman 100 % y los productos de cada categoría también) o calculada: unidades totales de la línea ÷ unidades totales del grupo (categorías sobre la empresa; productos sobre su categoría). Se redondea a 4 decimales; la última línea del grupo recibe 1 menos la suma de las demás | `calcular_participacion`, `validar_participacion_manual` | HU-12 |
| 8 | Distribución | Primero por categorías y luego por productos. Todas las líneas excepto la última: redondeo(unidades × participación); la última recibe el remanente. Si el remanente es negativo, se rechaza y se piden porcentajes corregidos | `distribuir` | HU-13 |
| 9 | Ventas brutas | Unidades de la línea × precio de la línea | `ventas_brutas` | HU-14 |
| 10 | Descuentos y netas | Descuento = redondeo(ventas brutas de la línea × % de la línea en ese periodo, 2 decimales); ventas netas = brutas − descuentos | `aplicar_descuentos` | HU-29 |
| 11 | Contado y crédito | Contado del periodo = redondeo(ventas netas del periodo × % de contado, 2 decimales); crédito = ventas netas − contado | `contado_credito` | HU-30 |
| 12 | Disponibilidad | Si las unidades proyectadas del periodo superan la disponibilidad, alerta con la diferencia; no se modifica la proyección | `comparar_disponibilidad` | HU-28 |
| 13 | Cuadre e indicadores | Suma de líneas = total; brutas − descuentos = netas; contado + crédito = netas. Precio promedio = ventas brutas ÷ unidades; crecimiento de las ventas netas entre el primer y el último periodo; línea líder = mayores ventas brutas; % de descuento = descuentos ÷ ventas brutas | `controles_cuadre`, `indicadores` | HU-15 |

La X centrada (método abreviado de clase) da la misma proyección y puede mostrarse como alternativa, pero el cálculo oficial usa X consecutiva.

## 6. Casos de prueba

### 6.1 Caso 1: Calzados Andinos (Excel de referencia)

Datos mensuales de enero a mayo: 850, 920, 980, 1 080 y 1 170. Tres categorías sin productos, con participación manual: Damas 45 % a 38 USD, Caballeros 35 % a 45 USD y Niños 20 % a 28 USD. Descuentos: Damas 5 % en julio, Caballeros 4 % y Niños 3 % en agosto. Contado 60 %. Horizonte de 3 meses.

Resultados: n = 5; ΣX = 15; ΣY = 5 000; ΣX² = 55; ΣXY = 15 800; b = 80; a = 760; Y = 760 + 80X; R² = 0,9907 (Alta).

| Concepto | Junio (X = 6) | Julio (X = 7) | Agosto (X = 8) | Total |
|---|---|---|---|---|
| Unidades | 1 240 | 1 320 | 1 400 | 3 960 |
| Damas / Caballeros / Niños | 558 / 434 / 248 | 594 / 462 / 264 | 630 / 490 / 280 | 1 782 / 1 386 / 792 |
| Ventas brutas | 47 678,00 | 50 754,00 | 53 830,00 | 152 262,00 |
| Descuentos | 0,00 | 1 128,60 | 1 117,20 | 2 245,80 |
| Ventas netas | 47 678,00 | 49 625,40 | 52 712,80 | 150 016,20 |
| Contado (60 %) | 28 606,80 | 29 775,24 | 31 627,68 | 90 009,72 |
| Crédito | 19 071,20 | 19 850,16 | 21 085,12 | 60 006,48 |

### 6.2 Caso 2: distribuidora ficticia (caso propio)

Datos trimestrales de 6 trimestres (caso par). La categoría Bebidas tiene dos productos: Jugo a 1,25 USD (84, 92, 91, 102, 108, 112) y Agua a 0,80 USD (42, 46, 46, 51, 54, 57). La categoría Snacks no tiene productos y su precio promedio es 2,10 USD (84, 92, 91, 102, 108, 112). Total por trimestre: 210, 230, 228, 255, 270 y 281. Participación calculada. Descuento de 10 % en Snacks en X = 8. Contado 70 %. Disponibilidad de 320 por trimestre. Horizonte de 4 trimestres.

Resultados: n = 6; ΣX = 21; ΣY = 1 474; ΣX² = 91; ΣXY = 5 410; b = 14,3429; a = 195,4667; R² = 0,9581 (Alta). Participación: Bebidas 0,6004 y Snacks 0,3996; dentro de Bebidas, Jugo 0,6655 y Agua 0,3345.

| Concepto | X = 7 | X = 8 | X = 9 | X = 10 | Total |
|---|---|---|---|---|---|
| Unidades | 296 | 310 | 325 | 339 | 1 270 |
| Bebidas (Jugo / Agua) | 178 (118 / 60) | 186 (124 / 62) | 195 (130 / 65) | 204 (136 / 68) | 763 |
| Snacks | 118 | 124 | 130 | 135 | 507 |
| Ventas brutas | 443,30 | 465,00 | 487,50 | 507,90 | 1 903,70 |
| Descuentos | 0,00 | 26,04 | 0,00 | 0,00 | 26,04 |
| Ventas netas | 443,30 | 438,96 | 487,50 | 507,90 | 1 877,66 |
| Contado (70 %) | 310,31 | 307,27 | 341,25 | 355,53 | 1 314,36 |
| Crédito | 132,99 | 131,69 | 146,25 | 152,37 | 563,30 |
| Disponibilidad 320 | Sin alerta | Sin alerta | Alerta: faltan 5 | Alerta: faltan 19 | |

Los valores de los Casos 1 y 2 se recalcularon de forma independiente el 18/12/2026 y coinciden.

### 6.3 Casos de prueba del sistema

| ID | Qué prueba | Datos | Resultado esperado | Historia |
|---|---|---|---|---|
| CP-01 | Recta, caso impar | Caso 1 | b = 80, a = 760, R² = 0,9907 (Alta) | HU-08, HU-11 |
| CP-02 | Recta, caso par | Caso 2 | b = 14,3429, a = 195,4667, R² = 0,9581 | HU-08, HU-11 |
| CP-03 | Proyección | Casos 1 y 2 | 1 240, 1 320, 1 400 / 296, 310, 325, 339 | HU-09 |
| CP-04 | Historial insuficiente | 4 periodos | Bloquea el cálculo e indica el motivo | HU-08 |
| CP-05 | Proyección negativa | 500, 400, 300, 200, 100; h = 3 | 0, −100, −200; 0 es válido y hay advertencia en X = 7 y 8 | HU-09 |
| CP-06 | Confiabilidad media y baja | 100, 115, 110, 130, 135 / 200, 230, 210, 250, 240 | R² = 0,8705 (Media) / 0,5814 (Baja, con advertencia) | HU-11 |
| CP-07 | Participación calculada | Caso 2 | 60,04 % / 39,96 %; 66,55 % / 33,45 % | HU-12 |
| CP-08 | Participación manual inválida | 45 %, 35 %, 15 % | Se rechaza porque no suma 100 % | HU-12 |
| CP-09 | Distribución con remanente | Casos 1 y 2 | 558 / 434 / 248; 178 (118 / 60) y 118 | HU-13 |
| CP-10 | Remanente negativo | 3 unidades al 50 %, 50 % y 0 % | 2, 2 y −1: se rechaza | HU-13 |
| CP-11 | Brutas, descuentos y netas | Casos 1 y 2 | 152 262,00 − 2 245,80 = 150 016,20 / 1 903,70 − 26,04 = 1 877,66 | HU-14, HU-29 |
| CP-12 | Contado y crédito | Casos 1 y 2 | 90 009,72 y 60 006,48 / 1 314,36 y 563,30 | HU-30 |
| CP-13 | Disponibilidad | Caso 1 con 1 300 al mes; Caso 2 con 320 | Caso 1: alerta en julio (faltan 20) y agosto (faltan 100); Caso 2: alerta en X = 9 y 10 | HU-28 |
| CP-14 | Historial constante | 100, 100, 100, 100, 100 | b = 0; proyección de 100; R² "no aplica" con aviso | HU-08, HU-11 |

En el Sprint 1, la HU-08 verifica b, a y las sumatorias de CP-01, CP-02, CP-04 y CP-14; los valores de R² de esos casos los verifica la HU-11.

## 7. API REST

Pendiente (parte 2, antes del 21/12/2026).

## 8. Pantallas

Pendiente (parte 2, antes del 21/12/2026).

## 9. Entorno y despliegue

La instalación local está en el README del repositorio. Lo demás queda pendiente (parte 2, antes del 21/12/2026).

## 10. Historias por sprint

Cada historia tiene su especificación, sus tareas de ingeniería y una subsección "Implementado" que llena `/cerrar`. Estado y avance: ver `docs/ESTADO.md`.

### 10.1 Sprint 1 (15/12 al 21/12/2026)

Objetivo: el contador registra una empresa con sus categorías, productos, historial y precios, y obtiene la recta, la proyección de 3 periodos y la participación de cada categoría, con resultados iguales al Excel de referencia. Compromiso: 34 puntos.

### IT-01 Arquitectura, repositorio y base de datos

Responsable: Anthony. Puntos: 3. Depende de: ninguna. Épica: E0.

Descripción: repositorio con estructura de ramas, README inicial, modelo de datos y diagrama entidad-relación, y plantilla base de la web.

Criterios de aceptación:

1. El proyecto Django corre en la PC de cada integrante, conectado a su PostgreSQL local, siguiendo el README.
2. Los modelos del Sprint 1 de la sección 4 existen con sus restricciones y migraciones, y el diagrama entidad-relación coincide con ellos.
3. La web tiene una plantilla base con menú, estilos e inicio de sesión, de la que heredan las demás pantallas.

Tareas de ingeniería:

| Tarea | Nombre | Tipo | Horas | Responsable | Fechas |
|---|---|---|---|---|---|
| TI-01.1 | Crear el proyecto Django, conectar PostgreSQL y el repositorio con ramas y README | Otra | 4 | Anthony | 13/12 |
| TI-01.2 | Modelos del Sprint 1 según la sección 4 y diagrama entidad-relación | Desarrollo | 4 | Heidy | 15/12 |
| TI-01.3 | Plantilla base de la web: menú, estilos e inicio de sesión | Desarrollo | 4 | Rosa | 15/12 |

Material de referencia: para TI-01.2, los modelos de la rama `heidy` (anteriores a las respuestas del PO); para TI-01.3, el prototipo HTML de la carpeta TI-01.3 (ver sección 12).

#### Implementado

Hecha el 21/12/2026. Pull requests #1 (TI-01.2), #3 (TI-01.3), #4 (revisión) y #5 (cierre). Ficha: [IT-01](historias/IT-01.md).

TI-01.1, anterior al flujo de trabajo con skills: estructura del proyecto Django con las apps `config`, `core`, `calculos`, `web` y `api`, conexión a PostgreSQL por `.env` con django-environ, `.env.example`, `.gitignore`, `requirements.txt` y README de instalación. Commit 23fcd04 en `develop`.

TI-01.2 (Heidy): los diez modelos del Sprint 1 de la sección 4 en `core/models.py`, con sus `UniqueConstraint` y validadores; una sola migración `core/migrations/0001_initial.py`; los modelos registrados en `core/admin.py`; pruebas en `core/tests.py`; diagrama entidad-relación en `docs/diagrama_er_predicont.jpg`.

TI-01.3 (Rosa): plantilla base `web/templates/web/base.html` (bloques `titulo` y `contenido`), menú `web/templates/web/_menu.html`, estilos `web/static/web/css/estilos.css` y `web/static/web/js/principal.js`, inicio de sesión y pantalla de inicio (`web/urls.py` con `login`, `logout` e `inicio`; `web/views.py`; `login.html` e `inicio.html`), configuración de sesión en `config/settings.py` y pruebas en `web/tests.py`.

Decisiones al construir:
- `DetalleProyeccion.participacion` es obligatoria y la fila del total lleva 1.0000 (D-H1).
- Las opciones del menú sin pantalla aparecen como "Próximamente", y cada historia agrega su enlace.
- El cierre de sesión es por POST.
- En el Sprint 1 los usuarios se crean con `createsuperuser` y el admin de Django.

### HU-02 Registrar empresa

Responsable: Heidy. Puntos: 3. Depende de: IT-01. Épica: E1.

Historia: Como contador, quiero registrar una empresa con su nombre, unidad de medida, moneda y tipo de periodo general, para usar el sistema con cualquier tipo de negocio.

Criterios de aceptación:

1. Se registra, edita y lista una empresa.
2. No se permiten nombres duplicados.
3. El tipo de periodo general (semanal, mensual, trimestral o anual) queda guardado y se usa en todos los cálculos de la empresa. La moneda es USD en esta versión.

Además: al crear una empresa se crea automáticamente su "Presupuesto principal" (sección 4).

Tareas de ingeniería:

| Tarea | Nombre | Tipo | Horas | Responsable | Fechas |
|---|---|---|---|---|---|
| TI-02.1 | Crear, editar y listar empresas | Desarrollo | 4 | Heidy | 16/12 |
| TI-02.2 | Validar nombres duplicados y tipo de periodo | Desarrollo | 1,5 | Heidy | 16/12 |

#### Implementado

Hecha el 21/12/2026. Pull request #10 (TI-02.1, TI-02.2 y revisión) y un pull request aparte para el cierre. Ficha: [HU-02](historias/HU-02.md).

TI-02.1 (Heidy): `crear_empresa` en `core/servicios.py` (empresa con moneda USD y su "Presupuesto principal" en una sola transacción); `EmpresaForm` en `web/forms.py`; vistas `empresa_lista`, `empresa_crear` y `empresa_editar` en `web/views.py` con sus URLs en `web/urls.py` (`/empresas/`, `/empresas/nueva/` y `/empresas/<int:pk>/editar/`); plantillas `web/templates/web/empresas/lista.html` y `formulario.html`; enlace "Empresas" en `_menu.html`.

TI-02.2 (Heidy): restricción `uniq_empresa_nombre_sin_mayusculas` sobre `Lower("nombre")` en `Empresa`, en la migración `core/migrations/0002_empresa_nombre_sin_mayusculas.py`; `empresa_tiene_datos` en `core/servicios.py`; en `EmpresaForm`, `clean_nombre` y `tipo_periodo` deshabilitado cuando la empresa tiene datos.

Decisiones al construir:
- D-H2 (ratificada por el PO el 22/12/2026): el tipo de periodo no se cambia si la empresa tiene periodos históricos o proyecciones.
- D-H3 (ratificada por el PO el 22/12/2026): el nombre no se repite aunque cambien las mayúsculas o haya espacios al inicio o al final.
- Las empresas se crean siempre con `crear_empresa`, para que ninguna quede sin su "Presupuesto principal".
- No se eliminan empresas; hasta HU-01 cualquier usuario con sesión ve todas.

### HU-03 Registrar categorías y productos

Responsable: Heidy. Puntos: 5. Depende de: HU-02. Épica: E2.

Historia: Como contador, quiero crear categorías y, si lo necesito, productos dentro de cada una, para organizar lo que vende la empresa.

Criterios de aceptación:

1. Se crean categorías con o sin productos.
2. En cualquier momento se agregan productos a una categoría existente o nuevas categorías.
3. No se permiten nombres repetidos dentro de la misma empresa o categoría.

Tareas de ingeniería:

| Tarea | Nombre | Tipo | Horas | Responsable | Fechas |
|---|---|---|---|---|---|
| TI-03.1 | Modelos y formularios de categorías y productos | Desarrollo | 5 | Heidy | 16/12 al 17/12 |
| TI-03.2 | Pantalla de categorías con sus productos | Desarrollo | 4 | Rosa | 17/12 |

#### Implementado

Hecha el 21/12/2026. Pull requests #12 (TI-03.1), #22 (TI-03.2) y #23 (revisión y cierre). Ficha: [HU-03](historias/HU-03.md).

TI-03.1 (Heidy): restricciones `uniq_categoria_empresa_nombre_sin_mayusculas` y `uniq_producto_categoria_nombre_sin_mayusculas` sobre `Lower("nombre")` en `Categoria` y `Producto`, en la migración `core/migrations/0003_categoria_producto_nombre_sin_mayusculas.py`; `crear_categoria`, `crear_producto`, `categoria_tiene_datos_como_linea` y `MENSAJE_PRIMER_PRODUCTO` en `core/servicios.py`; `CategoriaForm` y `ProductoForm` en `web/forms.py`.

TI-03.2 (Rosa): vistas `categoria_empresas`, `categoria_lista`, `categoria_crear` y `producto_crear` en `web/views.py` con sus URLs en `web/urls.py` (`/categorias/`, `/empresas/<int:empresa_pk>/categorias/`, `/empresas/<int:empresa_pk>/categorias/nueva/` y `/categorias/<int:categoria_pk>/productos/nuevo/`); plantillas `web/templates/web/categorias/empresas.html` y `lista.html`; enlace "Categorías y productos" en `_menu.html`.

Decisiones al construir:
- D-H4 (ratificada por el PO el 22/12/2026): los nombres de categorías y productos no se repiten aunque cambien las mayúsculas o haya espacios al inicio o al final.
- D-H5 (provisional; el equipo la mantiene): una categoría sin productos que ya tiene ventas históricas, precio o participación manual como categoría no acepta su primer producto, y se muestra el motivo.
- Las categorías y los productos se crean siempre con `crear_categoria` y `crear_producto`, que ponen el `orden` al final de su grupo; ese orden es el que usan las líneas de HU-12.
- Las categorías y los productos son de la empresa, no del presupuesto. No se editan, renombran ni eliminan (no está en los criterios); hasta HU-01 cualquier usuario con sesión ve todas las empresas.

### HU-04 Registrar historial de ventas

Responsable: Rosa. Puntos: 5. Depende de: HU-03. Épica: E2.

Historia: Como contador, quiero registrar las unidades vendidas por periodo de cada producto, o de cada categoría si no tiene productos, para tener la base de las proyecciones.

Criterios de aceptación:

1. Se ingresan, editan y eliminan periodos con su etiqueta y unidades.
2. Se exigen al menos 5 periodos consecutivos y sin huecos.
3. Se rechazan unidades negativas o vacías.
4. El historial se registra en el tipo de periodo de la empresa; si el dato original está en otro tipo, el usuario lo convierte antes de ingresarlo. Si una línea no vendió en un periodo, se registra 0.

Tareas de ingeniería:

| Tarea | Nombre | Tipo | Horas | Responsable | Fechas |
|---|---|---|---|---|---|
| TI-04.1 | Tabla editable del historial de ventas | Desarrollo | 5 | Rosa | 16/12 al 17/12 |
| TI-04.2 | Validar 5 periodos consecutivos y unidades no negativas | Desarrollo | 3 | Rosa | 18/12 |

#### Implementado

Hecha el 21/12/2026. Pull request #24 (TI-04.2, TI-04.1, revisión y cierre). Ficha: [HU-04](historias/HU-04.md).

TI-04.2 (Rosa): `PeriodoHistoricoForm` y `UNIDADES_MAXIMAS` en `web/forms.py` (etiqueta y unidades por línea, obligatorias, enteras y ≥ 0); `aviso_historial` en `core/servicios.py`, que usa `MINIMO_PERIODOS` y `validar_historial` de `calculos`.

TI-04.1 (Rosa): `lineas_venta`, `agregar_periodo`, `editar_periodo`, `eliminar_ultimo_periodo`, `unidades_de_periodo` y `periodos_con_ventas` en `core/servicios.py`; vistas `historial_empresas`, `historial_lista`, `historial_periodo_nuevo`, `historial_periodo_editar` y `historial_eliminar_ultimo` en `web/views.py` con sus URLs en `web/urls.py` (`/historial/`, `/empresas/<int:empresa_pk>/historial/`, `/empresas/<int:empresa_pk>/historial/nuevo/`, `/empresas/<int:empresa_pk>/historial/<int:numero>/editar/` y `/empresas/<int:empresa_pk>/historial/eliminar-ultimo/`); plantillas `web/templates/web/historial/empresas.html`, `lista.html` y `periodo.html`; enlace "Historial de ventas" en `_menu.html`.

Decisiones al construir:
- D-R1 (ratificada por el PO el 22/12/2026): solo se elimina el último periodo, así los periodos siguen siendo 1, 2, … n sin renumerar; un periodo del medio se corrige editándolo. Los periodos se agregan siempre al final (X = mayor + 1).
- D-R2 (ratificada por el PO el 22/12/2026): el historial se guarda aunque tenga menos de 5 periodos; solo se bloquea el cálculo (HU-08, CP-04) y la pantalla avisa cuántos faltan.
- El historial es del "Presupuesto principal" de la empresa. Una línea creada después de registrar periodos se ve con "—" en la tabla y hay que escribir sus unidades al editar; mientras tanto `obtener_historial` la cuenta como 0.
- Marcar `Presupuesto.pendiente_recalculo` al editar el historial no está en los criterios y no se construyó.

### HU-05 Registrar precios

Responsable: Heidy. Puntos: 2. Depende de: HU-03. Épica: E2.

Historia: Como contador, quiero registrar el precio de cada producto, o un precio promedio por categoría si no tiene productos, para valorar la proyección en dinero.

Criterios de aceptación:

1. Cada producto o categoría sin productos tiene un precio.
2. El precio admite 2 decimales y es mayor que 0.
3. No se calcula el presupuesto si falta algún precio.

Tareas de ingeniería:

| Tarea | Nombre | Tipo | Horas | Responsable | Fechas |
|---|---|---|---|---|---|
| TI-05.1 | Registro de precios con validación | Desarrollo | 3 | Heidy | 18/12 |

#### Implementado

Hecha el 21/12/2026. Pull request #13 (TI-05.1, revisión y cierre). Ficha: [HU-05](historias/HU-05.md).

TI-05.1 (Heidy): restricción `precio_linea_mayor_que_cero` en `PrecioLinea`, en la migración `core/migrations/0004_precio_mayor_que_cero.py`; `obtener_precios`, `lineas_sin_precio` y `guardar_precios` en `core/servicios.py`; `PreciosForm` en `web/forms.py`; vistas `precio_empresas` y `precio_lista` en `web/views.py` con sus URLs en `web/urls.py` (`/precios/` y `/empresas/<int:empresa_pk>/precios/`); plantillas `web/templates/web/precios/empresas.html` y `lista.html`; enlace "Precios" en `_menu.html`.

Decisiones al construir:
- D-H6 (ratificada por el PO el 22/12/2026): sin precios se bloquea solo el cálculo en dinero (HU-14); la proyección de unidades no se bloquea. HU-05 deja `lineas_sin_precio` y el aviso de la pantalla; el bloqueo se comprueba en una PA de HU-14.
- Un precio vacío borra el que había. Las líneas se identifican como `(categoria_id, producto_id o None)`, igual que en HU-12.
- La pantalla usa el "Presupuesto principal" de la empresa.

### HU-08 Calcular la recta por mínimos cuadrados

Responsable: Anthony. Puntos: 8. Depende de: HU-04. Épica: E3.

Historia: Como contador, quiero que el sistema calcule a, b, la ecuación y su interpretación con X consecutiva (1, 2, … n), para obtener la tendencia sin cálculos manuales.

Criterios de aceptación:

1. Con 5 periodos (850, 920, 980, 1 080, 1 170) usa X = 1 a 5 y muestra ΣX = 15, ΣY = 5 000, ΣX² = 55, ΣXY = 15 800, b = 80 y a = 760 (Y = 760 + 80X).
2. Con 6 periodos (210, 230, 228, 255, 270, 281) usa X = 1 a 6 y muestra ΣX = 21, ΣY = 1 474, ΣX² = 91, ΣXY = 5 410, b = 14,3429 y a = 195,4667.
3. Con menos de 5 periodos bloquea el cálculo e indica el motivo.
4. La recta se calcula con el total de unidades de la empresa (suma de todas sus categorías y productos).
5. Si se registra un valor de referencia (por ejemplo a = 766 del enunciado), se muestra aparte, identificado, sin reemplazar el calculado.

Casos de prueba: CP-01, CP-02, CP-04 y CP-14 (sección 6.3). Pasos del modelo de cálculo: 1 a 4.

Tareas de ingeniería:

| Tarea | Nombre | Tipo | Horas | Responsable | Fechas |
|---|---|---|---|---|---|
| TI-08.1 | Servicio de mínimos cuadrados con X consecutiva y redondeo exacto | Desarrollo | 5 | Anthony | 16/12 al 17/12 |
| TI-08.2 | Pruebas automáticas con los casos CP-01, CP-02, CP-04 y CP-14 (sumatorias, a y b) | Desarrollo | 3 | Anthony | 17/12 |
| TI-08.3 | Pantalla del procedimiento y la ecuación | Desarrollo | 4 | Rosa | 19/12 |

#### Implementado

Hecha el 21/12/2026. Pull requests #6 (TI-08.2 y TI-08.1), #15 (TI-08.3), #17 y #18 (cierre). Ficha: [HU-08](historias/HU-08.md).

TI-08.2 y TI-08.1 (Anthony): `calculos/servicios.py` con `MINIMO_PERIODOS`, `HistorialInvalido`, `validar_historial`, `serie_total`, `Recta`, `calcular_recta` (sumatorias, b y a con `Decimal`, sin redondear, sin `float`) e `interpretar_recta`; pruebas en `calculos/tests.py` con CP-01, CP-02, CP-04 y CP-14.

TI-08.3 (Rosa): `obtener_historial` en `core/servicios.py`; pantalla `proyeccion` (`/proyeccion/?empresa=<id>`, `web/templates/web/proyeccion/recta.html`) con el procedimiento, la ecuación, la interpretación y el valor de referencia aparte; opción "Proyección" del menú habilitada; pruebas en `core/tests.py` y `web/tests.py`.

Decisiones al construir:
- No se guarda `Proyeccion`; lo hace HU-09.
- El valor de referencia se registra en el admin de Django en el Sprint 1.
- a y b se muestran con 4 decimales.
- La vista valida los periodos guardados antes de calcular, para detectar huecos.
- D-A1 respondida por el PO: no se agrega un texto especial para b = 0.

### HU-09 Proyectar los periodos siguientes

Responsable: Anthony. Puntos: 3. Depende de: HU-08. Épica: E3.

Historia: Como contador, quiero proyectar las unidades de 1 a 12 periodos siguientes (3 por defecto), para conocer la demanda esperada.

Criterios de aceptación:

1. Caso impar, 3 periodos: 1 240, 1 320 y 1 400.
2. Caso par: 296, 310 y 325.
3. Se usa redondeo aritmético (0,5 sube), igual que Excel.
4. Acepta de 1 a 12 periodos y avisa que mientras más lejana es la proyección, mayor es la incertidumbre.
5. Con 500, 400, 300, 200 y 100 el periodo 7 da −100: se muestra una advertencia, no se guarda como válido y no se reemplaza por 0.

Casos de prueba: CP-03 y CP-05. Paso del modelo de cálculo: 6.

Tareas de ingeniería:

| Tarea | Nombre | Tipo | Horas | Responsable | Fechas |
|---|---|---|---|---|---|
| TI-09.1 | Proyección de 1 a 12 periodos con redondeo, aviso de negativos y pruebas | Desarrollo | 3 | Anthony | 18/12 |
| TI-09.2 | Tabla de proyección en pantalla | Desarrollo | 2 | Heidy | 19/12 |

#### Implementado

Hecha el 22/12/2026. Pull requests #9 (TI-09.1), #19 (TI-09.2) y #25 (cierre). Ficha: [HU-09](historias/HU-09.md).

TI-09.1 (Anthony): `HORIZONTE_MINIMO`, `HORIZONTE_MAXIMO`, `HORIZONTE_POR_DEFECTO`, `HorizonteInvalido`, `AVISO_INCERTIDUMBRE`, `ValorProyectado`, `proyectar`, `proyeccion_valida` y `advertencias_proyeccion` en `calculos/servicios.py`; `guardar_proyeccion` en `core/servicios.py`, dentro de una transacción; pruebas con CP-03, CP-05 y CP-14 en `calculos/tests.py` y `core/tests.py`.

TI-09.2 (Heidy): `HorizonteForm` en `web/forms.py`; pantalla `proyeccion_unidades` (`/proyeccion/unidades/?empresa=<id>`, `web/templates/web/proyeccion/unidades.html`) con el horizonte, la tabla con el total, las advertencias de negativos y el aviso de incertidumbre; enlace "Proyectar periodos" en `recta.html`; pruebas en `web/tests.py`.

Decisiones al construir:
- a y b se usan sin redondear para proyectar; se redondean a 8 decimales solo al guardar.
- Una proyección con negativos no crea ninguna fila; se muestran sus valores y las advertencias. El horizonte elegido sí se guarda.
- Solo se guarda la fila del total por periodo (participación 1.0000); el reparto es de HU-13.
- `r2` vacío con NO_APLICA significa "confiabilidad pendiente" hasta HU-11; la pantalla no muestra la confiabilidad.
- Etiqueta "Periodo X", confirmada por el PO (D-A2).
- El aviso de incertidumbre se muestra siempre con la tabla.
- Pantalla propia, enlazada desde la recta; el menú no cambia. Después de guardar se redirige, para que recargar no cree otra proyección.

### HU-12 Calcular la participación

Responsable: Anthony. Puntos: 5. Depende de: HU-04. Épica: E4.

Historia: Como contador, quiero obtener el porcentaje de participación de cada categoría y de cada producto dentro de su categoría, calculado del historial o ingresado a mano, para distribuir la proyección.

Criterios de aceptación:

1. La participación calculada es igual a las unidades totales de la línea ÷ las unidades totales del grupo; con 450, 350 y 200 unidades da 45 %, 35 % y 20 %.
2. El contador puede escribir los porcentajes a mano; se aceptan solo si las categorías suman 100 %, y también los productos dentro de cada categoría.
3. Se muestra el procedimiento e indica si cada valor es calculado o manual.

Casos de prueba: CP-07 y CP-08. Paso del modelo de cálculo: 7.

Tareas de ingeniería:

| Tarea | Nombre | Tipo | Horas | Responsable | Fechas |
|---|---|---|---|---|---|
| TI-12.1 | Servicio de participación calculada y manual (4 decimales) con pruebas | Desarrollo | 4 | Anthony | 19/12 |
| TI-12.2 | Pantalla de participación con su procedimiento y opción manual | Desarrollo | 3 | Heidy | 20/12 |

#### Implementado

Hecha el 21/12/2026. Pull requests #8 (TI-12.1), #16 (TI-12.2) y #21 (cierre). Ficha: [HU-12](historias/HU-12.md).

TI-12.1 (Anthony): `ParticipacionInvalida`, `calcular_participacion` y `validar_participacion_manual` en `calculos/servicios.py`; `obtener_participacion` y `guardar_participacion_manual` en `core/servicios.py`; pruebas con CP-07, CP-08 y el criterio 1.

TI-12.2 (Heidy): `ParticipacionForm` en `web/forms.py`; pantalla `participacion` (`/participacion/?empresa=<id>`, `web/templates/web/participacion/participacion.html`) con el procedimiento, el origen de cada valor, el formulario manual y el cambio de modo; opción "Participación" en el menú; pruebas en `web/tests.py`.

Decisiones al construir:
- Modo único por presupuesto.
- La última línea del grupo es la de mayor `orden` (y luego `id`).
- Un grupo en 0, o una última línea negativa, da un error con el motivo y se pide usar la participación manual.
- La suma manual se valida exacta.
- La participación calculada no se guarda; el reparto se guarda en HU-13.
- D-A3 respondida por el PO: la participación queda en 0; el ajuste se estima en la Sprint Planning 2.

### Tareas comunes del Sprint 1

Las tareas TI-00.n no pertenecen a una historia: no tienen ficha ni pasan por las skills. Su responsable registra el resultado y la evidencia en `docs/ESTADO.md`, en la sección del sprint.

| Tarea | Nombre | Tipo | Horas | Responsable | Fechas |
|---|---|---|---|---|---|
| TI-00.1 | Prueba completa con los datos del Excel y correcciones | Corrección | 2 | Rosa | 20/12 |
| TI-00.2 | Actualizar el tablero y el documento, y preparar la Sprint Review | Otra | 2 | Anthony | 20/12 al 21/12 |

### 10.2 Sprint 2 (22/12 al 29/12/2026)

Historias: HU-13, HU-14, HU-29, HU-30, HU-15, HU-01, HU-18 y HU-19 (37 puntos). Especificación pendiente (parte 2).

### 10.3 Sprint 3 (30/12/2026 al 07/01/2027)

Historias: HU-20, HU-21, HU-22, HU-24, HU-10, HU-28, HU-31, HU-11 e IT-02 (33 puntos). Especificación pendiente (parte 2).

### 10.4 Reserva

Historias: HU-16, HU-23, HU-25, HU-17, HU-26, HU-07, HU-27 y HU-32 (37 puntos). Especificación pendiente (parte 2). HU-06 fue eliminada el 18/12/2026.

## 11. Inventario de lo construido

Lista de todo lo que ya está terminado y unido a `develop`. Antes de construir algo, revisar aquí si ya existe. Solo lo actualiza `/cerrar` (y Anthony).

| Componente | Tipo | Archivo | Historia | Fecha |
|---|---|---|---|---|
| Proyecto Django con las apps `config`, `core`, `calculos`, `web` y `api` | Estructura | `config/`, `manage.py` | IT-01 (TI-01.1) | 13/12/2026 |
| Conexión a PostgreSQL por variables de entorno | Configuración | `config/settings.py`, `.env.example` | IT-01 (TI-01.1) | 13/12/2026 |
| Dependencias del proyecto | Configuración | `requirements.txt` | IT-01 (TI-01.1) | 13/12/2026 |
| Guía de instalación local | Documentación | `README.md` | IT-01 (TI-01.1) | 13/12/2026 |
| Modelos del Sprint 1: `Empresa`, `Categoria`, `Producto`, `Presupuesto`, `PeriodoHistorico`, `VentaHistorica`, `PrecioLinea`, `ParticipacionManual`, `Proyeccion` y `DetalleProyeccion` (solo unidades y participación), con restricciones y validadores | Modelo | `core/models.py` | IT-01 (TI-01.2) | 20/12/2026 |
| Migración inicial de `core` | Migración | `core/migrations/0001_initial.py` | IT-01 (TI-01.2) | 20/12/2026 |
| Modelos del Sprint 1 en el admin de Django | Admin | `core/admin.py` | IT-01 (TI-01.2) | 20/12/2026 |
| Diagrama entidad-relación | Documentación | `docs/diagrama_er_predicont.jpg` | IT-01 (TI-01.2) | 20/12/2026 |
| Plantilla base (bloques `titulo` y `contenido`) | Plantilla | `web/templates/web/base.html` | IT-01 (TI-01.3) | 21/12/2026 |
| Menú de la web ("Empresas" habilitada por HU-02, "Categorías y productos" por HU-03, "Historial de ventas" por HU-04, "Precios" por HU-05, "Proyección" por HU-08 y "Participación" agregada por HU-12) | Plantilla | `web/templates/web/_menu.html` | IT-01 (TI-01.3), HU-02 (TI-02.1), HU-03 (TI-03.2), HU-04 (TI-04.1), HU-05 (TI-05.1), HU-08 (TI-08.3), HU-12 (TI-12.2) | 21/12/2026 |
| Estilos y script del menú | Estático | `web/static/web/css/estilos.css`, `web/static/web/js/principal.js` | IT-01 (TI-01.3) | 21/12/2026 |
| Inicio de sesión, cierre de sesión e inicio (URL `login`, `logout`, `inicio`) | Vista y plantilla | `web/urls.py`, `web/views.py`, `web/templates/web/login.html`, `web/templates/web/inicio.html` | IT-01 (TI-01.3) | 21/12/2026 |
| Configuración de sesión (`LOGIN_URL`, `LOGIN_REDIRECT_URL`, `LOGOUT_REDIRECT_URL`) y rutas de la web | Configuración | `config/settings.py`, `config/urls.py` | IT-01 (TI-01.3) | 21/12/2026 |
| Crear empresa con su "Presupuesto principal" (`crear_empresa`) | Servicio | `core/servicios.py` | HU-02 (TI-02.1) | 21/12/2026 |
| Saber si una empresa tiene historial o proyecciones (`empresa_tiene_datos`) | Servicio | `core/servicios.py` | HU-02 (TI-02.2) | 21/12/2026 |
| Formulario de empresa (`EmpresaForm`), con nombre sin repetir sin distinguir mayúsculas y tipo de periodo bloqueado con datos | Formulario | `web/forms.py` | HU-02 (TI-02.1 y TI-02.2) | 21/12/2026 |
| Pantallas de empresas: lista, registrar y editar (URL `empresa_lista`, `empresa_crear`, `empresa_editar`) | Vista y plantilla | `web/views.py`, `web/urls.py`, `web/templates/web/empresas/lista.html`, `web/templates/web/empresas/formulario.html` | HU-02 (TI-02.1) | 21/12/2026 |
| Nombre de empresa único sin distinguir mayúsculas (`uniq_empresa_nombre_sin_mayusculas`) | Modelo y migración | `core/models.py`, `core/migrations/0002_empresa_nombre_sin_mayusculas.py` | HU-02 (TI-02.2) | 21/12/2026 |
| Nombres de categoría y de producto únicos sin distinguir mayúsculas (`uniq_categoria_empresa_nombre_sin_mayusculas`, `uniq_producto_categoria_nombre_sin_mayusculas`) | Modelo y migración | `core/models.py`, `core/migrations/0003_categoria_producto_nombre_sin_mayusculas.py` | HU-03 (TI-03.1) | 21/12/2026 |
| Crear categoría y producto al final de su grupo (`crear_categoria`, `crear_producto`) | Servicio | `core/servicios.py` | HU-03 (TI-03.1) | 21/12/2026 |
| Saber si una categoría tiene datos como línea, para no agregarle su primer producto (`categoria_tiene_datos_como_linea`, `MENSAJE_PRIMER_PRODUCTO`) | Servicio | `core/servicios.py` | HU-03 (TI-03.1) | 21/12/2026 |
| Formularios de categoría y de producto (`CategoriaForm`, `ProductoForm`), con nombre sin repetir sin distinguir mayúsculas y regla del primer producto | Formulario | `web/forms.py` | HU-03 (TI-03.1) | 21/12/2026 |
| Pantallas de categorías: elegir empresa y lista de categorías con sus productos, con agregar categoría y producto (URL `categoria_empresas`, `categoria_lista`, `categoria_crear`, `producto_crear`) | Vista y plantilla | `web/views.py`, `web/urls.py`, `web/templates/web/categorias/empresas.html`, `web/templates/web/categorias/lista.html` | HU-03 (TI-03.2) | 21/12/2026 |
| Formulario de un periodo del historial (`PeriodoHistoricoForm`, `UNIDADES_MAXIMAS`), con etiqueta y unidades por línea obligatorias, enteras y ≥ 0 | Formulario | `web/forms.py` | HU-04 (TI-04.2) | 21/12/2026 |
| Aviso del historial: periodos que faltan para llegar a 5 o huecos (`aviso_historial`) | Servicio | `core/servicios.py` | HU-04 (TI-04.2) | 21/12/2026 |
| Líneas de venta de una empresa (`lineas_venta`) | Servicio | `core/servicios.py` | HU-04 (TI-04.1) | 21/12/2026 |
| Agregar, editar y eliminar el último periodo del historial (`agregar_periodo`, `editar_periodo`, `eliminar_ultimo_periodo`) | Servicio | `core/servicios.py` | HU-04 (TI-04.1) | 21/12/2026 |
| Unidades de un periodo y tabla del historial con "—" en líneas sin dato (`unidades_de_periodo`, `periodos_con_ventas`) | Servicio | `core/servicios.py` | HU-04 (TI-04.1) | 21/12/2026 |
| Pantallas del historial de ventas: elegir empresa, tabla, agregar, editar y eliminar el último periodo (URL `historial_empresas`, `historial_lista`, `historial_periodo_nuevo`, `historial_periodo_editar`, `historial_eliminar_ultimo`) | Vista y plantilla | `web/views.py`, `web/urls.py`, `web/templates/web/historial/empresas.html`, `web/templates/web/historial/lista.html`, `web/templates/web/historial/periodo.html` | HU-04 (TI-04.1) | 21/12/2026 |
| Precio mayor que 0 en la base de datos (`precio_linea_mayor_que_cero`) | Modelo y migración | `core/models.py`, `core/migrations/0004_precio_mayor_que_cero.py` | HU-05 (TI-05.1) | 21/12/2026 |
| Precios de las líneas (`obtener_precios`, `guardar_precios`) | Servicio | `core/servicios.py` | HU-05 (TI-05.1) | 21/12/2026 |
| Líneas sin precio, para bloquear el cálculo en dinero (`lineas_sin_precio`) | Servicio | `core/servicios.py` | HU-05 (TI-05.1) | 21/12/2026 |
| Formulario de precios (`PreciosForm`), con coma decimal, mayor que 0 y 2 decimales | Formulario | `web/forms.py` | HU-05 (TI-05.1) | 21/12/2026 |
| Pantallas de precios: elegir empresa y tabla de precios con aviso de faltantes (URL `precio_empresas`, `precio_lista`) | Vista y plantilla | `web/views.py`, `web/urls.py`, `web/templates/web/precios/empresas.html`, `web/templates/web/precios/lista.html` | HU-05 (TI-05.1) | 21/12/2026 |
| Validación del historial: X consecutiva desde 1 y n ≥ 5 (`MINIMO_PERIODOS`, `HistorialInvalido`, `validar_historial`) | Cálculo | `calculos/servicios.py` | HU-08 (TI-08.1) | 21/12/2026 |
| Serie total de la empresa (`serie_total`) | Cálculo | `calculos/servicios.py` | HU-08 (TI-08.1) | 21/12/2026 |
| Recta por mínimos cuadrados con X consecutiva (`Recta`, `calcular_recta`) | Cálculo | `calculos/servicios.py` | HU-08 (TI-08.1) | 21/12/2026 |
| Interpretación de la pendiente (`interpretar_recta`) | Cálculo | `calculos/servicios.py` | HU-08 (TI-08.1) | 21/12/2026 |
| Historial de un presupuesto por línea y periodo (`obtener_historial`) | Servicio | `core/servicios.py` | HU-08 (TI-08.3) | 21/12/2026 |
| Pantalla del procedimiento de la recta (URL `proyeccion`), con el enlace "Proyectar periodos" agregado por HU-09 | Vista y plantilla | `web/views.py`, `web/urls.py`, `web/templates/web/proyeccion/recta.html` | HU-08 (TI-08.3), HU-09 (TI-09.2) | 21/12/2026 |
| Horizonte de la proyección y aviso de incertidumbre (`HORIZONTE_MINIMO`, `HORIZONTE_MAXIMO`, `HORIZONTE_POR_DEFECTO`, `HorizonteInvalido`, `AVISO_INCERTIDUMBRE`) | Cálculo | `calculos/servicios.py` | HU-09 (TI-09.1) | 21/12/2026 |
| Proyección de unidades de 1 a 12 periodos con `ROUND_HALF_UP` (`ValorProyectado`, `proyectar`) | Cálculo | `calculos/servicios.py` | HU-09 (TI-09.1) | 21/12/2026 |
| Validez y advertencias de una proyección con negativos (`proyeccion_valida`, `advertencias_proyeccion`) | Cálculo | `calculos/servicios.py` | HU-09 (TI-09.1) | 21/12/2026 |
| Guardado de la proyección vigente con la fila del total por periodo (`guardar_proyeccion`) | Servicio | `core/servicios.py` | HU-09 (TI-09.1) | 21/12/2026 |
| Formulario del horizonte (`HorizonteForm`, `MENSAJE_HORIZONTE`) | Formulario | `web/forms.py` | HU-09 (TI-09.2) | 21/12/2026 |
| Pantalla de proyección de unidades (URL `proyeccion_unidades`) | Vista y plantilla | `web/views.py`, `web/urls.py`, `web/templates/web/proyeccion/unidades.html` | HU-09 (TI-09.2) | 21/12/2026 |
| Participación calculada de un grupo (`ParticipacionInvalida`, `calcular_participacion`) | Cálculo | `calculos/servicios.py` | HU-12 (TI-12.1) | 21/12/2026 |
| Validación de la participación manual (`validar_participacion_manual`) | Cálculo | `calculos/servicios.py` | HU-12 (TI-12.1) | 21/12/2026 |
| Participación de un presupuesto, calculada o manual (`obtener_participacion`) | Servicio | `core/servicios.py` | HU-12 (TI-12.1) | 21/12/2026 |
| Guardado de la participación manual (`guardar_participacion_manual`) | Servicio | `core/servicios.py` | HU-12 (TI-12.1) | 21/12/2026 |
| Formulario de participación manual (`ParticipacionForm`) | Formulario | `web/forms.py` | HU-12 (TI-12.2) | 21/12/2026 |
| Pantalla de participación (URL `participacion`) | Vista y plantilla | `web/views.py`, `web/urls.py`, `web/templates/web/participacion/participacion.html` | HU-12 (TI-12.2) | 21/12/2026 |

## 12. Material de referencia

Trabajo previo que sirve como idea para las historias pendientes. No cuenta como construido: la historia que lo use lo revisa contra este plan, lo corrige y recién al cerrarla entra al inventario.

| Material | Dónde está | Sirve para | Qué hay que corregir |
|---|---|---|---|
| Modelos y migraciones de TI-01.2 | Rama `heidy`, `core/models.py` | Base del modelo de datos (TI-01.2) | Agregar ANUAL al tipo de periodo; quitar `tipo_periodo` de `Producto`; agregar `Presupuesto` y mover a él el historial y los precios; quitar el método IMPAR/PAR de `Proyeccion`; agregar las tablas del Sprint 1 que faltan (sección 4) |
| Diagrama entidad-relación | Carpeta del proyecto, `diagrama/` y `TI-01.2 Diagrama ER/` | Relaciones entre entidades | Actualizarlo con el modelo de la sección 4 |
| Prototipo de menú e inicio de sesión | Carpeta del proyecto, `TI-01.3 Inicio y menu/` (HTML, CSS y JS) | Diseño visual de la plantilla base (TI-01.3) | Pasarlo a plantillas de Django con inicio de sesión real |

## 13. Registro de decisiones

| Fecha | Decisión | Origen |
|---|---|---|
| 17/12/2026 | La recta se calcula con el total de la empresa y luego se reparte por participación | Respuesta del PO, pregunta 1 |
| 17/12/2026 | Un solo tipo de periodo por cálculo (semanal, mensual, trimestral o anual); se elimina HU-06 | Respuesta del PO, pregunta 2 |
| 17/12/2026 | La disponibilidad la ingresa el usuario y solo genera alertas (HU-28) | Respuesta del PO, pregunta 3 |
| 17/12/2026 | Participación manual o calculada como total de la línea ÷ total del grupo, no como promedio de porcentajes | Respuesta del PO, pregunta 4 |
| 17/12/2026 | R²: Alta ≥ 0,90; Media de 0,70 a menos de 0,90; Baja < 0,70 con advertencia | Respuesta del PO, pregunta 5 |
| 17/12/2026 | El remanente va a la última línea; si es negativo, se rechaza | Respuesta del PO, pregunta 6 |
| 17/12/2026 | Se exigen 5 periodos de historial como mínimo | Respuesta del PO, pregunta 7 |
| 17/12/2026 | X consecutiva; la centrada es opcional. El a calculado es el principal y el de referencia se muestra aparte | Respuestas del PO a otros grupos |
| 17/12/2026 | Horizonte de 1 a 12 periodos, 3 por defecto, con aviso de incertidumbre; proyección negativa con advertencia | Respuestas del PO a otros grupos |
| 17/12/2026 | Moneda USD; descuentos y contado/crédito entran al alcance; gráficos después de los cálculos | Respuestas del PO a otros grupos |
| 18/12/2026 | Nuevas HU-28 a HU-32; HU-16 y HU-23 pasan a la reserva; refinamiento con Planning Poker | Equipo, refinamiento del backlog |
| 18/12/2026 | Se agrega la entidad Presupuesto (el "escenario" de la guía), creada automáticamente con cada empresa | Equipo, diseño del modelo de datos |
| 18/12/2026 | TI-08.2 se limita a CP-01, CP-02, CP-04 y CP-14 (sumatorias, a y b); R² en HU-11 y proyección en HU-09. Se aprueban los criterios de IT-01, la DoD con la subsección "Implementado", Retrofit para la app y el nombre de TI-04.2 | Equipo, revisión del plan |
| 18/12/2026 | Planificación en dos niveles (plan general de la responsable y plan propio de cada tarea); aprobación de pull request por una integrante distinta de la autora (Anthony para cálculo y PLAN); dudas de negocio al PO y técnicas al equipo; reparto de tareas en la Sprint Planning; pull request de ficha solo si la historia tiene tareas de varias personas | Equipo, revisión del flujo |
| 18/12/2026 | Flujo de trabajo basado en especificaciones con skills de Claude Code; inventario desde cero con TI-01.1 como único componente construido | Equipo |
| 22/12/2026 | El PO acepta las 8 historias del Sprint 1 y ratifica D-H2, D-H3, D-H4, D-H6, D-R1 y D-R2 | Sprint Review 1 |
| 22/12/2026 | Una categoría con datos como línea no acepta su primer producto (D-H5) | Equipo; no quedó clara para el PO |
| 22/12/2026 | Los periodos proyectados se nombran "Periodo X"; no se agrega un texto especial para b = 0 | Sprint Review 1, D-A1 y D-A2 |
| 22/12/2026 | La participación de un grupo sin ventas queda en 0, en lugar de mostrar un error | Sprint Review 1, D-A3 |
| 22/12/2026 | Al registrar una empresa, la unidad de medida se puede escribir y el sistema sugiere unidades de referencia | Sprint Review 1, pedido del PO |
