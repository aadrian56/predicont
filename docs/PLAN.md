# Predicont: plan maestro del sistema

Grupo 3, Computación Móvil y Presupuestos, ESPOCH Sede Morona Santiago. Versión 2, 22/12/2026: agrega el Sprint 2 y el diseño de la API.

## 0. Cómo usar este plan

Este documento es la especificación de Predicont: dice qué se construye, con qué reglas y cómo se comprueba. Lo edita solo Anthony (Scrum Master). La única excepción es la skill `/cerrar`, que al cerrar una historia escribe en su subsección "Implementado" y en la sección 11, "Inventario de lo construido". Cualquier cambio a este archivo necesita la aprobación de Anthony en el pull request.

El avance diario, las dudas y las faltas no van aquí sino en `docs/ESTADO.md`. Lo que hizo cada persona en cada historia va en su ficha, en `docs/historias/`.

La fuente para el docente es el Word del entregable. Si cambia algo de la especificación, se actualizan los dos en la misma fecha.

Partes pendientes de este plan: las secciones 8 (pantallas) y 9 (despliegue) y las historias del Sprint 3 y de la reserva (10.3 y 10.4). Se escriben a más tardar en la Sprint Planning del 30/12/2026.

## 1. Resumen del proyecto

Predicont es un sistema para la carrera de Contabilidad y Auditoría que elabora el presupuesto de ventas de cualquier empresa a partir de su historial. Es un proyecto multidisciplinario: el Grupo 3 desarrolla el software y la asignatura de Presupuestos aporta el método y valida los resultados.

El contador registra en la web la empresa, sus categorías y productos, el historial de unidades vendidas, los precios y los datos del presupuesto. El sistema proyecta las unidades por mínimos cuadrados con el total de la empresa, las reparte por participación entre categorías y productos, y calcula ventas brutas, descuentos, ventas netas, ventas al contado y a crédito, con alertas de disponibilidad. El gerente consulta los resultados desde una app Android que consume la API y no modifica nada.

El Excel de Calzados Andinos es el caso de referencia, no el límite: el sistema debe servir para cualquier empresa que registre sus ventas en unidades.

Roles del proyecto: el Product Owner es el Ing. Guido Logroño (Presupuestos); el coach y evaluador es el Ing. Paúl Machado (Computación Móvil); Anthony Martínez es Scrum Master y desarrollador (cálculo, integración y despliegue); Heidy Bacacela desarrolla la web y la base de datos; Rosa Chimbolema desarrolla la API y la app. "Responsable" de una historia significa quien coordina y responde por ella, no quien la hace sola.

Roles del sistema: el superadministrador tiene acceso total: ve todas las empresas, crea usuarios de cualquier rol y asigna qué empresas ve cada uno; el contador crea empresas (la que crea se le asigna sola), crea gerentes y los asigna a sus empresas, registra datos, calcula y revisa en la web, y ve solo las que tiene asignadas; el gerente puede tener varias empresas y solo las consulta desde la app; en la web solo puede cambiar su contraseña.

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

A `main` solo llega la entrega de cada sprint, por pull request y después de que el Product Owner la acepta. La entrega sale de una rama `entrega-sprint-n` creada desde `develop`, en la que se quitan los archivos internos de desarrollo (`.claude/`, `CLAUDE.md`, `docs/PLAN.md`, `docs/ESTADO.md` y `docs/historias/`). Nunca se une `main` ni una rama de entrega hacia `develop`, porque se borrarían esos archivos.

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
| `PerfilUsuario` | `usuario` (1:1 con el usuario de Django), `rol` (SUPERADMIN, CONTADOR, GERENTE), `debe_cambiar_clave` (sí o no, por defecto no) | Contraseña con el hash de Django. En la migración, los superusuarios existentes pasan a SUPERADMIN y los demás a CONTADOR, sin empresas asignadas. Un superusuario sin perfil se trata como SUPERADMIN. `debe_cambiar_clave` se activa cuando otra persona le pone la contraseña al usuario y se apaga cuando él la cambia; a los usuarios existentes no se les pide |
| `UsuarioEmpresa` | `usuario`, `empresa` | Único por usuario y empresa; un usuario ve solo sus empresas, y el SUPERADMIN ve todas |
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
| `Proyeccion` | `presupuesto`, `creado_por`, `fecha_calculo`, `n`, `suma_x`, `suma_y`, `suma_x2`, `suma_xy`, `a`, `b` (8 decimales), `r2` (6 decimales, vacío si no aplica), `confiabilidad` (ALTA, MEDIA, BAJA, NO_APLICA), `horizonte`, `vigente` (sí o no) | Cada proyección crea una fila; la última válida es la vigente. El recálculo del dinero actualiza el detalle de la vigente y no crea otra |
| `DetalleProyeccion` | `proyeccion`, `numero_periodo`, `etiqueta`, `categoria` y `producto` (los dos vacíos en la fila del total), `participacion` (4 decimales), `unidades` (entero ≥ 0; una proyección con valores negativos no se guarda, ver paso 6 de la sección 5), `ventas_brutas`, `descuento`, `ventas_netas`, `contado`, `credito` (2 decimales), `faltante_disponibilidad` (opcional) | Una fila por línea y periodo, más la del total. Los montos aceptan vacío: quedan vacíos, no en 0, si falta un precio; contado y crédito, también si no hay % de contado |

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
| 7 | Participación | Manual (categorías suman 100 % y los productos de cada categoría también) o calculada: unidades totales de la línea ÷ unidades totales del grupo (categorías sobre la empresa; productos sobre su categoría). Se redondea a 4 decimales; la última línea del grupo recibe 1 menos la suma de las demás. En modo calculado, "última línea" es la última con ventas mayores que 0, y las líneas sin ventas quedan en 0. Un grupo sin ventas queda en 0 % sin error | `calcular_participacion`, `validar_participacion_manual` | HU-12 |
| 8 | Distribución | Primero por categorías y luego por productos. Todas las líneas excepto la última: redondeo(unidades × participación); la última recibe el remanente. En modo calculado, "última línea" es la última con ventas mayores que 0, y las líneas sin ventas reciben 0 unidades; en modo manual es la última con porcentaje mayor que 0, y las líneas con 0 % reciben 0 unidades. Si el remanente es negativo, se rechaza y se piden porcentajes corregidos. Si toda la empresa está sin ventas, se informa que no se puede distribuir | `distribuir` | HU-13 |
| 9 | Ventas brutas | Unidades de la línea × precio de la línea | `ventas_brutas` | HU-14 |
| 10 | Descuentos y netas | Descuento = redondeo(ventas brutas de la línea × % de la línea en ese periodo, 2 decimales); ventas netas = brutas − descuentos | `aplicar_descuentos` | HU-29 |
| 11 | Contado y crédito | Contado del periodo = redondeo(ventas netas del periodo × % de contado, 2 decimales); crédito = ventas netas − contado | `contado_credito` | HU-30 |
| 12 | Disponibilidad | Si las unidades proyectadas del periodo superan la disponibilidad, alerta con la diferencia; no se modifica la proyección | `comparar_disponibilidad` | HU-28 |
| 13 | Cuadre e indicadores | Suma de líneas = total; brutas − descuentos = netas; contado + crédito = netas. Precio promedio = ventas brutas ÷ unidades; crecimiento de las ventas netas entre el primer y el último periodo; línea líder = mayores ventas brutas; % de descuento = descuentos ÷ ventas brutas | `controles_cuadre`, `indicadores` | HU-15 |

Recálculo del dinero: al guardar un precio, un descuento, el % de contado o la participación, un solo servicio de `core` vuelve a calcular los pasos 9 a 11 de la proyección vigente; si cambió la participación, también el paso 8. Las unidades totales proyectadas no cambian. Se bloquea solo lo que depende del dato que falta, y se avisa cuál es:

| Qué falta | Sigue funcionando | Queda vacío |
|---|---|---|
| El precio de una línea de la proyección | Recta, total proyectado y unidades por línea | Todos los montos, incluidos los totales |
| El % de una línea en participación manual (por ejemplo, se agregó una categoría) | Guardar precios y descuentos, recta y total proyectado | Unidades por línea y montos |
| El % de contado | Todo lo anterior y las ventas netas | Contado y crédito |

El mismo criterio se aplica si el remanente sale negativo:

| Cuándo sale negativo | Qué pasa |
|---|---|
| Al proyectar, con una participación ya guardada | Se guarda el total de cada periodo; las unidades por línea y los montos quedan vacíos, con un aviso del motivo |
| Al guardar porcentajes manuales, o al pulsar "usar calculada" o "usar manual" | No se guarda ningún cambio, el modo sigue igual y se muestra el motivo |

Si la participación es calculada, el aviso recomienda usar la manual; el sistema no cambia de modo solo.

Un 0 escrito por el usuario (0 % de contado o de descuento) es un dato válido, no un dato que falta.

El recálculo de precios, descuentos y contado usa las unidades por línea ya guardadas; no las reparte otra vez, porque el historial pudo cambiar después de proyectar. Si cambia el historial o se agrega una categoría o un producto, hay que proyectar otra vez para que se refleje (el aviso es de HU-31). Los descuentos se guardan por número de periodo; los de periodos fuera de la proyección vigente no se usan.

Indicadores sin división entre 0: el precio promedio queda vacío si no hay unidades; el % de descuento, si no hay ventas brutas; el crecimiento, si el horizonte es de 1 periodo o las ventas netas del primero son 0. Si dos categorías empatan como líder, se muestra la primera en orden.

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

### 6.3 Caso 3: empresa ficticia de la guía (4 líneas)

Es el Caso 2 de la guía del docente. Tiene los mismos totales trimestrales que el Caso 2 del grupo (210, 230, 228, 255, 270 y 281), con cuatro líneas sin productos y participación manual: A 40 % a 12,50 USD, B 30 % a 8,00 USD, C 20 % a 20,00 USD y D 10 % a 5,75 USD. Sin descuentos. Horizonte de 4 trimestres. La recta es la del Caso 2.

| Concepto | X = 7 | X = 8 | X = 9 | X = 10 | Total |
|---|---|---|---|---|---|
| Unidades | 296 | 310 | 325 | 339 | 1 270 |
| A / B / C / D | 118 / 89 / 59 / 30 | 124 / 93 / 62 / 31 | 130 / 98 / 65 / 32 | 136 / 102 / 68 / 33 | 508 / 382 / 254 / 126 |
| Ventas brutas | 3 539,50 | 3 712,25 | 3 893,00 | 4 065,75 | 15 210,50 |

Los valores se recalcularon el 22/12/2026 y coinciden con los de la guía.

### 6.4 Casos de prueba del sistema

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
| CP-10 | Remanente negativo y línea en 0 % (participación manual) | 3 unidades: a) cinco líneas al 20 %; b) 50 %, 50 % y 0 % | a) 1, 1, 1, 1 y −1: se rechaza; b) 2, 1 y 0: se acepta | HU-13 |
| CP-11 | Brutas, descuentos y netas | Casos 1 y 2 | 152 262,00 − 2 245,80 = 150 016,20 / 1 903,70 − 26,04 = 1 877,66 | HU-14, HU-29 |
| CP-12 | Contado y crédito | Casos 1 y 2 | 90 009,72 y 60 006,48 / 1 314,36 y 563,30 | HU-30 |
| CP-13 | Disponibilidad | Caso 1 con 1 300 al mes; Caso 2 con 320 | Caso 1: alerta en julio (faltan 20) y agosto (faltan 100); Caso 2: alerta en X = 9 y 10 | HU-28 |
| CP-14 | Historial constante | 100, 100, 100, 100, 100 | b = 0; proyección de 100; R² "no aplica" con aviso | HU-08, HU-11 |
| CP-15 | Línea sin ventas, distribución calculada | Ventas totales de 100, 100 y 0; 301 unidades | Participación 50 %, 50 % y 0 %; 151, 150 y 0 unidades | HU-13, HU-33 |
| CP-16 | Línea sin ventas, participación calculada | Ventas totales de 1, 1, 4 y 0 | 0,1667, 0,1667, 0,6666 y 0; no da error | HU-33 |
| CP-17 | Empresa sin ventas | Todas las líneas en 0 | Participación en 0 % sin error; al distribuir se informa que no es posible | HU-13, HU-33 |
| CP-18 | Cuatro líneas y precios con centavos | Caso 3 | X = 7: 118 / 89 / 59 / 30; ventas brutas 15 210,50 | HU-13, HU-14 |
| CP-19 | Recálculo al cambiar un precio | Caso 1 con el precio de Damas de 38 a 40, sin volver a proyectar | Unidades iguales; brutas 155 826,00; descuentos 2 305,20; netas 153 520,80; contado 92 112,48; crédito 61 408,32 | HU-14, HU-29, HU-30 |
| CP-20 | Falta un precio | Caso 1 sin el precio de Niños | Se ven las unidades; todos los montos vacíos (`null` en la API) y se indica que falta el precio de Niños | HU-14, HU-19 |
| CP-21 | API sin token o con token vencido | Petición a un endpoint de consulta | 401 | HU-18 |
| CP-22 | API con empresa no asignada | Gerente pide una empresa que no tiene | 403 | HU-18 |
| CP-23 | Proyección con valores de referencia | Caso 1 con a = 766 y b = 80; h = 3 | Segunda tabla, aparte: 1 246, 1 326 y 1 406; total 3 978. La proyección oficial y el presupuesto siguen con a = 760 | Sprint 3 |
| CP-24 | Usuario desactivado o con contraseña cambiada | Se usa un token emitido antes, directamente y después de renovarlo | 401 al consultar en los dos casos | HU-18 |
| CP-25 | Gerente con varias empresas | Dos contadores asignan una empresa cada uno al mismo gerente | El gerente ve las dos; cada contador ve y quita solo la suya | HU-01 |
| CP-26 | Contraseña temporal | Un contador crea un gerente y este intenta entrar a la app; luego cambia su contraseña en la web | Primero 403 con el aviso de cambiarla; después entra con la nueva, y la temporal ya no sirve | HU-01, HU-18 |

En el Sprint 1, la HU-08 verifica b, a y las sumatorias de CP-01, CP-02, CP-04 y CP-14; los valores de R² de esos casos los verifica la HU-11.

### 6.5 Relación con los casos de la guía

La rúbrica final usa la numeración de la guía. Esta tabla dice con qué caso del grupo se comprueba cada uno.

| CP de la guía | CP del grupo |
|---|---|
| CP-01 y CP-02 | CP-01 |
| CP-03 | CP-03 |
| CP-04 | CP-09 |
| CP-05 | CP-11 |
| CP-06 | CP-02 |
| CP-07 | CP-03 |
| CP-08 y CP-09 | CP-18 |
| CP-10 (coeficientes manuales) | CP-23, en el Sprint 3 |
| CP-11 | CP-08 |
| CP-12 | CP-04 |
| CP-13 | CP-21 |
| CP-14 | CP-22 |
| CP-15 (app sin conexión) | HU-25, en la reserva |

## 7. API REST

### 7.1 Reglas generales

La API es solo de consulta: la app no modifica datos. Todas las direcciones piden token, salvo iniciar sesión, renovarla y ver la documentación. La API no calcula: entrega lo que guardó la web, del "Presupuesto principal" y su proyección vigente.

El token se maneja con `djangorestframework-simplejwt` y la documentación con `drf-spectacular`. El token de acceso dura 30 minutos y el de renovación 30 días; al renovar se entrega también un token de renovación nuevo, así la sesión solo se cierra tras 30 días sin usar la app. La API acepta solo autenticación por token, no la sesión de la web, para que una petición sin token responda 401 y no 403.

Configuración obligatoria de `simplejwt`: `ROTATE_REFRESH_TOKENS` y `CHECK_REVOKE_TOKEN` activados. Sin el segundo, cambiar la contraseña no cierra las sesiones abiertas y un celular perdido seguiría entrando hasta 30 días. Desactivar al usuario también las cierra. Si se cambió la contraseña, renovar todavía puede responder 200, pero el token que entrega ya no sirve: la consulta siguiente responde 401. Por eso la app, si recibe 401 justo después de renovar, vuelve a la pantalla de inicio de sesión. Se comprueba con CP-24.

Puede consultar la API cualquier usuario activo, de cualquier rol, y ve las mismas empresas que le corresponden en la sección 1. La asignación se lee de la base de datos en cada petición, no del token: si a un gerente se le quita una empresa, deja de verla en ese momento.

| Método | Dirección | Entrega | Tarea |
|---|---|---|---|
| POST | `/api/sesion/` | Token de acceso y de renovación | TI-18.1 |
| POST | `/api/sesion/renovar/` | Tokens nuevos | TI-18.1 |
| GET | `/api/empresas/` | Empresas asignadas al usuario | TI-19.1 |
| GET | `/api/empresas/<id>/datos/` | Categorías, productos, precios e historial | TI-19.1 |
| GET | `/api/empresas/<id>/proyeccion/` | Sumatorias, a, b, ecuación y unidades proyectadas | TI-19.1 |
| GET | `/api/empresas/<id>/presupuesto/` | Unidades y montos por línea y periodo | TI-19.2 |
| GET | `/api/empresas/<id>/resumen/` | Totales, indicadores y controles de cuadre | TI-19.2 |
| GET | `/api/docs/` | Documentación navegable | TI-19.3 |

Formato: los montos, precios, porcentajes, participaciones, coeficientes y sumatorias van como texto con punto decimal, para no perder decimales; las unidades, como número entero; las fechas, en ISO 8601. Un dato que todavía no se puede calcular va en `null`, nunca en 0. `r2` y `confiabilidad` van en `null` hasta HU-11, y `pendiente_recalculo` hasta HU-31.

`fecha_calculo` es la fecha de la proyección; no cambia al recalcular el dinero.

| Código | Cuándo |
|---|---|
| 200 | Respuesta correcta |
| 400 | Faltan el usuario o la contraseña |
| 401 | Credenciales incorrectas, sin token o con token vencido |
| 403 | La empresa existe, pero no está asignada al usuario; o, al iniciar sesión, el usuario todavía tiene una contraseña temporal |
| 404 | La empresa no existe, o se pide su proyección, presupuesto o resumen y todavía no tiene una proyección guardada |

Los errores llevan el motivo en `detail`, como en Django REST Framework. En el 400 de `/api/sesion/`, el motivo va en el campo que falta.

### 7.2 Respuestas

Los ejemplos usan el Caso 1. Los `id` son de muestra.

`POST /api/sesion/` recibe `username` y `password`, y devuelve `access` y `refresh`. `POST /api/sesion/renovar/` recibe `refresh` y devuelve `access` y `refresh`. Son los nombres de la librería. Si el usuario tiene una contraseña temporal, iniciar sesión responde 403, sin tokens, con el motivo "Cambia tu contraseña en la web antes de usar la app.". Esta comprobación va en TI-18.2, porque usa el campo que crea TI-01.4.

`GET /api/empresas/`

```json
[
  {"id": 1, "nombre": "Calzados Andinos", "unidad_medida": "pares", "moneda": "USD", "tipo_periodo": "MENSUAL", "tiene_proyeccion": true}
]
```

`GET /api/empresas/1/datos/`. Una categoría con productos lleva `precio` en `null` y los precios en sus productos. En el historial, `producto_id` es `null` si la línea es la categoría.

```json
{
  "empresa": {"id": 1, "nombre": "Calzados Andinos", "unidad_medida": "pares", "moneda": "USD", "tipo_periodo": "MENSUAL"},
  "categorias": [
    {"id": 1, "nombre": "Damas", "precio": "38.00", "productos": []}
  ],
  "historial": [
    {"numero": 1, "etiqueta": "Enero", "total_unidades": 850,
     "lineas": [{"categoria_id": 1, "producto_id": null, "nombre": "Damas", "unidades": 383}]}
  ]
}
```

`GET /api/empresas/1/proyeccion/`. `ecuacion` es el mismo texto que muestra la web.

```json
{
  "empresa_id": 1,
  "fecha_calculo": "2026-12-29T15:00:00-05:00",
  "n": 5,
  "suma_x": "15.000000",
  "suma_y": "5000.000000",
  "suma_x2": "55.000000",
  "suma_xy": "15800.000000",
  "a": "760.00000000",
  "b": "80.00000000",
  "ecuacion": "Y = 760,0000 + 80,0000X",
  "r2": null,
  "confiabilidad": null,
  "pendiente_recalculo": null,
  "horizonte": 3,
  "periodos": [
    {"numero": 6, "etiqueta": "Periodo 6", "unidades": 1240},
    {"numero": 7, "etiqueta": "Periodo 7", "unidades": 1320},
    {"numero": 8, "etiqueta": "Periodo 8", "unidades": 1400}
  ],
  "total_unidades": 3960
}
```

`GET /api/empresas/1/presupuesto/`. Cada periodo trae una fila por línea y su total. El contado y el crédito se calculan sobre el total del periodo, por eso no van en las líneas.

```json
{
  "empresa_id": 1,
  "fecha_calculo": "2026-12-29T15:00:00-05:00",
  "pendiente_recalculo": null,
  "porcentaje_contado": "60.00",
  "lineas_sin_precio": [],
  "mensaje": null,
  "periodos": [
    {
      "numero": 6,
      "etiqueta": "Periodo 6",
      "lineas": [
        {"categoria_id": 1, "categoria": "Damas", "producto_id": null, "producto": null, "participacion": "0.4500", "unidades": 558, "ventas_brutas": "21204.00", "descuento": "0.00", "ventas_netas": "21204.00"}
      ],
      "total": {"unidades": 1240, "ventas_brutas": "47678.00", "descuento": "0.00", "ventas_netas": "47678.00", "contado": "28606.80", "credito": "19071.20"}
    }
  ]
}
```

Si falta un precio, se entregan las unidades, todos los montos van en `null`, `lineas_sin_precio` lista los nombres (`["Niños"]`) y `mensaje` dice "Falta el precio de Niños.". Si no hay % de contado, solo `contado` y `credito` van en `null`.

Una proyección sin reparto (guardada en el Sprint 1, o con la participación manual incompleta) devuelve cada periodo con `lineas` vacía (`[]`), el total de unidades, los montos en `null` y el motivo en `mensaje`, por ejemplo "Falta el porcentaje de Gorras.". No responde 404.

`GET /api/empresas/1/resumen/`

```json
{
  "empresa_id": 1,
  "fecha_calculo": "2026-12-29T15:00:00-05:00",
  "ecuacion": "Y = 760,0000 + 80,0000X",
  "r2": null,
  "confiabilidad": null,
  "pendiente_recalculo": null,
  "lineas_sin_precio": [],
  "mensaje": null,
  "periodos": [
    {"numero": 6, "etiqueta": "Periodo 6", "unidades": 1240, "ventas_brutas": "47678.00", "descuento": "0.00", "ventas_netas": "47678.00", "contado": "28606.80", "credito": "19071.20"}
  ],
  "totales": {"unidades": 3960, "ventas_brutas": "152262.00", "descuento": "2245.80", "ventas_netas": "150016.20", "contado": "90009.72", "credito": "60006.48"},
  "indicadores": {"precio_promedio": "38.45", "crecimiento_ventas_netas": "10.56", "porcentaje_descuento": "1.47", "categoria_lider": "Damas"},
  "cuadre": {"unidades": true, "descuentos": true, "contado_credito": true}
}
```

`crecimiento_ventas_netas` y `porcentaje_descuento` son porcentajes con 2 decimales. Los controles de cuadre van en `null` si no hay montos, y los indicadores, en los casos sin división de la sección 5.

## 8. Pantallas

Pendiente. Las maquetas de la app se escriben para el 30/12/2026.

## 9. Entorno y despliegue

La instalación local está en el README del repositorio. El despliegue en Render se escribe con IT-02, en el Sprint 3.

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

Casos de prueba: CP-01, CP-02, CP-04 y CP-14 (sección 6.4). Pasos del modelo de cálculo: 1 a 4.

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
- Desde TI-33.2 (HU-33), un grupo sin ventas queda en 0 % y el remanente va a la última línea con ventas. Si aun así queda negativo, se muestra el motivo y se pide usar la participación manual.
- La suma manual se valida exacta.
- La participación calculada no se guarda; el reparto se guarda en HU-13.
- D-A3 respondida por el PO: la participación de un grupo sin ventas queda en 0. Hecho en HU-33 (TI-33.2).

### Tareas comunes del Sprint 1

Las tareas TI-00.n no pertenecen a una historia: no tienen ficha ni pasan por las skills. Su responsable registra el resultado y la evidencia en `docs/ESTADO.md`, en la sección del sprint.

| Tarea | Nombre | Tipo | Horas | Responsable | Fechas |
|---|---|---|---|---|---|
| TI-00.1 | Prueba completa con los datos del Excel y correcciones | Corrección | 2 | Anthony | 20/12 |
| TI-00.2 | Actualizar el tablero y el documento, y preparar la Sprint Review | Otra | 2 | Anthony | 20/12 al 21/12 |
| TI-00.3 | Script con los casos de prueba comunes (`fixtures/cargar_casos_prueba.py`) | Otra | 1 | Anthony | 22/12 |

### 10.2 Sprint 2 (22/12 al 29/12/2026)

Objetivo: el contador convierte la proyección en presupuesto (unidades por línea, ventas brutas, descuentos, ventas netas, contado y crédito), lo revisa en un resumen que cuadra con el Excel, y esos resultados quedan disponibles en una API protegida por usuario y empresa. Compromiso: 40 puntos y 63 horas. No se trabaja el 25/12. Todo debe estar en `develop` el 28/12 en la noche; solo TI-19.3 queda para la mañana del 29/12. Sprint Review 2: 29/12, de 15:00 a 17:00.

| Integrante | Responsable de | Puntos | Horas de sus tareas |
|---|---|---|---|
| Anthony | HU-13, HU-30, HU-19 | 15 | 20 |
| Heidy | HU-01, HU-33, HU-15 | 14 | 22 |
| Rosa | HU-18, HU-14, HU-29 | 11 | 21 |

Orden: HU-13 → HU-14 → HU-29 → HU-30 → HU-15 → HU-19. En paralelo: HU-01 → HU-18, y HU-33. Las funciones de cálculo (TI-14.1, TI-29.1, TI-30.1 y TI-15.1) no usan la base de datos, por eso pueden adelantarse a la historia anterior.

Si hay atraso, sale primero TI-33.1 y después TI-01.6 (mientras tanto, el superadministrador crea y asigna a los gerentes, y les cambia la contraseña). TI-33.2 no sale, porque de ella depende la participación calculada.

El 27/12, TI-29.2 (Rosa) y TI-30.1 (Anthony) agregan su monto al mismo servicio de recálculo. Para no chocar, Rosa sube primero TI-29.2; Anthony adelanta la función y su prueba, actualiza su rama y recién entonces la conecta.

Datos de prueba: quien agrega un dato nuevo actualiza `fixtures/cargar_casos_prueba.py` en la misma tarea. TI-13.2 agrega el Caso 3; TI-29.2, los descuentos de los Casos 1 y 2; TI-01.5, un usuario por rol. El repositorio es público: las contraseñas de prueba no se escriben en el archivo, se piden al ejecutarlo, y el script no se corre en el servidor de Render.

Migraciones: las tablas y los campos nuevos del sprint se crean en una sola tarea (TI-01.4), para que no choquen las migraciones de tres ramas. Heidy la sube el mismo 23/12, porque TI-18.2 la necesita el 24/12.

### HU-13 Distribuir las unidades proyectadas

Responsable: Anthony. Puntos: 5. Depende de: HU-09 y HU-12. Épica: E4.

Historia: Como contador, quiero repartir las unidades proyectadas entre categorías y productos según su participación, para planificar cada línea.

Criterios de aceptación:

1. Con 1 240 unidades y participaciones de 45 %, 35 % y 20 % se obtiene 558, 434 y 248.
2. La última categoría o producto recibe el remanente del redondeo. En modo calculado es la última con ventas, y las líneas sin ventas reciben 0. En modo manual es la última con porcentaje mayor que 0, y las líneas con 0 % reciben 0.
3. La suma repartida es igual al total proyectado en todos los periodos.
4. Si el remanente de la última línea sale negativo, no se acepta y se pide corregir los porcentajes.
5. Si toda la empresa está sin ventas, se informa que no se puede hacer la distribución calculada.

Además: TI-13.2 crea en `core/servicios.py` el servicio único de recálculo (sección 5). TI-14.2, TI-29.2 y TI-30.1 le agregan su monto; nadie crea otro. Si no hay proyección vigente, el servicio no hace nada. Si el remanente sale negativo, se aplica la tabla de la sección 5. Los botones "usar calculada" y "usar manual" pasan por un servicio de `core` que cambia el modo y ejecuta el recálculo; si no hay proyección vigente, solo cambia el modo.

La última línea con ventas se determina por las unidades vendidas en el historial (`unidades`, que ya devuelve `obtener_participacion`), no por la participación redondeada: una línea con muy pocas ventas puede quedar en 0,0000 y aun así tiene ventas.

Si falta un dato, se bloquea solo lo que depende de él (tabla de la sección 5): el precio se guarda igual y se avisa qué falta.

CP-15 y CP-17 se prueban aquí con la participación ya dada (función `distribuir`). El recorrido completo desde el historial se prueba en TI-33.2, para que HU-13 pueda cerrarse el 24/12.

Casos de prueba: CP-09, CP-10, CP-15, CP-17 y CP-18. Paso del modelo de cálculo: 8.

Tareas de ingeniería:

| Tarea | Nombre | Tipo | Horas | Responsable | Fechas |
|---|---|---|---|---|---|
| TI-13.1 | Función `distribuir` en dos niveles, con remanente y pruebas | Desarrollo | 4 | Anthony | 23/12 |
| TI-13.2 | Guardar la distribución en `DetalleProyeccion`, mostrarla por periodo y crear el servicio de recálculo | Desarrollo | 4 | Anthony | 24/12 |

#### Implementado

Hecha el 24/12/2026. Pull request #30 (TI-13.1, TI-13.2 y revisión) y un pull request aparte para el cierre, hecho después de unir el #30. Ficha: [HU-13](historias/HU-13.md).

TI-13.1 (Anthony): `DistribucionInvalida`, `LineaReparto` y `distribuir` en `calculos/servicios.py`; pruebas con CP-09, CP-10, CP-15, CP-17 y las unidades de CP-18 en `calculos/tests.py`.

TI-13.2 (Anthony): servicio de recálculo y lectura del reparto en `core/servicios.py` (tabla siguiente); `guardar_proyeccion` y `guardar_participacion_manual` ahora también reparten; sección "Distribución por línea" en la pantalla `proyeccion_unidades` (`web/templates/web/proyeccion/unidades.html`); Caso 3 en `fixtures/cargar_casos_prueba.py`; pruebas en `core/tests.py` y `web/tests.py`.

Servicios de `core/servicios.py` que usan las historias siguientes:

| Función | Qué hace |
|---|---|
| `recalcular_presupuesto(presupuesto, repartir=False)` | Servicio único de recálculo. Sin proyección vigente no hace nada. Con `repartir=True` (cambió la participación) reemplaza las filas por línea; con `repartir=False` conserva las unidades guardadas. No cambia los totales de unidades por periodo. Si no se puede repartir, lanza `ParticipacionInvalida` y no cambia nada |
| `cambiar_modo_participacion(presupuesto, modo)` | Cambia el modo y llama a `recalcular_presupuesto` con `repartir=True` en la misma transacción. Lo usan los botones "usar calculada" y "usar manual" |
| `proyeccion_vigente(presupuesto)` | Devuelve la proyección vigente o `None` |
| `obtener_distribucion(proyeccion)` | Devuelve los periodos, cada uno con `numero`, `etiqueta`, `total` y `lineas` (vacía si no hay reparto); `total` y `lineas` son filas de `DetalleProyeccion` |
| `motivo_sin_reparto(proyeccion)` | Devuelve `None` si hay reparto; si no, el texto del aviso |

TI-14.2, TI-29.2 y TI-30.1 agregan su monto dentro de `recalcular_presupuesto`, después del reparto y en ese orden. Cada una llama a `recalcular_presupuesto(presupuesto)` al guardar su dato (precio, descuento y % de contado). Desde el 24/12/2026, el servicio calcula los tres: ventas brutas (HU-14), descuentos y ventas netas (HU-29) y contado y crédito (HU-30).

Cambios en la pantalla de Participación, que es de HU-12 (falta F-A3, corregida en TI-13.2):
- Una barra muestra el modo en uso y el botón para cambiarlo. En modo calculado, el formulario manual queda plegado; con errores queda abierto con lo escrito.
- El formulario separa las categorías y los productos de cada categoría en tarjetas (`grupo_categorias` y `grupos_productos` en `ParticipacionForm`, plantilla `_campo_porcentaje.html`). Los nombres de los campos enviados no cambian.
- `principal.js` muestra la suma de cada tarjeta al escribir y avisa de los errores antes de guardar. Es solo una ayuda: el servidor siempre valida.
- Los mensajes dicen qué participación se usa ahora y si se actualizó el reparto. El procedimiento pasó debajo del formulario.

También se corrigió F-A1, de HU-09: la opción "Proyección" del menú se marca como activa en `proyeccion_unidades`.

Decisiones al construir:
- Líneas con 0 % en modo manual: reciben 0 y no entran en el reparto; el remanente va a la última con porcentaje mayor que 0. Vale para las categorías y para los productos de cada una. Por ejemplo, 3 unidades al 50 %, 50 % y 0 % dan 2, 1 y 0 (CP-10 b).
- Una categoría con productos no tiene fila propia en `DetalleProyeccion`: su subtotal es la suma de sus productos. La `participacion` de un producto es la de su categoría, no la de toda la empresa.
- El motivo de una proyección sin reparto no se guarda, se obtiene al consultarla. Las proyecciones del Sprint 1 no tienen reparto: hay que proyectar otra vez.
- El reparto se muestra en `proyeccion_unidades`; no hay URL, migraciones ni opción de menú nuevas.
- Desde TI-33.2 (HU-33), en modo calculado un grupo sin ventas queda en 0 % y no impide repartir las demás líneas. Solo si toda la empresa está sin ventas se informa que no se puede repartir.

### HU-14 Calcular las ventas brutas

Responsable: Rosa. Puntos: 3. Depende de: HU-13 y HU-05. Épica: E4.

Historia: Como contador, quiero calcular las ventas brutas por categoría, producto y periodo, para conocer los ingresos esperados.

Criterios de aceptación:

1. Ventas brutas = unidades × precio.
2. Con los precios del Excel (38, 45 y 28) el total del trimestre es 152 262,00.
3. La suma por categorías coincide con la suma por periodos.

Además: si falta un precio se bloquea el cálculo en dinero y se indica qué líneas no lo tienen, con `lineas_sin_precio` de HU-05 (D-H6, ratificada por el PO). Solo cuentan las líneas que están en la proyección vigente: un producto agregado después no borra los montos ya calculados. La proyección de unidades no se bloquea y los montos quedan vacíos, no en 0. Al guardar un precio, los montos se recalculan solos.

Casos de prueba: CP-11 (ventas brutas), CP-18, CP-19 y CP-20. Paso del modelo de cálculo: 9.

Tareas de ingeniería:

| Tarea | Nombre | Tipo | Horas | Responsable | Fechas |
|---|---|---|---|---|---|
| TI-14.1 | Función `ventas_brutas` con pruebas y bloqueo por falta de precio | Desarrollo | 2 | Rosa | 24/12 |
| TI-14.2 | Mostrar las ventas brutas por línea y periodo | Desarrollo | 2 | Rosa | 26/12 |

#### Implementado

Hecha el 24/12/2026. Pull request #35 (TI-14.1, TI-14.2, revisión y cierre). Ficha: [HU-14](historias/HU-14.md).

TI-14.1 (Rosa): `DOS_DECIMALES`, `PrecioFaltante` y `ventas_brutas` en `calculos/servicios.py`; pruebas con CP-11, CP-18, CP-19, CP-20 y el cuadre del criterio 3 en `calculos/tests.py`.

TI-14.2 (Rosa): ventas brutas dentro de `recalcular_presupuesto`, `precios_faltantes` y la llamada al recálculo en `guardar_precios`, en `core/servicios.py`; sección "Ventas brutas" en la pantalla `proyeccion_unidades` (`web/views.py` y `web/templates/web/proyeccion/unidades.html`); pruebas en `core/tests.py` y `web/tests.py`.

Funciones que usan las historias siguientes:

| Función | Qué hace |
|---|---|
| `ventas_brutas(lineas)` (`calculos/servicios.py`) | Recibe los pares `(unidades, precio)` de un periodo y devuelve `(montos, total)`: cada monto es unidades × precio redondeado a 2 decimales con `ROUND_HALF_UP`, y `total` es su suma. Lista vacía: `([], Decimal("0.00"))`. Rechaza `float`, unidades negativas o no enteras y precios ≤ 0 |
| `PrecioFaltante` (`calculos/servicios.py`) | Subclase de `ValueError` que lanza `ventas_brutas` si algún precio es `None`; `posiciones` lleva los índices de las líneas sin precio. No devuelve montos parciales |
| `precios_faltantes(proyeccion)` (`core/servicios.py`) | Nombres ("Categoría / Producto" o "Categoría") de las líneas de la proyección que no tienen precio, en orden. Lista vacía si todas lo tienen o si no hay reparto. `lineas_sin_precio` de HU-05 no cambió |

Decisiones al construir:
- Las ventas brutas se calculan sobre las filas por línea ya guardadas, sin repartir otra vez: una línea agregada después de proyectar no cuenta y no borra los montos.
- Si falta un precio o la proyección no tiene reparto, `ventas_brutas` queda en `None` (no en 0) en todas las filas de la proyección, incluidas las del total. Las unidades se siguen viendo (D-H6).
- Los montos se recalculan al proyectar, al guardar la participación y al guardar un precio. La pantalla solo lee: no recalcula en un GET; si la proyección se guardó antes de HU-14, avisa que hay que guardar los precios o proyectar otra vez.
- En `recalcular_presupuesto` las ventas brutas van primero, después del reparto; el comentario queda para los montos de TI-29.2 y TI-30.1.
- En `web/views.py` la parte común de `_filas_distribucion` pasó a `_filas_por_linea_y_periodo(periodos, campo)`, que también usa `_filas_ventas_brutas`; la tabla de unidades no cambió. Los montos se muestran con `_monto` ("152 262,00").
- Sin modelos, migraciones, URL ni opciones de menú nuevas.

### HU-29 Descuentos y ventas netas

Responsable: Rosa. Puntos: 5. Depende de: HU-14. Épica: E4.

Historia: Como contador, quiero registrar un porcentaje de descuento por categoría o producto y por periodo, para obtener las ventas netas.

Criterios de aceptación:

1. El descuento admite de 0 % a 100 %, con 0 % por defecto.
2. Descuento = ventas brutas × %; con el Excel, Damas en el periodo 2 con 5 % da 1 128,60 y el total del trimestre es 2 245,80.
3. Ventas netas = ventas brutas − descuentos; en el trimestre suman 150 016,20.

Además: al guardar un descuento, los montos se recalculan solos.

Casos de prueba: CP-11 y CP-19. Paso del modelo de cálculo: 10.

Tareas de ingeniería:

| Tarea | Nombre | Tipo | Horas | Responsable | Fechas |
|---|---|---|---|---|---|
| TI-29.1 | Función `aplicar_descuentos` con pruebas | Desarrollo | 3 | Rosa | 26/12 |
| TI-29.2 | Pantalla para registrar los descuentos por línea y periodo, y ver las ventas netas | Desarrollo | 4 | Rosa | 27/12 |

#### Implementado

Hecha el 24/12/2026. Pull request #37 (TI-29.1, TI-29.2, revisión y cierre). Ficha: [HU-29](historias/HU-29.md).

TI-29.1 (Rosa): `aplicar_descuentos` en `calculos/servicios.py`; pruebas con CP-11 y CP-19 en `calculos/tests.py`.

TI-29.2 (Rosa): descuentos y ventas netas dentro de `recalcular_presupuesto`, `obtener_descuentos` y `guardar_descuentos` en `core/servicios.py`; `DescuentosForm` en `web/forms.py`; pantalla "Descuentos" (`/descuentos/`) con su opción en el menú; descuentos de los Casos 1 y 2 en `fixtures/cargar_casos_prueba.py`; pruebas en `core/tests.py` y `web/tests.py`.

Funciones que usan las historias siguientes:

| Función | Qué hace |
|---|---|
| `aplicar_descuentos(lineas)` (`calculos/servicios.py`) | Recibe los pares `(ventas_brutas, porcentaje)` de un periodo, con el porcentaje de 0 a 100, y devuelve `(descuentos, netas, total_descuentos, total_netas)`: descuento = redondeo(brutas × porcentaje ÷ 100, 2 decimales, `ROUND_HALF_UP`) y neta = brutas − descuento. Rechaza `float`, valores vacíos, brutas negativas y porcentajes fuera de 0 a 100 |
| `obtener_descuentos(presupuesto)` (`core/servicios.py`) | `(categoria_id, producto_id o None, numero_periodo) -> porcentaje` de los descuentos guardados |
| `guardar_descuentos(presupuesto, descuentos)` (`core/servicios.py`) | Valida todo, guarda y llama a `recalcular_presupuesto`. Un 0 o `None` borra la fila. Funciona sin proyección vigente |

La fila del total de cada periodo de `DetalleProyeccion` lleva ahora `descuento` y `ventas_netas` (vacíos si falta un precio o no hay reparto): HU-30, HU-15 y HU-19 las leen con `obtener_distribucion`, sin volver a calcular.

Decisiones al construir:
- El descuento es por línea y periodo: cada producto, o la categoría si no tiene productos. Una categoría con productos no tiene descuento propio; su subtotal es la suma de sus productos.
- Sin fila en `DescuentoLinea` el descuento es 0 %; por eso escribir 0 o dejar la casilla vacía borra la fila.
- Los periodos de la pantalla son los de la proyección vigente; sin ella no hay formulario. Los descuentos de periodos fuera de la proyección se conservan y no se usan.
- `recalcular_presupuesto` calcula ventas brutas y después descuentos y ventas netas; el contado y crédito (TI-30.1) va a continuación, donde está el comentario.
- En `web/views.py`, `_filas_ventas_brutas` usa ahora `_filas_montos(periodos, campo)`, que también arma las tablas de descuentos y ventas netas.
- Sin modelos ni migraciones nuevas.

### HU-30 Ventas al contado y a crédito

Responsable: Anthony. Puntos: 2. Depende de: HU-29. Épica: E4.

Historia: Como contador, quiero indicar qué porcentaje de las ventas netas se cobra al contado, para conocer cuánto queda a crédito.

Criterios de aceptación:

1. Cada empresa registra su porcentaje de contado, entre 0 % y 100 %.
2. Con 60 % se obtiene 90 009,72 al contado y 60 006,48 a crédito en el trimestre.
3. Contado + crédito = ventas netas en cada periodo.

Además: al guardar el porcentaje, los montos se recalculan solos. Sin porcentaje registrado, contado y crédito quedan vacíos.

Casos de prueba: CP-12 y CP-19. Paso del modelo de cálculo: 11.

Tareas de ingeniería:

| Tarea | Nombre | Tipo | Horas | Responsable | Fechas |
|---|---|---|---|---|---|
| TI-30.1 | Función `contado_credito` con pruebas, y campo del porcentaje en la web | Desarrollo | 3 | Anthony | 27/12 |

#### Implementado

Hecha el 24/12/2026. Pull requests #33 (parte 1 de TI-30.1) y #38 (parte 2, revisión y cierre). Ficha: [HU-30](historias/HU-30.md).

TI-30.1 (Anthony): `contado_credito` en `calculos/servicios.py`; `guardar_porcentaje_contado` y el contado y crédito dentro de `recalcular_presupuesto` en `core/servicios.py`; `ContadoForm` en `web/forms.py`; pantalla "Contado y crédito" (`/contado-credito/`) con su opción en el menú; pruebas con CP-12 y CP-19 en `calculos/tests.py`, `core/tests.py` y `web/tests.py`.

Funciones que usan las historias siguientes:

| Función | Qué hace |
|---|---|
| `contado_credito(ventas_netas, porcentaje)` (`calculos/servicios.py`) | Recibe las ventas netas de un periodo y el porcentaje de 0 a 100, y devuelve `(contado, credito)`: contado = redondeo(ventas netas × porcentaje ÷ 100, 2 decimales, `ROUND_HALF_UP`) y crédito = ventas netas − contado. Rechaza `float` |
| `guardar_porcentaje_contado(presupuesto, porcentaje)` (`core/servicios.py`) | Valida de 0 a 100 con 2 decimales como máximo, guarda y llama a `recalcular_presupuesto`. `None` quita el porcentaje. Funciona sin proyección vigente |

La fila del total de cada periodo de `DetalleProyeccion` lleva ahora `contado` y `credito`: HU-15 y HU-19 los leen con `obtener_distribucion`, sin volver a calcular.

Decisiones al construir:
- `recalcular_presupuesto` calcula el contado y crédito al final, después de los descuentos y ventas netas. Las filas por línea dejan `contado` y `credito` vacíos.
- Si faltan las ventas netas o el porcentaje, los dos montos quedan vacíos, no en 0. Un 0 % es un dato y sí se calcula.
- El total del presupuesto es la suma de los periodos ya redondeados, no el porcentaje aplicado al total.
- El porcentaje se puede quitar dejando la casilla vacía, igual que un precio.
- La pantalla solo lee: no recalcula en un GET. Un solo aviso dice lo que falta: la proyección, el reparto, un precio o el porcentaje. Si la proyección se guardó antes de HU-30, avisa que hay que guardar el porcentaje o proyectar otra vez. Sin porcentaje, las ventas netas se siguen viendo.
- Sin modelos ni migraciones nuevas.

### HU-15 Resumen del presupuesto en la web

Responsable: Heidy. Puntos: 8. Depende de: HU-14, HU-29 y HU-30. Épica: E4.

Historia: Como contador, quiero ver un resumen con la ecuación, las unidades, las ventas brutas, los indicadores y los controles de cuadre, para revisar lo que verá el gerente.

Criterios de aceptación:

1. Muestra la ecuación, las unidades, las ventas brutas, los descuentos, las ventas netas y las ventas al contado y a crédito por periodo.
2. Muestra el crecimiento, el precio promedio por unidad y la categoría líder.
3. Muestra si los controles de cuadre se cumplen.

Además: los indicadores que dividen entre 0 quedan vacíos, y se define el empate de la categoría líder (sección 5).

Casos de prueba: CP-11 y CP-12. Paso del modelo de cálculo: 13.

Tareas de ingeniería:

| Tarea | Nombre | Tipo | Horas | Responsable | Fechas |
|---|---|---|---|---|---|
| TI-15.1 | Funciones `controles_cuadre` e `indicadores` con pruebas | Desarrollo | 3 | Heidy | 26/12 |
| TI-15.2 | Pantalla del resumen, con totales, indicadores y cuadre | Desarrollo | 6 | Heidy | 27/12 al 28/12 |

#### Implementado

Hecha el 25/12/2026. Pull requests #40 (TI-15.1) y #41 (TI-15.2, revisión y cierre). Ficha: [HU-15](historias/HU-15.md).

TI-15.1 (Heidy): `controles_cuadre` e `indicadores` en `calculos/servicios.py`; pruebas con CP-11 y CP-12 en `calculos/tests.py`.

TI-15.2 (Heidy): `resumen_presupuesto` en `core/servicios.py`; pantalla "Resumen" (`/resumen/`), de solo consulta, con su opción en el menú; pruebas de los Casos 1 y 2 en `core/tests.py` y `web/tests.py`.

Funciones que usan las historias siguientes:

| Función | Qué hace |
|---|---|
| `resumen_presupuesto(proyeccion)` (`core/servicios.py`) | Lee la proyección guardada, sin recalcular, y devuelve `periodos` (lo que da `obtener_distribucion`), `totales` (`unidades` y los cinco montos), `indicadores` y `cuadre`. Es la que debe usar TI-19.2 |
| `controles_cuadre(periodos)` (`calculos/servicios.py`) | Devuelve `unidades`, `descuentos` y `contado_credito` con `True`, `False` o `None` si no se puede comprobar |
| `indicadores(periodos, ventas_por_categoria)` (`calculos/servicios.py`) | Devuelve `precio_promedio`, `crecimiento_ventas_netas`, `porcentaje_descuento` (2 decimales, `ROUND_HALF_UP`) y `categoria_lider`, o `None` en el que no se puede calcular |

Decisiones al construir:
- Un control se cumple solo si cuadra en todos los periodos, con diferencia de 0; no basta con que cuadren los totales.
- Sin montos, los tres controles quedan vacíos. Si solo falta el % de contado, queda vacío únicamente el de contado y crédito.
- El líder es la categoría, con la suma de sus productos. En un empate gana la primera en orden, también si todas suman 0.
- Los indicadores salen de los totales del presupuesto y no dependen del % de contado.
- La ecuación es la de la proyección guardada, no la del historial actual.
- La pantalla muestra también el % de descuento. Lo que falta se ve como "—", con un solo aviso: el primer dato que hay que resolver.
- Sin modelos ni migraciones nuevas.

### HU-01 Gestionar usuarios y roles

Responsable: Heidy. Puntos: 3. Depende de: IT-01. Épica: E1.

Historia: Como superadministrador, quiero crear usuarios con rol (contador o gerente) y asignarles empresas, para que cada persona vea solo la información que le corresponde.

Criterios de aceptación:

1. Se crea un usuario con rol y una o varias empresas asignadas.
2. Un gerente no ve empresas que no tiene asignadas.
3. Las contraseñas se guardan cifradas con hash.

Además:

- Un contador ve solo sus empresas en todas las pantallas ya construidas, también si escribe la dirección a mano. El superadministrador ve todas.
- La empresa que crea un contador se le asigna sola.
- El gerente puede tener varias empresas. En la web solo ve la página para cambiar su contraseña.
- El contador crea gerentes, no otros roles, y los asigna solo a sus empresas. Si el gerente ya existe, escribe su usuario y le agrega la empresa, sin crear otra cuenta.
- Un contador puede quitarle a un gerente el acceso a una empresa suya. No ve ni cambia las demás empresas del gerente.
- Solo el superadministrador cambia la contraseña de otra persona o desactiva usuarios. Cada usuario puede cambiar la suya.
- La contraseña que pone otra persona es temporal: así el contador que creó a un gerente no puede entrar después con su cuenta. Mientras no la cambie, el usuario solo puede abrir la página "Cambiar contraseña" y la app no lo deja entrar. Se usa la vista de Django para cambiar contraseñas.
- El nombre de usuario no se repite aunque cambien las mayúsculas ("Pedro" y "pedro" son el mismo). Django no lo impide solo; hay que validarlo.
- Al limitar las pantallas hay que revisar todas las vistas de `web/views.py` y actualizar sus pruebas, que hoy usan un usuario sin rol.
- Los usuarios actuales se convierten como dice la sección 4. Los que pasan a CONTADOR empiezan sin empresas, hasta que el superadministrador se las asigne.
- La función que devuelve las empresas visibles de un usuario va en `core/servicios.py` y se crea en TI-01.4, porque la usan la web (TI-01.5) y la API (TI-18.2).

Casos de prueba: CP-25 y CP-26.

Las tareas siguen la numeración de IT-01 (TI-01.1 a TI-01.3) para no repetir códigos.

Tareas de ingeniería:

| Tarea | Nombre | Tipo | Horas | Responsable | Fechas |
|---|---|---|---|---|---|
| TI-01.4 | Modelos y migración del Sprint 2: `PerfilUsuario`, `UsuarioEmpresa`, `DescuentoLinea` y montos de `DetalleProyeccion`; empresas visibles de un usuario | Desarrollo | 3 | Heidy | 23/12 |
| TI-01.5 | Crear usuarios con rol y empresas, y limitar cada pantalla a las empresas del usuario | Desarrollo | 4 | Heidy | 24/12 |
| TI-01.6 | El contador crea gerentes y los asigna a sus empresas; contraseña temporal y página para cambiarla | Desarrollo | 3 | Heidy | 27/12 |

#### Implementado

Hecha el 24/12/2026. Pull requests #32 (TI-01.4), #34 (TI-01.5) y #36 (TI-01.6, revisión y cierre). Ficha: [HU-01](historias/HU-01.md).

TI-01.4 (Heidy): `Rol`, `PerfilUsuario`, `UsuarioEmpresa`, `DescuentoLinea` y los montos `ventas_brutas`, `descuento`, `ventas_netas`, `contado` y `credito` de `DetalleProyeccion` en `core/models.py`, en una sola migración, `core/migrations/0005_usuarios_descuentos_montos.py`, que da perfil a los usuarios que ya existían; `rol_usuario`, `empresas_visibles` y `tiene_clave_temporal` en `core/servicios.py`; `DescuentoLinea` en `core/admin.py`.

TI-01.5 (Heidy): `buscar_usuario`, `asignar_empresa` y el parámetro `usuario` de `crear_empresa` en `core/servicios.py`; admin de usuarios `UsuarioAdmin` en `core/admin.py`; decorador `acceso_contador` y filtro con `empresas_visibles` en todas las vistas de empresas de `web/views.py`; menú según el rol y aviso del gerente en `inicio.html`; usuarios por rol en `fixtures/cargar_casos_prueba.py`.

TI-01.6 (Heidy): `quitar_empresa`, `agregar_gerente` y `marcar_clave_temporal` en `core/servicios.py`; contraseña temporal en el admin; `CambiarClaveView` (URL `cambiar_clave`), `gerente_lista`, `gerente_crear` y `gerente_quitar_empresa` en `web/views.py` y `web/urls.py`; `GerenteForm` en `web/forms.py`; plantillas `web/templates/web/cambiar_clave.html`, `web/templates/web/gerentes/lista.html` y `nuevo.html`; sección "Cuenta" del menú.

Funciones que usan las historias siguientes:

| Función | Qué hace |
|---|---|
| `rol_usuario(usuario)` (`core/servicios.py`) | El `Rol` del perfil; un superusuario sin perfil es SUPERADMIN; `None` sin sesión o sin perfil |
| `empresas_visibles(usuario)` (`core/servicios.py`) | `QuerySet` de empresas: todas para el SUPERADMIN, las asignadas para los demás y ninguna si no está activo o no tiene rol. Se usa con `get_object_or_404` |
| `tiene_clave_temporal(usuario)` (`core/servicios.py`) | `True` si otra persona le puso la contraseña y todavía no la cambia. La API la usa para el 403 al iniciar sesión (TI-18.2) |
| `acceso_contador` (`web/views.py`) | Decorador de las vistas de empresas: exige sesión, rol CONTADOR o SUPERADMIN y que la contraseña no sea temporal |

Decisiones al construir:
- El superadministrador administra los usuarios desde el admin de Django (rol, empresas, desactivar y cambiar contraseñas); el contador tiene pantallas propias para sus gerentes. Los permisos de Django (`is_staff`, `is_superuser`) los decide el rol al guardar: solo el SUPERADMIN entra al admin.
- En la web, una empresa no asignada responde 404, igual que una que no existe; la API responde 403 (sección 7.1).
- Un usuario sin perfil que no es superusuario no tiene rol y no ve ninguna empresa.
- D-H7: si el contador escribe un usuario que existe pero no es un gerente activo, se rechaza con un mensaje y no se cambia nada (respuesta provisional de Heidy, ratificada por Anthony el 24/12/2026 y por Rosa el 26/12/2026). Al gerente que ya existe no se le pide ni se le cambia la contraseña.
- La contraseña es temporal cuando otra persona la pone: el contador al crear un gerente, y el superadministrador al crear un usuario o al cambiar la de otro. Mientras lo sea, solo se abren "Cambiar contraseña" y "Cerrar sesión", y no se entra al admin.
- El rol se lee en el menú con `user.perfil.rol`, sin context processor. Los usuarios de prueba de `web/tests.py` son SUPERADMIN, y el acceso por rol tiene sus propias pruebas.
- El diagrama entidad-relación no se actualizó con los modelos del Sprint 2.

### HU-33 Ajustes de la Sprint Review 1

Responsable: Heidy. Puntos: 3. Prioridad: Should. Depende de: HU-02 y HU-12. Épica: E2.

Historia: Como contador, quiero que el sistema me sugiera la unidad de medida y no falle cuando un grupo no tiene ventas, para registrar y calcular sin interrupciones.

Criterios de aceptación:

1. Al escribir la unidad de medida se sugieren unidades de referencia, y se puede guardar otra que no esté en la lista.
2. Si un grupo suma 0 unidades en todo el historial, su participación calculada queda en 0 % y no aparece un error.
3. Los resultados de CP-07 y CP-08 no cambian.

La regla de la última línea con ventas está en el paso 7 de la sección 5. TI-33.2 cambia `calcular_participacion`, que hoy da error con un grupo en 0 y puede darlo si la última línea no vendió.

Casos de prueba: CP-07, CP-08, CP-15, CP-16 y CP-17.

Tareas de ingeniería:

| Tarea | Nombre | Tipo | Horas | Responsable | Fechas |
|---|---|---|---|---|---|
| TI-33.1 | Lista de sugerencias en el campo "Unidad de medida" | Desarrollo | 1 | Heidy | 26/12 |
| TI-33.2 | Participación en 0 para un grupo sin ventas, con pruebas | Corrección | 2 | Anthony | 26/12 |

#### Implementado

Hecha el 26/12/2026. Pull requests #47 (TI-33.1), #49 (TI-33.2) y #50 (revisión y cierre). Ficha: [HU-33](historias/HU-33.md).

TI-33.1 (Heidy): sugerencias en "Unidad de medida" al registrar y al editar una empresa, con `UNIDADES_SUGERIDAS` en `web/forms.py` y un `datalist` en `web/templates/web/empresas/formulario.html`; pruebas en `web/tests.py`.

TI-33.2 (Anthony): `ultima_con_ventas` y la regla nueva de `calcular_participacion` en `calculos/servicios.py`; procedimiento de la pantalla de participación en `web/views.py` y `participacion.html`; empresas de CP-15, CP-16 y CP-17 en `fixtures/cargar_casos_prueba.py`; pruebas en `calculos/tests.py`, `core/tests.py` y `web/tests.py`.

Decisiones al construir:
- Las sugerencias no validan: el campo sigue siendo texto libre, con "unidades" por defecto y hasta 50 caracteres.
- `calcular_participacion` conserva lo que recibe y lo que devuelve. Un grupo sin ventas da todo en 0; si hay ventas, el remanente va a la última línea con ventas.
- El cálculo y la pantalla usan `ultima_con_ventas`, así que señalan la misma línea. Un grupo sin ventas dice "Sin ventas" en lugar de una división entre 0.
- Si el remanente queda negativo aunque todas las líneas vendan, se conserva el error que pide usar la participación manual.
- Una categoría sin ventas ya no impide repartir las demás. Una empresa sin ventas muestra 0 % y, al distribuir, se informa que no es posible.
- Sin modelos ni migraciones nuevas.

### HU-18 Autenticación por token

Responsable: Rosa. Puntos: 3. Depende de: HU-01. Épica: E5.

Historia: Como gerente, quiero autenticarme en la API con mis credenciales, para que la información de la empresa esté protegida.

Criterios de aceptación:

1. Credenciales válidas devuelven un token con duración limitada que la app renueva sola mientras se usa.
2. Sin token o con un token vencido la API responde 401.
3. Un gerente que pide una empresa no asignada recibe 403.

TI-18.1 agrega las dos librerías a `requirements.txt`; probadas con Django 5.2.20 y Django REST Framework 3.18.3: `djangorestframework-simplejwt==5.5.1` y `drf-spectacular==0.30.0`. Al actualizar la rama, los tres corren `pip install -r requirements.txt`.

Diseño: sección 7. Casos de prueba: CP-21, CP-22, CP-24 y CP-26.

Tareas de ingeniería:

| Tarea | Nombre | Tipo | Horas | Responsable | Fechas |
|---|---|---|---|---|---|
| TI-18.1 | Iniciar sesión y renovar el token (criterios 1 y 2) con pruebas | Desarrollo | 3 | Rosa | 23/12 |
| TI-18.2 | Permiso por empresa (criterio 3) y aviso de contraseña temporal, con pruebas; necesita TI-01.4 | Desarrollo | 2 | Rosa | 24/12 |

#### Implementado

Hecha el 24/12/2026. Pull request #39. Ficha: [HU-18](historias/HU-18.md).

TI-18.1 (Rosa): las dos librerías en `requirements.txt`; `REST_FRAMEWORK` y `SIMPLE_JWT` en `config/settings.py`; `api/` en `config/urls.py` y `api/urls.py`; `IniciarSesion` y `RenovarSesion` en `api/views.py`.

TI-18.2 (Rosa): `IniciarSesionSerializer` en `api/serializers.py` y el permiso `AccesoEmpresa` en `api/permisos.py`; pruebas de las dos tareas en `api/tests.py`, con CP-21, CP-22, CP-24 y CP-26 (parte de la app).

Lo que usan las historias siguientes:

| Elemento | Qué hace |
|---|---|
| `AccesoEmpresa` (`api/permisos.py`) | La vista de una empresa recibe `empresa_id` en la URL y declara `permission_classes = [IsAuthenticated, AccesoEmpresa]`, en ese orden. Sin token: 401. Empresa inexistente: 404. No visible según `empresas_visibles`: 403. Si pasa, la vista lee la empresa por ese id sin volver a filtrar |
| `api/urls.py` | Las rutas nuevas de la API se agregan ahí; ya cuelgan de `api/` |

Decisiones al construir:
- La API solo acepta token, no la sesión de la web, y exige autenticación por defecto.
- La contraseña temporal se revisa después de validar usuario y contraseña: una contraseña incorrecta sigue dando 401.
- La asignación de empresa se lee en cada petición, no viaja en el token.
- El permiso se prueba con vistas que solo existen en las pruebas; 401, 403 y 404 se comprueban con endpoints reales en HU-19.
- Sin modelos ni migraciones nuevas.

### HU-19 Endpoints de consulta

Responsable: Anthony. Puntos: 8. Depende de: HU-15 y HU-18. Épica: E5.

Historia: Como gerente, quiero consultar por API mis empresas, los datos ingresados, la proyección, el presupuesto y el resumen, para usarlos desde la app.

Criterios de aceptación:

1. Los endpoints responden JSON con los valores del caso de prueba.
2. Los resultados coinciden con la web.
3. Los endpoints están documentados en una página navegable.

Diseño: sección 7. Casos de prueba: CP-01, CP-03, CP-09, CP-11, CP-12 y CP-20, comparados con la web. El R² de CP-01 se comprueba con HU-11.

TI-19.1 mueve `_ecuacion`, que hoy está en `web/views.py`, a `core/servicios.py`, para que la web y la API muestren el mismo texto sin copiar el código.

Tareas de ingeniería:

| Tarea | Nombre | Tipo | Horas | Responsable | Fechas |
|---|---|---|---|---|---|
| TI-19.1 | Endpoints de empresas, datos y proyección | Desarrollo | 4 | Rosa | 28/12 |
| TI-19.2 | Endpoints de presupuesto y resumen | Desarrollo | 4 | Anthony | 28/12 |
| TI-19.3 | Página de documentación de la API | Documentación | 1 | Rosa | 29/12 |

#### Implementado

Hecha el 25/12/2026. Pull requests #43 (especificación y plan), #44 (TI-19.1), #45 (TI-19.2), #46 (TI-19.3) y #48 (corrección de F-A4, revisión y cierre). Ficha: [HU-19](historias/HU-19.md).

TI-19.1 (Rosa): `ListaEmpresas`, `DatosEmpresa` y `ProyeccionEmpresa` en `api/views.py`, con sus serializadores en `api/serializers.py` y sus rutas en `api/urls.py`. `PRESUPUESTO_PRINCIPAL`, `presupuesto_principal`, `cuatro_decimales` y `texto_ecuacion` pasan de `web/views.py` a `core/servicios.py`. Pruebas con CP-01 (sin R²) y CP-03 en `api/tests.py` y `core/tests.py`.

TI-19.2 (Anthony): `PresupuestoEmpresa` y `ResumenEmpresa` en `api/views.py`, con sus serializadores y rutas. `_aviso_resumen`, de la pantalla del resumen, pasa a `core/servicios.py` como `aviso_resumen`. Pruebas con CP-09, CP-11, CP-12 y CP-20, y comparación con las pantallas de la web, en `api/tests.py` y `core/tests.py`.

TI-19.3 (Rosa): página `/api/docs/` (Swagger UI), que lee el esquema de `/api/docs/esquema/`; título, descripción general y versión en `SPECTACULAR_SETTINGS` (`config/settings.py`). La corrección de F-A4 (Anthony) agrega `IniciarSesionDocumentacion` en `api/serializers.py`, para que la página muestre los tokens que entrega `/api/sesion/`.

Lo que usan las historias siguientes:

| Elemento | Qué hace |
|---|---|
| `presupuesto_principal(empresa)` (`core/servicios.py`) | Devuelve el "Presupuesto principal", o `None` si la empresa no lo tiene |
| `texto_ecuacion(recta)` (`core/servicios.py`) | Texto de la ecuación, igual en la web y en la API. Recibe la recta o la proyección guardada |
| `aviso_resumen(proyeccion, totales, falta_porcentaje)` (`core/servicios.py`) | Devuelve `(tipo, detalle)` del primer dato que falta, o `(None, None)`. La web y la API ponen cada una su texto, y una prueba comprueba que digan lo mismo |
| `proyeccion_o_404(empresa_id)` (`api/views.py`) | Devuelve la proyección vigente del presupuesto principal, o responde 404 con el motivo |
| `r2`, `confiabilidad` y `pendiente_recalculo` | Van fijos en `null` en `api/views.py`; HU-11 y HU-31 los completan ahí |
| `_BaseConsultaTests` (`api/tests.py`) | Prepara los Casos 1 y 2 ya proyectados y un usuario con token, para probar endpoints |

Decisiones al construir:
- La API solo lee lo guardado: no calcula ni recalcula. Los totales salen de las mismas funciones que usa la web.
- `mensaje` lleva solo el primer dato que falta, con el texto de la pantalla del resumen. La sección 7.2 no define dos casos: si solo falta el % de contado, dice "Falta registrar el porcentaje de contado."; si la proyección es anterior a los montos, pide proyectar otra vez.
- `lineas_sin_precio` sale de las líneas de la proyección (`precios_faltantes`), no de las líneas actuales de la empresa.
- `datos/` responde 200 aunque no haya proyección. Una línea sin dato en un periodo lleva `unidades` en `null`.
- La `participacion` de un producto es dentro de su categoría, y una categoría con productos no tiene fila ni subtotal. HU-22 debe tenerlo en cuenta.
- Los montos salen sin límite de dígitos: con el del modelo, un total muy grande respondería 500.
- En el 400 de `/api/sesion/`, el motivo va en el campo que falta, no en `detail`. HU-20 debe tenerlo en cuenta.
- La página de documentación abre sin token y carga Swagger UI de internet: sin conexión sale vacía.
- Tiempos de respuesta en local: percentil 95 de 135 ms como máximo (`docs/ESTADO.md`, sección 8).
- Sin modelos ni migraciones nuevas, y sin cambios en `calculos/`.

### Tareas comunes del Sprint 2

Responsable del cierre: Anthony. Siguen las mismas reglas que las del Sprint 1: no tienen ficha y su resultado se registra en `docs/ESTADO.md`. La numeración continúa desde TI-00.3.

| Tarea | Nombre | Tipo | Horas | Responsable | Fechas |
|---|---|---|---|---|---|
| TI-00.4 | Prueba completa en la web y en la API con los Casos 1, 2 y 3, y correcciones | Corrección | 2 | Heidy | 29/12 |
| TI-00.5 | Cierre del Sprint 2: tablero, documento, burndown, Sprint Review 2, Retrospectiva 2 y pull request de `entrega-sprint-2` a `main` | Otra | 3 | Anthony | 29/12 |

### 10.3 Sprint 3 (30/12/2026 al 07/01/2027)

Historias: HU-20, HU-21, HU-22, HU-24, HU-10, HU-28, HU-31, HU-11 e IT-02 (33 puntos). Especificación pendiente.

Para revisar en su Sprint Planning:

- Segunda tabla "Proyección con valores de referencia" (CP-23), para cumplir el CP-10 de la guía, con un campo en la web para registrar el valor de referencia, que hoy solo se escribe en el admin.
- HU-26, desbloqueo con huella, rostro o PIN del teléfono, hoy en la reserva.
- HU-25, falta de conexión, hoy en la reserva: la rúbrica final evalúa el manejo de errores de la app (CP-15 de la guía).
- Límite de intentos de inicio de sesión en la API, con el despliegue (IT-02).

### 10.4 Reserva

Historias: HU-16, HU-23, HU-25, HU-17, HU-26, HU-07, HU-27 y HU-32 (37 puntos). Especificación pendiente. HU-06 fue eliminada el 18/12/2026.

## 11. Inventario de lo construido

Lista de todo lo que ya está terminado y unido a `develop`. Antes de construir algo, revisar aquí si ya existe. Solo lo actualiza `/cerrar` (y Anthony).

| Componente | Tipo | Archivo | Historia | Fecha |
|---|---|---|---|---|
| Proyecto Django con las apps `config`, `core`, `calculos`, `web` y `api` | Estructura | `config/`, `manage.py` | IT-01 (TI-01.1) | 13/12/2026 |
| Conexión a PostgreSQL por variables de entorno | Configuración | `config/settings.py`, `.env.example` | IT-01 (TI-01.1) | 13/12/2026 |
| Dependencias del proyecto, incluidas `djangorestframework-simplejwt` y `drf-spectacular` | Configuración | `requirements.txt` | IT-01 (TI-01.1), HU-18 (TI-18.1) | 24/12/2026 |
| Guía de instalación local | Documentación | `README.md` | IT-01 (TI-01.1) | 13/12/2026 |
| Modelos del Sprint 1: `Empresa`, `Categoria`, `Producto`, `Presupuesto`, `PeriodoHistorico`, `VentaHistorica`, `PrecioLinea`, `ParticipacionManual`, `Proyeccion` y `DetalleProyeccion` (solo unidades y participación), con restricciones y validadores | Modelo | `core/models.py` | IT-01 (TI-01.2) | 20/12/2026 |
| Migración inicial de `core` | Migración | `core/migrations/0001_initial.py` | IT-01 (TI-01.2) | 20/12/2026 |
| Modelos del Sprint 1 en el admin de Django, y `DescuentoLinea` desde HU-01 | Admin | `core/admin.py` | IT-01 (TI-01.2), HU-01 (TI-01.4) | 20/12/2026; modificado el 24/12/2026 |
| Diagrama entidad-relación | Documentación | `docs/diagrama_er_predicont.jpg` | IT-01 (TI-01.2) | 20/12/2026 |
| Plantilla base (bloques `titulo` y `contenido`) | Plantilla | `web/templates/web/base.html` | IT-01 (TI-01.3) | 21/12/2026 |
| Menú de la web ("Empresas" habilitada por HU-02, "Categorías y productos" por HU-03, "Historial de ventas" por HU-04, "Precios" por HU-05, "Proyección" por HU-08 y "Participación" agregada por HU-12; "Contado y crédito" por HU-30; "Descuentos" por HU-29; "Resumen" por HU-15; desde HU-13, "Proyección" también se marca como activa en `proyeccion_unidades`; desde HU-01, las opciones de empresas solo para CONTADOR y SUPERADMIN, el rol debajo del nombre y la sección "Cuenta" con "Gerentes" y "Cambiar contraseña") | Plantilla | `web/templates/web/_menu.html` | IT-01 (TI-01.3), HU-02 (TI-02.1), HU-03 (TI-03.2), HU-04 (TI-04.1), HU-05 (TI-05.1), HU-08 (TI-08.3), HU-12 (TI-12.2), HU-13 (TI-13.2, F-A1), HU-30 (TI-30.1), HU-29 (TI-29.2), HU-01 (TI-01.5 y TI-01.6), HU-15 (TI-15.2) | 21/12/2026; modificado el 25/12/2026 |
| Estilos y script del menú; suma en vivo y avisos del formulario de participación, agregados por HU-13; desde HU-30, los avisos valen también para formularios de porcentajes sin suma | Estático | `web/static/web/css/estilos.css`, `web/static/web/js/principal.js` | IT-01 (TI-01.3), HU-13 (TI-13.2, F-A3), HU-30 (TI-30.1) | 21/12/2026; modificado el 24/12/2026 |
| Inicio de sesión, cierre de sesión e inicio (URL `login`, `logout`, `inicio`); desde HU-01 el inicio lleva a "Cambiar contraseña" si es temporal y muestra un aviso al gerente | Vista y plantilla | `web/urls.py`, `web/views.py`, `web/templates/web/login.html`, `web/templates/web/inicio.html` | IT-01 (TI-01.3), HU-01 (TI-01.5 y TI-01.6) | 21/12/2026; modificado el 24/12/2026 |
| Configuración de sesión (`LOGIN_URL`, `LOGIN_REDIRECT_URL`, `LOGOUT_REDIRECT_URL`) y rutas de la web | Configuración | `config/settings.py`, `config/urls.py` | IT-01 (TI-01.3) | 21/12/2026 |
| Crear empresa con su "Presupuesto principal" (`crear_empresa`); desde HU-01 recibe `usuario` y, si es CONTADOR, le asigna la empresa | Servicio | `core/servicios.py` | HU-02 (TI-02.1), HU-01 (TI-01.5) | 21/12/2026; modificado el 24/12/2026 |
| Saber si una empresa tiene historial o proyecciones (`empresa_tiene_datos`) | Servicio | `core/servicios.py` | HU-02 (TI-02.2) | 21/12/2026 |
| Formulario de empresa (`EmpresaForm`), con nombre sin repetir sin distinguir mayúsculas y tipo de periodo bloqueado con datos; desde HU-33, sugiere unidades de medida (`UNIDADES_SUGERIDAS`) | Formulario | `web/forms.py` | HU-02 (TI-02.1 y TI-02.2), HU-33 (TI-33.1) | 21/12/2026; modificado el 25/12/2026 |
| Pantallas de empresas: lista, registrar y editar (URL `empresa_lista`, `empresa_crear`, `empresa_editar`), con la lista de unidades sugeridas en el formulario desde HU-33 | Vista y plantilla | `web/views.py`, `web/urls.py`, `web/templates/web/empresas/lista.html`, `web/templates/web/empresas/formulario.html` | HU-02 (TI-02.1), HU-33 (TI-33.1) | 21/12/2026; modificado el 25/12/2026 |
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
| Precios de las líneas (`obtener_precios`, `guardar_precios`); desde HU-14, `guardar_precios` llama a `recalcular_presupuesto` | Servicio | `core/servicios.py` | HU-05 (TI-05.1), HU-14 (TI-14.2) | 21/12/2026; modificado el 24/12/2026 |
| Líneas sin precio, para bloquear el cálculo en dinero (`lineas_sin_precio`) | Servicio | `core/servicios.py` | HU-05 (TI-05.1) | 21/12/2026 |
| Formulario de precios (`PreciosForm`), con coma decimal, mayor que 0 y 2 decimales | Formulario | `web/forms.py` | HU-05 (TI-05.1) | 21/12/2026 |
| Pantallas de precios: elegir empresa y tabla de precios con aviso de faltantes (URL `precio_empresas`, `precio_lista`) | Vista y plantilla | `web/views.py`, `web/urls.py`, `web/templates/web/precios/empresas.html`, `web/templates/web/precios/lista.html` | HU-05 (TI-05.1) | 21/12/2026 |
| Validación del historial: X consecutiva desde 1 y n ≥ 5 (`MINIMO_PERIODOS`, `HistorialInvalido`, `validar_historial`) | Cálculo | `calculos/servicios.py` | HU-08 (TI-08.1) | 21/12/2026 |
| Serie total de la empresa (`serie_total`) | Cálculo | `calculos/servicios.py` | HU-08 (TI-08.1) | 21/12/2026 |
| Recta por mínimos cuadrados con X consecutiva (`Recta`, `calcular_recta`) | Cálculo | `calculos/servicios.py` | HU-08 (TI-08.1) | 21/12/2026 |
| Interpretación de la pendiente (`interpretar_recta`) | Cálculo | `calculos/servicios.py` | HU-08 (TI-08.1) | 21/12/2026 |
| Historial de un presupuesto por línea y periodo (`obtener_historial`) | Servicio | `core/servicios.py` | HU-08 (TI-08.3) | 21/12/2026 |
| Pantalla del procedimiento de la recta (URL `proyeccion`), con el enlace "Proyectar periodos" agregado por HU-09; desde HU-19, el texto de la ecuación sale de `texto_ecuacion` (`core`) | Vista y plantilla | `web/views.py`, `web/urls.py`, `web/templates/web/proyeccion/recta.html` | HU-08 (TI-08.3), HU-09 (TI-09.2), HU-19 (TI-19.1) | 21/12/2026; modificado el 25/12/2026 |
| Horizonte de la proyección y aviso de incertidumbre (`HORIZONTE_MINIMO`, `HORIZONTE_MAXIMO`, `HORIZONTE_POR_DEFECTO`, `HorizonteInvalido`, `AVISO_INCERTIDUMBRE`) | Cálculo | `calculos/servicios.py` | HU-09 (TI-09.1) | 21/12/2026 |
| Proyección de unidades de 1 a 12 periodos con `ROUND_HALF_UP` (`ValorProyectado`, `proyectar`) | Cálculo | `calculos/servicios.py` | HU-09 (TI-09.1) | 21/12/2026 |
| Validez y advertencias de una proyección con negativos (`proyeccion_valida`, `advertencias_proyeccion`) | Cálculo | `calculos/servicios.py` | HU-09 (TI-09.1) | 21/12/2026 |
| Guardado de la proyección vigente con la fila del total por periodo y, desde HU-13, las filas por línea (`guardar_proyeccion`) | Servicio | `core/servicios.py` | HU-09 (TI-09.1), HU-13 (TI-13.2) | 21/12/2026; modificado el 24/12/2026 |
| Formulario del horizonte (`HorizonteForm`, `MENSAJE_HORIZONTE`) | Formulario | `web/forms.py` | HU-09 (TI-09.2) | 21/12/2026 |
| Pantalla de proyección de unidades (URL `proyeccion_unidades`), con la sección "Distribución por línea" agregada por HU-13 y la sección "Ventas brutas" agregada por HU-14 | Vista y plantilla | `web/views.py`, `web/urls.py`, `web/templates/web/proyeccion/unidades.html` | HU-09 (TI-09.2), HU-13 (TI-13.2), HU-14 (TI-14.2) | 21/12/2026; modificado el 24/12/2026 |
| Participación calculada de un grupo (`ParticipacionInvalida`, `calcular_participacion`); desde HU-33, un grupo sin ventas queda en 0 y el remanente va a la última línea con ventas | Cálculo | `calculos/servicios.py` | HU-12 (TI-12.1), HU-33 (TI-33.2) | 21/12/2026; modificado el 26/12/2026 |
| Validación de la participación manual (`validar_participacion_manual`) | Cálculo | `calculos/servicios.py` | HU-12 (TI-12.1) | 21/12/2026 |
| Participación de un presupuesto, calculada o manual (`obtener_participacion`) | Servicio | `core/servicios.py` | HU-12 (TI-12.1) | 21/12/2026 |
| Guardado de la participación manual (`guardar_participacion_manual`), que desde HU-13 reparte otra vez la proyección vigente | Servicio | `core/servicios.py` | HU-12 (TI-12.1), HU-13 (TI-13.2) | 21/12/2026; modificado el 24/12/2026 |
| Formulario de participación manual (`ParticipacionForm`), con los campos agrupados en categorías y productos desde HU-13 (`grupo_categorias`, `grupos_productos`); desde HU-30, sus casillas salen de `_campo_porcentaje` | Formulario | `web/forms.py` | HU-12 (TI-12.2), HU-13 (TI-13.2, F-A3), HU-30 (TI-30.1) | 21/12/2026; modificado el 24/12/2026 |
| Pantalla de participación (URL `participacion`), con la barra del modo en uso y el formulario en tarjetas desde HU-13; desde HU-33, el procedimiento señala la línea que recibe el remanente y los grupos sin ventas | Vista y plantilla | `web/views.py`, `web/urls.py`, `web/templates/web/participacion/participacion.html` | HU-12 (TI-12.2), HU-13 (TI-13.2, F-A3), HU-33 (TI-33.2) | 21/12/2026; modificado el 26/12/2026 |
| Distribución de las unidades de un periodo en dos niveles, con remanente (`DistribucionInvalida`, `LineaReparto`, `distribuir`) | Cálculo | `calculos/servicios.py` | HU-13 (TI-13.1) | 24/12/2026 |
| Servicio único de recálculo de la proyección vigente (`recalcular_presupuesto`); TI-14.2, TI-29.2 y TI-30.1 le agregan sus montos (las ventas brutas, desde HU-14; los descuentos y ventas netas, desde HU-29; el contado y crédito, desde HU-30) | Servicio | `core/servicios.py` | HU-13 (TI-13.2), HU-14 (TI-14.2), HU-29 (TI-29.2), HU-30 (TI-30.1) | 24/12/2026 |
| Cambio entre participación calculada y manual, con recálculo (`cambiar_modo_participacion`) | Servicio | `core/servicios.py` | HU-13 (TI-13.2) | 24/12/2026 |
| Proyección vigente de un presupuesto (`proyeccion_vigente`) | Servicio | `core/servicios.py` | HU-13 (TI-13.2) | 24/12/2026 |
| Lectura del reparto por periodo y motivo si no lo hay (`obtener_distribucion`, `motivo_sin_reparto`) | Servicio | `core/servicios.py` | HU-13 (TI-13.2) | 24/12/2026 |
| Casilla de un porcentaje en el formulario de participación; desde HU-30, también en el de contado | Plantilla | `web/templates/web/participacion/_campo_porcentaje.html` | HU-13 (TI-13.2, F-A3), HU-30 (TI-30.1) | 24/12/2026 |
| Caso 3 en el script de casos de prueba | Datos de prueba | `fixtures/cargar_casos_prueba.py` | HU-13 (TI-13.2) | 24/12/2026 |
| Ventas brutas de un periodo, con bloqueo por falta de precio (`DOS_DECIMALES`, `PrecioFaltante`, `ventas_brutas`) | Cálculo | `calculos/servicios.py` | HU-14 (TI-14.1) | 24/12/2026 |
| Ventas brutas guardadas en `DetalleProyeccion` dentro del recálculo (`_calcular_ventas_brutas`, `_filas_por_linea_guardadas`) | Servicio | `core/servicios.py` | HU-14 (TI-14.2) | 24/12/2026 |
| Líneas de la proyección vigente sin precio (`precios_faltantes`) | Servicio | `core/servicios.py` | HU-14 (TI-14.2) | 24/12/2026 |
| Formato de montos y filas de las tablas de montos (`_monto`, `_filas_montos`, `_filas_ventas_brutas`, `_filas_por_linea_y_periodo`) | Vista | `web/views.py` | HU-14 (TI-14.2), HU-29 (TI-29.2) | 24/12/2026 |
| Descuentos y ventas netas de un periodo (`aplicar_descuentos`) | Cálculo | `calculos/servicios.py` | HU-29 (TI-29.1) | 24/12/2026 |
| Descuentos y ventas netas guardados dentro del recálculo (`_calcular_descuentos`) | Servicio | `core/servicios.py` | HU-29 (TI-29.2) | 24/12/2026 |
| Leer y guardar los descuentos por línea y periodo (`obtener_descuentos`, `guardar_descuentos`) | Servicio | `core/servicios.py` | HU-29 (TI-29.2) | 24/12/2026 |
| Formulario de descuentos por línea y periodo (`DescuentosForm`) | Formulario | `web/forms.py` | HU-29 (TI-29.2) | 24/12/2026 |
| Pantalla de descuentos y ventas netas (URL `descuentos`) | Vista y plantilla | `web/views.py`, `web/urls.py`, `web/templates/web/descuentos/descuentos.html` | HU-29 (TI-29.2) | 24/12/2026 |
| Descuentos de los Casos 1 y 2 en el script de casos de prueba | Datos de prueba | `fixtures/cargar_casos_prueba.py` | HU-29 (TI-29.2) | 24/12/2026 |
| Modelos del Sprint 2: `Rol`, `PerfilUsuario`, `UsuarioEmpresa`, `DescuentoLinea` y los montos de `DetalleProyeccion` (`ventas_brutas`, `descuento`, `ventas_netas`, `contado`, `credito`) | Modelo | `core/models.py` | HU-01 (TI-01.4) | 24/12/2026 |
| Migración del Sprint 2, con el perfil de los usuarios que ya existían | Migración | `core/migrations/0005_usuarios_descuentos_montos.py` | HU-01 (TI-01.4) | 24/12/2026 |
| Rol, empresas visibles y contraseña temporal de un usuario (`rol_usuario`, `empresas_visibles`, `tiene_clave_temporal`) | Servicio | `core/servicios.py` | HU-01 (TI-01.4) | 24/12/2026 |
| Buscar un usuario sin distinguir mayúsculas y asignar o quitar una empresa (`buscar_usuario`, `asignar_empresa`, `quitar_empresa`) | Servicio | `core/servicios.py` | HU-01 (TI-01.5 y TI-01.6) | 24/12/2026 |
| Agregar un gerente a una empresa del contador, con D-H7, y marca de contraseña temporal (`agregar_gerente`, `MENSAJE_NO_ES_GERENTE`, `MENSAJE_FALTA_CLAVE`, `marcar_clave_temporal`) | Servicio | `core/servicios.py` | HU-01 (TI-01.6) | 24/12/2026 |
| Admin de usuarios del superadministrador: rol, empresas, nombre sin repetir, permisos según el rol y contraseña temporal (`UsuarioAdmin`, `PerfilUsuarioInline`, `UsuarioEmpresaInline`, `MENSAJE_USUARIO_REPETIDO`) | Admin | `core/admin.py` | HU-01 (TI-01.5 y TI-01.6) | 24/12/2026 |
| Acceso a las pantallas de empresas por rol, empresa y contraseña temporal (`acceso_contador`, `MENSAJE_SOLO_CONTADOR`, `MENSAJE_SIN_ROL`, `MENSAJE_CLAVE_TEMPORAL`); todas las vistas de empresas filtran con `empresas_visibles` | Vista | `web/views.py` | HU-01 (TI-01.5 y TI-01.6) | 24/12/2026 |
| Página para cambiar la propia contraseña (URL `cambiar_clave`, `CambiarClaveView`) | Vista y plantilla | `web/views.py`, `web/urls.py`, `web/templates/web/cambiar_clave.html` | HU-01 (TI-01.6) | 24/12/2026 |
| Formulario para agregar un gerente (`GerenteForm`, `MENSAJE_CLAVES_DISTINTAS`) | Formulario | `web/forms.py` | HU-01 (TI-01.6) | 24/12/2026 |
| Pantallas de gerentes del contador: lista, agregar y quitar acceso (URL `gerente_lista`, `gerente_crear`, `gerente_quitar_empresa`) | Vista y plantilla | `web/views.py`, `web/urls.py`, `web/templates/web/gerentes/lista.html`, `web/templates/web/gerentes/nuevo.html` | HU-01 (TI-01.6) | 24/12/2026 |
| Usuarios de prueba por rol en el script de casos de prueba | Datos de prueba | `fixtures/cargar_casos_prueba.py` | HU-01 (TI-01.5) | 24/12/2026 |
| Contado y crédito de un periodo (`contado_credito`) | Cálculo | `calculos/servicios.py` | HU-30 (TI-30.1) | 24/12/2026 |
| Guardar o quitar el porcentaje de contado (`guardar_porcentaje_contado`) | Servicio | `core/servicios.py` | HU-30 (TI-30.1) | 24/12/2026 |
| Contado y crédito guardados dentro del recálculo (`_calcular_contado_credito`) | Servicio | `core/servicios.py` | HU-30 (TI-30.1) | 24/12/2026 |
| Formulario del porcentaje de contado (`ContadoForm`) y casilla de porcentaje común a los formularios (`_campo_porcentaje`) | Formulario | `web/forms.py` | HU-30 (TI-30.1) | 24/12/2026 |
| Pantalla de contado y crédito (URL `contado_credito`), con su tabla por periodo (`_tabla_contado`, `_monto_o_vacio`) | Vista y plantilla | `web/views.py`, `web/urls.py`, `web/templates/web/contado/contado_credito.html` | HU-30 (TI-30.1) | 24/12/2026 |
| Autenticación por token (`REST_FRAMEWORK`, `SIMPLE_JWT`) y rutas de la API bajo `api/` | Configuración | `config/settings.py`, `config/urls.py`, `api/urls.py` | HU-18 (TI-18.1) | 24/12/2026 |
| Iniciar y renovar sesión (`POST /api/sesion/` y `/api/sesion/renovar/`) | Endpoint | `api/views.py` | HU-18 (TI-18.1) | 24/12/2026 |
| Sin tokens con contraseña temporal (`IniciarSesionSerializer`) | Serializador | `api/serializers.py` | HU-18 (TI-18.2) | 24/12/2026 |
| Permiso por empresa (`AccesoEmpresa`): 404 si no existe, 403 si no está asignada | Permiso | `api/permisos.py` | HU-18 (TI-18.2) | 24/12/2026 |
| Controles de cuadre e indicadores del presupuesto (`MONTOS_PERIODO`, `controles_cuadre`, `indicadores`) | Cálculo | `calculos/servicios.py` | HU-15 (TI-15.1) | 25/12/2026 |
| Resumen de una proyección guardada, para la web y la API (`resumen_presupuesto`) | Servicio | `core/servicios.py` | HU-15 (TI-15.2) | 25/12/2026 |
| Pantalla del resumen del presupuesto (URL `resumen`), con su aviso de lo que falta y sus valores con unidad (`_con_unidad`); desde HU-19, el aviso y la ecuación salen de `aviso_resumen` y `texto_ecuacion` (`core`) | Vista y plantilla | `web/views.py`, `web/urls.py`, `web/templates/web/resumen/resumen.html` | HU-15 (TI-15.2), HU-19 (TI-19.1 y TI-19.2) | 25/12/2026 |
| "Presupuesto principal" de una empresa, para la web y la API (`PRESUPUESTO_PRINCIPAL`, `presupuesto_principal`) | Servicio | `core/servicios.py` | HU-19 (TI-19.1) | 25/12/2026 |
| Texto de la ecuación y valores con 4 decimales, para la web y la API (`texto_ecuacion`, `cuatro_decimales`) | Servicio | `core/servicios.py` | HU-19 (TI-19.1) | 25/12/2026 |
| Primer dato que falta en el resumen, para la web y la API (`aviso_resumen`) | Servicio | `core/servicios.py` | HU-15 (TI-15.2), HU-19 (TI-19.2) | 25/12/2026 |
| Empresas del usuario, con `tiene_proyeccion` (`GET /api/empresas/`, `ListaEmpresas`) | Endpoint | `api/views.py`, `api/serializers.py`, `api/urls.py` | HU-19 (TI-19.1) | 25/12/2026 |
| Categorías, productos, precios e historial de una empresa (`GET /api/empresas/<id>/datos/`, `DatosEmpresa`) | Endpoint | `api/views.py`, `api/serializers.py`, `api/urls.py` | HU-19 (TI-19.1) | 25/12/2026 |
| Sumatorias, coeficientes, ecuación y unidades de la proyección vigente (`GET /api/empresas/<id>/proyeccion/`, `ProyeccionEmpresa`), con 404 si no hay (`proyeccion_o_404`) | Endpoint | `api/views.py`, `api/serializers.py`, `api/urls.py` | HU-19 (TI-19.1) | 25/12/2026 |
| Unidades y montos por línea y periodo (`GET /api/empresas/<id>/presupuesto/`, `PresupuestoEmpresa`), con el mensaje de lo que falta (`_lo_que_falta`, `MENSAJES_AVISO`) | Endpoint | `api/views.py`, `api/serializers.py`, `api/urls.py` | HU-19 (TI-19.2) | 25/12/2026 |
| Totales, indicadores y controles de cuadre (`GET /api/empresas/<id>/resumen/`, `ResumenEmpresa`), con el mismo mensaje de lo que falta | Endpoint | `api/views.py`, `api/serializers.py`, `api/urls.py` | HU-19 (TI-19.2) | 25/12/2026 |
| Página de documentación de la API (`/api/docs/`, URL `api_docs` y `api_esquema`, `SPECTACULAR_SETTINGS`) | Documentación | `config/settings.py`, `api/urls.py` | HU-19 (TI-19.3) | 25/12/2026 |
| Respuesta de `/api/sesion/` en la página de documentación (`IniciarSesionDocumentacion`) | Documentación | `api/serializers.py` | HU-19 (TI-19.3, F-A4) | 25/12/2026 |
| Última línea con ventas de un grupo, la que recibe el remanente (`ultima_con_ventas`) | Cálculo | `calculos/servicios.py` | HU-33 (TI-33.2) | 26/12/2026 |
| Empresas de CP-15, CP-16 y CP-17 en el script de casos de prueba | Datos de prueba | `fixtures/cargar_casos_prueba.py` | HU-33 (TI-33.2) | 26/12/2026 |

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
| 22/12/2026 | Sprint 2 con 40 puntos: se agrega HU-33, ajustes de la Sprint Review 1 (3 puntos). Reparto: Anthony HU-13, HU-30 y HU-19; Heidy HU-01, HU-33 y HU-15; Rosa HU-18, HU-14 y HU-29 | Equipo, Sprint Planning 2 |
| 22/12/2026 | Calendario del Sprint 2: TI-19.1 y TI-19.3 pasan a Rosa y TI-00.4 a Heidy; y se agrega TI-01.6 para Heidy; 63 horas en total | Equipo, Sprint Planning 2 |
| 22/12/2026 | En modo calculado, el remanente va a la última línea con ventas; las líneas sin ventas reciben 0 | Equipo; se informa al PO en la Sprint Review 2, porque ajusta su respuesta sobre el remanente |
| 22/12/2026 | Al guardar un precio, un descuento, el % de contado o la participación, los montos se recalculan solos; si falta un precio, quedan vacíos | Equipo |
| 22/12/2026 | El contador ve solo sus empresas y la que crea se le asigna sola; el superadministrador ve todas; el gerente consulta desde la app | Equipo |
| 22/12/2026 | La API usa `simplejwt` y `drf-spectacular`; los datos que no se pueden calcular van en `null` | Equipo |
| 22/12/2026 | El Caso 2 de la guía entra como Caso 3 del grupo | Equipo |
| 22/12/2026 | El contador crea gerentes y los asigna solo a sus empresas; un gerente puede tener varias; solo el superadministrador cambia la contraseña de otros o desactiva usuarios | Equipo |
| 22/12/2026 | La sesión de la app dura 30 días sin usarla | Equipo |
| 22/12/2026 | El CP-10 de la guía se cumple en el Sprint 3 con una segunda tabla de valores de referencia; el oficial sigue siendo el calculado | Equipo |
| 22/12/2026 | Si falta un dato, se bloquea solo lo que depende de él y se avisa cuál es | Equipo |
| 23/12/2026 | La contraseña que pone otra persona es temporal, y el usuario debe cambiarla en la web antes de usar el sistema | Equipo |
| 24/12/2026 | Si el remanente sale negativo al proyectar, se guarda solo el total de cada periodo, sin reparto ni montos y con un aviso; al guardar porcentajes o cambiar de modo, no se guarda nada | Equipo (D-A4); se informa al PO en la Sprint Review 2 |
| 24/12/2026 | La última línea con ventas se determina por las unidades del historial. Los botones de modo de participación también recalculan | Equipo (D-A4) |
| 24/12/2026 | Si al pulsar "usar calculada" o "usar manual" no se puede repartir por cualquier motivo (falta un % o no hay ventas) y hay una proyección vigente, el modo no cambia, se conserva el reparto anterior y se muestra el motivo | Equipo, plan de HU-13 |
| 24/12/2026 | En modo manual, el remanente va a la última línea con porcentaje mayor que 0; las líneas con 0 % reciben 0. Cambia el CP-10 | Equipo; se informa al PO en la Sprint Review 2, porque ajusta su respuesta sobre el remanente |
