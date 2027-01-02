# Predicont: plan maestro del sistema

Grupo 3, Computación Móvil y Presupuestos, ESPOCH Sede Morona Santiago. Versión 3, 26/12/2026: agrega el Sprint 3, las pantallas de la app y el despliegue.

## 0. Cómo usar este plan

Este documento es la especificación de Predicont: dice qué se construye, con qué reglas y cómo se comprueba. Lo edita solo Anthony (Scrum Master). La única excepción es la skill `/cerrar`, que al cerrar una historia escribe en su subsección "Implementado" y en la sección 11, "Inventario de lo construido". Cualquier cambio a este archivo necesita la aprobación de Anthony en el pull request.

El avance diario, las dudas y las faltas no van aquí sino en `docs/ESTADO.md`. Lo que hizo cada persona en cada historia va en su ficha, en `docs/historias/`.

La fuente para el docente es el Word del entregable. Si cambia algo de la especificación, se actualizan los dos en la misma fecha.

Parte pendiente de este plan: las historias de la reserva (10.4).

## 1. Resumen del proyecto

Predicont es un sistema para la carrera de Contabilidad y Auditoría que elabora el presupuesto de ventas de cualquier empresa a partir de su historial. Es un proyecto multidisciplinario: el Grupo 3 desarrolla el software y la asignatura de Presupuestos aporta el método y valida los resultados.

El contador registra en la web la empresa, sus categorías y productos, el historial de unidades vendidas, los precios y los datos del presupuesto. El sistema proyecta las unidades por mínimos cuadrados con el total de la empresa, las reparte por participación entre categorías y productos, y calcula ventas brutas, descuentos, ventas netas, ventas al contado y a crédito, con alertas de disponibilidad. El gerente consulta los resultados desde una app Android que consume la API y no modifica nada.

El Excel de Calzados Andinos es el caso de referencia, no el límite: el sistema debe servir para cualquier empresa que registre sus ventas en unidades.

Roles del proyecto: el Product Owner es el Ing. Guido Logroño (Presupuestos); el coach y evaluador es el Ing. Paúl Machado (Computación Móvil); Anthony Martínez es Scrum Master y desarrollador (cálculo, integración y despliegue); Heidy Bacacela desarrolla la web y la base de datos; Rosa Chimbolema desarrolla la API y la app. "Responsable" de una historia significa quien coordina y responde por ella, no quien la hace sola.

Roles del sistema: el superadministrador tiene acceso total: ve todas las empresas, crea usuarios de cualquier rol y asigna qué empresas ve cada uno; el contador crea empresas (la que crea se le asigna sola), crea gerentes y los asigna a sus empresas, registra datos, calcula y revisa en la web, y ve solo las que tiene asignadas; el gerente puede tener varias empresas y solo las consulta desde la app. Si su contraseña es temporal, crea la suya en la misma app (HU-35); en la web solo puede cambiar su contraseña.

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
├── build.sh          construcción en Render (IT-02)
├── manage.py
└── requirements.txt
```

Flujo de datos: el contador ingresa los datos en `web`, que los guarda con los modelos de `core`; al calcular, `web` lee los datos, llama a las funciones de `calculos` y guarda el resultado; `api` entrega esos resultados ya calculados; la app solo muestra lo que entrega la API; las pocas cuentas que hace son para mostrar (sección 8.2).

## 3. Reglas del equipo

### 3.1 Ramas y pull requests

Las ramas son `main` (versión estable), `develop` (integración) y una por integrante: `anthony`, `heidy` y `rosa`. Nadie sube directo a `main` ni a `develop`: todo entra a `develop` por pull request. Cada pull request lo aprueba una integrante distinta de la autora; nadie aprueba su propio código. Los que tocan `calculos/`, `docs/PLAN.md` o `CLAUDE.md` los aprueba Anthony; si el autor es Anthony, aprueba Heidy o Rosa, y él los une como administrador. El pull request con la ficha y el plan general de una historia lo aprueba una integrante que tenga tareas en esa historia.

Antes de empezar una tarea, cada uno actualiza su rama con `develop`, porque por ahí llegan las fichas y los planes aprobados.

`main` guarda la versión estable, que es la que publica Render. Solo llega ahí una entrega, por pull request y cuando Anthony lo decide; la aceptación del Product Owner se registra en la Sprint Review, y si pide cambios se corrigen en `develop` y se hace otra entrega. La entrega sale de una rama `entrega-sprint-n` creada desde `develop`, en la que se quitan los archivos internos de desarrollo (`.claude/`, `CLAUDE.md`, `docs/PLAN.md`, `docs/ESTADO.md` y `docs/historias/`). Nunca se une `main` ni una rama de entrega hacia `develop`, porque se borrarían esos archivos.

### 3.2 Commits

Cada integrante hace commit de su propio trabajo desde su propia cuenta, porque la nota individual cuenta los commits de cada uno. Ninguna IA hace commit ni push. Formato del mensaje: `TI-08.1: servicio de minimos cuadrados con X consecutiva`. Para documentos de una historia: `HU-08: especificacion y plan` o `HU-08: cierre de la historia y actualizacion del PLAN`. Los commits son pequeños y de una sola tarea.

### 3.3 Código Python y Django

Todo lo propio va en español y sin tildes ni ñ: modelos, campos, funciones, variables, URLs, endpoints y nombres de archivos (`Empresa`, `calcular_recta`, `anio`, `categoria`). Lo que viene del framework queda en inglés (`models.Model`, `id`). Los textos que ve el usuario sí llevan tildes.

El cálculo va solo en `calculos`, en funciones puras que reciben números y devuelven resultados, sin consultar la base de datos; la web y la API las llaman, nunca las copian. Dinero, coeficientes y porcentajes usan `Decimal`, nunca `float`, y el redondeo es `ROUND_HALF_UP` (aritmético, igual que Excel).

El sistema sirve para cualquier empresa: ningún dato del Excel ni de los casos de prueba aparece en el código fuera de las pruebas y de `fixtures/`.

### 3.4 Código Android

Kotlin, arquitectura MVVM (pantallas, ViewModel, repositorio y fuente de datos remota), Retrofit para consumir la API, pantallas en XML con ViewBinding y fragments, Android 8.0 (API 26) como mínimo. Android Studio abre solo la carpeta `android/`. El proyecto se crea con File > New > New Project dentro de `predicont/android`, sin activar la opción de crear un repositorio Git, porque el repositorio ya existe. La clave de firma del APK (`*.jks`) nunca se sube.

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

La estructura de la sección 2 no se cambia: no se renombran, mueven ni borran las carpetas y apps existentes (`config`, `core`, `calculos`, `web`, `api`), ni se crean apps nuevas de Django sin aprobación de Anthony. Sí se agregan las carpetas previstas (`docs/`, `fixtures/`, `android/`, `.claude/`, `.github/`) y, dentro de cada app, lo normal de Django: `templates/`, `static/`, `tests/`, `urls.py`, `forms.py`, `serializers.py`. También está previsto `build.sh` en la raíz, para Render (IT-02). Si una historia necesita algo distinto, se anota como duda para Anthony.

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
| `Disponibilidad` | `presupuesto`, `numero_periodo` (X proyectado), `unidades` (entero ≥ 0) | Opcional; se compara con el total proyectado del periodo. Sin fila no se compara; 0 es un dato |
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
| 4 | Ecuación | Y = a + b·X. Interpretación: "cada periodo se venden en promedio b unidades más (o menos si b es negativa)". Un valor de referencia (por ejemplo a = 766) se muestra aparte y no reemplaza al calculado; su proyección se ve en una segunda tabla | `calcular_recta` | HU-08, HU-34 |
| 5 | Confiabilidad | R² = 1 − Σ(Y − Ŷ)² / Σ(Y − Ȳ)². Alta si R² ≥ 0,90; Media de 0,70 a menos de 0,90; Baja si es menor a 0,70, con advertencia. Se clasifica con el valor sin redondear. Si todas las ventas son iguales, b = 0 y R² "no aplica" con aviso | `valores_tendencia` (Ŷ), `calcular_r2`, `clasificar_confiabilidad` | HU-11 |
| 6 | Proyección | Para X = n+1 … n+h (h de 1 a 12, 3 por defecto): redondeo(a + b·X). 0 es válido. Un valor negativo muestra advertencia, no se reemplaza por 0 y la proyección no se guarda como válida. Cada periodo sigue el nombre que usa la empresa (ver "Nombre de los periodos proyectados") | `proyectar`, `etiquetas_siguientes` | HU-09, HU-11 (TI-11.3) |
| 7 | Participación | Manual (categorías suman 100 % y los productos de cada categoría también) o calculada: unidades totales de la línea ÷ unidades totales del grupo (categorías sobre la empresa; productos sobre su categoría). Se redondea a 4 decimales; la última línea del grupo recibe 1 menos la suma de las demás. En modo calculado, "última línea" es la última con ventas mayores que 0, y las líneas sin ventas quedan en 0. Un grupo sin ventas queda en 0 % sin error | `calcular_participacion`, `validar_participacion_manual` | HU-12 |
| 8 | Distribución | Primero por categorías y luego por productos. Todas las líneas excepto la última: redondeo(unidades × participación); la última recibe el remanente. En modo calculado, "última línea" es la última con ventas mayores que 0, y las líneas sin ventas reciben 0 unidades; en modo manual es la última con porcentaje mayor que 0, y las líneas con 0 % reciben 0 unidades. Si el remanente es negativo, se rechaza y se piden porcentajes corregidos. Si toda la empresa está sin ventas, se informa que no se puede distribuir | `distribuir` | HU-13 |
| 9 | Ventas brutas | Unidades de la línea × precio de la línea | `ventas_brutas` | HU-14 |
| 10 | Descuentos y netas | Descuento = redondeo(ventas brutas de la línea × % de la línea en ese periodo, 2 decimales); ventas netas = brutas − descuentos | `aplicar_descuentos` | HU-29 |
| 11 | Contado y crédito | Contado del periodo = redondeo(ventas netas del periodo × % de contado, 2 decimales); crédito = ventas netas − contado | `contado_credito` | HU-30 |
| 12 | Disponibilidad | Si las unidades proyectadas del periodo superan la disponibilidad, alerta con la diferencia; no se modifica la proyección | `comparar_disponibilidad` | HU-28 |
| 13 | Cuadre e indicadores | Suma de líneas = total; brutas − descuentos = netas; contado + crédito = netas. Precio promedio = ventas brutas ÷ unidades; crecimiento de las ventas netas entre el primer y el último periodo; línea líder = mayores ventas brutas; % de descuento = descuentos ÷ ventas brutas | `controles_cuadre`, `indicadores` | HU-15 |

Nombre de los periodos proyectados: continúan la secuencia que escribió la empresa en su historial, sin suponer ningún nombre:

| Últimos dos del historial | Los que siguen |
|---|---|
| T5, T6 | T7, T8 |
| Periodo 4, Periodo 5 | Periodo 6, Periodo 7 |
| Abril, Mayo | Junio, Julio |
| Noviembre 2026, Diciembre 2026 | Enero 2027, Febrero 2027 |
| Dos nombres que no siguen un orden | "Periodo" y su número, por ejemplo Periodo 6 |

Se reconocen los nombres con un solo número, al final, los meses, completos o con tres letras, solos o con un año de cuatro cifras, y los trimestres con su año: "T", "Q" o "Trimestre", un número del 1 al 4 y un año de cuatro cifras (después de "T4 2025", "T1 2026"). Se conservan los ceros (T06, T07) y las mayúsculas (MAYO, JUNIO). Con otro número además del final ("2026-12", "Semana 52 2025"), con otra forma ("Nov-26") o con más de 60 caracteres, queda "Periodo" y su número. Solo se continúa si el último nombre es de verdad el que sigue al penúltimo. El nombre se guarda al proyectar: una proyección anterior conserva los suyos hasta proyectar otra vez.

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
| Al guardar porcentajes manuales, o al pulsar "Calculados" o "Manuales" | No se guarda ningún cambio, el modo sigue igual y se muestra el motivo |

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
| CP-23 | Proyección con valores de referencia | Caso 1 con a = 766 y b = 80; h = 3 | Segunda tabla, aparte: 1 246, 1 326 y 1 406; total 3 978. La proyección oficial y el presupuesto siguen con a = 760 | HU-34 |
| CP-24 | Usuario desactivado o con contraseña cambiada | Se usa un token emitido antes, directamente y después de renovarlo | 401 al consultar en los dos casos | HU-18 |
| CP-25 | Gerente con varias empresas | Dos contadores asignan una empresa cada uno al mismo gerente | El gerente ve las dos; cada contador ve y quita solo la suya | HU-01 |
| CP-26 | Contraseña temporal | Un contador crea un gerente y este intenta entrar a la app; luego cambia su contraseña, en la app o en la web | Primero 403, sin tokens; después entra con la nueva, y la temporal ya no sirve | HU-01, HU-18, HU-35 |
| CP-27 | Aviso de recálculo | Caso 1: después de proyectar, las ventas de mayo pasan de 1 170 a 1 200 | Queda pendiente de recalcular y se siguen viendo 1 240, 1 320 y 1 400; al proyectar otra vez, b = 86, a = 748 y 1 264, 1 350 y 1 436 (total 4 050), sin aviso | HU-31 |
| CP-28 | App sin conexión | Se abre el resumen del Caso 1 con conexión y después en modo avión | Aviso, botón de reintentar y el último resumen consultado con su fecha y hora; la app no se cierra | HU-25 |
| CP-29 | Límite de intentos | Seis inicios de sesión seguidos en la API con el mismo usuario y contraseña incorrecta | Los cinco primeros responden 401 y el sexto, 429; al pasar un minuto se puede volver a intentar | IT-02 |
| CP-30 | Crear la contraseña en la app | Gerente con contraseña temporal; prueba con una nueva de 5 caracteres, con la misma temporal y con una válida; al final, otra vez con la temporal | Las dos primeras, 400 con el motivo; la válida, 200 con los tokens, y la app abre "Mis empresas"; la temporal, 401 | HU-35 |
| CP-31 | Tendencia de cada periodo vendido | Casos 1 y 2 | Caso 1: 840, 920, 1 000, 1 080 y 1 160; el que más se aleja es el tercero (980, 20 menos). Caso 2: 210, 224, 238, 253, 267 y 282; el tercero (228, 10 menos) | HU-11, HU-24 |
| CP-32 | Parte de cada categoría y producto en la app | Casos 1 y 2, total de los periodos proyectados | Caso 1: 45, 35 y 20 % de las unidades; 44, 41 y 15 % del dinero. Caso 2: Bebidas 60 % y Snacks 40 % de las unidades; 44 y 56 % del dinero; Jugo 40 % y 33 %; Agua 20 % y 11 % | HU-23 |
| CP-33 | "Ver cómo se calculó" de Gráficos | Casos 1 y 2, octavo periodo | Caso 1: 760 + 80 × 8 = 1 400; Damas, 45 % de 1 400 = 630. Caso 2: 195,4667 + 14,3429 × 8 = 310,21, que se redondea a 310; Bebidas, 186 de 310; Jugo, 66,55 % de 186 = 124 | HU-23 |
| CP-34 | Ventas registradas después de proyectar, en la app | Caso 1: después de proyectar, se registra el sexto periodo con 1 250 | El sexto periodo sale una sola vez, por vender y con 1 240, y Resumen avisa que falta recalcular; al proyectar otra vez, sale como vendido con 1 250 | HU-22, HU-23 |
| CP-35 | Nombre de los periodos proyectados | Historiales que terminan en: Abril y Mayo; T5 y T6; Periodo 4 y Periodo 5; Noviembre 2026 y Diciembre 2026; T3 2025 y T4 2025; Feria y Rebajas (n = 5) | Junio, Julio y Agosto; T7 y T8; Periodo 6; Enero 2027; T1 2026; Periodo 6 | HU-11 (TI-11.3), F-A25 |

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
| CP-10 (coeficientes manuales) | CP-23 (HU-34), en el Sprint 3 |
| CP-11 | CP-08 |
| CP-12 | CP-04 |
| CP-13 | CP-21 |
| CP-14 | CP-22 |
| CP-15 (app sin conexión) | CP-28 (HU-25), en el Sprint 3 |

## 7. API REST

### 7.1 Reglas generales

La API es solo de consulta: la app no modifica los datos de las empresas. La única excepción es la contraseña temporal, que el propio usuario cambia por la suya (HU-35). Todas las direcciones piden token, salvo iniciar sesión, renovarla, crear la contraseña y ver la documentación. La API no calcula: entrega lo que guardó la web, del "Presupuesto principal" y su proyección vigente. Solo `tendencia` se obtiene al consultar, con la recta guardada y la misma función de `calculos` que usa la web.

El token se maneja con `djangorestframework-simplejwt` y la documentación con `drf-spectacular`. El token de acceso dura 30 minutos y el de renovación 30 días; al renovar se entrega también un token de renovación nuevo, así la sesión solo se cierra tras 30 días sin usar la app. La API acepta solo autenticación por token, no la sesión de la web, para que una petición sin token responda 401 y no 403.

Configuración obligatoria de `simplejwt`: `ROTATE_REFRESH_TOKENS` y `CHECK_REVOKE_TOKEN` activados. Sin el segundo, cambiar la contraseña no cierra las sesiones abiertas y un celular perdido seguiría entrando hasta 30 días. Desactivar al usuario también las cierra. Si se cambió la contraseña, renovar todavía puede responder 200, pero el token que entrega ya no sirve: la consulta siguiente responde 401. Por eso la app, si recibe 401 justo después de renovar, vuelve a la pantalla de inicio de sesión. Se comprueba con CP-24.

Puede consultar la API cualquier usuario activo, de cualquier rol, y ve las mismas empresas que le corresponden en la sección 1. La asignación se lee de la base de datos en cada petición, no del token: si a un gerente se le quita una empresa, deja de verla en ese momento.

| Método | Dirección | Entrega | Tarea |
|---|---|---|---|
| POST | `/api/sesion/` | Token de acceso y de renovación | TI-18.1 |
| POST | `/api/sesion/renovar/` | Tokens nuevos | TI-18.1 |
| POST | `/api/sesion/clave/` | Cambia la contraseña temporal y entrega los tokens | TI-35.1 |
| GET | `/api/empresas/` | Empresas asignadas al usuario | TI-19.1 |
| GET | `/api/empresas/<id>/datos/` | Categorías, productos, precios e historial | TI-19.1 |
| GET | `/api/empresas/<id>/proyeccion/` | Sumatorias, a, b, ecuación, unidades proyectadas y lo que marca la tendencia en cada periodo vendido | TI-19.1; TI-11.2 agrega `tendencia` |
| GET | `/api/empresas/<id>/presupuesto/` | Unidades y montos por línea y periodo | TI-19.2 |
| GET | `/api/empresas/<id>/resumen/` | Totales, indicadores y controles de cuadre | TI-19.2 |
| GET | `/api/docs/` | Documentación navegable | TI-19.3 |

Formato: los montos, precios, porcentajes, participaciones, coeficientes y sumatorias van como texto con punto decimal, para no perder decimales; las unidades, como número entero; las fechas, en ISO 8601. Un dato que todavía no se puede calcular va en `null`, nunca en 0. `r2` lleva 6 decimales y `confiabilidad` es `ALTA`, `MEDIA`, `BAJA` o `NO_APLICA`; con `NO_APLICA`, `r2` va en `null`. Los dos van en `null` si la proyección se guardó antes de HU-11. `pendiente_recalculo` es `true` si el historial cambió después de proyectar, y `false` si no (HU-31).

`fecha_calculo` es la fecha de la proyección; no cambia al recalcular el dinero.

| Código | Cuándo |
|---|---|
| 200 | Respuesta correcta |
| 400 | Faltan el usuario o la contraseña, o la contraseña nueva no cumple las reglas (HU-35) |
| 401 | Credenciales incorrectas, sin token o con token vencido |
| 403 | La empresa existe, pero no está asignada al usuario; o, al iniciar sesión, el usuario todavía tiene una contraseña temporal |
| 404 | La empresa no existe, o se pide su proyección, presupuesto o resumen y todavía no tiene una proyección guardada |
| 429 | Más de 5 intentos de inicio de sesión, o de crear la contraseña, en un minuto con el mismo usuario y desde la misma dirección (IT-02) |

Los errores llevan el motivo en `detail`, como en Django REST Framework. En el 400 de `/api/sesion/`, el motivo va en el campo que falta.

### 7.2 Respuestas

Los ejemplos usan el Caso 1. Los `id` son de muestra.

`POST /api/sesion/` recibe `username` y `password`, y devuelve `access` y `refresh`. `POST /api/sesion/renovar/` recibe `refresh` y devuelve `access` y `refresh`. Son los nombres de la librería. Si el usuario tiene una contraseña temporal, iniciar sesión responde 403, sin tokens, con el motivo "Cambia tu contraseña en la web antes de usar la app.". Esta comprobación va en TI-18.2, porque usa el campo que crea TI-01.4. TI-35.1 cambia ese motivo por "Tu contraseña es temporal: crea la tuya para entrar.".

`POST /api/sesion/clave/` recibe `username`, `password` (la temporal) y `nueva`, y devuelve `access` y `refresh`, como al iniciar sesión. Si la nueva no cumple las reglas, responde 400 con los motivos en `nueva`; si la temporal es incorrecta, 401. Solo sirve para una contraseña temporal: si ya no lo es, responde 403.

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
  "r2": "0.990712",
  "confiabilidad": "ALTA",
  "pendiente_recalculo": false,
  "horizonte": 3,
  "periodos": [
    {"numero": 6, "etiqueta": "Junio", "unidades": 1240},
    {"numero": 7, "etiqueta": "Julio", "unidades": 1320},
    {"numero": 8, "etiqueta": "Agosto", "unidades": 1400}
  ],
  "total_unidades": 3960,
  "tendencia": [
    {"numero": 1, "etiqueta": "Enero", "unidades": 850, "tendencia": 840}
  ]
}
```

`tendencia` trae una fila por cada periodo vendido que entró en el cálculo (los `n` primeros): lo que se vendió y lo que marca la recta, a + b·X, redondeado a entero (CP-31). No se guarda: sale de `valores_tendencia` con la a, la b y la n de la proyección vigente. Las unidades son las del historial de hoy; si un periodo se eliminó después de proyectar, no aparece.

`GET /api/empresas/1/presupuesto/`. Cada periodo trae una fila por línea y su total. El contado y el crédito se calculan sobre el total del periodo, por eso no van en las líneas.

```json
{
  "empresa_id": 1,
  "fecha_calculo": "2026-12-29T15:00:00-05:00",
  "pendiente_recalculo": false,
  "porcentaje_contado": "60.00",
  "lineas_sin_precio": [],
  "mensaje": null,
  "periodos": [
    {
      "numero": 6,
      "etiqueta": "Junio",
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
  "r2": "0.990712",
  "confiabilidad": "ALTA",
  "pendiente_recalculo": false,
  "lineas_sin_precio": [],
  "mensaje": null,
  "periodos": [
    {"numero": 6, "etiqueta": "Junio", "unidades": 1240, "ventas_brutas": "47678.00", "descuento": "0.00", "ventas_netas": "47678.00", "contado": "28606.80", "credito": "19071.20"}
  ],
  "totales": {"unidades": 3960, "ventas_brutas": "152262.00", "descuento": "2245.80", "ventas_netas": "150016.20", "contado": "90009.72", "credito": "60006.48"},
  "indicadores": {"precio_promedio": "38.45", "crecimiento_ventas_netas": "10.56", "porcentaje_descuento": "1.47", "categoria_lider": "Damas"},
  "cuadre": {"unidades": true, "descuentos": true, "contado_credito": true}
}
```

`crecimiento_ventas_netas` y `porcentaje_descuento` son porcentajes con 2 decimales. Los controles de cuadre van en `null` si no hay montos, y los indicadores, en los casos sin división de la sección 5.

## 8. Pantallas de la app

Maquetas aprobadas el 26/12/2026 y navegables en [Maquetas de Predicont Móvil](https://claude.ai/artifact/8m6ketrjRvw7wqGQR5BE9U): se abren con "Play" desde el inicio de sesión. Muestran el Caso 1 (mensual, sin productos) y el Caso 2 (trimestral, con productos). Si una maqueta y este plan dicen cosas distintas, vale el plan. Sus cifras son de los casos de prueba y no van en el código.

### 8.1 Qué muestra cada pantalla

| Pantalla | Contenido | Datos | Historia |
|---|---|---|---|
| Inicio de sesión | Cuatro láminas que pasan solas (cuánto vas a vender, qué deja más dinero, mes a mes y qué tan segura es la proyección); abajo, usuario, contraseña e "Iniciar sesión" | `/api/sesion/` | HU-20 |
| Crea tu contraseña | Cuatro láminas con consejos (que sea larga, mezcla letras y números, no uses tus datos, es solo tuya), los dos campos, tres reglas que se marcan al cumplirse y "Guardar y entrar" | `/api/sesion/clave/` | HU-35 |
| Mis empresas | Una tarjeta por empresa: cuánto se espera vender y en qué periodos, cuánto crece y una barra por periodo. Sin proyección, dice que la calcula el contador en la web. Botón "Salir" | `/empresas/` y `/resumen/` de cada empresa con proyección | HU-21 |
| Resumen | Total de ventas netas y crecimiento, barras por periodo, contado y crédito con su porcentaje y su monto, la categoría que más dinero deja, precio promedio, ventas brutas y descuentos | `/resumen/`, y `porcentaje_contado` de `/presupuesto/` | HU-21 |
| Gráficos | Botones Todo, categorías y productos, que cambian las dos gráficas: tendencia (vendido y por vender) y círculo en unidades o en dinero. Al final, "Ver cómo se calculó" | `/datos/`, `/presupuesto/` y `/proyeccion/` | HU-23 |
| Por mes | Barras de todos los periodos, apiladas por categoría; al tocar uno, sus categorías y productos | `/datos/` y `/presupuesto/` | HU-22 |
| Confiabilidad | Medidor con el nivel, el porqué con barras y la línea de tendencia, y dos partes plegables: "¿Qué significa cada nivel?" y "Ver cómo se calculó" | `/proyeccion/` | HU-24 |
| Sin conexión | La misma pantalla con el último dato guardado; arriba, el aviso, su fecha y "Reintentar" | Lo guardado en el teléfono | HU-25 |

### 8.2 Reglas comunes

Navegación. Dentro de una empresa, arriba van su nombre, su tipo de periodo y su unidad, con el botón "Mis empresas" a la derecha; no hay flecha, porque no decía adónde llevaba. Abajo va el menú con las cuatro pestañas. La tercera se llama según `tipo_periodo`: Por semana, Por mes, Por trimestre o Por año; en este plan se le dice "Por mes". El atrás del celular vuelve de cualquier pestaña a Resumen, de Resumen a "Mis empresas" y de ahí sale de la app, sin cerrar la sesión.

Tamaños. La app se acomoda al ancho y al alto del celular: nada lleva un ancho fijo y, si el contenido no entra, la pantalla se desliza hacia abajo con el menú fijo. Cuando falta espacio, el dibujo de las láminas se achica antes que el texto, y etiquetas como "Más dinero" bajan a otra línea en lugar de montarse. Las maquetas se probaron en vertical en 360 x 640, 393 x 852, 412 x 915 y 480 x 960. Cada pantalla de la app se prueba al menos en 360 x 640 y en 412 x 915.

Textos. Cada parte lleva una pregunta como título y la responde en una frase, para que el gerente entienda sin que nadie le explique. Se dice "Ya vendido" y "Por vender", no "histórico" y "proyectado". Las fórmulas solo van en "Ver cómo se calculó".

Periodos. La app muestra la `etiqueta` que entrega la API y nunca la inventa. En los ejes se abrevia: los meses con sus tres primeras letras, y un nombre largo que termina en número, como "Periodo 6", solo con su número. Según `tipo_periodo` dice semana, mes, trimestre o año. Los periodos por vender siguen el nombre que usa la empresa: después de Mayo va Junio y después de T6, T7 (sección 5).

Ventas registradas después de proyectar. `/datos/` entrega el historial de hoy y la proyección puede ser anterior. Para que un periodo no salga dos veces, la app muestra como vendidos solo los que tienen un `numero` menor que el del primer periodo proyectado; los demás aparecen cuando se proyecta otra vez (CP-34). El aviso de que falta recalcular sale en Resumen (HU-21).

Comparaciones. Las unidades por vender se comparan siempre con el último periodo vendido. El crecimiento del dinero es el `crecimiento_ventas_netas` de la API, que va del primer al último periodo proyectado, y la app dice cuáles son. Si sube, va en verde con flecha hacia arriba y "más que"; si baja, en rojo con flecha hacia abajo y "menos que"; si no cambia, "Igual".

Cuentas de la app. Los montos, las unidades, la recta y el R² son siempre los de la API. La app solo hace cuentas para mostrar: sumar productos o periodos, restar para comparar y sacar qué parte del total es cada categoría o producto. "Ver cómo se calculó" escribe la cuenta con los datos de la API, pero el resultado que se muestra es siempre el de la API. Los porcentajes se redondean a entero, así que pueden sumar 99 o 101; solo la participación de esa cuenta lleva 2 decimales.

Dinero. De lo ya vendido solo se muestran unidades, porque el sistema no guarda a qué precio se vendió. Los montos llevan el código de moneda de la empresa. Un dato en `null` se ve como "—", con el `mensaje` de la API.

Colores. Cada categoría conserva su color en todas las pantallas, según su orden: negro `#1F201E`, oliva `#7A7400`, amarillo `#F2E600`, azul `#4A90D9` y violeta `#5B3FA0`; desde la sexta, en los gráficos van juntas como "Otras", en gris `#BDBBB0`. Se eligieron para que también las distinga una persona con daltonismo, y siempre van con su nombre. Los productos usan el color de su categoría.

Periodo elegido. Gráficos y "Por mes" abren en el primer periodo por vender.

Muchos periodos. Las barras se deslizan de lado y abren donde se vea el periodo elegido. Los botones de categorías y productos también se deslizan.

Teclado. Al tocar un campo, el cuadro sube y el botón principal queda a la vista en celulares grandes y pequeños; al cerrarlo, baja. Si en un celular muy pequeño no entra todo el cuadro, se desliza con el campo activo a la vista. La tecla de acción dice "Siguiente" en el primer campo y "Listo" en el último.

Láminas. Pasan solas cada 4 segundos y también al deslizarlas o tocar los puntos. No llevan cifras. Si el teléfono tiene desactivadas las animaciones, no pasan solas.

Gráficos. La tendencia y el círculo usan MPAndroidChart 3.1.0, que funciona con pantallas en XML desde Android 4 y ya trae el toque, el degradado y el círculo. Las barras y el medidor se dibujan con vistas propias. Se descartó Vico porque su gráfico circular todavía es experimental. Se instala con `implementation("com.github.PhilJay:MPAndroidChart:v3.1.0")`, con la `v`, y agregando `https://jitpack.io` a los repositorios de `settings.gradle.kts`.

## 9. Entorno y despliegue

La instalación local está en el README del repositorio.

La web y la API se publican juntas en Render, con el plan gratis (IT-02). El servicio se construye con `build.sh`: instala las dependencias, junta los archivos estáticos y aplica las migraciones. Usa Gunicorn como servidor y WhiteNoise para los archivos estáticos.

Desde el 02/01/2027 el servicio publica `main` y se actualiza solo con cada entrega que se une ahí. Los cambios que entran a `develop` no llegan a la web publicada hasta la siguiente entrega.

Las variables se escriben en el panel de Render, nunca en el repositorio: `SECRET_KEY`, `DEBUG` (apagado), `ALLOWED_HOSTS`, `DATABASE_URL` y las del superadministrador inicial, que se crea al construir porque el plan gratis no tiene consola.

Límites del plan gratis, comprobados el 26/12/2026 en la documentación de Render: el servicio se detiene tras 15 minutos sin visitas y tarda cerca de un minuto en volver; la base de datos dura 30 días desde que se crea. Por eso la app espera más tiempo y avisa que el servidor está iniciando (HU-20), la base se creó el 02/01/2027 y vence el 01/02/2027, y antes de cada presentación se abre la página.

El script de casos de prueba no se corre en Render. Los datos de la demostración se registran a mano en la web publicada.

El APK se firma con una clave que guarda Anthony fuera del repositorio, con una copia. Se descarga desde una publicación (Release) de GitHub.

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

Corrección F-A15 (TI-00.6, Anthony, 29/12/2026): Inicio es un panel con los números de las empresas (`numeros_panel`), accesos rápidos y las últimas empresas, y el menú lleva íconos (`_icono.html`). "Empresas" usa tarjetas con una gráfica pequeña (`tarjetas_empresas`, `_tarjeta.html`), y "Unidad de medida" muestra su propia lista de sugerencias.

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

Corrección F-A18 (TI-00.6, Anthony, 30/12/2026): en "Empresas" se fija una empresa (`empresa_fijar` y `empresa_soltar`, `/empresas/<id>/fijar/` y `/empresas/<id>/soltar/`, por POST) y las nueve opciones del menú que trabajan con una empresa la abren directo. En la sesión se guarda solo su id, y en cada página se comprueba con `empresas_visibles`. Manda siempre la dirección: si trae otra empresa, se muestra y se guarda esa, y un aviso dice cuál es la fijada. Se quitaron los botones "Cambiar de empresa".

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

Corrección F-A19 (TI-00.6, Anthony, 30/12/2026): la empresa se elige con tarjetas (`categorias_por_empresa`) y cada categoría va en su propio cuadro con sus productos. Si ya no admite productos (D-H5), lo dice de entrada; la comprobación al enviar se mantiene.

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

Corrección F-A19 (TI-00.6, Anthony, 30/12/2026): la empresa se elige con tarjetas (`historial_por_empresa`). El historial lleva tres datos, una gráfica y la tabla con el periodo más reciente arriba y su total (`resumen_historial`); un dato vacío sigue siendo "—" y no suma. Al agregar o editar se ve lo del periodo anterior (`periodo_anterior`) y, al agregar, se sugiere el nombre que sigue (`sugerir_etiqueta`). Se quitó "Ver la recta".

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

Corrección F-A19 (TI-00.6, Anthony, 30/12/2026): la empresa se elige con tarjetas que dicen cuántos precios faltan (`precios_por_empresa`). Los precios van en un cuadro por categoría, con la moneda en cada casilla y "Falta el precio" en las vacías. Se puede guardar incompleto, y vaciar un precio lo sigue quitando.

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

TI-08.3 (Rosa): `obtener_historial` en `core/servicios.py`; pantalla `proyeccion` (`/proyeccion/?empresa=<id>`, `web/templates/web/proyeccion/recta.html`) con el procedimiento, la ecuación, la interpretación y el valor de referencia aparte; opción "Proyección" del menú habilitada. Desde F-A21 es la pestaña "Cómo se calculó", y el menú abre `proyeccion_unidades`; pruebas en `core/tests.py` y `web/tests.py`.

Decisiones al construir:
- No se guarda `Proyeccion`; lo hace HU-09.
- El valor de referencia se registra en el admin de Django en el Sprint 1; desde HU-34, también en "Proyección".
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

TI-09.2 (Heidy): `HorizonteForm` en `web/forms.py`; pantalla `proyeccion_unidades` (`/proyeccion/unidades/?empresa=<id>`, `web/templates/web/proyeccion/unidades.html`) con el horizonte, la tabla con el total, un aviso con los periodos negativos y el aviso de incertidumbre; desde F-A21, las dos pantallas se unen con pestañas; pruebas en `web/tests.py`.

Decisiones al construir:
- a y b se usan sin redondear para proyectar; se redondean a 8 decimales solo al guardar.
- Una proyección con negativos no crea ninguna fila; se muestran sus valores y un aviso que nombra los periodos negativos. El horizonte elegido sí se guarda.
- Solo se guarda la fila del total por periodo (participación 1.0000); el reparto es de HU-13.
- El R² y la confiabilidad se guardan desde HU-11. Una proyección anterior tiene `r2` vacío y NO_APLICA.
- Etiqueta "Periodo X", confirmada por el PO (D-A2). TI-11.3 la cambia para que siga el nombre que usa la empresa (D-A5).
- El aviso de incertidumbre se muestra siempre con la tabla.
- Pantalla propia; desde F-A21 es la que abre el menú, y la recta es su segunda pestaña. Después de guardar se redirige, para que recargar no cree otra proyección.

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

TI-12.2 (Heidy): `ParticipacionForm` en `web/forms.py`; pantalla `participacion` (`/participacion/?empresa=<id>`, `web/templates/web/participacion/participacion.html`) con el procedimiento, el origen de cada valor, el formulario manual y el cambio de modo; opción "Participación" en el menú; pruebas en `web/tests.py`. Desde F-A22, el procedimiento es "Ver cómo se calculó", el origen lo dice la opción marcada y los manuales se escriben en `editar.html` (`&editar=1`).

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

Objetivo: el contador convierte la proyección en presupuesto (unidades por línea, ventas brutas, descuentos, ventas netas, contado y crédito), lo revisa en un resumen que cuadra con el Excel, y esos resultados quedan disponibles en una API protegida por usuario y empresa. Compromiso: 40 puntos y 63 horas. No se trabaja el 25/12. Todo debe estar en `develop` el 28/12 en la noche; solo TI-19.3 queda para la mañana del 29/12. Sprint Review 2: prevista para el 29/12, de 15:00 a 17:00; no se realizó y se presenta junto con la del Sprint 3.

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

Además: TI-13.2 crea en `core/servicios.py` el servicio único de recálculo (sección 5). TI-14.2, TI-29.2 y TI-30.1 le agregan su monto; nadie crea otro. Si no hay proyección vigente, el servicio no hace nada. Si el remanente sale negativo, se aplica la tabla de la sección 5. Los botones "Calculados" y "Manuales" pasan por un servicio de `core` que cambia el modo y ejecuta el recálculo; si no hay proyección vigente, solo cambia el modo.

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

TI-13.2 (Anthony): servicio de recálculo y lectura del reparto en `core/servicios.py` (tabla siguiente); `guardar_proyeccion` y `guardar_participacion_manual` ahora también reparten; sección "Distribución por línea" (desde F-A21, la tabla "Unidades" de "Por categoría y producto") en la pantalla `proyeccion_unidades` (`web/templates/web/proyeccion/unidades.html`); Caso 3 en `fixtures/cargar_casos_prueba.py`; pruebas en `core/tests.py` y `web/tests.py`.

Servicios de `core/servicios.py` que usan las historias siguientes:

| Función | Qué hace |
|---|---|
| `recalcular_presupuesto(presupuesto, repartir=False)` | Servicio único de recálculo. Sin proyección vigente no hace nada. Con `repartir=True` (cambió la participación) reemplaza las filas por línea; con `repartir=False` conserva las unidades guardadas. No cambia los totales de unidades por periodo. Si no se puede repartir, lanza `ParticipacionInvalida` y no cambia nada |
| `cambiar_modo_participacion(presupuesto, modo)` | Cambia el modo y llama a `recalcular_presupuesto` con `repartir=True` en la misma transacción. Lo usan los botones "Calculados" y "Manuales" |
| `proyeccion_vigente(presupuesto)` | Devuelve la proyección vigente o `None` |
| `obtener_distribucion(proyeccion)` | Devuelve los periodos, cada uno con `numero`, `etiqueta`, `total` y `lineas` (vacía si no hay reparto); `total` y `lineas` son filas de `DetalleProyeccion` |
| `motivo_sin_reparto(proyeccion)` | Devuelve `None` si hay reparto; si no, el texto del aviso |

TI-14.2, TI-29.2 y TI-30.1 agregan su monto dentro de `recalcular_presupuesto`, después del reparto y en ese orden. Cada una llama a `recalcular_presupuesto(presupuesto)` al guardar su dato (precio, descuento y % de contado). Desde el 24/12/2026, el servicio calcula los tres: ventas brutas (HU-14), descuentos y ventas netas (HU-29) y contado y crédito (HU-30).

Cambios en la pantalla de Participación, que es de HU-12 (falta F-A3, corregida en TI-13.2):
- Desde F-A22, dos opciones fijas, "Calculados" y "Manuales", muestran cuál está en uso. Los manuales se escriben aparte, con `&editar=1`; con errores se queda ahí, con lo escrito. Si se agrega o se borra una categoría o un producto y los guardados ya no sirven, se avisa cuál falta y el modo no cambia hasta corregirlos.
- El formulario separa las categorías y los productos de cada categoría en cuadros (`grupo_categorias` y `grupos_productos` en `ParticipacionForm`, plantillas `_cuadro_porcentajes.html` y `_campo_porcentaje.html`). Los nombres de los campos enviados no cambian.
- `principal.js` muestra la suma de cada cuadro y cuánto falta o sobra, y al guardar dice qué cuadro completar. Es solo una ayuda: el servidor siempre valida.
- Los mensajes dicen qué participación se usa ahora y si se actualizó el reparto. Desde F-A22, el procedimiento es "Ver cómo se calculó", debajo de la tabla y solo en Calculados.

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

TI-14.2 (Rosa): ventas brutas dentro de `recalcular_presupuesto`, `precios_faltantes` y la llamada al recálculo en `guardar_precios`, en `core/servicios.py`; sección "Ventas brutas" (desde F-A21, la segunda tabla de "Por categoría y producto") en la pantalla `proyeccion_unidades` (`web/views.py` y `web/templates/web/proyeccion/unidades.html`); pruebas en `core/tests.py` y `web/tests.py`.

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

TI-29.2 (Rosa): descuentos y ventas netas dentro de `recalcular_presupuesto`, `obtener_descuentos` y `guardar_descuentos` en `core/servicios.py`; `DescuentosForm` en `web/forms.py`; pantalla "Descuentos" (`/descuentos/`) con su opción en el menú; descuentos de los Casos 1 y 2 en `fixtures/cargar_casos_prueba.py`; pruebas en `core/tests.py` y `web/tests.py`. Desde F-A23 (TI-00.6), la empresa se elige con tarjetas y la pantalla tiene tres pestañas: "Descuentos", "Detalle por (periodo)" y "Comparar (periodos)".

Funciones que usan las historias siguientes:

| Función | Qué hace |
|---|---|
| `aplicar_descuentos(lineas)` (`calculos/servicios.py`) | Recibe los pares `(ventas_brutas, porcentaje)` de un periodo, con el porcentaje de 0 a 100, y devuelve `(descuentos, netas, total_descuentos, total_netas)`: descuento = redondeo(brutas × porcentaje ÷ 100, 2 decimales, `ROUND_HALF_UP`) y neta = brutas − descuento. Rechaza `float`, valores vacíos, brutas negativas y porcentajes fuera de 0 a 100 |
| `obtener_descuentos(presupuesto)` (`core/servicios.py`) | `(categoria_id, producto_id o None, numero_periodo) -> porcentaje` de los descuentos guardados |
| `guardar_descuentos(presupuesto, descuentos)` (`core/servicios.py`) | Valida todo, guarda y llama a `recalcular_presupuesto`. Un 0 o `None` borra la fila. Funciona sin proyección vigente |

La fila del total de cada periodo de `DetalleProyeccion` lleva ahora `descuento` y `ventas_netas` (vacíos si falta un precio o no hay reparto): HU-30, HU-15 y HU-19 las leen con `obtener_distribucion`, sin volver a calcular.

Decisiones al construir:
- El descuento es por línea y periodo: cada producto, o la categoría si no tiene productos. Una categoría con productos no tiene descuento propio; su subtotal es la suma de sus productos.
- Sin fila en `DescuentoLinea` el descuento es 0 %; por eso escribir 0 o dejar la casilla vacía borra la fila. Desde F-A23, un 0 se ve como casilla vacía.
- Los periodos de la pantalla son los de la proyección vigente; sin ella no hay formulario. Los descuentos de periodos fuera de la proyección se conservan y no se usan.
- `recalcular_presupuesto` calcula ventas brutas y después descuentos y ventas netas; el contado y crédito (TI-30.1) va a continuación, donde está el comentario.
- En `web/views.py`, `_filas_ventas_brutas` usa ahora `_filas_montos(periodos, campo)`, que también arma las pestañas "Detalle" y "Comparar" de "Descuentos" (F-A23).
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

TI-30.1 (Anthony): `contado_credito` en `calculos/servicios.py`; `guardar_porcentaje_contado` y el contado y crédito dentro de `recalcular_presupuesto` en `core/servicios.py`; `ContadoForm` en `web/forms.py`; pantalla "Contado y crédito" (`/contado-credito/`) con su opción en el menú; pruebas con CP-12 y CP-19 en `calculos/tests.py`, `core/tests.py` y `web/tests.py`. Desde F-A23 (TI-00.6), la empresa se elige con tarjetas y una barra muestra cómo se reparten las ventas netas.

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

TI-15.2 (Heidy): `resumen_presupuesto` en `core/servicios.py`; pantalla "Resumen" (`/resumen/`), de solo consulta, con su opción en el menú; pruebas de los Casos 1 y 2 en `core/tests.py` y `web/tests.py`. Desde F-A24 (TI-00.6), la empresa se elige con tarjetas y la pantalla lleva un panel con gráfico, `&periodo=` para ver un solo periodo, tres tarjetas, la tabla por periodo y "Respaldo del cálculo".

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
- La pantalla muestra también el % de descuento. Lo que falta se ve como "—", con un solo aviso: el primer dato que hay que resolver. Desde F-A24, sin montos el panel va en unidades y no salen las tarjetas de contado y descuentos.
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

Corrección F-A16 (TI-00.6, Anthony, 29/12/2026): crear un gerente y editar sus empresas son dos pantallas. `gerente_editar` (`gerentes/<id>/empresas/`, plantilla `editar.html`) reemplaza a `gerente_quitar_empresa`, y se marcan varias empresas en un solo guardado. Al crear, el sistema sugiere la contraseña temporal (`generar_clave_temporal`), que se ve solo antes de guardar. Si el gerente ya existe, se avisa y se pide confirmar. Cada contador sigue viendo y cambiando solo sus empresas (CP-25).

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

TI-33.2 (Anthony): `ultima_con_ventas` y la regla nueva de `calcular_participacion` en `calculos/servicios.py`; procedimiento de la pantalla de participación en `web/views.py` y `participacion.html` (desde F-A22, en `_como_se_calculo.html`); empresas de CP-15, CP-16 y CP-17 en `fixtures/cargar_casos_prueba.py`; pruebas en `calculos/tests.py`, `core/tests.py` y `web/tests.py`.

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
| `pendiente_recalculo` | Va fijo en `null` en `api/views.py`; HU-31 lo completa ahí. `r2` y `confiabilidad` salen desde HU-11 |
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
| TI-00.5 | Cierre del Sprint 2: tablero, documento, burndown, Sprint Review 2 (conjunta con la del Sprint 3), Retrospectiva 2 y pull request de `entrega-sprint-2` a `main` | Otra | 3 | Anthony | 29/12 |

### 10.3 Sprint 3 (30/12/2026 al 07/01/2027)

Objetivo: el gerente consulta el presupuesto desde su celular y el sistema queda publicado. Compromiso: 47 puntos. Heidy ya terminó sus historias y adelanta dos de la reserva, HU-17 y HU-16 (10.4), que no suman a este sprint. El código empieza el 28/12 con lo que no depende de nadie. No se trabaja el 01/01. Sprint Review 3: 07/01. Entrega final: 08/01.

| Integrante | Responsable de | Puntos | Horas de sus tareas |
|---|---|---|---|
| Anthony | HU-11, HU-34, IT-02, HU-24 | 16 | 25 |
| Heidy | HU-28, HU-31, HU-10, HU-23 | 14 | 24 |
| Rosa | HU-20, HU-35, HU-21, HU-22, HU-25 | 17 | 28 |

Las tareas comunes van aparte, al final de esta sección.

| Etapa | Fechas | Historias |
|---|---|---|
| 1 | 28/12 al 31/12 | HU-11, HU-34, HU-28, HU-31, HU-10, HU-20 y después HU-21; la API de HU-35; web y API publicadas (IT-02) |
| 2 | 02/01 al 05/01 | HU-22, HU-23, HU-24, HU-25 y el APK (IT-02), que esperan a HU-21; la pantalla de HU-35 |
| 3 | 06/01 al 07/01 | Prueba completa, correcciones y Sprint Review 3 |

Si hay atraso, HU-16 y HU-17 se dejan de lado, porque son de la reserva. Si el Product Owner pide cambios en la Sprint Review conjunta de los Sprints 2 y 3, el equipo decide cuáles entran antes de la entrega final.

Para no chocar en las mismas plantillas, cada historia pone su sección en un archivo aparte dentro de `web/templates/web/` y agrega una sola línea en la pantalla. HU-34, HU-31 y HU-10 cambian "Proyección de unidades"; HU-11, HU-28 y HU-31, el resumen.

Migraciones: solo HU-28 cambia la base de datos.

Datos de prueba: TI-28.2 agrega la disponibilidad de los Casos 1 y 2 (CP-13) a `fixtures/cargar_casos_prueba.py`.

Las pantallas de la app están en la sección 8. El menú inferior tiene cuatro pestañas: Resumen, Gráficos, Por mes y Confiabilidad. TI-21.1 las deja creadas, con las consultas a la API que usan las cuatro, y cada historia llena la suya, para no tocar la pantalla de otra persona. Por eso HU-22, HU-23 y HU-24 solo necesitan TI-21.1: si TI-21.2 se atrasa, pueden empezar igual. Al final, HU-23 usa el plegable que crea TI-24.1.

### HU-11 Indicador R² y confiabilidad

Responsable: Anthony. Puntos: 2. Depende de: HU-08. Épica: E3.

Historia: Como contador, quiero ver el coeficiente R² y su nivel de confiabilidad, para saber si la proyección lineal es confiable.

Criterios de aceptación:

1. Caso impar: R² = 0,9907.
2. Caso par: R² = 0,9581.
3. Alta si R² ≥ 0,90; Media de 0,70 a menos de 0,90; Baja si es menor a 0,70, con una advertencia para revisar el historial.

Además: el R² se ve en "Proyección", con su procedimiento en "Cómo se calculó", y en "Resumen". Se muestra con 4 decimales, pero se clasifica con el valor sin redondear. Si todas las ventas son iguales dice "No aplica", con un aviso; si las ventas varían y b = 0, R² es 0 y la confiabilidad es Baja.

El R² se guarda al proyectar. Una proyección guardada antes de esta historia no lo tiene: la web pide proyectar otra vez y la API entrega `r2` y `confiabilidad` en `null`. La API entrega los dos en `/proyeccion/` y `/resumen/` (sección 7), y los usa HU-24.

`valores_tendencia` da lo que marca la recta en cada periodo vendido. Se calcula una sola vez, en `calculos`, y sirve para el R², para el gráfico de la web (HU-10) y para la app: la API lo entrega en `tendencia` (sección 7.2).

Sin modelos ni migraciones nuevas: `Proyeccion` ya tiene `r2` y `confiabilidad`.

TI-11.3 corrige la falta F-A7, de HU-09: hoy todas las empresas ven "Periodo 6" en lugar del nombre que usan. La función recibe los nombres del historial, y la web se los pasa al proyectar. Va aquí porque es la historia en curso que toca el cálculo, y antes de HU-28, HU-34 y HU-10, que muestran esos nombres.

Casos de prueba: CP-01, CP-02, CP-06, CP-14, CP-31 y CP-35. Pasos del modelo de cálculo: 5 y 6.

Tareas de ingeniería:

| Tarea | Nombre | Tipo | Horas | Responsable | Fechas |
|---|---|---|---|---|---|
| TI-11.1 | Funciones `valores_tendencia`, `calcular_r2` y `clasificar_confiabilidad` con pruebas | Desarrollo | 2 | Anthony | 28/12 |
| TI-11.2 | Guardar el R² al proyectar, mostrarlo en la web y entregarlo por la API junto con `tendencia` | Desarrollo | 2 | Anthony | 28/12 |
| TI-11.3 | Nombres de los periodos proyectados según los de la empresa (F-A7), con pruebas | Corrección | 1 | Anthony | 28/12 |

#### Implementado

Hecha el 27/12/2026. Pull request #58. Ficha: [HU-11](historias/HU-11.md).

TI-11.1 (Anthony): `valores_tendencia`, `redondear_unidades`, `calcular_r2`, `clasificar_confiabilidad` y el resultado `ResultadoR2` en `calculos/servicios.py`; pruebas con CP-01, CP-02, CP-06, CP-14 y CP-31 en `calculos/tests.py`. La corrección de F-A14, en `redondear_unidades`, hace que las unidades que terminan exactamente en ,5 se redondeen siempre igual que en Excel.

TI-11.2 (Anthony): en `core/servicios.py`, `guardar_proyeccion` guarda el R² y su nivel, y se agregan `confiabilidad_guardada`, `obtener_tendencia` y `texto_r2`; sección del R², que desde F-A24 es la primera columna de "Respaldo del cálculo" (`web/templates/web/resumen/_respaldo.html`); sus avisos están en `_aviso_confiabilidad.html`, que usan "Resumen" y las dos pestañas de "Proyección"; `r2`, `confiabilidad` y `tendencia` en `api/views.py` y `api/serializers.py`; pruebas en `core/tests.py`, `web/tests.py` y `api/tests.py`.

TI-11.3 (Anthony): `etiquetas_siguientes` en `calculos/servicios.py`; `proyectar` recibe los nombres del historial y la vista `proyeccion_unidades` se los pasa; pruebas con CP-35 en `calculos/tests.py`, `web/tests.py` y `api/tests.py`. Corrige F-A7.

Lo que usan las historias siguientes:

| Elemento | Qué hace |
|---|---|
| `valores_tendencia(a, b, n)` (`calculos/servicios.py`) | Lista con lo que marca la recta en X = 1 … n, sin redondear. Con n más el horizonte da la recta completa del gráfico (HU-10) |
| `redondear_unidades(valor)` (`calculos/servicios.py`) | Unidades enteras con redondeo aritmético. Lo usan `proyectar` y `tendencia` |
| `calcular_r2(y, a, b)` (`calculos/servicios.py`) | Recibe las ventas de cada periodo, y la a y la b sin redondear. Devuelve `ResultadoR2`: `suma_residuos`, `suma_total`, `r2` (`None` si no aplica) y `confiabilidad` |
| `proyectar(a, b, n, h, etiquetas=None)` (`calculos/servicios.py`) | `etiquetas` son los nombres del historial, en orden. Sin ellos, cada periodo se llama "Periodo" y su número |
| `guardar_proyeccion(presupuesto, recta, resultado_r2, valores, usuario)` (`core/servicios.py`) | `resultado_r2` es lo que devuelve `calcular_r2`, y es obligatorio. HU-28 y HU-31 deben tenerlo en cuenta |
| `confiabilidad_guardada(proyeccion)` (`core/servicios.py`) | Devuelve el nivel guardado, o `None` si la proyección es anterior a esta historia |
| `obtener_tendencia(proyeccion)` (`core/servicios.py`) | Devuelve `numero`, `etiqueta`, `unidades` y `tendencia` de cada periodo que entró en el cálculo. Es lo que entrega la API |

Decisiones al construir:
- El R² y su nivel se guardan al proyectar. "Cómo se calculó" los calcula con el historial de hoy; "Proyección", "Resumen" y la API leen lo guardado. Pueden diferir hasta proyectar otra vez, y ese aviso es de HU-31.
- El R² se muestra con 4 decimales a partir de los 6 que se guardan (`texto_r2`), para que las dos pantallas y la app digan lo mismo. En casos raros difiere en 0,0001 de redondear el valor completo.
- El nivel se decide comparando el R² con 15 decimales, porque `Decimal` puede dejar un 0,90 exacto en 0,8999…9. Un 0,90 exacto es Alta y un 0,70 exacto, Media.
- Una proyección anterior a esta historia y una que no aplica están guardadas igual (`r2` vacío y NO_APLICA). Dice "No aplica" solo si la b guardada es 0; si no, pide proyectar otra vez.
- Baja, "No aplica" y la proyección anterior llevan su aviso; en "Resumen", desde F-A24, sale arriba, con los demás. Alta y Media, no. `aviso_resumen` y el `mensaje` de la API no hablan del R².
- Nombres: continúan los meses, completos o de tres letras, solos o con un año de cuatro cifras, los trimestres con su año (desde F-A25) y los nombres con un solo número, al final. Se conservan los ceros y las mayúsculas. Con otro número ("2026-12", "Semana 52 2025"), con otra forma ("Nov-26") o con más de 60 caracteres, queda "Periodo" y su número. "Setiembre" no se reconoce.
- `tendencia` usa la a y la b guardadas, con 8 decimales: puede diferir en 1 si el valor termina en ,5, y puede ser negativa en los primeros periodos. HU-24 debe tenerlo en cuenta.
- Sin modelos ni migraciones nuevas.

### HU-34 Proyección con valores de referencia

Responsable: Anthony. Puntos: 3. Depende de: HU-09. Épica: E3.

Historia: Como contador, quiero registrar un valor de referencia para a y b y ver una segunda tabla con esa proyección, para compararla con el resultado oficial.

Criterios de aceptación:

1. El contador escribe en la web los valores de referencia de a y b.
2. En el Caso 1, con a = 766, b = 80 y 3 periodos, la segunda tabla muestra 1 246, 1 326 y 1 406, con un total de 3 978.
3. La proyección oficial y el presupuesto no cambian: siguen con el a calculado (760).

Además: el formulario y la tabla van en "Proyección de unidades", debajo de la proyección oficial. Se escriben los dos valores o ninguno; dejar los dos vacíos los quita. Aceptan hasta 4 decimales, y b puede ser negativa.

La tabla usa los mismos periodos de la proyección vigente y muestra las unidades oficiales, las de referencia y la diferencia (en el Caso 1, 6 por periodo y 18 en total). Sin proyección vigente no aparece. Un resultado negativo se muestra con un aviso y no se cambia por 0.

La proyección de referencia no se guarda como `Proyeccion` y no aparece en el resumen, la API ni la app. El bloque "Valor de referencia" de la pantalla de la recta (HU-08) sigue igual.

Sin modelos ni migraciones nuevas: `Presupuesto` ya tiene `a_referencia` y `b_referencia`, que hasta ahora se escriben en el admin.

Esta tabla es la decisión DE-11, que se informa al Product Owner en la Sprint Review conjunta de los Sprints 2 y 3.

Caso de prueba: CP-23. Paso del modelo de cálculo: 6, con los valores de referencia.

Tareas de ingeniería:

| Tarea | Nombre | Tipo | Horas | Responsable | Fechas |
|---|---|---|---|---|---|
| TI-34.1 | Guardar los valores de referencia y calcular su proyección, con pruebas | Desarrollo | 2 | Anthony | 30/12 |
| TI-34.2 | Formulario y segunda tabla en "Proyección de unidades" | Desarrollo | 3 | Anthony | 30/12 al 31/12 |

#### Implementado

Hecha el 30/12/2026. Pull request #83 (especificación, plan, TI-34.1, TI-34.2, revisión y cierre). Ficha: [HU-34](historias/HU-34.md).

TI-34.1 (Anthony): `guardar_valores_referencia` y `obtener_proyeccion_referencia` en `core/servicios.py`; pruebas con CP-23 en `core/tests.py`.

TI-34.2 (Anthony): sección "Comparar con otros valores" en `web/templates/web/proyeccion/_referencia.html`, que "Proyección de unidades" incluye al final, después de "Por categoría y producto" (F-A21); `CampoReferencia` y `ReferenciaForm` en `web/forms.py`; `_datos_referencia` y el envío en `web/views.py`; estilos en `web/static/web/css/estilos.css`; pruebas con CP-23 en `web/tests.py`.

Lo que usan las historias siguientes:

| Elemento | Qué hace |
|---|---|
| `guardar_valores_referencia(presupuesto, a, b)` (`core/servicios.py`) | Guarda los dos valores, o los quita con `None` en los dos. Si algo está mal, lanza `ValidationError` con el mensaje en su campo y no guarda nada |
| `obtener_proyeccion_referencia(proyeccion)` (`core/servicios.py`) | `filas` (`numero`, `etiqueta`, `oficial`, `referencia` y `diferencia`) y los tres totales, en enteros sin formato. `None` si falta la a o la b |
| `CampoReferencia` (`web/forms.py`) | Casilla de un número con coma decimal: acepta espacios en los miles y el signo "−", y rechaza el punto |
| `_referencia.html` (`web/templates/web/proyeccion/`) | El formulario y la tabla. `_datos_vigente` entrega sus datos en `referencia` |
| `accion=guardar_referencia` | Distingue este envío del formulario del horizonte, en la misma URL |

Decisiones al construir:
- La diferencia es la referencia menos la oficial, y lleva su signo.
- Comparar no proyecta, no recalcula y no pone ni quita la marca de pendiente de recalcular.
- La comparación usa los periodos y los valores oficiales de la proyección guardada, no el historial de hoy. Por eso funciona también con menos de 5 periodos. Sin proyección vigente no aparece la sección, y un envío directo no guarda nada.
- El botón dice "Comparar" y no "Guardar", para que no parezca que cambia la proyección. Los dos valores sí se guardan; vaciar las dos casillas los quita.
- Los decimales van con coma. El punto se rechaza, porque "1.000" se leería como 1.
- Si el admin dejó un solo valor, sale en su casilla y no hay tabla. Si dejó más de 4 decimales, el cálculo los usa todos.
- El mensaje después de comparar sale dentro de la sección y una sola vez. Va en la sesión, y `base.html` no cambia.
- DE-11 se informa al Product Owner en la Sprint Review conjunta de los Sprints 2 y 3, porque la del Sprint 2 no se realizó.
- Límites conocidos: con valores de 10 cifras enteras y casi 1 000 periodos, el cálculo falla. En un celular de 320 de ancho, la tabla por periodo se desliza de lado.
- Sin modelos, migraciones, URLs ni endpoints nuevos.

### HU-28 Registrar la disponibilidad

Responsable: Heidy. Puntos: 3. Depende de: HU-09. Épica: E4.

Historia: Como contador, quiero registrar cuántas unidades puede ofrecer la empresa en cada periodo proyectado, para saber si la proyección se puede cumplir.

Criterios de aceptación:

1. Se registra la disponibilidad por periodo en la unidad de medida de la empresa.
2. Con una proyección de 1 400 y una disponibilidad de 1 200 se muestra una alerta con la diferencia de 200.
3. La disponibilidad no modifica las unidades proyectadas.

Además: tiene su propia pantalla, "Disponibilidad", con su opción en el menú y una casilla por periodo de la proyección vigente; sin ella no hay formulario. Se compara con el total de la empresa, no por producto. Dejar una casilla vacía quita el dato y ese periodo no se compara; un 0 sí se compara.

La alerta dice cuántas unidades faltan. Se ve en esa pantalla y en el resumen; no sale en la API ni en la app. Lo que falta se guarda en `faltante_disponibilidad`, en la fila del total del periodo, y se actualiza al guardar la disponibilidad y al proyectar. Los datos de periodos fuera de la proyección vigente se conservan y no se usan, igual que los descuentos.

Crea la tabla `Disponibilidad` y el campo `faltante_disponibilidad` en una migración nueva.

Caso de prueba: CP-13. Paso del modelo de cálculo: 12.

Tareas de ingeniería:

| Tarea | Nombre | Tipo | Horas | Responsable | Fechas |
|---|---|---|---|---|---|
| TI-28.1 | Modelo, migración y función `comparar_disponibilidad` con pruebas | Desarrollo | 2 | Heidy | 28/12 |
| TI-28.2 | Pantalla "Disponibilidad" con sus alertas, y alerta en el resumen | Desarrollo | 3 | Heidy | 29/12 |

#### Implementado

Hecha el 28/12/2026. Pull requests #60 (TI-28.1) y #62 (TI-28.2, revisión y cierre). Ficha: [HU-28](historias/HU-28.md).

TI-28.1 (Heidy): `comparar_disponibilidad` en `calculos/servicios.py`; modelo `Disponibilidad`, también en el admin, y campo `faltante_disponibilidad` de `DetalleProyeccion` en `core/models.py`, con la migración `core/migrations/0006_disponibilidad.py`; `obtener_disponibilidad` y `guardar_disponibilidad` en `core/servicios.py`; pruebas con CP-13 en `calculos/tests.py` y `core/tests.py`, y en `api/tests.py`, que la API no cambia.

TI-28.2 (Heidy): pantalla "Disponibilidad" (`/disponibilidad/`) con su opción en el menú; `CampoEntero` y `DisponibilidadForm` en `web/forms.py`; alerta en `web/templates/web/resumen/_disponibilidad.html`, que usan esa pantalla y "Resumen"; disponibilidad de los Casos 1 y 2 en `fixtures/cargar_casos_prueba.py`; pruebas con CP-13 en `web/tests.py`. Desde F-A24 (TI-00.6), la empresa se elige con tarjetas, cada periodo lleva su resultado y una barra, y la pantalla avisa de los cambios sin guardar y del recálculo.

Lo que usan las historias siguientes:

| Elemento | Qué hace |
|---|---|
| `comparar_disponibilidad(unidades, disponibilidad)` (`calculos/servicios.py`) | Unidades que faltan en un periodo: `None` si no hay dato, 0 si alcanza y la diferencia si no alcanza. Una disponibilidad de 0 sí es un dato |
| `faltante_disponibilidad` (`DetalleProyeccion`) | Ese resultado, guardado solo en la fila del total de cada periodo. En las filas por línea queda vacío |
| `obtener_disponibilidad(presupuesto)` (`core/servicios.py`) | Devuelve `{numero_periodo: unidades}` con todo lo registrado, también lo de periodos fuera de la proyección vigente |
| `guardar_disponibilidad(presupuesto, disponibilidad)` (`core/servicios.py`) | Recibe `{numero_periodo: unidades o None}` y actualiza lo que falta. `None` borra el dato; los periodos que no recibe no cambian. Si un valor no es válido, lanza `ValidationError` y no guarda ninguno |
| `guardar_proyeccion` (`core/servicios.py`) | Desde esta historia también guarda lo que falta, antes de repartir. HU-31 debe conservarlo |
| `CampoEntero` (`web/forms.py`) | Casilla de un número entero que acepta espacios en los miles y rechaza puntos y comas. Sirve para corregir F-H1, del historial de ventas |

Decisiones al construir:
- La comparación va aparte de `recalcular_presupuesto`, porque solo usa el total del periodo. Se guarda aunque falte un precio o no se pueda repartir. Guardar precios, descuentos, contado o participación no la cambia.
- Las pantallas leen lo guardado y no comparan otra vez. Cada periodo dice "Faltan" y cuántas, "Alcanza", o "—" si no hay dato.
- La alerta es un solo archivo para las dos pantallas y solo sale si falta en algún periodo. Va aparte de `aviso_resumen`, que también usa la API.
- Si una casilla no es válida, no se guarda ninguna.
- La casilla rechaza puntos y comas porque el campo entero de Django guardaría "1.000" como 1, sin avisar.
- Las proyecciones anteriores a esta historia quedan con `faltante_disponibilidad` vacío, sin alerta, hasta que se registra la disponibilidad.
- Una sola migración, la `0006`. No cambia los datos que ya existen, y cada integrante debe correr `python manage.py migrate` en su base.

### HU-31 Aviso de recálculo

Responsable: Heidy. Puntos: 3. Depende de: HU-04 y HU-09. Épica: E3.

Historia: Como contador, quiero que el sistema me avise cuando cambio el historial después de calcular, para decidir cuándo recalcular.

Criterios de aceptación:

1. Al agregar, editar o eliminar un dato del historial, la proyección queda marcada como "pendiente de recalcular".
2. El recálculo ocurre solo cuando el usuario lo confirma.
3. Se conserva el último resultado calculado como referencia hasta que se confirme el recálculo; el historial completo de proyecciones corresponde a HU-27.

Además: también se marca al agregar una categoría o un producto. Cambiar solo la etiqueta de un periodo no marca, porque no cambia el cálculo. Si no hay proyección vigente, no se marca nada.

El aviso sale en el historial, en "Proyección de unidades", en el resumen, desde F-A23, en "Descuentos" y "Contado y crédito" y, desde F-A24, en "Disponibilidad", con un botón que lleva a proyectar otra vez. Pulsar "Proyectar y guardar" es la confirmación y quita la marca. Guardar un precio, un descuento, el % de contado o la participación no la quita.

Si la proyección nueva tiene negativos, no se guarda: queda la anterior y el aviso sigue. Si al eliminar quedan menos de 5 periodos, no se puede proyectar, pero el último resultado se sigue viendo en "Proyección de unidades"; hoy esa pantalla solo muestra el error.

La API entrega `pendiente_recalculo` en `/proyeccion/`, `/presupuesto/` y `/resumen/` (sección 7). Sin modelos ni migraciones nuevas: `Presupuesto` ya tiene el campo.

Caso de prueba: CP-27.

Tareas de ingeniería:

| Tarea | Nombre | Tipo | Horas | Responsable | Fechas |
|---|---|---|---|---|---|
| TI-31.1 | Marcar y quitar `pendiente_recalculo`, y entregarlo por la API, con pruebas | Desarrollo | 2 | Heidy | 30/12 |
| TI-31.2 | Aviso en el historial, la proyección y el resumen | Desarrollo | 2 | Heidy | 30/12 |

#### Implementado

Hecha el 28/12/2026. Pull requests #66 (TI-31.1) y #67 (TI-31.2, revisión y cierre). Ficha: [HU-31](historias/HU-31.md).

TI-31.1 (Heidy): `_marcar_pendiente` en `core/servicios.py`, que usan los servicios que agregan, editan o eliminan periodos y los que crean categorías o productos; `guardar_proyeccion` quita la marca; `pendiente_recalculo` como `true` o `false` en `api/views.py` y `api/serializers.py`; pruebas con CP-27 en `core/tests.py` y `api/tests.py`.

TI-31.2 (Heidy): aviso en `web/templates/web/proyeccion/_pendiente_recalculo.html`, que usan el historial, las dos pestañas de "Proyección", "Resumen", desde F-A23, "Descuentos" y "Contado y crédito" y, desde F-A24, "Disponibilidad"; `_datos_vigente` en `web/views.py`, para ver el último resultado también con menos de 5 periodos; pruebas con CP-27 en `web/tests.py`.

Lo que usan las historias siguientes:

| Elemento | Qué hace |
|---|---|
| `Presupuesto.pendiente_recalculo` (`core/models.py`) | `True` si el historial, las categorías o los productos cambiaron después de guardar la proyección vigente. Las vistas y la API solo lo leen; no comparan el historial |
| `_marcar_pendiente(presupuestos)` (`core/servicios.py`) | Recibe una consulta y marca los presupuestos que tienen proyección vigente. Todo servicio nuevo que cambie el historial o las líneas, como el de HU-07, debe llamarla en la misma transacción |
| `guardar_proyeccion` (`core/servicios.py`) | Es el único lugar que quita la marca. Si hay negativos no guarda nada, y la marca queda como estaba |
| `pendiente_recalculo` (API) | `true` o `false` en `/proyeccion/`, `/presupuesto/` y `/resumen/`; ya nunca `null`. También es `true` al agregar una categoría o un producto, y HU-21 debe tenerlo en cuenta |
| `_pendiente_recalculo.html` (`web/templates/web/proyeccion/`) | El aviso. Cada pantalla lo agrega con una línea `include`, y su vista le pasa `pendiente_recalculo` y `empresa`. Con `en_proyeccion=True` no lleva el botón para ir a proyectar. Con `en_calculo=True` dice que los números son los del historial de hoy. Con `lineas_nuevas` ("Descuentos", F-A23) dice qué se agregó después de proyectar |
| `_datos_vigente(presupuesto)` (`web/views.py`) | Lo que "Proyección de unidades" muestra de la proyección vigente, o `{}` si no hay. Ahora se ve también con menos de 5 periodos; HU-34 y HU-10 deben tenerlo en cuenta |

Decisiones al construir:
- El cambio y la marca van en la misma transacción: se guardan los dos o ninguno.
- Editar un periodo marca solo si cambia alguna unidad, con el dato vacío como 0. Cambiar la etiqueta o guardar sin cambios no marca.
- Una categoría o un producto nuevos marcan todos los presupuestos de la empresa con proyección vigente, porque las líneas son de la empresa.
- Guardar precios, descuentos, contado, participación o disponibilidad no pone ni quita la marca.
- Con menos de 5 periodos, "Proyección de unidades" muestra por qué no se puede proyectar, el aviso y el último resultado, sin el formulario.
- Con negativos se ven los valores que no se guardaron, y el aviso dice que sigue guardada la proyección anterior.
- El aviso va aparte de `aviso_resumen`, que dice qué dato falta. Los dos pueden salir a la vez.
- Los cambios hechos en el admin no avisan. Las proyecciones guardadas antes de esta historia empiezan sin marca, hasta el siguiente cambio.
- Límites conocidos: si otra persona cambia el historial de la misma empresa justo mientras se guarda una proyección, la marca se puede perder. Si se borra en el admin la proyección vigente con el aviso puesto, el aviso sigue en el historial y en "Proyección de unidades" hasta proyectar otra vez.

### HU-10 Gráfico de tendencia

Responsable: Heidy. Puntos: 3. Depende de: HU-09 y HU-11. Épica: E3.

Historia: Como contador o gerente, quiero ver un gráfico con las ventas reales, la recta y la proyección, para entender la tendencia.

Criterios de aceptación:

1. Muestra los puntos históricos.
2. Muestra la recta y los periodos proyectados diferenciados.
3. Los ejes indican el periodo y la unidad de medida.

Además: va en "Proyección de unidades", al lado de la lista por periodo, o encima si no caben, y se dibuja con la proyección vigente; sin ella no aparece. Las ventas reales y las proyectadas se distinguen por el color y también por la forma. Funciona sin internet, por si falla la conexión en la presentación. La recta se dibuja completa, con `valores_tendencia` de HU-11. El gerente ve su gráfico en la app, con HU-23.

Se comprueba con el Caso 1: cinco puntos reales, la recta y tres puntos proyectados (1 240, 1 320 y 1 400). Sin modelos ni migraciones nuevas.

Tareas de ingeniería:

| Tarea | Nombre | Tipo | Horas | Responsable | Fechas |
|---|---|---|---|---|---|
| TI-10.1 | Datos del gráfico (puntos reales, recta y proyección) con pruebas | Desarrollo | 1 | Heidy | 31/12 |
| TI-10.2 | Gráfico en "Proyección de unidades" | Desarrollo | 3 | Heidy | 31/12 |

#### Implementado

Hecha el 28/12/2026. Pull request #69 (especificación, plan, TI-10.1, TI-10.2, revisión y cierre). Ficha: [HU-10](historias/HU-10.md).

TI-10.1 (Heidy): `obtener_grafico` en `core/servicios.py`, con los datos de cada periodo; pruebas con CP-03, CP-14, CP-31 y CP-34 en `core/tests.py`.

TI-10.2 (Heidy): gráfico en SVG en `web/templates/web/proyeccion/_grafico.html`, que "Proyección de unidades" incluye después de la fila para proyectar (F-A21); `_datos_grafico` y `_marcas_eje` en `web/views.py`; estilos en `web/static/web/css/estilos.css`; la letra de la web guardada en `web/static/web/fuentes/` (F-H3); pruebas en `web/tests.py`.

Lo que usan las historias siguientes:

| Elemento | Qué hace |
|---|---|
| `obtener_grafico(proyeccion)` (`core/servicios.py`) | Una fila por periodo, del primero vendido al último proyectado: `numero`, `etiqueta`, `real`, `recta` (sin redondear) y `proyectado`, con `None` donde no hay dato |
| `_datos_grafico(proyeccion)` (`web/views.py`) | Las posiciones y los textos del dibujo, listos para la plantilla. `_datos_vigente` los entrega en `grafico` |
| `_grafico.html` (`web/templates/web/proyeccion/`) | El gráfico. "Ver los valores del gráfico" está en `_valores_grafico.html`, debajo del gráfico y de la lista. La comparación de HU-34 va al final |
| `web/static/web/fuentes/` | La letra de la web, con su licencia (`OFL.txt`). La web ya no pide nada a internet, y una prueba lo comprueba: las historias siguientes no deben enlazar archivos de otros sitios |

Decisiones al construir:
- Las ventas reales son las del historial de hoy; la recta y lo proyectado, los guardados. Si el historial cambia después de proyectar, solo se mueve la venta real.
- Un periodo eliminado después de proyectar conserva su lugar, sin punto y con "—" en el eje. Uno registrado después sale solo como proyectado, hasta proyectar otra vez (CP-34).
- El gráfico sale siempre que se ve la proyección vigente, también con menos de 5 periodos. Con negativos no sale; con un horizonte no válido se sigue viendo el último guardado.
- En la tabla, la recta de un periodo proyectado es lo que se guardó. Redondearla otra vez, con la a y la b de 8 decimales, podría dar 1 menos.
- Las ventas reales son círculos oscuros y lo proyectado, rombos amarillos sobre un fondo claro: se distinguen también en blanco y negro.
- El eje de ventas usa valores redondos y no siempre empieza en 0, para que se note cuánto se aleja cada venta de la recta. Si todas las ventas son iguales, empieza en 0; baja de 0 solo si la recta lo hace.
- Si los nombres de los periodos no entran, se escriben salteados. Uno de más de 16 letras se corta en el eje, y va completo en el punto y en la tabla. En un celular el gráfico se desliza de lado, como las tablas.
- Límite conocido: `/api/docs/` todavía necesita internet, porque descarga su visor de otro sitio.
- Sin modelos, migraciones, URLs ni endpoints nuevos.

### HU-20 Iniciar y cerrar sesión en la app

Responsable: Rosa. Puntos: 3. Depende de: HU-18. Épica: E6.

Historia: Como gerente, quiero iniciar sesión una sola vez y mantenerla abierta, para consultar sin escribir mi contraseña cada vez.

Criterios de aceptación:

1. Credenciales válidas abren la pantalla principal y la sesión queda guardada.
2. Credenciales inválidas muestran un mensaje claro.
3. Un botón permite cerrar la sesión.

Además: TI-20.1 crea el proyecto en `android/` con la base que usan las demás historias: capas de MVVM, Retrofit, colores de la web y la dirección de la API, que es la del servidor local al desarrollar y la de Render en el APK. También agrega `android/keystore.properties` al `.gitignore`, la librería de los gráficos y los colores de las categorías (sección 8.2).

El inicio lleva las láminas y el cuadro que sube con el teclado (sección 8). Las láminas son un componente que recibe el dibujo, el título y el texto, para usarlo también en "Crea tu contraseña" (HU-35).

La sesión se guarda cifrada en el teléfono y la contraseña no se guarda nunca. El token se renueva solo. Si la renovación falla, o la consulta responde 401 justo después de renovar, la app vuelve al inicio de sesión con un aviso (sección 7.1). Los mensajes de un 401 los escribe la app, porque la librería de la API los envía en inglés.

El servidor gratis tarda cerca de un minuto en volver si nadie lo estaba usando (sección 9). Por eso la app espera hasta 90 segundos por respuesta y, si pasan más de 5, avisa que el servidor está iniciando. TI-20.2 lo deja listo para todas las consultas, porque con la sesión guardada la primera es la de "Mis empresas". Si aun así no responde, sigue HU-25.

Con una contraseña temporal, la app abre "Crea tu contraseña" (HU-35); hasta que esa pantalla exista, muestra el motivo que envía la API.

Casos de prueba: CP-24 y CP-26, vistos desde la app.

Tareas de ingeniería:

| Tarea | Nombre | Tipo | Horas | Responsable | Fechas |
|---|---|---|---|---|---|
| TI-20.1 | Proyecto Android base: MVVM, Retrofit, librería de gráficos, colores y dirección de la API | Desarrollo | 3 | Rosa | 28/12 |
| TI-20.2 | Iniciar, mantener y cerrar la sesión, con las láminas del inicio y pruebas | Desarrollo | 5 | Rosa | 28/12 al 30/12 |

#### Implementado

Hecha el 28/12/2026. Pull requests #61 (especificación, plan y TI-20.1), #64 (corrección de F-R3 y TI-20.2) y #68 (pruebas de aceptación, revisión y cierre). Ficha: [HU-20](historias/HU-20.md).

TI-20.1 (Rosa): proyecto `android/`, con el identificador `predicont.espoch`; la base que usan todas las pantallas (`Contenedor`, `ApiPredicont`, `Consultas`, `Respuesta`, `EmpresaRepositorio` y `PrincipalActivity`); los colores de la web y de las categorías, la letra y el tema; MPAndroidChart instalada; y la sección 9 del README, con cómo abrir, ejecutar y probar la app.

TI-20.2 (Rosa): inicio de sesión con las láminas (`InicioSesionFragment`, `AccesoViewModel`, `LaminasView`); "Mis empresas" con los nombres y el botón "Salir" (`EmpresasFragment`); sesión guardada con los tokens cifrados (`SesionRepositorio`, `SesionCifrada`); renovación automática (`InterceptorSesion`); franja de servidor lento (`AvisoServidor`); y mensajes de error (`Mensajes.kt`). Pruebas con CP-24 en `InterceptorSesionTest` y con CP-26 en `SesionRepositorioTest`.

Lo que usan las historias siguientes. Las rutas parten de `android/app/src/main/java/predicont/espoch/`; las que empiezan con `res/`, de `android/app/src/main/`:

| Elemento | Qué hace |
|---|---|
| `Contenedor` (`Contenedor.kt`) | Crea una sola vez los clientes de la API y los repositorios. Cada historia agrega aquí su repositorio, y la fábrica de su ViewModel lo toma de ahí |
| `ApiPredicont` (`datos/remoto/ApiPredicont.kt`) | Todas las direcciones de la API en una sola interfaz. Cada historia agrega las suyas |
| `Consultas` y `Respuesta` (`datos/remoto/Consultas.kt`, `datos/Respuesta.kt`) | Todo repositorio consulta con `consultas.consultar`, como `EmpresaRepositorio`. Devuelve `Exito`, `Rechazada` (código, motivo y motivos por campo), `SinInternet` o `SinRespuesta`; nunca una excepción |
| `SesionRepositorio` (`datos/SesionRepositorio.kt`) | El único lugar que abre y cierra la sesión: `iniciar`, `guardar` y `cerrar`. Al cambiar, `PrincipalActivity` elige sola la pantalla, así que HU-35 solo llama a `guardar(tokens)`. Todos los cierres pasan por la función privada `cerrar(porLaApi)`: ahí HU-25 agrega el borrado de sus datos |
| `InterceptorSesion` y `AvisoServidor` (`datos/remoto/`) | El token, su renovación y la franja de servidor lento funcionan para todas las consultas. Ninguna pantalla trata tokens ni respuestas 401 |
| `mensaje(respuesta)` (`pantallas/comun/Mensajes.kt`) | El texto de cada error, igual en toda la app |
| `LaminasView` (`pantallas/comun/`) y `fragment_acceso.xml` (`res/layout/`) | Las láminas y el diseño que comparten las pantallas de acceso. HU-35 pone dentro su formulario |
| `AccesoViewModel` (`pantallas/sesion/`) | Conserva en memoria el usuario y la contraseña recién escritos, para que HU-35 no los pida otra vez |
| "Mis empresas" (`pantallas/empresas/`) | Muestra los nombres y consulta cada vez que la pantalla vuelve a verse. HU-21 cambia los nombres por las tarjetas |
| `colores_categorias` (`res/values/colors.xml`), `estilos.xml` y `dimens.xml` | Los colores de los gráficos (HU-23), y los estilos y medidas que comparten las pantallas |

Decisiones al construir:
- La sesión se cierra sola únicamente si la API responde 401 al renovar o al repetir la consulta. Sin internet, sin respuesta o con un error del servidor sigue abierta, para que HU-25 pueda mostrar los datos guardados.
- Si varias consultas reciben 401 a la vez, el token se renueva una sola vez. Si se toca "Salir" mientras se renueva, los tokens nuevos se descartan.
- Los tokens se cifran con una clave de Android Keystore, el almacén seguro del teléfono, y nunca se guardan sin cifrar. Los datos de la app no se copian a la nube ni a otro teléfono.
- Al abrir o cerrar la sesión no queda ninguna pantalla detrás: después de "Salir", el atrás del celular no regresa a "Mis empresas".
- Al desarrollar, la app consulta a `http://127.0.0.1:8000/` con `adb reverse tcp:8000 tcp:8000`, y solo esa versión permite HTTP. IT-02 escribe la dirección de Render en `urlApiRender` (`android/gradle.properties`); mientras esté vacía, el APK final no se genera.
- Las versiones de las herramientas y las librerías son fijas (`android/gradle/libs.versions.toml`), y se compila con Java 21. No se aceptan las actualizaciones que sugiere Android Studio: a otra persona podría dejar de abrirle el proyecto.
- El identificador `predicont.espoch` (D-R4) no se puede cambiar después de repartir el APK.
- Cada historia crea su paquete dentro de `pantallas/` y su archivo `res/values/textos_<pantalla>.xml`, para que tres personas no toquen los mismos archivos.
- El grosor de la letra se elige en cada texto o en su estilo, nunca en el tema (F-R3).
- Sin empresas asignadas, la lista dice "Todavía no tienes empresas asignadas.".
- Límites conocidos: si se borra a un usuario en el admin, la API responde 500 al renovar (F-R4, de HU-18) y la app no cierra la sesión sola. Falta ver la app en Android 8.0 y con el servidor de Render.
- Sin cambios en Django: no hay modelos, migraciones ni endpoints nuevos.

### HU-35 Crear la contraseña en la app

Responsable: Rosa. Puntos: 3. Depende de: HU-18 y HU-20. Épica: E6.

Historia: Como gerente, quiero cambiar mi contraseña temporal desde la app, para empezar a usarla sin entrar a la web.

Criterios de aceptación:

1. Si la contraseña es temporal, la app muestra "Crea tu contraseña" en lugar de entrar.
2. La nueva se escribe dos veces y cumple las mismas reglas que en la web. Si algo falla, la app dice qué.
3. Al guardarla, el gerente entra directo a sus empresas y la temporal ya no sirve.
4. Sin la contraseña temporal correcta no se puede cambiar.

Además: la pantalla se abre cuando iniciar sesión responde 403, y usa el usuario y la contraseña temporal que el gerente acaba de escribir, que no se guardan en el teléfono. La app revisa que las dos sean iguales, que tengan 8 caracteres o más y que no sean solo números; las demás reglas las revisa la API con los validadores de Django (sección 7.2). Lleva láminas con consejos y sube con el teclado, como el inicio (sección 8).

La contraseña nueva no puede ser igual a la temporal, ni en la app ni en la web, porque quien creó la cuenta la conoce. Hoy la web permite repetirla: TI-35.1 lo corrige en las dos con la misma función. No hay modelos ni migraciones nuevas, porque se usa `debe_cambiar_clave`.

Casos de prueba: CP-26 y CP-30.

Tareas de ingeniería:

| Tarea | Nombre | Tipo | Horas | Responsable | Fechas |
|---|---|---|---|---|---|
| TI-35.1 | API para cambiar la contraseña temporal, con pruebas | Desarrollo | 2 | Heidy | 28/12 |
| TI-35.2 | Pantalla "Crea tu contraseña" en la app, con pruebas | Desarrollo | 2 | Rosa | 04/01 al 05/01 |

#### Implementado

Hecha el 30/12/2026. Pull requests #59 (especificación y plan), #65 (TI-35.1), #85 (plan de TI-35.2) y #86 (TI-35.2, pruebas de aceptación, revisión y cierre). Ficha: [HU-35](historias/HU-35.md).

TI-35.1 (Heidy): `POST /api/sesion/clave/` cambia la contraseña temporal y devuelve los tokens; la web usa las mismas reglas. Corrige también F-R1: la API ya no recorta los espacios de la contraseña. Pruebas con CP-30 en `CrearClaveTests` y con CP-26 en `ClaveTemporalTests` (`api/tests.py`); las reglas, en `PruebaClaveNueva` (`core/tests.py`); y la web, en `GerentesYClaveTemporalTests` (`web/tests.py`).

TI-35.2 (Rosa): si iniciar sesión responde 403, la app abre "Crea tu contraseña"; al guardarla, entra a "Mis empresas". Pruebas con CP-30 en `CrearClaveViewModelTest` y con CP-26 en `SesionRepositorioTest`; las reglas, en `ReglasClaveTest`; y el paso desde el inicio, en `AccesoViewModelTest`.

En la web y la API:

| Elemento | Qué hace |
|---|---|
| `validar_clave_nueva(usuario, actual, nueva)` (`core/servicios.py`) | Las reglas de Django y, mientras la contraseña sea temporal, no repetirla. Da todos los motivos a la vez |
| `cambiar_clave_temporal(usuario, actual, nueva)` (`core/servicios.py`) | Valida, guarda la contraseña y quita la marca de temporal. Si algo falla, no cambia nada |
| `CrearClave` (`api/views.py`) y `CrearClaveSerializer` (`api/serializers.py`) | El endpoint. No pide token |
| `CambiarClaveForm` (`web/forms.py`) | El formulario de Django con `validar_clave_nueva`. Lo usa `CambiarClaveView` |

En la app, las rutas parten de `android/app/src/main/java/predicont/espoch/`:

| Elemento | Qué hace |
|---|---|
| `CrearClaveFragment` y `CrearClaveViewModel` (`pantallas/sesion/`) | La pantalla, dentro de `fragment_acceso.xml`, y qué hacer con cada respuesta |
| `reglas(nueva, repetida)` (`pantallas/sesion/ReglasClave.kt`) | Cuáles de las tres reglas de la app se cumplen. No usa vistas |
| `SesionRepositorio.crearClave(usuario, temporal, nueva)` (`datos/`) | Envía el cambio. Con 200 guarda los tokens y abre la sesión; con un error no guarda nada |
| `claveTemporal` y `volverAlInicio(aviso)`, en `AccesoViewModel` (`pantallas/sesion/`) | Abren la pantalla y vuelven al inicio con un aviso |
| `consejo_larga`, `consejo_mezcla`, `consejo_datos` y `consejo_tuya` (`res/drawable/`) | Los dibujos de las láminas, hechos por Anthony |

Decisiones al construir:
- La API revisa en este orden y se detiene en el primer error: datos que faltan (400), usuario y temporal (401), si todavía es temporal (403) y las reglas (400).
- Repetir la temporal lo avisa la API, con su motivo, para que la regla esté en un solo lugar. Quien ya tiene una contraseña propia puede repetirla en la web, como antes.
- El 403 de `/api/sesion/` dice "Tu contraseña es temporal: crea la tuya para entrar.".
- Con un 401 la app vuelve al inicio y avisa que la temporal ya no sirve. Cubre el caso en que la contraseña cambió pero la respuesta no llegó.
- Mientras se envía, el atrás no hace nada y varios toques envían una sola vez.
- Las contraseñas quedan solo en memoria: ni Android ni la app las guardan en el teléfono.
- Límites conocidos: en 360 x 640 las láminas se ven sin el dibujo, y con la letra en 1,3 o más se ocultan. Falta ver la app en Android 8.0 y con el servidor de Render, y escuchar la pantalla con el lector de pantalla.
- Sin modelos ni migraciones nuevas.

### HU-21 Resumen en la app

Responsable: Rosa. Puntos: 5. Depende de: HU-19 y HU-20. Épica: E6.

Historia: Como gerente, quiero elegir una empresa y ver el resumen del presupuesto, para conocer las ventas proyectadas desde mi celular.

Criterios de aceptación:

1. Lista solo las empresas asignadas.
2. Muestra unidades y dinero de los periodos proyectados, el crecimiento y la categoría líder, con los mismos valores de la web.
3. Se llega al resumen en 3 toques o menos tras abrir la app.

Además: con la sesión guardada, la app abre en la lista de empresas y con un toque se llega al resumen. "Mis empresas" muestra cómo viene cada una: pide el `/resumen/` de las que tienen proyección, y cada tarjeta se llena apenas llega su respuesta. Si una falla, se ve solo su nombre y se puede abrir igual. No se suman las empresas entre sí, porque pueden tener distinto tipo de periodo. La que no tiene proyección lo dice (`tiene_proyeccion`).

El resumen sale de `/resumen/` y los números se escriben igual que en la web ("152 262,00"). El porcentaje de contado sale de `/presupuesto/` y el de crédito es el resto hasta 100. Con un solo periodo proyectado no hay crecimiento y esa línea no aparece.

La cabecera con el botón "Mis empresas" y el atrás del celular siguen la sección 8.2 y sirven para las cuatro pestañas.

Un dato en `null` se ve como "—", con el `mensaje` de la API. Si `pendiente_recalculo` es `true`, avisa que el historial cambió y que se ve el último resultado confirmado.

Casos de prueba: CP-11 y CP-12, con los valores del Caso 1 en la app, y CP-20.

Tareas de ingeniería:

| Tarea | Nombre | Tipo | Horas | Responsable | Fechas |
|---|---|---|---|---|---|
| TI-21.1 | "Mis empresas", cabecera, menú inferior con las cuatro pestañas y consultas a la API | Desarrollo | 3 | Rosa | 30/12 |
| TI-21.2 | Pestaña "Resumen", con pruebas | Desarrollo | 4 | Rosa | 31/12 |

#### Implementado

Hecha el 29/12/2026. Pull requests #72 (especificación, plan, TI-21.1 y corrección de F-R5) y #73 (corrección de F-R6, TI-21.2, pruebas de aceptación, revisión y cierre). Ficha: [HU-21](historias/HU-21.md).

TI-21.1 (Rosa): las cuatro consultas de una empresa (`EmpresaRepositorio`); "Mis empresas", con una tarjeta por empresa (`EmpresasFragment`, `EmpresasAdapter`); la empresa abierta, con la cabecera, el menú y las cuatro pestañas (`EmpresaFragment`, `EmpresaViewModel`); y las piezas comunes (`Formato.kt`, `BarrasView`, `colorCategoria` y los estilos). Pruebas con CP-11, CP-12 y CP-20 en `ConsultasDeEmpresaTest`; lo que se lee en la tarjeta, en `TarjetaTest`.

TI-21.2 (Rosa): la pestaña "Resumen" (`ResumenFragment`, `TextosResumen`), con los avisos, el total, las barras, el cobro y los cuatro datos del final. Pruebas con CP-11, CP-12, CP-20 y CP-34 en `TextosResumenTest`.

Lo que usan las historias siguientes. Las rutas parten de `android/app/src/main/java/predicont/espoch/`; las que empiezan con `res/`, de `android/app/src/main/`; y las que empiezan con `android/`, de la raíz del repositorio:

| Elemento | Qué hace |
|---|---|
| `empresaViewModel()` y `EmpresaViewModel` (`pantallas/empresas/`) | Lo que se sabe de la empresa abierta: `empresa` y, en `estado`, `resumen`, `presupuesto`, `datos`, `proyeccion`, `cargando` y `mensaje`. Cada dato está en `null` hasta que llega. Las pestañas solo dibujan: no consultan a la API |
| `EmpresaRepositorio` (`datos/`) | Las consultas `empresas`, `resumen`, `presupuesto`, `datos` y `proyeccion`. Todo lo que la app sabe de una empresa pasa por aquí: aquí lo guarda HU-25 |
| `EmpresaFragment` (`pantallas/empresas/`) | La cabecera, el menú, la barra de carga y el mensaje de error, iguales para las cuatro pestañas. HU-25 agrega aquí la fecha y "Reintentar" |
| `DetalleFragment` (`pantallas/detalle/`) y `ConfiabilidadFragment` (`pantallas/confiabilidad/`) | Las pestañas que llenan HU-22 y HU-24, cada una con su diseño y su archivo de textos. Cada historia cambia solo los archivos de la suya |
| `Formato.kt` (`pantallas/comun/`) | Escribe los números, los porcentajes y los periodos igual en toda la app: ninguna pantalla los escribe por su cuenta. Un dato en `null` sale como "—" |
| `BarrasView` (`pantallas/comun/`) | Una barra por periodo, con la altura desde 0 y textos arriba y abajo. HU-22 y HU-24 hacen las suyas, porque van apiladas o llevan una línea encima |
| `colorCategoria(posicion)` (`pantallas/comun/Categorias.kt`) | El color según el lugar de la categoría en `/datos/`; desde la sexta, el de "Otras" |
| `TextoConFlecha` (`pantallas/comun/`) | Una línea con la flecha y el color de cuánto sube o baja |
| Estilos `Pregunta`, `Explicacion`, `Recuadro`, `Aviso`, `NombreDato` y `Dato` (`res/values/estilos.xml`) | Las partes que se repiten en las pestañas. En el archivo, sus nombres empiezan con `Widget.Predicont.` |
| `Casos` (`android/app/src/test/java/predicont/espoch/Casos.kt`) | Las respuestas de la API de los Casos 1 y 2, y del Caso 1 sin el precio de Niños, para las pruebas de cualquier pantalla |

Decisiones al construir:
- Al abrir una empresa, y cada vez que se vuelve a la app, se hacen las cuatro consultas a la vez; al cambiar de pestaña, ninguna. Mientras llega la respuesta se sigue viendo lo anterior.
- Si falla una consulta, se ve lo que sí llegó y un solo mensaje, debajo de la cabecera. Con un 403 o un 404 se borra lo que se veía y sale el motivo de la API: se perdió el acceso, o la empresa o su proyección ya no existen.
- La app no calcula montos, unidades ni indicadores: solo resta de 100 el porcentaje de contado. Los montos se leen como `BigDecimal` y pasan a `Float` solo para dibujar.
- `Formato.kt` redondea con `HALF_UP`, como la web. Por sí solo, Android redondea la mitad al par.
- Los montos no se parten en dos líneas: si uno no entra, se achica su letra. En las tarjetas, las barras se angostan hasta que entran todas; en "Resumen", si no entran, se deslizan de lado.
- El botón "Mis empresas" baja a otra fila si al lado se partiría una palabra del nombre de la empresa (F-R6).
- "Salir" y el menú no responden durante el primer medio segundo, para que un doble toque en la pantalla anterior no los active.
- Se agregó la librería `navigation-ui`, de la misma versión que Navigation, para unir el menú con las pestañas.
- Límites conocidos: falta ver la app en Android 8.0 y con el servidor de Render.
- Sin cambios en Django: no hay modelos, migraciones ni endpoints nuevos.

### HU-22 Detalle por categoría y producto en la app

Responsable: Rosa. Puntos: 3. Depende de: HU-21. Épica: E6.

Historia: Como gerente, quiero ver el detalle por categoría, producto y periodo, para analizar qué aporta más.

Criterios de aceptación:

1. Muestra unidades y ventas brutas por categoría y producto.
2. Permite cambiar de periodo.
3. Los totales cuadran con el resumen.

Además: usa `/datos/` para lo ya vendido y `/presupuesto/` para lo que está por vender. Arriba van las barras de todos los periodos, en unidades y apiladas por categoría; al tocar una se ve su detalle abajo. La pestaña se llama "Por mes" o según el tipo de periodo (sección 8.2).

Un periodo por vender muestra, en cada categoría, las unidades, su parte del total, las ventas brutas, el descuento si lo tiene y la diferencia con el último periodo vendido. Los productos van dentro de su categoría, con su parte de ella. La categoría con más ventas brutas en ese periodo lleva la etiqueta "Más dinero". Un periodo ya vendido muestra solo las unidades.

El total del periodo es el que entrega la API y el subtotal de una categoría es la suma de sus productos. Si no hay reparto o falta un precio, muestra el `mensaje`.

Casos de prueba: CP-09 y CP-11, con los valores de los Casos 1 y 2 en la app, y CP-34.

Tareas de ingeniería:

| Tarea | Nombre | Tipo | Horas | Responsable | Fechas |
|---|---|---|---|---|---|
| TI-22.1 | Pestaña "Por mes", con pruebas | Desarrollo | 7 | Rosa | 02/01 al 03/01 |

#### Implementado

Hecha el 29/12/2026. Pull request #76 (especificación, plan, TI-22.1, corrección de F-R7, pruebas de aceptación, revisión y cierre). Ficha: [HU-22](historias/HU-22.md).

TI-22.1 (Rosa): la pestaña "Por mes" (`DetalleFragment`), con las barras de todos los periodos, apiladas por categoría, y abajo el detalle del elegido, con sus categorías y productos. Pruebas con CP-09, CP-11, CP-17, CP-20 y CP-34 en `DetalleTest`; el periodo elegido, en `DetalleViewModelTest`.

Las rutas parten de `android/app/src/main/java/predicont/espoch/`:

| Elemento | Qué hace |
|---|---|
| `columnas` y `detalle` (`pantallas/detalle/Detalle.kt`) | Arman lo que dibuja cada barra y todo lo que se lee de un periodo. No usan vistas, y por eso se prueban con los valores exactos |
| `DetalleViewModel` (`pantallas/detalle/`) | El periodo elegido. Se conserva al cambiar de pestaña y no cambia el de "Gráficos" |
| `ColumnasAdapter`, `Grupos` y `BarraApiladaView` (`pantallas/detalle/`) | La lista de barras que se desliza de lado, con los títulos "Ya vendido" y "Por vender" |
| `DosPartesLayout` (`pantallas/detalle/`) | Pone el nombre y el monto lado a lado; si no entran, el monto baja a otra línea |
| `PeriodoPresupuesto.descuentoDe(categoriaId, productoId)` (`pantallas/comun/Periodos.kt`, de HU-23) | El descuento del periodo, de una categoría o de un producto; `null` si falta alguno |

Decisiones al construir:
- La pestaña abre en el primer periodo por vender, con el último vendido a la vista si entra.
- Solo se crean las barras que se ven, para que sirva igual con más de 100 periodos.
- Los totales, los montos y las unidades son los de la API. La app solo suma los productos de una categoría, resta para comparar con el último periodo vendido y saca qué parte es cada línea.
- La diferencia de un producto va corta ("+6", "−6" o "Igual"); la del periodo y la de una categoría llevan la frase completa y la flecha.
- En las barras, desde la sexta categoría van juntas como "Otras". En el detalle, cada una lleva su nombre.
- El `mensaje` de la API sale si el periodo no tiene líneas o si faltan sus ventas brutas. Si solo falta el porcentaje de contado, no, porque la pestaña no lo usa. Si falta un precio, las unidades se ven igual.
- "Más dinero" va en la primera si hay empate, y en ninguna si falta un precio o todas están en 0.
- `TextView.mostrar(diferencia)`, de HU-23, usa `TextoConFlecha`, para que la flecha tenga una sola pieza. Heidy lo confirmó y "Gráficos" se ve igual.
- Límites conocidos: falta ver la app en Android 8.0 y con el servidor de Render, y escuchar la pestaña con TalkBack.
- Sin cambios en Django: no hay modelos, migraciones ni endpoints nuevos.

### HU-25 Manejo de errores y falta de conexión

Responsable: Rosa. Puntos: 3. Depende de: HU-21. Épica: E6.

Historia: Como gerente, quiero mensajes claros cuando no hay conexión, para saber qué ocurre y reintentar.

Criterios de aceptación:

1. Sin red se muestra un aviso y el botón de reintentar.
2. Se muestra el último dato consultado con su fecha.
3. La app no se cierra ante errores de la API.

Además: guarda en el teléfono la última respuesta de cada empresa con su fecha y hora, para "Mis empresas" y las cuatro pestañas, y la borra al cerrar la sesión. "Reintentar" vuelve a consultar: si hay conexión, el aviso desaparece y se ven los datos nuevos. El mensaje distingue entre no tener internet y que el servidor no responda. Si no hay nada guardado, muestra solo el aviso y el botón.

Caso de prueba: CP-28.

Tareas de ingeniería:

| Tarea | Nombre | Tipo | Horas | Responsable | Fechas |
|---|---|---|---|---|---|
| TI-25.1 | Avisos, reintento y último dato guardado, con pruebas | Desarrollo | 4 | Rosa | 03/01 al 04/01 |

#### Implementado

Hecha el 30/12/2026. Pull request #85 (especificación, plan, TI-25.1, pruebas de aceptación, revisión y cierre). Ficha: [HU-25](historias/HU-25.md).

TI-25.1 (Rosa): si no se puede consultar, "Mis empresas" y las cuatro pestañas muestran lo último consultado, con su fecha y hora, el motivo y el botón "Reintentar". Pruebas con CP-28 en `EmpresaViewModelTest` y `EmpresasViewModelTest`; el guardado y el borrado, en `UltimosDatosTest`, `DatosGuardadosTest` y `SesionRepositorioTest`; los textos, en `AvisoTest`; y el cifrado, en el teléfono, en `DatosCifradosTest`.

Las rutas parten de `android/app/src/main/java/predicont/espoch/`:

| Elemento | Qué hace |
|---|---|
| `UltimosDatos` (`datos/`) | Guarda la lista de empresas, los resúmenes y las cuatro respuestas de cada empresa abierta (`DatosCompletos`), con su fecha. Descarta lo que llega después de cerrar la sesión |
| `DatosCifrados` y `AlmacenDatos` (`datos/local/`) | Un archivo cifrado por cada dato, en la carpeta privada de la app y fuera de las copias de Android. Al borrar todo, se borra también la clave |
| `Cifrador` (`datos/local/`) | Cifra con una clave de Android Keystore. Es el código que estaba dentro de `SesionCifrada`, que ahora lo usa |
| `EmpresaRepositorio.completos(id, alLlegar)` (`datos/`) | Hace las cuatro consultas de una empresa a la vez y las guarda juntas |
| `alCerrar`, en `SesionRepositorio` (`datos/`) | Borra los datos en todos los cierres, antes de volver al inicio de sesión, y al empezar sin una sesión |
| `Aviso` y `avisoDe` (`pantallas/comun/Aviso.kt`) | Deciden el título, el texto, la fecha y si lleva botón. No usan vistas |
| `AvisoView` (`pantallas/comun/`) | El recuadro. Ocupa como máximo la mitad del lugar; si no entra, se desliza por dentro |

Decisiones al construir:
- Los avisos son tres: "No hay conexión a internet", "El servidor no responde" y "El servidor tuvo un problema". El último también sale si la respuesta no se entiende.
- Al abrir se ve enseguida lo guardado y después se cambia por lo nuevo. Si tarda más de 5 segundos, un aviso amarillo dice de cuándo es lo que se ve.
- Si falla una de las cuatro consultas, se ven las cuatro guardadas, sin mezclar fechas. Si no hay guardadas, lo que llegó y "Falta una parte de los datos.".
- Con un 403 o un 404 se borra lo guardado de esa empresa y sale el motivo de la API, sin "Reintentar".
- No se descargan empresas que no se abrieron, y nada se consulta solo al volver la conexión: se usa "Reintentar" o se vuelve a la app.
- Límites conocidos: con la letra en 1,3 o más y una pantalla de 360 x 640, hay que deslizar dentro del aviso para ver completo el botón. Falta ver la app en Android 8.0 y con el servidor de Render, y escuchar el aviso con el lector de pantalla.
- Sin cambios en Django: no hay modelos, migraciones ni endpoints nuevos.

### HU-23 Gráficos en la app

Responsable: Heidy. Puntos: 5. Depende de: HU-21 y HU-24 (solo el plegable). Épica: E6.

Historia: Como gerente, quiero ver los gráficos de tendencia y de participación en la app, para entender la evolución de las ventas.

Criterios de aceptación:

1. Muestra históricos y proyección en el gráfico de tendencia.
2. Muestra la participación en un gráfico circular.
3. Se adaptan al tamaño de la pantalla.

Además: van en la pestaña "Gráficos". Arriba hay botones fijos: Todo, cada categoría y, si la categoría elegida tiene productos, una segunda fila con ellos. La selección manda en toda la pantalla, así que las dos gráficas cambian a la vez; tocar una parte del círculo también cambia la selección.

El de tendencia usa `/datos/` y `/presupuesto/`. Muestra las unidades de cada periodo, lo vendido en gris y lo que está por vender en amarillo; al tocar o arrastrar se lee el valor de ese periodo y su diferencia con el último vendido. No dibuja la recta completa, que está en la web (HU-10).

El circular suma todos los periodos por vender y se ve en unidades o en dinero (ventas brutas), porque la categoría que más vende puede no ser la que más dinero deja (CP-32). Lo que no está elegido queda en gris. Si no hay reparto, muestra el `mensaje` de la API en lugar de los gráficos por categoría; si falta un precio, lo muestra en "Dinero" y las unidades se ven igual.

"Ver cómo se calculó" va al final, empieza cerrado y al abrirse la pantalla baja para mostrarlo. Usa el plegable que crea TI-24.1 e indica la ecuación, como pide la guía. Explica lo que esté elegido:

| Elegido | Qué muestra |
|---|---|
| Todo | La `ecuacion` de `/proyeccion/`, qué es X y la cuenta del periodo: a + b × X (con signo menos si b es negativa), con hasta 2 decimales en el resultado, y las unidades a las que se redondea |
| Categoría sin productos | Su `participacion` y la cuenta sobre el total del periodo |
| Categoría con productos | Cuántas unidades del total son suyas y el porcentaje del círculo. No lleva la participación con decimales, porque la API entrega la de cada producto dentro de su categoría y no la de ella |
| Producto | Su `participacion` dentro de la categoría y la cuenta sobre las unidades de esa categoría |
| Periodo ya vendido | Que es el dato real y no se calcula |

Si la cuenta difiere en 1 de las unidades de la API, es por el remanente que recibe la última línea (paso 8 de la sección 5): se muestran las de la API.

Casos de prueba: CP-32, CP-33 y CP-34.

Tareas de ingeniería:

| Tarea | Nombre | Tipo | Horas | Responsable | Fechas |
|---|---|---|---|---|---|
| TI-23.1 | Gráfico de tendencia, con los botones por categoría y producto, y "Ver cómo se calculó" | Desarrollo | 6 | Heidy | 02/01 al 03/01 |
| TI-23.2 | Gráfico circular en unidades y en dinero, con pruebas | Desarrollo | 3 | Heidy | 03/01 al 04/01 |

#### Implementado

Hecha el 30/12/2026. Pull requests #74 (especificación, plan y TI-23.1), #75 (TI-23.2 y corrección de F-H6), #77 (resultados de tres pruebas de aceptación) y #82 (el plegable, las otras dos pruebas de aceptación, revisión y cierre). Ficha: [HU-23](historias/HU-23.md).

TI-23.1 (Heidy): los botones por categoría y producto, la tendencia y "Ver cómo se calculó", dentro del plegable de HU-24. Pruebas con CP-33 en `CuentaTest` y con CP-34 en `PeriodosTest` y `TendenciaTest`.

TI-23.2 (Heidy): el círculo en unidades y en dinero, con su lista. Pruebas con CP-32 en `CirculoTest`.

Las rutas parten de `android/app/src/main/java/predicont/espoch/`:

| Elemento | Qué hace |
|---|---|
| `GraficosViewModel` y `Seleccion` (`pantallas/graficos/`) | La categoría, el producto y el periodo elegidos, y si el círculo va en dinero. Está en un solo lugar, y por eso todo cambia a la vez |
| `yaVendidos`, `unidadesDe`, `ventasBrutasDe` y `Diferencia` (`pantallas/comun/Periodos.kt`) | Qué periodos se muestran como vendidos (CP-34), las sumas de una categoría o de un producto, y la comparación con el último vendido. También los usa HU-22 |
| `hastaDecimales` (`pantallas/comun/Formato.kt`) | Un número con los decimales que tenga, hasta un máximo y sin ceros de más |
| `Tendencia.kt`, `Circulo.kt` y `Cuenta.kt` (`pantallas/graficos/`) | Todo lo que se lee y lo que se dibuja. No usan vistas, y por eso se prueban con los valores exactos |
| `TendenciaView`, `CirculoView` y `CirculoConLista` (`pantallas/graficos/`) | El dibujo, sobre MPAndroidChart, y el toque. La lista del círculo va al lado o, si no entra, debajo |

Decisiones al construir:
- El toque lo atienden las vistas y no la librería. En la tendencia cuenta solo la distancia de lado; en el círculo, solo el anillo. Arrastrar hacia abajo mueve la pantalla.
- Si no entran los nombres de todos los periodos, sale uno cada tantos; el elegido se ve siempre. Con más de 20 periodos solo se dibuja el punto del elegido.
- Una categoría es una sola parte del círculo y se separa en sus productos solo si hay uno elegido. Una en 0 sale en la lista y no en el círculo.
- La categoría elegida que está en "Otras" sale aparte, en un gris más oscuro.
- El lugar de la lista se decide con la fila más ancha de toda la empresa, para que el círculo no se mueva al elegir. Por lo mismo, la pantalla se ajusta cuando aparece la fila de productos.
- En "Dinero" se aclara "Ventas brutas, antes de los descuentos.", porque "Resumen" muestra las netas.
- Una categoría o un producto agregado después de proyectar conserva su botón, y una frase dice que saldrá al proyectar otra vez.
- "Ver cómo se calculó" no aparece si falta con qué escribir la cuenta. Al cambiar lo elegido sigue abierto; al volver a la pestaña, empieza cerrado.
- Límites conocidos: una categoría de menos del 0,5 % sale con "0 %"; y falta ver la app en un teléfono de verdad, en Android 8.0 y con el servidor de Render, y escuchar la pestaña con un lector de pantalla.
- Sin cambios en Django: no hay modelos, migraciones ni endpoints nuevos.

### HU-24 Confiabilidad y cálculo en la app

Responsable: Anthony. Puntos: 3. Depende de: HU-21 y HU-11. Épica: E6.

Historia: Como gerente, quiero ver qué tan confiable es la proyección y, si lo deseo, cómo se calculó, para confiar en los números.

Criterios de aceptación:

1. Muestra la confiabilidad como Alta, Media o Baja.
2. Una sección plegable "Ver cómo se calculó" muestra la ecuación y el procedimiento.
3. Los valores coinciden con la web.

Además: va en la pestaña "Confiabilidad" y usa `/proyeccion/`. Un medidor marca el R² en porcentaje, sin decimales, sobre las zonas Baja, Media y Alta. El nivel es siempre el de la API: si el redondeo se ve en otra zona (por ejemplo 89,96 %, que es Media), el porcentaje se muestra con 2 decimales.

"¿Por qué es alta?" (o media, o baja) lo explica con los datos de la empresa: una barra por periodo vendido con la línea de tendencia encima, que se tocan para comparar lo vendido con lo que marcaba la tendencia, y que abre en el que más se alejó; el porcentaje de los cambios que sigue la tendencia; y con cuántos periodos se calculó. La primera razón depende del nivel:

| Nivel | Primera razón | Consejo del medidor |
|---|---|---|
| Alta | Las ventas van casi sobre la línea | Buena guía para planificar |
| Media | Las ventas siguen la línea, con algunas variaciones | Úsala como referencia |
| Baja | Las ventas se alejan mucho de la línea | Úsala con cuidado: conviene revisar el historial |

Con `NO_APLICA` no hay medidor: se ve el motivo. En `null`, "—" y el aviso de que hay que proyectar otra vez en la web. La línea de tendencia puede quedar por debajo de 0 en los primeros periodos, y la app debe poder dibujarla.

"Ver cómo se calculó" empieza cerrado, queda como componente para usarlo también en Gráficos (HU-23) y muestra el R² con 4 decimales, la ecuación, n, ΣX, ΣY, ΣX², ΣXY, b y a.

Casos de prueba: CP-01, CP-02, CP-06 y CP-31, vistos desde la app.

Tareas de ingeniería:

| Tarea | Nombre | Tipo | Horas | Responsable | Fechas |
|---|---|---|---|---|---|
| TI-24.1 | Pestaña "Confiabilidad", con pruebas | Desarrollo | 6 | Anthony | 02/01 al 03/01 |

#### Implementado

Hecha el 29/12/2026. Pull requests #78 (especificación y plan general), #79 (plan de la tarea y el plegable) y #80 (la pestaña, corrección de F-A17, pruebas de aceptación, revisión y cierre). Ficha: [HU-24](historias/HU-24.md).

TI-24.1 (Anthony): la pestaña "Confiabilidad" (`ConfiabilidadFragment`), con el medidor, "¿Por qué es alta?" (o media, o baja) con las barras y la línea de tendencia, "¿Qué significa cada nivel?" y "Ver cómo se calculó". Pruebas con CP-01, CP-02, CP-06, CP-14 y CP-31 en `ConfiabilidadTest`; el plegable, en `PlegableLayoutTest`, que necesita el emulador.

Las rutas parten de `android/app/src/main/java/predicont/espoch/`:

| Elemento | Qué hace |
|---|---|
| `PlegableLayout` (`pantallas/comun/`) | Un título que abre y cierra lo que se escribe adentro en el XML. El título va en `app:titulo`. Empieza cerrado y, al abrirse, la pantalla baja para mostrarlo. Es también para "Gráficos": falta conectarlo ahí, en HU-23 |
| `Nivel` (`pantallas/confiabilidad/Confiabilidad.kt`) | Los tres niveles, con sus textos y su signo. Es el único lugar de la app con los límites 0,90 y 0,70 |
| `confiabilidad`, `comparacion`, `escala`, `calculo` y `queSignifica` (el mismo archivo) | Arman todo lo que se lee y las alturas de lo que se dibuja. No usan vistas, y por eso se prueban con los valores exactos |
| `MedidorView` y `MedidorConTexto` (`pantallas/confiabilidad/`) | El medidor con su aguja y, al lado, el nivel y el consejo; si no entran, van debajo |
| `BarrasAdapter`, `BarraVendidaView` y `LineaTendencia` (`pantallas/confiabilidad/`) | Las barras, que se deslizan de lado, y la línea de tendencia encima |
| `conCuatroDecimales` (`pantallas/comun/Formato.kt`) | Siempre 4 decimales, sin separar los miles, como la ecuación de la API |

Decisiones al construir:
- El nivel es siempre el de la API. Los límites de `Nivel` solo sirven para dibujar las zonas, escribir los textos y elegir los decimales del porcentaje.
- Si el porcentaje redondeado cae en otra zona, lleva 2 decimales y, si todavía cae en otra, los que hagan falta hasta 4.
- La diferencia es la resta de los dos enteros de la API: "20 menos", "10 más" o "Igual". Si hay empate en el que más se alejó, abre en el primero.
- La línea es una recta del primer al último valor de `tendencia`. Unirlos uno por uno la quebraría, porque llegan redondeados.
- Con una tendencia negativa la base baja, y las barras siguen naciendo en 0.
- Los signos de las razones: visto verde en Alta, raya gris en Media y aviso rojo en Baja, siempre con su texto.
- Sin R², "Ver cómo se calculó" sigue a la vista con los demás valores, y en el R² dice "No aplica" o "—". "¿Por qué es…?" no sale. Un nivel que la app no conozca se trata como `null`.
- Si el historial cambió después de proyectar, se ve lo que entrega la API. El aviso de recalcular sale en "Resumen".
- Al volver a entrar, la pestaña empieza otra vez en el periodo que más se alejó y con los plegables cerrados.
- Límites conocidos: falta ver la app en Android 8.0 y con el servidor de Render, y escuchar la pestaña con TalkBack.
- Sin cambios en Django: no hay modelos, migraciones ni endpoints nuevos.

### IT-02 Despliegue y APK

Responsable: Anthony. Puntos: 8. Depende de: HU-21 (solo el APK). Épica: E0.

Ítem técnico: desplegar la web y la API en Render y generar el APK firmado, con un límite de intentos al iniciar sesión en la API.

Criterios de terminado:

1. La web y la API responden en una dirección pública con HTTPS.
2. El APK firmado se instala en un teléfono y consulta la API publicada.
3. El sexto intento de inicio de sesión en un minuto responde 429.

Además: el despliegue sigue la sección 9. El límite es de 5 intentos por minuto para cada usuario y dirección, en `/api/sesion/` y en `/api/sesion/clave/` (HU-35); la app muestra el motivo. Sus tareas empiezan en TI-02.3 porque HU-02 ya usó TI-02.1 y TI-02.2; su ficha es `docs/historias/IT-02.md`.

Las contraseñas de la clave de firma van en `android/keystore.properties`, que tampoco se sube: TI-20.1 lo agrega al `.gitignore`.

Casos de prueba: CP-21, CP-22 y CP-29 en la dirección publicada.

Tareas de ingeniería:

| Tarea | Nombre | Tipo | Horas | Responsable | Fechas |
|---|---|---|---|---|---|
| TI-02.3 | Límite de intentos de inicio de sesión en la API, con pruebas | Desarrollo | 2 | Anthony | 03/01 |
| TI-02.4 | Preparar la configuración de producción y publicar la web y la API | Desarrollo | 4 | Anthony | 29/12 al 31/12 |
| TI-02.5 | APK firmado, uno solo: se genera otro únicamente si la app cambia | Desarrollo | 3 | Anthony | 03/01 al 05/01 |

#### Implementado

Hecha el 02/01/2027. Pull requests #94 (especificación, plan general y TI-02.4), #95 (TI-02.3), #96 (TI-02.5) y #98 (Release, PA-02.5, revisión y cierre). Ficha: [IT-02](historias/IT-02.md).

La web y la API están en `https://predicont.onrender.com/`. El APK está en el Release [v1.0](https://github.com/aadrian56/predicont/releases/tag/v1.0), creado desde `main`.

TI-02.3 (Anthony): el sexto intento en un minuto responde 429 con su motivo, en `/api/sesion/` y en `/api/sesion/clave/`. Pruebas con CP-29 en `LimiteSesionTests` (`api/tests.py`).

TI-02.4 (Anthony): ajustes de producción, construcción en Render y superadministrador inicial. Pruebas en `PruebaSuperadminInicial` y `PruebaAjustesProduccion` (`core/tests.py`). CP-21 y CP-22 se comprobaron en la dirección publicada (PA-02.7).

TI-02.5 (Anthony): firma del APK final, con los datos de `android/keystore.properties`. Se probó en un teléfono, descargado desde el Release (PA-02.5).

| Elemento | Qué hace |
|---|---|
| `LimiteSesion` y `ConLimiteDeIntentos` (`api/limites.py`) | Cuentan los intentos por usuario, dirección y endpoint. El número está en `DEFAULT_THROTTLE_RATES` (`config/settings.py`) |
| `direccion_cliente(request)` (`api/limites.py`) | La dirección real, de `CF-Connecting-IP`. `X-Forwarded-For` no se usa, porque se puede falsificar |
| Bloque `if not DEBUG` (`config/settings.py`) | WhiteNoise, `SECURE_PROXY_SSL_HEADER` y cookies seguras |
| `build.sh` | Instala, junta los estáticos, migra y corre `crear_superadmin`. `.gitattributes` le asegura saltos de línea LF |
| `crear_superadmin_inicial(nombre, clave)` (`core/servicios.py`) | Crea el primer superadministrador. Si ya hay uno, no cambia nada |
| `faltaFirma` (`android/app/build.gradle.kts`) | Sin la clave no se genera el APK final y se dice el motivo. Las pruebas y el APK de desarrollo no la necesitan |

Decisiones al construir:

- Gunicorn corre con un solo proceso y cuatro hilos, porque los intentos se cuentan en la memoria del proceso. Con más procesos, el límite fallaría.
- Cada endpoint lleva su propia cuenta, y cuentan también los intentos correctos. El inicio de sesión de la web no tiene límite.
- Se generó un solo APK, el final. Solo se genera otro si cambia la app, y en ese caso sube `versionCode`.
- La base de Render usa PostgreSQL 18 y vence el 01/02/2027.

### Tareas comunes del Sprint 3

Responsable del cierre: Anthony. Siguen las mismas reglas que las del Sprint 1: no tienen ficha y su resultado se registra en `docs/ESTADO.md`. La numeración continúa desde TI-00.5.

| Tarea | Nombre | Tipo | Horas | Responsable | Fechas |
|---|---|---|---|---|---|
| TI-00.6 | Prueba completa en la web publicada y en la app con los Casos 1, 2 y 3, tiempos de respuesta y correcciones | Corrección | 4 | Heidy | 06/01 |
| TI-00.7 | Manual técnico: arquitectura, API, instalación y despliegue, y unión del documento | Otra | 3 | Anthony | 03/01 al 05/01 |
| TI-00.11 | Manual técnico: clases y modelo de datos (con el diagrama actualizado por HU-28), pantallas y desarrollo de los sprints | Otra | 3 | Heidy | 04/01 al 05/01 |
| TI-00.8 | Manual de usuario de la web y de la app | Otra | 5 | Rosa | 05/01 al 06/01 |
| TI-00.9 | Informe de cierre; lo escriben los tres y lo une Anthony | Otra | 3 | Anthony | 06/01 al 07/01 |
| TI-00.10 | Cierre del Sprint 3: tablero, documento, burndown, Sprint Review 3, Retrospectiva 3 y pull request de `entrega-sprint-3` a `main` | Otra | 3 | Anthony | 07/01 al 08/01 |

### 10.4 Reserva

Historias: HU-17, HU-16, HU-26, HU-07, HU-27 y HU-32 (29 puntos). HU-06 fue eliminada el 18/12/2026.

HU-17 y HU-16 las adelanta Heidy durante el Sprint 3, primero HU-17, pero no pertenecen a ese sprint ni suman a sus puntos. Su especificación está a continuación. La de las demás está pendiente.

### HU-17 Exportar el resumen

Responsable: Heidy. Puntos: 3. Depende de: HU-15. Épica: E4.

Historia: Como contador, quiero exportar el resumen a PDF o Excel desde la web, para compartirlo fuera del sistema.

Criterios de aceptación:

1. El archivo contiene el resumen completo.
2. Los valores coinciden con la pantalla.
3. El nombre del archivo incluye la empresa y la fecha.

Además: se entrega como un reporte en PDF, listo para la gerencia; no se hace en Excel. Un botón en "Resumen", "Descargar reporte", lo genera con la proyección vigente. Lleva, en este orden: la empresa, la fecha y quién lo generó; la ecuación, el R² y la confiabilidad; el gráfico de tendencia; las unidades, las ventas brutas, los descuentos, las ventas netas, el contado y el crédito por periodo; el detalle por categoría y producto; los indicadores y los controles de cuadre. El detalle es una sola tabla con el total de todos los periodos: unidades y ventas brutas, con subtotal por categoría y total general (D-H8). Si la disponibilidad no alcanza, lleva la misma alerta que "Resumen" (D-H9).

El reporte no calcula nada: toma los mismos valores guardados que muestra "Resumen". Sin proyección vigente no hay botón. Si la proyección está pendiente de recalcular, si falta un precio o si la confiabilidad es baja, el reporte lo dice, igual que la pantalla. Los nombres de periodos, la unidad y la moneda son los de la empresa. Tiene que verse bien también con 12 periodos y con muchos productos: la hoja es vertical, u horizontal solo si los montos no entran; los periodos van en filas y las tablas largas pasan a otra hoja repitiendo el encabezado.

Solo lo descarga quien puede ver esa empresa en la web. El gerente no lo usa: la app no cambia. El nombre del archivo no lleva tildes ni signos.

El PDF se genera en el servidor y sin internet, con una librería de Python que no necesite programas instalados aparte, porque el plan gratis de Render no permite agregarlos. La librería se elige en `/planificar HU-17` y se agrega a `requirements.txt`. No se guarda en la base de datos. Sin modelos ni migraciones nuevas.

Casos de prueba: CP-01, CP-03, CP-09, CP-11 y CP-12, con los mismos valores en el reporte y en la pantalla.

Tareas de ingeniería:

| Tarea | Nombre | Tipo | Horas | Responsable | Fechas |
|---|---|---|---|---|---|
| TI-17.1 | Generar el reporte en PDF, con sus tablas y pruebas | Desarrollo | 4 | Heidy | Al empezar la historia |
| TI-17.2 | Gráfico de tendencia en el reporte y botón "Descargar reporte" | Desarrollo | 3 | Heidy | Después de TI-17.1 |

#### Implementado

Hecha el 31/12/2026. Pull requests #88 (especificación, plan y TI-17.1) y #91 (TI-17.2, corrección de F-H7, pruebas de aceptación, revisión y cierre). Ficha: [HU-17](historias/HU-17.md).

TI-17.1 (Heidy): el reporte en PDF con sus tablas, sus avisos y la descarga. TI-17.2 (Heidy): el gráfico de tendencia y el botón. Pruebas en `ReporteResumenTests`, con CP-01, CP-03, CP-11 y CP-12; de CP-09, los totales por línea.

| Elemento | Qué hace |
|---|---|
| `_datos_resumen` (`web/views.py`) | Los datos y textos de "Resumen". Los usan la pantalla y el reporte, y por eso los valores no pueden ser distintos |
| `_datos_reporte`, `_avisos_reporte` y `_nombre_reporte` (`web/views.py`) | Lo que solo lleva el reporte: fecha, usuario, avisos, gráfico, detalle y nombre del archivo |
| `resumen_reporte` (`/resumen/reporte/?empresa=<id>`) | Descarga el PDF, con los mismos permisos que "Resumen" |
| `generar_reporte` (`web/reporte.py`) | Arma el PDF con textos ya listos: no lee la base de datos ni calcula |
| `dibujar_tendencia(grafico, unidad_medida, nombre_periodo)` (`web/reporte.py`) | El gráfico de la web, con líneas y figuras, desde lo que da `_datos_grafico` |

Decisiones al construir:
- La librería es ReportLab 5.2.0, con `pillow` y `charset-normalizer`: se instalan solo con `pip`. Después de unir hay que correr `pip install -r requirements.txt`.
- ReportLab no lee `.woff2`: la letra de la web está también en `.ttf`. No tiene el signo "≥", así que el reporte no lo usa.
- La fecha y el autor son los de la descarga, no los de la proyección.
- El archivo se llama `resumen-<empresa>-<aaaa-mm-dd>.pdf`, con el nombre de la empresa hasta 60 letras.
- El reporte repite todos los avisos de "Resumen", no solo los que nombra la especificación.
- Sin proyección vigente, la dirección escrita a mano lleva a "Resumen".
- El título, la ecuación y el gráfico van siempre juntos. En hoja horizontal y con avisos pasan a la segunda hoja, y la primera queda con espacio libre.
- Límites conocidos: un emoji o una letra de otro alfabeto puede salir como un cuadro vacío; y falta comprobar la descarga en el servidor de Render.
- Sin modelos, migraciones ni endpoints nuevos.

### HU-16 Gráfico de participación en la web

Responsable: Heidy. Puntos: 3. Depende de: HU-12. Épica: E4.

Historia: Como contador, quiero ver un gráfico de la participación de cada categoría y producto, para identificar qué aporta más a las ventas.

Criterios de aceptación:

1. Muestra un gráfico circular con el porcentaje de cada categoría.
2. Permite ver la participación de los productos de una categoría.
3. Los porcentajes coinciden con el cálculo de la participación.

Además: va en "Participación", con los porcentajes que usa la empresa, calculados o manuales. Empieza después de HU-17. El diseño nuevo de "Participación" (F-A22) ya le deja su lugar: un `include` antes de la tabla, en `participacion.html`. Va en su propio archivo dentro de `web/templates/web/`, para no chocar.

Se dibuja en SVG y sin internet, como el de HU-10. Cada parte lleva su nombre y su porcentaje en texto, para no depender solo del color. Una línea en 0 % sale en la lista y no en el dibujo. Una categoría sin productos no se puede abrir. Los porcentajes salen de `obtener_participacion`, sin otro cálculo. Sin modelos ni migraciones nuevas.

Casos de prueba: CP-07, y el Caso 1, con 45 %, 35 % y 20 %.

Tareas de ingeniería:

| Tarea | Nombre | Tipo | Horas | Responsable | Fechas |
|---|---|---|---|---|---|
| TI-16.1 | Gráfico circular en "Participación", con pruebas | Desarrollo | 3 | Heidy | Después de HU-17 |

#### Implementado

Hecha el 31/12/2026. Pull request #93 (especificación, plan, TI-16.1, pruebas de aceptación, revisión y cierre). Ficha: [HU-16](historias/HU-16.md).

TI-16.1 (Heidy): el gráfico circular de "Participación", con su lista. Pruebas en `GraficoParticipacionTests`, con CP-07 y el Caso 1, y con CP-15, CP-16 y CP-17 por las líneas en 0 %.

| Elemento | Qué hace |
|---|---|
| `_datos_circulo(resultado, categoria)` (`web/views.py`) | Prepara la lista y las partes del círculo con lo que da `obtener_participacion`, que la vista ya pide para la tabla |
| `_grafico.html` (`web/templates/web/participacion/`) | Dibuja el círculo en SVG y su lista |
| `&categoria=<id>` en la dirección de "Participación" | Muestra los productos de esa categoría en el gráfico |

Decisiones al construir:
- Una categoría con productos se abre con un enlace en su nombre, y la página se recarga: funciona sin JavaScript y con el botón de atrás. Con una categoría sin productos, de otra empresa o que no existe, se ven todas.
- Al abrir una categoría, sus productos forman el círculo completo, como sus porcentajes en la tabla.
- Hay diez colores, y los cinco primeros son los de la app. Desde la línea once se repiten, separados por un borde blanco. No se juntan en "Otras", porque habría que sumar porcentajes.
- El porcentaje va también sobre las partes de 10 % o más; en las menores no entra.
- Si todo está en 0 % se ve la lista sin círculo. Donde no sale la tabla, tampoco sale el gráfico.
- El círculo de la app muestra las unidades o el dinero proyectados, sin decimales: sus porcentajes pueden no ser iguales a estos.
- Sin modelos, migraciones ni endpoints nuevos.

## 11. Inventario de lo construido

Lista de todo lo que ya está terminado y unido a `develop`. Antes de construir algo, revisar aquí si ya existe. Solo lo actualiza `/cerrar` (y Anthony).

| Componente | Tipo | Archivo | Historia | Fecha |
|---|---|---|---|---|
| Proyecto Django con las apps `config`, `core`, `calculos`, `web` y `api` | Estructura | `config/`, `manage.py` | IT-01 (TI-01.1) | 13/12/2026 |
| Conexión a PostgreSQL por variables de entorno | Configuración | `config/settings.py`, `.env.example` | IT-01 (TI-01.1) | 13/12/2026 |
| Dependencias del proyecto, incluidas `djangorestframework-simplejwt` y `drf-spectacular`; desde HU-17, `reportlab`, `pillow` y `charset-normalizer`; desde IT-02, `gunicorn` y `whitenoise` | Configuración | `requirements.txt` | IT-01 (TI-01.1), HU-18 (TI-18.1), HU-17 (TI-17.1), IT-02 (TI-02.4) | 24/12/2026; modificado el 02/01/2027 |
| Guía de instalación local y, desde HU-20, cómo abrir, ejecutar y probar la app (sección 9); desde IT-02, cómo se genera el APK final | Documentación | `README.md` | IT-01 (TI-01.1), HU-20 (TI-20.1), IT-02 (TI-02.5) | 13/12/2026; modificado el 02/01/2027 |
| Modelos del Sprint 1: `Empresa`, `Categoria`, `Producto`, `Presupuesto`, `PeriodoHistorico`, `VentaHistorica`, `PrecioLinea`, `ParticipacionManual`, `Proyeccion` y `DetalleProyeccion` (solo unidades y participación), con restricciones y validadores | Modelo | `core/models.py` | IT-01 (TI-01.2) | 20/12/2026 |
| Migración inicial de `core` | Migración | `core/migrations/0001_initial.py` | IT-01 (TI-01.2) | 20/12/2026 |
| Modelos del Sprint 1 en el admin de Django, `DescuentoLinea` desde HU-01 y `Disponibilidad` desde HU-28 | Admin | `core/admin.py` | IT-01 (TI-01.2), HU-01 (TI-01.4), HU-28 (TI-28.1) | 20/12/2026; modificado el 28/12/2026 |
| Diagrama entidad-relación | Documentación | `docs/diagrama_er_predicont.jpg` | IT-01 (TI-01.2) | 20/12/2026 |
| Plantilla base (bloques `titulo` y `contenido`); desde HU-10, ya no pide la letra a Google; desde F-A18, el aviso de estar viendo una empresa distinta de la fijada | Plantilla | `web/templates/web/base.html` | IT-01 (TI-01.3), HU-10 (TI-10.2, F-H3), F-A18 (TI-00.6) | 21/12/2026; modificado el 30/12/2026 |
| Menú de la web ("Empresas" habilitada por HU-02, "Categorías y productos" por HU-03, "Historial de ventas" por HU-04, "Precios" por HU-05, "Proyección" por HU-08 y "Participación" agregada por HU-12; "Contado y crédito" por HU-30; "Descuentos" por HU-29; "Resumen" por HU-15; "Disponibilidad" por HU-28; desde HU-13, "Proyección" también se marca como activa en `proyeccion_unidades`; desde HU-01, las opciones de empresas solo para CONTADOR y SUPERADMIN, el rol debajo del nombre y la sección "Cuenta" con "Gerentes" y "Cambiar contraseña"; desde F-A15, un ícono en cada opción; desde F-A18, el cuadro de la empresa fijada, que abren directo las nueve opciones; desde F-A21, "Proyección" abre `proyeccion_unidades`) | Plantilla | `web/templates/web/_menu.html`, `web/templates/web/_icono.html` | IT-01 (TI-01.3), HU-02 (TI-02.1), HU-03 (TI-03.2), HU-04 (TI-04.1), HU-05 (TI-05.1), HU-08 (TI-08.3), HU-12 (TI-12.2), HU-13 (TI-13.2, F-A1), HU-30 (TI-30.1), HU-29 (TI-29.2), HU-01 (TI-01.5 y TI-01.6), HU-15 (TI-15.2), HU-28 (TI-28.2), F-A15, F-A18 y F-A21 (TI-00.6) | 21/12/2026; modificado el 30/12/2026 |
| Estilos y script del menú; suma en vivo y avisos del formulario de participación, agregados por HU-13; desde HU-30, los avisos valen también para formularios de porcentajes sin suma; desde HU-10, los estilos del gráfico de tendencia y la letra guardada en el proyecto; desde F-A15, la lista de sugerencias de una casilla; desde F-A19, los subtotales y el total al agregar o editar un periodo; desde HU-34, los de "Comparar con otros valores"; desde F-A21, los estilos de las dos pestañas de "Proyección", los botones "Unidades" y "Ventas brutas" y el inicio del gráfico en lo proyectado; desde F-A22, los estilos de "Participación" y la suma por cuadro, con lo que falta o sobra; desde F-A23, los estilos de "Descuentos" y "Contado y crédito" y el aviso de cambios sin guardar; desde F-A24, los estilos de "Disponibilidad" y "Resumen", y ese aviso también para casillas de números enteros; desde HU-16, los estilos del gráfico circular | Estático | `web/static/web/css/estilos.css`, `web/static/web/js/principal.js` | IT-01 (TI-01.3), HU-13 (TI-13.2, F-A3), HU-30 (TI-30.1), HU-10 (TI-10.2, F-H3), F-A15, F-A18, F-A19, F-A21, F-A22, F-A23 y F-A24 (TI-00.6), HU-34 (TI-34.2), HU-16 (TI-16.1) | 21/12/2026; modificado el 31/12/2026 |
| Inicio de sesión, cierre de sesión e inicio (URL `login`, `logout`, `inicio`); desde HU-01 el inicio lleva a "Cambiar contraseña" si es temporal y muestra un aviso al gerente; desde F-A15, el inicio es un panel con números, accesos rápidos y las últimas empresas | Vista y plantilla | `web/urls.py`, `web/views.py`, `web/templates/web/login.html`, `web/templates/web/inicio.html` | IT-01 (TI-01.3), HU-01 (TI-01.5 y TI-01.6), F-A15 (TI-00.6) | 21/12/2026; modificado el 29/12/2026 |
| Configuración de sesión (`LOGIN_URL`, `LOGIN_REDIRECT_URL`, `LOGOUT_REDIRECT_URL`) y rutas de la web; desde F-A23, hasta 10 000 casillas por envío (`DATA_UPLOAD_MAX_NUMBER_FIELDS`) | Configuración | `config/settings.py`, `config/urls.py` | IT-01 (TI-01.3), F-A23 (TI-00.6) | 21/12/2026; modificado el 31/12/2026 |
| Crear empresa con su "Presupuesto principal" (`crear_empresa`); desde HU-01 recibe `usuario` y, si es CONTADOR, le asigna la empresa | Servicio | `core/servicios.py` | HU-02 (TI-02.1), HU-01 (TI-01.5) | 21/12/2026; modificado el 24/12/2026 |
| Saber si una empresa tiene historial o proyecciones (`empresa_tiene_datos`) | Servicio | `core/servicios.py` | HU-02 (TI-02.2) | 21/12/2026 |
| Formulario de empresa (`EmpresaForm`), con nombre sin repetir sin distinguir mayúsculas y tipo de periodo bloqueado con datos; desde HU-33, sugiere unidades de medida (`UNIDADES_SUGERIDAS`) | Formulario | `web/forms.py` | HU-02 (TI-02.1 y TI-02.2), HU-33 (TI-33.1) | 21/12/2026; modificado el 25/12/2026 |
| Pantallas de empresas: lista, registrar y editar (URL `empresa_lista`, `empresa_crear`, `empresa_editar`), con la lista de unidades sugeridas en el formulario desde HU-33; desde F-A18, la lista lleva el botón "Fijar empresa" y la fijada va primera | Vista y plantilla | `web/views.py`, `web/urls.py`, `web/templates/web/empresas/lista.html`, `web/templates/web/empresas/formulario.html`, `web/templates/web/empresas/_tarjeta.html` | HU-02 (TI-02.1), HU-33 (TI-33.1), F-A18 (TI-00.6) | 21/12/2026; modificado el 30/12/2026 |
| Nombre de empresa único sin distinguir mayúsculas (`uniq_empresa_nombre_sin_mayusculas`) | Modelo y migración | `core/models.py`, `core/migrations/0002_empresa_nombre_sin_mayusculas.py` | HU-02 (TI-02.2) | 21/12/2026 |
| Nombres de categoría y de producto únicos sin distinguir mayúsculas (`uniq_categoria_empresa_nombre_sin_mayusculas`, `uniq_producto_categoria_nombre_sin_mayusculas`) | Modelo y migración | `core/models.py`, `core/migrations/0003_categoria_producto_nombre_sin_mayusculas.py` | HU-03 (TI-03.1) | 21/12/2026 |
| Crear categoría y producto al final de su grupo (`crear_categoria`, `crear_producto`); desde HU-31, dejan la proyección pendiente de recalcular | Servicio | `core/servicios.py` | HU-03 (TI-03.1), HU-31 (TI-31.1) | 21/12/2026; modificado el 28/12/2026 |
| Saber si una categoría tiene datos como línea, para no agregarle su primer producto (`categoria_tiene_datos_como_linea`, `MENSAJE_PRIMER_PRODUCTO`) | Servicio | `core/servicios.py` | HU-03 (TI-03.1) | 21/12/2026 |
| Formularios de categoría y de producto (`CategoriaForm`, `ProductoForm`), con nombre sin repetir sin distinguir mayúsculas y regla del primer producto | Formulario | `web/forms.py` | HU-03 (TI-03.1) | 21/12/2026 |
| Pantallas de categorías: elegir empresa y lista de categorías con sus productos, con agregar categoría y producto (URL `categoria_empresas`, `categoria_lista`, `categoria_crear`, `producto_crear`); desde F-A19, tarjetas para elegir empresa y un cuadro por categoría | Vista y plantilla | `web/views.py`, `web/urls.py`, `web/templates/web/categorias/` | HU-03 (TI-03.2), F-A19 (TI-00.6) | 21/12/2026; modificado el 30/12/2026 |
| Formulario de un periodo del historial (`PeriodoHistoricoForm`, `UNIDADES_MAXIMAS`), con nombre y unidades por línea obligatorias, enteras y ≥ 0; desde F-A19, con las casillas agrupadas por categoría (`agrupar_casillas`) | Formulario | `web/forms.py` | HU-04 (TI-04.2), F-A19 (TI-00.6) | 21/12/2026; modificado el 30/12/2026 |
| Aviso del historial: periodos que faltan para llegar a 5 o huecos (`aviso_historial`) | Servicio | `core/servicios.py` | HU-04 (TI-04.2) | 21/12/2026 |
| Líneas de venta de una empresa (`lineas_venta`) | Servicio | `core/servicios.py` | HU-04 (TI-04.1) | 21/12/2026 |
| Agregar, editar y eliminar el último periodo del historial (`agregar_periodo`, `editar_periodo`, `eliminar_ultimo_periodo`); desde HU-31, dejan la proyección pendiente de recalcular (editar, solo si cambia alguna unidad) | Servicio | `core/servicios.py` | HU-04 (TI-04.1), HU-31 (TI-31.1) | 21/12/2026; modificado el 28/12/2026 |
| Unidades de un periodo y tabla del historial con "—" en líneas sin dato (`unidades_de_periodo`, `periodos_con_ventas`) | Servicio | `core/servicios.py` | HU-04 (TI-04.1) | 21/12/2026 |
| Pantallas del historial de ventas: elegir empresa, tabla, agregar, editar y eliminar el último periodo (URL `historial_empresas`, `historial_lista`, `historial_periodo_nuevo`, `historial_periodo_editar`, `historial_eliminar_ultimo`); desde HU-31, la tabla lleva el aviso de recálculo; desde F-A19, tarjetas para elegir empresa, tres datos, gráfica, tabla con totales y un cuadro por categoría al agregar y editar | Vista y plantilla | `web/views.py`, `web/urls.py`, `web/templates/web/historial/empresas.html`, `web/templates/web/historial/lista.html`, `web/templates/web/historial/periodo.html` | HU-04 (TI-04.1), HU-31 (TI-31.2), F-A19 (TI-00.6) | 21/12/2026; modificado el 30/12/2026 |
| Precio mayor que 0 en la base de datos (`precio_linea_mayor_que_cero`) | Modelo y migración | `core/models.py`, `core/migrations/0004_precio_mayor_que_cero.py` | HU-05 (TI-05.1) | 21/12/2026 |
| Precios de las líneas (`obtener_precios`, `guardar_precios`); desde HU-14, `guardar_precios` llama a `recalcular_presupuesto` | Servicio | `core/servicios.py` | HU-05 (TI-05.1), HU-14 (TI-14.2) | 21/12/2026; modificado el 24/12/2026 |
| Líneas sin precio, para bloquear el cálculo en dinero (`lineas_sin_precio`) | Servicio | `core/servicios.py` | HU-05 (TI-05.1) | 21/12/2026 |
| Formulario de precios (`PreciosForm`), con coma decimal, mayor que 0 y 2 decimales; desde F-A19, con las casillas agrupadas por categoría | Formulario | `web/forms.py` | HU-05 (TI-05.1), F-A19 (TI-00.6) | 21/12/2026; modificado el 30/12/2026 |
| Pantallas de precios: elegir empresa y precios con aviso de faltantes (URL `precio_empresas`, `precio_lista`); desde F-A19, tarjetas para elegir empresa y un cuadro por categoría | Vista y plantilla | `web/views.py`, `web/urls.py`, `web/templates/web/precios/empresas.html`, `web/templates/web/precios/lista.html` | HU-05 (TI-05.1), F-A19 (TI-00.6) | 21/12/2026; modificado el 30/12/2026 |
| Validación del historial: X consecutiva desde 1 y n ≥ 5 (`MINIMO_PERIODOS`, `HistorialInvalido`, `validar_historial`) | Cálculo | `calculos/servicios.py` | HU-08 (TI-08.1) | 21/12/2026 |
| Serie total de la empresa (`serie_total`) | Cálculo | `calculos/servicios.py` | HU-08 (TI-08.1) | 21/12/2026 |
| Recta por mínimos cuadrados con X consecutiva (`Recta`, `calcular_recta`) | Cálculo | `calculos/servicios.py` | HU-08 (TI-08.1) | 21/12/2026 |
| Interpretación de la pendiente (`interpretar_recta`) | Cálculo | `calculos/servicios.py` | HU-08 (TI-08.1) | 21/12/2026 |
| Historial de un presupuesto por línea y periodo (`obtener_historial`) | Servicio | `core/servicios.py` | HU-08 (TI-08.3) | 21/12/2026 |
| Pantalla del procedimiento de la recta (URL `proyeccion`), desde F-A21, pestaña "Cómo se calculó", con cuatro cuadros y el ejemplo del primer periodo (`_ejemplo_proyeccion`); desde HU-19, el texto de la ecuación sale de `texto_ecuacion` (`core`); desde HU-11, lleva la sección del R² | Vista y plantilla | `web/views.py`, `web/urls.py`, `web/templates/web/proyeccion/recta.html` | HU-08 (TI-08.3), HU-09 (TI-09.2), HU-19 (TI-19.1), HU-11 (TI-11.2), TI-00.6 (F-A13 y F-A21) | 21/12/2026; modificado el 30/12/2026 |
| Horizonte de la proyección y aviso de incertidumbre (`HORIZONTE_MINIMO`, `HORIZONTE_MAXIMO`, `HORIZONTE_POR_DEFECTO`, `HorizonteInvalido`, `AVISO_INCERTIDUMBRE`) | Cálculo | `calculos/servicios.py` | HU-09 (TI-09.1) | 21/12/2026 |
| Proyección de unidades de 1 a 12 periodos con `ROUND_HALF_UP` (`ValorProyectado`, `proyectar`); desde HU-11, redondea con `redondear_unidades` y recibe los nombres del historial (`etiquetas`) | Cálculo | `calculos/servicios.py` | HU-09 (TI-09.1), HU-11 (TI-11.1 y TI-11.3) | 21/12/2026; modificado el 26/12/2026 |
| Validez y advertencias de una proyección con negativos (`proyeccion_valida`, `advertencias_proyeccion`) | Cálculo | `calculos/servicios.py` | HU-09 (TI-09.1) | 21/12/2026 |
| Guardado de la proyección vigente con la fila del total por periodo y, desde HU-13, las filas por línea (`guardar_proyeccion`); desde HU-11, recibe `resultado_r2` y guarda el R² y su nivel; desde HU-28, guarda lo que falta según la disponibilidad; desde HU-31, quita la marca de pendiente de recalcular | Servicio | `core/servicios.py` | HU-09 (TI-09.1), HU-13 (TI-13.2), HU-11 (TI-11.2), HU-28 (TI-28.1), HU-31 (TI-31.1) | 21/12/2026; modificado el 28/12/2026 |
| Formulario del horizonte (`HorizonteForm`, `MENSAJE_HORIZONTE`) | Formulario | `web/forms.py` | HU-09 (TI-09.2) | 21/12/2026 |
| Pantalla de proyección de unidades (URL `proyeccion_unidades`), con la sección "Distribución por línea" agregada por HU-13 y la sección "Ventas brutas" agregada por HU-14; desde HU-11, calcula el R² que se guarda, y los periodos siguen los nombres del historial; desde HU-31, lleva el aviso de recálculo y muestra la proyección vigente también con menos de 5 periodos; desde HU-10, lleva la sección "Gráfico de tendencia"; desde HU-34, la sección "Comparar con otros valores", con su propio formulario; desde F-A21, pestaña "Proyección": avisos, tres tarjetas, fila para proyectar, gráfico con la lista por periodo, "Por categoría y producto" (une "Distribución por línea" y "Ventas brutas") y la comparación; sin empresa, se elige con tarjetas | Vista y plantilla | `web/views.py`, `web/urls.py`, `web/templates/web/proyeccion/unidades.html` | HU-09 (TI-09.2), HU-13 (TI-13.2), HU-14 (TI-14.2), HU-11 (TI-11.2 y TI-11.3), HU-31 (TI-31.2), HU-10 (TI-10.2), HU-34 (TI-34.2), F-A21 (TI-00.6) | 21/12/2026; modificado el 30/12/2026 |
| Participación calculada de un grupo (`ParticipacionInvalida`, `calcular_participacion`); desde HU-33, un grupo sin ventas queda en 0 y el remanente va a la última línea con ventas | Cálculo | `calculos/servicios.py` | HU-12 (TI-12.1), HU-33 (TI-33.2) | 21/12/2026; modificado el 26/12/2026 |
| Validación de la participación manual (`validar_participacion_manual`) | Cálculo | `calculos/servicios.py` | HU-12 (TI-12.1) | 21/12/2026 |
| Participación de un presupuesto, calculada o manual (`obtener_participacion`) | Servicio | `core/servicios.py` | HU-12 (TI-12.1) | 21/12/2026 |
| Guardado de la participación manual (`guardar_participacion_manual`), que desde HU-13 reparte otra vez la proyección vigente | Servicio | `core/servicios.py` | HU-12 (TI-12.1), HU-13 (TI-13.2) | 21/12/2026; modificado el 24/12/2026 |
| Formulario de participación manual (`ParticipacionForm`), con los campos agrupados en categorías y productos desde HU-13 (`grupo_categorias`, `grupos_productos`); desde HU-30, sus casillas salen de `_campo_porcentaje`; desde F-A22, siguen el orden de la pantalla y `campo_por_corregir` dice dónde va el cursor | Formulario | `web/forms.py` | HU-12 (TI-12.2), HU-13 (TI-13.2, F-A3), HU-30 (TI-30.1), F-A22 (TI-00.6) | 21/12/2026; modificado el 30/12/2026 |
| Pantalla de participación (URL `participacion`), que señala la línea que recibe el remanente y los grupos sin ventas (HU-33); desde F-A22, con tarjetas para elegir empresa, dos opciones fijas, tabla con barras, "Ver cómo se calculó" y la edición de los manuales con `&editar=1`; desde HU-16, con el gráfico circular antes de la tabla | Vista y plantilla | `web/views.py`, `web/urls.py`, `participacion.html`, `empresas.html`, `editar.html`, `_encabezado.html`, `_opciones.html`, `_tabla.html`, `_como_se_calculo.html` y `_cuadro_porcentajes.html`, en `web/templates/web/participacion/` | HU-12 (TI-12.2), HU-13 (TI-13.2, F-A3), HU-33 (TI-33.2), F-A22 (TI-00.6), HU-16 (TI-16.1) | 21/12/2026; modificado el 31/12/2026 |
| Distribución de las unidades de un periodo en dos niveles, con remanente (`DistribucionInvalida`, `LineaReparto`, `distribuir`) | Cálculo | `calculos/servicios.py` | HU-13 (TI-13.1) | 24/12/2026 |
| Servicio único de recálculo de la proyección vigente (`recalcular_presupuesto`); TI-14.2, TI-29.2 y TI-30.1 le agregan sus montos (las ventas brutas, desde HU-14; los descuentos y ventas netas, desde HU-29; el contado y crédito, desde HU-30) | Servicio | `core/servicios.py` | HU-13 (TI-13.2), HU-14 (TI-14.2), HU-29 (TI-29.2), HU-30 (TI-30.1) | 24/12/2026 |
| Cambio entre participación calculada y manual, con recálculo (`cambiar_modo_participacion`) | Servicio | `core/servicios.py` | HU-13 (TI-13.2) | 24/12/2026 |
| Proyección vigente de un presupuesto (`proyeccion_vigente`) | Servicio | `core/servicios.py` | HU-13 (TI-13.2) | 24/12/2026 |
| Lectura del reparto por periodo y motivo si no lo hay (`obtener_distribucion`, `motivo_sin_reparto`) | Servicio | `core/servicios.py` | HU-13 (TI-13.2) | 24/12/2026 |
| Casilla de un porcentaje en el formulario de participación | Plantilla | `web/templates/web/participacion/_campo_porcentaje.html` | HU-13 (TI-13.2, F-A3) | 24/12/2026; modificado el 31/12/2026 |
| Caso 3 en el script de casos de prueba | Datos de prueba | `fixtures/cargar_casos_prueba.py` | HU-13 (TI-13.2) | 24/12/2026 |
| Ventas brutas de un periodo, con bloqueo por falta de precio (`DOS_DECIMALES`, `PrecioFaltante`, `ventas_brutas`) | Cálculo | `calculos/servicios.py` | HU-14 (TI-14.1) | 24/12/2026 |
| Ventas brutas guardadas en `DetalleProyeccion` dentro del recálculo (`_calcular_ventas_brutas`, `_filas_por_linea_guardadas`) | Servicio | `core/servicios.py` | HU-14 (TI-14.2) | 24/12/2026 |
| Líneas de la proyección vigente sin precio (`precios_faltantes`) | Servicio | `core/servicios.py` | HU-14 (TI-14.2) | 24/12/2026 |
| Formato de montos y filas de las tablas de montos (`_monto`, `_filas_montos`, `_filas_ventas_brutas`, `_filas_por_linea_y_periodo`) | Vista | `web/views.py` | HU-14 (TI-14.2), HU-29 (TI-29.2) | 24/12/2026 |
| Descuentos y ventas netas de un periodo (`aplicar_descuentos`) | Cálculo | `calculos/servicios.py` | HU-29 (TI-29.1) | 24/12/2026 |
| Descuentos y ventas netas guardados dentro del recálculo (`_calcular_descuentos`) | Servicio | `core/servicios.py` | HU-29 (TI-29.2) | 24/12/2026 |
| Leer y guardar los descuentos por línea y periodo (`obtener_descuentos`, `guardar_descuentos`) | Servicio | `core/servicios.py` | HU-29 (TI-29.2) | 24/12/2026 |
| Formulario de descuentos por línea y periodo (`DescuentosForm`); desde F-A23, agrupa las casillas por categoría y `cambios()` devuelve solo lo que cambió | Formulario | `web/forms.py` | HU-29 (TI-29.2), F-A23 (TI-00.6) | 24/12/2026; modificado el 31/12/2026 |
| Pantalla de descuentos y ventas netas (URL `descuentos`); desde F-A23, con tarjetas para elegir empresa y las pestañas `vista=detalle` y `vista=comparar` | Vista y plantilla | `web/views.py`, `web/urls.py`, `web/templates/web/descuentos/` (`descuentos.html`, `empresas.html`, `_encabezado.html`, `_casillas.html`, `_ventas.html`, `_detalle.html`, `_comparar.html` y `_tabla_montos.html`) | HU-29 (TI-29.2), F-A23 (TI-00.6) | 24/12/2026; modificado el 31/12/2026 |
| Descuentos de los Casos 1 y 2 en el script de casos de prueba | Datos de prueba | `fixtures/cargar_casos_prueba.py` | HU-29 (TI-29.2) | 24/12/2026 |
| Modelos del Sprint 2: `Rol`, `PerfilUsuario`, `UsuarioEmpresa`, `DescuentoLinea` y los montos de `DetalleProyeccion` (`ventas_brutas`, `descuento`, `ventas_netas`, `contado`, `credito`) | Modelo | `core/models.py` | HU-01 (TI-01.4) | 24/12/2026 |
| Migración del Sprint 2, con el perfil de los usuarios que ya existían | Migración | `core/migrations/0005_usuarios_descuentos_montos.py` | HU-01 (TI-01.4) | 24/12/2026 |
| Rol, empresas visibles y contraseña temporal de un usuario (`rol_usuario`, `empresas_visibles`, `tiene_clave_temporal`) | Servicio | `core/servicios.py` | HU-01 (TI-01.4) | 24/12/2026 |
| Buscar un usuario sin distinguir mayúsculas y asignar o quitar una empresa (`buscar_usuario`, `asignar_empresa`, `quitar_empresa`) | Servicio | `core/servicios.py` | HU-01 (TI-01.5 y TI-01.6) | 24/12/2026 |
| Agregar un gerente a una empresa del contador, con D-H7, y marca de contraseña temporal (`agregar_gerente`, `MENSAJE_NO_ES_GERENTE`, `MENSAJE_FALTA_CLAVE`, `marcar_clave_temporal`) | Servicio | `core/servicios.py` | HU-01 (TI-01.6) | 24/12/2026 |
| Admin de usuarios del superadministrador: rol, empresas, nombre sin repetir, permisos según el rol y contraseña temporal (`UsuarioAdmin`, `PerfilUsuarioInline`, `UsuarioEmpresaInline`, `MENSAJE_USUARIO_REPETIDO`) | Admin | `core/admin.py` | HU-01 (TI-01.5 y TI-01.6) | 24/12/2026 |
| Acceso a las pantallas de empresas por rol, empresa y contraseña temporal (`acceso_contador`, `MENSAJE_SOLO_CONTADOR`, `MENSAJE_SIN_ROL`, `MENSAJE_CLAVE_TEMPORAL`); todas las vistas de empresas filtran con `empresas_visibles` | Vista | `web/views.py` | HU-01 (TI-01.5 y TI-01.6) | 24/12/2026 |
| Página para cambiar la propia contraseña (URL `cambiar_clave`, `CambiarClaveView`); desde HU-35 usa `CambiarClaveForm`, con las reglas de `validar_clave_nueva` | Vista y plantilla | `web/views.py`, `web/forms.py`, `web/urls.py`, `web/templates/web/cambiar_clave.html` | HU-01 (TI-01.6), HU-35 (TI-35.1) | 24/12/2026; modificado el 28/12/2026 |
| Reglas de los gerentes de un contador (`gerentes_visibles`, `guardar_empresas_gerente`, `crear_gerente`, `generar_clave_temporal`) | Servicio | `core/servicios.py` | HU-01, F-A16 (TI-00.6) | 29/12/2026 |
| Formularios para crear un gerente y editar sus empresas (`GerenteForm`, `EmpresasGerenteForm`, `CampoEmpresas`) | Formulario | `web/forms.py` | HU-01 (TI-01.6), F-A16 (TI-00.6) | 24/12/2026; modificado el 29/12/2026 |
| Pantallas de gerentes del contador: lista, crear y editar empresas (URL `gerente_lista`, `gerente_crear`, `gerente_editar`) | Vista y plantilla | `web/views.py`, `web/urls.py`, `web/templates/web/gerentes/` | HU-01 (TI-01.6), F-A16 (TI-00.6) | 24/12/2026; modificado el 29/12/2026 |
| Usuarios de prueba por rol en el script de casos de prueba | Datos de prueba | `fixtures/cargar_casos_prueba.py` | HU-01 (TI-01.5) | 24/12/2026 |
| Contado y crédito de un periodo (`contado_credito`) | Cálculo | `calculos/servicios.py` | HU-30 (TI-30.1) | 24/12/2026 |
| Guardar o quitar el porcentaje de contado (`guardar_porcentaje_contado`) | Servicio | `core/servicios.py` | HU-30 (TI-30.1) | 24/12/2026 |
| Contado y crédito guardados dentro del recálculo (`_calcular_contado_credito`) | Servicio | `core/servicios.py` | HU-30 (TI-30.1) | 24/12/2026 |
| Formulario del porcentaje de contado (`ContadoForm`), casilla de porcentaje común a los formularios (`_campo_porcentaje`) y el porcentaje como se escribe (`escribir_porcentaje`, F-A23) | Formulario | `web/forms.py` | HU-30 (TI-30.1), F-A23 (TI-00.6) | 24/12/2026; modificado el 31/12/2026 |
| Pantalla de contado y crédito (URL `contado_credito`), con su tabla por periodo (`_tabla_contado`, `_monto_o_vacio`); desde F-A23, con tarjetas para elegir empresa y una barra del reparto | Vista y plantilla | `web/views.py`, `web/urls.py`, `web/templates/web/contado/` (`contado_credito.html`, `empresas.html` y `_reparto.html`) | HU-30 (TI-30.1), F-A23 (TI-00.6) | 24/12/2026; modificado el 31/12/2026 |
| Autenticación por token (`REST_FRAMEWORK`, `SIMPLE_JWT`) y rutas de la API bajo `api/` | Configuración | `config/settings.py`, `config/urls.py`, `api/urls.py` | HU-18 (TI-18.1) | 24/12/2026 |
| Iniciar y renovar sesión (`POST /api/sesion/` y `/api/sesion/renovar/`); desde IT-02, iniciar sesión tiene límite de intentos | Endpoint | `api/views.py` | HU-18 (TI-18.1), IT-02 (TI-02.3) | 24/12/2026; modificado el 02/01/2027 |
| Sin tokens con contraseña temporal (`IniciarSesionSerializer`, `AVISO_CLAVE_TEMPORAL`); desde HU-35 no recorta los espacios de la contraseña (`_SesionSerializer`) | Serializador | `api/serializers.py` | HU-18 (TI-18.2), HU-35 (TI-35.1, F-R1) | 24/12/2026; modificado el 28/12/2026 |
| Permiso por empresa (`AccesoEmpresa`): 404 si no existe, 403 si no está asignada | Permiso | `api/permisos.py` | HU-18 (TI-18.2) | 24/12/2026 |
| Controles de cuadre e indicadores del presupuesto (`MONTOS_PERIODO`, `controles_cuadre`, `indicadores`) | Cálculo | `calculos/servicios.py` | HU-15 (TI-15.1) | 25/12/2026 |
| Resumen de una proyección guardada, para la web y la API (`resumen_presupuesto`) | Servicio | `core/servicios.py` | HU-15 (TI-15.2) | 25/12/2026 |
| Pantalla del resumen del presupuesto (URL `resumen`), con su aviso de lo que falta y sus valores con unidad (`_con_unidad`); desde HU-19, el aviso y la ecuación salen de `aviso_resumen` y `texto_ecuacion` (`core`); desde HU-11, lleva el R²; desde HU-28, la alerta de disponibilidad; desde HU-31, el aviso de recálculo; desde HU-17, sus datos salen de `_datos_resumen`, que también usa el reporte, y lleva el botón "Descargar reporte"; desde F-A24, tarjetas para elegir empresa, panel con `&periodo=`, tarjetas y respaldo (`_panel_resumen`, `_tarjetas_resumen`, `_respaldo_resumen`) | Vista y plantilla | `web/views.py`, `web/urls.py`, `web/templates/web/resumen/` (`resumen.html`, `empresas.html`, `_panel.html`, `_tarjetas.html`, `_barras.html`, `_tabla.html`, `_respaldo.html` y `_marca.html`) | HU-15 (TI-15.2), HU-19 (TI-19.1 y TI-19.2), HU-11 (TI-11.2), HU-28 (TI-28.2), HU-31 (TI-31.2), HU-17 (TI-17.1, TI-17.2), F-A24 (TI-00.6) | 25/12/2026; modificado el 31/12/2026 |
| "Presupuesto principal" de una empresa, para la web y la API (`PRESUPUESTO_PRINCIPAL`, `presupuesto_principal`) | Servicio | `core/servicios.py` | HU-19 (TI-19.1) | 25/12/2026 |
| Texto de la ecuación y valores con 4 decimales, para la web y la API (`texto_ecuacion`, `cuatro_decimales`) | Servicio | `core/servicios.py` | HU-19 (TI-19.1) | 25/12/2026 |
| Primer dato que falta en el resumen, para la web y la API (`aviso_resumen`) | Servicio | `core/servicios.py` | HU-15 (TI-15.2), HU-19 (TI-19.2) | 25/12/2026 |
| Empresas del usuario, con `tiene_proyeccion` (`GET /api/empresas/`, `ListaEmpresas`) | Endpoint | `api/views.py`, `api/serializers.py`, `api/urls.py` | HU-19 (TI-19.1) | 25/12/2026 |
| Categorías, productos, precios e historial de una empresa (`GET /api/empresas/<id>/datos/`, `DatosEmpresa`) | Endpoint | `api/views.py`, `api/serializers.py`, `api/urls.py` | HU-19 (TI-19.1) | 25/12/2026 |
| Sumatorias, coeficientes, ecuación y unidades de la proyección vigente (`GET /api/empresas/<id>/proyeccion/`, `ProyeccionEmpresa`), con 404 si no hay (`proyeccion_o_404`); desde HU-11, también `r2`, `confiabilidad` y `tendencia` (`PeriodoTendenciaSerializer`); desde HU-31, `pendiente_recalculo` ya no va en `null` | Endpoint | `api/views.py`, `api/serializers.py`, `api/urls.py` | HU-19 (TI-19.1), HU-11 (TI-11.2), HU-31 (TI-31.1) | 25/12/2026; modificado el 28/12/2026 |
| Unidades y montos por línea y periodo (`GET /api/empresas/<id>/presupuesto/`, `PresupuestoEmpresa`), con el mensaje de lo que falta (`_lo_que_falta`, `MENSAJES_AVISO`); desde HU-31, `pendiente_recalculo` ya no va en `null` | Endpoint | `api/views.py`, `api/serializers.py`, `api/urls.py` | HU-19 (TI-19.2), HU-31 (TI-31.1) | 25/12/2026; modificado el 28/12/2026 |
| Totales, indicadores y controles de cuadre (`GET /api/empresas/<id>/resumen/`, `ResumenEmpresa`), con el mismo mensaje de lo que falta; desde HU-11, también `r2` y `confiabilidad`; desde HU-31, `pendiente_recalculo` ya no va en `null` | Endpoint | `api/views.py`, `api/serializers.py`, `api/urls.py` | HU-19 (TI-19.2), HU-11 (TI-11.2), HU-31 (TI-31.1) | 25/12/2026; modificado el 28/12/2026 |
| Página de documentación de la API (`/api/docs/`, URL `api_docs` y `api_esquema`, `SPECTACULAR_SETTINGS`) | Documentación | `config/settings.py`, `api/urls.py` | HU-19 (TI-19.3), HU-35 (TI-35.1) | 25/12/2026; modificado el 28/12/2026 |
| Respuesta de `/api/sesion/` en la página de documentación (`IniciarSesionDocumentacion`) | Documentación | `api/serializers.py` | HU-19 (TI-19.3, F-A4) | 25/12/2026 |
| Última línea con ventas de un grupo, la que recibe el remanente (`ultima_con_ventas`) | Cálculo | `calculos/servicios.py` | HU-33 (TI-33.2) | 26/12/2026 |
| Empresas de CP-15, CP-16 y CP-17 en el script de casos de prueba | Datos de prueba | `fixtures/cargar_casos_prueba.py` | HU-33 (TI-33.2) | 26/12/2026 |
| R² y nivel de confiabilidad (`ResultadoR2`, `calcular_r2`, `clasificar_confiabilidad`, `R2_MINIMO_ALTA`, `R2_MINIMO_MEDIA`) | Cálculo | `calculos/servicios.py` | HU-11 (TI-11.1) | 26/12/2026 |
| Lo que marca la recta en cada periodo, sin redondear, para el R², la API y el gráfico (`valores_tendencia`) | Cálculo | `calculos/servicios.py` | HU-11 (TI-11.1) | 26/12/2026 |
| Redondeo aritmético de unidades a entero, también en los valores que terminan en ,5 (`redondear_unidades`, `QUINCE_DECIMALES`) | Cálculo | `calculos/servicios.py` | HU-11 (TI-11.1, F-A14) | 26/12/2026; modificado el 27/12/2026 |
| Nombres de los periodos proyectados, según los del historial (`etiquetas_siguientes`, `MESES`, `LARGO_ETIQUETA`) | Cálculo | `calculos/servicios.py` | HU-11 (TI-11.3, F-A7) | 26/12/2026 |
| Nivel de confiabilidad guardado, o `None` si la proyección es anterior a HU-11 (`confiabilidad_guardada`) | Servicio | `core/servicios.py` | HU-11 (TI-11.2) | 26/12/2026 |
| Lo vendido y lo que marca la recta en cada periodo, para la API (`obtener_tendencia`) | Servicio | `core/servicios.py` | HU-11 (TI-11.2) | 26/12/2026 |
| R² con 4 decimales, a partir de los 6 que se guardan (`texto_r2`) | Servicio | `core/servicios.py` | HU-11 (TI-11.2) | 26/12/2026 |
| Avisos de la confiabilidad, en `_aviso_confiabilidad.html`, para "Resumen" y las dos pestañas de "Proyección"; desde F-A24, el R² de "Resumen" va en `_respaldo.html` (`_datos_confiabilidad`, `_suma_de_cuadrados`) | Vista y plantilla | `web/views.py`, `web/templates/web/resumen/_respaldo.html`, `web/templates/web/proyeccion/_aviso_confiabilidad.html` | HU-11 (TI-11.2), F-A21 y F-A24 (TI-00.6) | 26/12/2026; modificado el 31/12/2026 |
| Unidades que faltan en un periodo según la disponibilidad (`comparar_disponibilidad`) | Cálculo | `calculos/servicios.py` | HU-28 (TI-28.1) | 28/12/2026 |
| Modelo `Disponibilidad` y campo `faltante_disponibilidad` de `DetalleProyeccion` | Modelo | `core/models.py` | HU-28 (TI-28.1) | 28/12/2026 |
| Migración de la disponibilidad | Migración | `core/migrations/0006_disponibilidad.py` | HU-28 (TI-28.1) | 28/12/2026 |
| Leer y guardar la disponibilidad por periodo (`obtener_disponibilidad`, `guardar_disponibilidad`) | Servicio | `core/servicios.py` | HU-28 (TI-28.1) | 28/12/2026 |
| Lo que falta en cada periodo, guardado al proyectar y al registrar la disponibilidad (`_actualizar_faltante`) | Servicio | `core/servicios.py` | HU-28 (TI-28.1) | 28/12/2026 |
| Casilla de un número entero que acepta espacios en los miles y rechaza puntos y comas (`CampoEntero`) | Formulario | `web/forms.py` | HU-28 (TI-28.2) | 28/12/2026 |
| Formulario de disponibilidad por periodo (`DisponibilidadForm`); desde F-A24, cada casilla lleva lo guardado, para avisar de los cambios | Formulario | `web/forms.py` | HU-28 (TI-28.2), F-A24 (TI-00.6) | 28/12/2026; modificado el 31/12/2026 |
| Pantalla de disponibilidad (URL `disponibilidad`); desde F-A24, con tarjetas para elegir empresa, resultado con barra y aviso de recálculo | Vista y plantilla | `web/views.py`, `web/urls.py`, `web/templates/web/disponibilidad/` (`disponibilidad.html` y `empresas.html`) | HU-28 (TI-28.2), F-A24 (TI-00.6) | 28/12/2026; modificado el 31/12/2026 |
| Alerta de los periodos en los que falta disponibilidad, para "Disponibilidad" y "Resumen" (`_faltantes`, `_texto_faltan`) | Vista y plantilla | `web/views.py`, `web/templates/web/resumen/_disponibilidad.html` | HU-28 (TI-28.2) | 28/12/2026 |
| Disponibilidad de los Casos 1 y 2 en el script de casos de prueba | Datos de prueba | `fixtures/cargar_casos_prueba.py` | HU-28 (TI-28.2) | 28/12/2026 |
| Marca de proyección pendiente de recalcular (`_marcar_pendiente`, que escribe `Presupuesto.pendiente_recalculo`) | Servicio | `core/servicios.py` | HU-31 (TI-31.1) | 28/12/2026 |
| Aviso de recálculo, para el historial, las dos pestañas de "Proyección", "Resumen", "Descuentos", "Contado y crédito" y "Disponibilidad" | Plantilla | `web/templates/web/proyeccion/_pendiente_recalculo.html` | HU-31 (TI-31.2), F-A21, F-A23 y F-A24 (TI-00.6) | 28/12/2026; modificado el 31/12/2026 |
| Datos de la proyección vigente para "Proyección de unidades" (`_datos_vigente`); desde HU-10, también los del gráfico; desde HU-34, también los de la comparación; desde F-A21, también las tarjetas y la lista por periodo | Vista | `web/views.py` | HU-31 (TI-31.2), HU-10 (TI-10.2), HU-34 (TI-34.2), F-A21 (TI-00.6) | 28/12/2026; modificado el 30/12/2026 |
| Proyecto Android, con el identificador `predicont.espoch`, versiones fijas, Java 21 y Android 8.0 (API 26) como mínimo | Estructura (app) | `android/`, `android/gradle/libs.versions.toml`, `android/app/build.gradle.kts` | HU-20 (TI-20.1), HU-21 (TI-21.1) | 28/12/2026 |
| Dirección de la API (`BuildConfig.URL_API`): la de la PC al desarrollar y la de Render en el APK final (`urlApiRender`, escrita por IT-02) | Configuración (app) | `android/app/build.gradle.kts`, `android/gradle.properties`, `android/app/src/debug/` | HU-20 (TI-20.1), IT-02 (TI-02.5) | 28/12/2026; modificado el 02/01/2027 |
| Clientes de la API y repositorios, creados una sola vez (`PredicontApp`, `Contenedor`) | Estructura (app) | `android/app/src/main/java/predicont/espoch/PredicontApp.kt`, `android/app/src/main/java/predicont/espoch/Contenedor.kt` | HU-20 (TI-20.1, TI-20.2), HU-25 (TI-25.1) | 28/12/2026; modificado el 30/12/2026 |
| Consultas a la API (`ApiPredicont`, `Consultas`, `crearClienteHttp`) y su resultado (`Respuesta`) | Datos (app) | `android/app/src/main/java/predicont/espoch/datos/remoto/`, `android/app/src/main/java/predicont/espoch/datos/Respuesta.kt` | HU-20 (TI-20.1, TI-20.2), HU-21 (TI-21.1), HU-35 (TI-35.2) | 28/12/2026; modificado el 30/12/2026 |
| Empresas de quien inició sesión y, de cada una, su resumen, presupuesto, datos y proyección (`EmpresaRepositorio`, `Empresa`). Desde HU-25 guarda lo último que llegó y hace juntas las cuatro consultas de una empresa (`completos`) | Datos (app) | `android/app/src/main/java/predicont/espoch/datos/EmpresaRepositorio.kt`, `android/app/src/main/java/predicont/espoch/datos/remoto/Empresa.kt` | HU-20 (TI-20.1), HU-21 (TI-21.1), HU-25 (TI-25.1) | 28/12/2026; modificado el 30/12/2026 |
| Iniciar, mantener y cerrar la sesión (`SesionRepositorio`), con los tokens cifrados (`AlmacenSesion`, `SesionCifrada`) y fuera de las copias de Android. Al cerrarla se borran los datos guardados (`alCerrar`). Desde HU-35 también cambia la contraseña temporal (`crearClave`) | Datos (app) | `android/app/src/main/java/predicont/espoch/datos/SesionRepositorio.kt`, `android/app/src/main/java/predicont/espoch/datos/local/`, `android/app/src/main/res/xml/reglas_copia.xml` | HU-20 (TI-20.2), HU-25 (TI-25.1), HU-35 (TI-35.2) | 28/12/2026; modificado el 30/12/2026 |
| Token en cada consulta y su renovación automática (`InterceptorSesion`) | Datos (app) | `android/app/src/main/java/predicont/espoch/datos/remoto/InterceptorSesion.kt` | HU-20 (TI-20.2) | 28/12/2026 |
| Franja de servidor lento a los 5 segundos (`AvisoServidor`) | Datos (app) | `android/app/src/main/java/predicont/espoch/datos/remoto/AvisoServidor.kt`, `android/app/src/main/java/predicont/espoch/pantallas/PrincipalActivity.kt` | HU-20 (TI-20.2) | 28/12/2026 |
| Única actividad, que elige la pantalla según la sesión (`PrincipalActivity`), y navegación | Pantalla (app) | `android/app/src/main/java/predicont/espoch/pantallas/PrincipalActivity.kt`, `android/app/src/main/res/navigation/navegacion.xml` | HU-20 (TI-20.1, TI-20.2), HU-21 (TI-21.1), HU-35 (TI-35.2) | 28/12/2026; modificado el 30/12/2026 |
| Inicio de sesión (`InicioSesionFragment`, `AccesoViewModel`); desde HU-35, con una contraseña temporal abre "Crea tu contraseña" | Pantalla (app) | `android/app/src/main/java/predicont/espoch/pantallas/sesion/`, `android/app/src/main/res/layout/formulario_inicio_sesion.xml` | HU-20 (TI-20.2), HU-35 (TI-35.2) | 28/12/2026; modificado el 30/12/2026 |
| Láminas que pasan solas (`LaminasView`, `Lamina`) y diseño común de las pantallas de acceso | Pantalla (app) | `android/app/src/main/java/predicont/espoch/pantallas/comun/`, `android/app/src/main/res/layout/fragment_acceso.xml` | HU-20 (TI-20.2) | 28/12/2026 |
| "Mis empresas", con una tarjeta por empresa y el botón "Salir" (`EmpresasFragment`, `EmpresasViewModel`, `EmpresasAdapter`) | Pantalla (app) | `android/app/src/main/java/predicont/espoch/pantallas/empresas/`, `android/app/src/main/res/layout/fragment_empresas.xml`, `android/app/src/main/res/layout/item_empresa.xml` | HU-20 (TI-20.2), HU-21 (TI-21.1, TI-21.2), HU-25 (TI-25.1) | 28/12/2026; modificado el 30/12/2026 |
| Texto de cada error, igual en toda la app (`mensaje`) | Función (app) | `android/app/src/main/java/predicont/espoch/pantallas/comun/Mensajes.kt`, `android/app/src/main/res/values/textos_comunes.xml` | HU-20 (TI-20.2), HU-21 (TI-21.1) | 28/12/2026 |
| Tema, letra, colores de la web y de las categorías (`colores_categorias`), estilos y medidas | Diseño (app) | `android/app/src/main/res/values/`, `android/app/src/main/res/font/` | HU-20 (TI-20.1, TI-20.2), HU-21 (TI-21.1, TI-21.2), HU-22 (TI-22.1), HU-24 (TI-24.1), HU-23 (TI-23.1, TI-23.2), HU-35 (TI-35.2) | 28/12/2026; modificado el 30/12/2026 |
| Librería de los gráficos, MPAndroidChart 3.1.0, instalada para HU-23 | Configuración (app) | `android/gradle/libs.versions.toml`, `android/app/build.gradle.kts` | HU-20 (TI-20.1) | 28/12/2026 |
| Datos del gráfico de tendencia, una fila por periodo (`obtener_grafico`) | Servicio | `core/servicios.py` | HU-10 (TI-10.1) | 28/12/2026 |
| Gráfico de tendencia en SVG, con "Ver los valores del gráfico" en `_valores_grafico.html`, para "Proyección de unidades" (`_datos_grafico`, `_marcas_eje`, `_unidades_o_vacio`); desde F-A21, en dos anchos | Vista y plantilla | `web/views.py`, `web/templates/web/proyeccion/_grafico.html`, `web/templates/web/proyeccion/_valores_grafico.html` | HU-10 (TI-10.2), F-A21 (TI-00.6) | 28/12/2026; modificado el 30/12/2026 |
| Letra de la web (Bricolage Grotesque), guardada en el proyecto con su licencia; desde HU-17, también en `.ttf`, para el reporte en PDF | Estático | `web/static/web/fuentes/` | HU-10 (TI-10.2, F-H3), HU-17 (TI-17.1) | 28/12/2026; modificado el 31/12/2026 |
| Lo que entrega cada consulta de una empresa (`Resumen`, `Presupuesto`, `DatosEmpresa`, `Proyeccion`), con los montos en `BigDecimal` (`Decimales.kt`) | Datos (app) | `android/app/src/main/java/predicont/espoch/datos/remoto/` | HU-21 (TI-21.1) | 28/12/2026 |
| Una empresa abierta: cabecera, menú inferior, carga y errores (`EmpresaFragment`), y sus cuatro consultas (`EmpresaViewModel`, `empresaViewModel()`) | Pantalla (app) | `android/app/src/main/java/predicont/espoch/pantallas/empresas/`, `android/app/src/main/res/layout/fragment_empresa.xml`, `android/app/src/main/res/navigation/pestanas.xml`, `android/app/src/main/res/menu/pestanas.xml` | HU-21 (TI-21.1, TI-21.2), HU-25 (TI-25.1) | 28/12/2026; modificado el 30/12/2026 |
| Pestaña "Resumen" (`ResumenFragment`, `TextosResumen`) | Pantalla (app) | `android/app/src/main/java/predicont/espoch/pantallas/resumen/`, `android/app/src/main/res/layout/fragment_resumen.xml` | HU-21 (TI-21.2) | 29/12/2026 |
| Las otras tres pestañas, para que cada historia llene la suya: "Gráficos" (HU-23, ya construida), "Por mes" (HU-22, ya construida) y "Confiabilidad" (HU-24, ya construida) | Pantalla (app) | `android/app/src/main/java/predicont/espoch/pantallas/graficos/`, `android/app/src/main/java/predicont/espoch/pantallas/detalle/`, `android/app/src/main/java/predicont/espoch/pantallas/confiabilidad/` | HU-21 (TI-21.1), HU-22 (TI-22.1), HU-24 (TI-24.1), HU-23 (TI-23.1, TI-23.2) | 28/12/2026; modificado el 30/12/2026 |
| Cómo se escriben los números, los porcentajes y los periodos en toda la app (`Formato.kt`); con los decimales que tenga, `hastaDecimales`; con 4 decimales fijos, `conCuatroDecimales` | Función (app) | `android/app/src/main/java/predicont/espoch/pantallas/comun/Formato.kt` | HU-21 (TI-21.1, TI-21.2), HU-24 (TI-24.1), HU-23 (TI-23.1) | 28/12/2026; modificado el 29/12/2026 |
| Barras por periodo (`BarrasView`), línea con flecha (`TextoConFlecha`) y color de cada categoría (`colorCategoria`) | Pantalla (app) | `android/app/src/main/java/predicont/espoch/pantallas/comun/`, `android/app/src/main/res/values/attrs.xml` | HU-21 (TI-21.1, TI-21.2) | 28/12/2026; modificado el 29/12/2026 |
| Respuestas de la API de los Casos 1 y 2, y del Caso 1 sin el precio de Niños y con un periodo registrado después de proyectar (CP-34), de una empresa sin reparto (CP-17), y `/proyeccion/` de CP-06 y CP-14, para las pruebas de la app (`Casos`) | Datos de prueba | `android/app/src/test/resources/casos/`, `android/app/src/test/java/predicont/espoch/Casos.kt` | HU-21 (TI-21.1), HU-24 (TI-24.1), HU-23 (TI-23.1) | 28/12/2026; modificado el 29/12/2026 |
| Pestaña "Por mes", con el detalle de un periodo por categoría y producto (`DetalleFragment`), y el periodo elegido (`DetalleViewModel`) | Pantalla (app) | `android/app/src/main/java/predicont/espoch/pantallas/detalle/`, `android/app/src/main/res/layout/fragment_detalle.xml`, `android/app/src/main/res/layout/item_categoria.xml`, `android/app/src/main/res/layout/item_producto.xml`, `android/app/src/main/res/values/textos_detalle.xml` | HU-22 (TI-22.1) | 29/12/2026 |
| Lo que dibuja cada barra y lo que se lee de cada periodo en "Por mes" (`columnas`, `elegida`, `leyenda`, `detalle`) | Función (app) | `android/app/src/main/java/predicont/espoch/pantallas/detalle/Detalle.kt` | HU-22 (TI-22.1) | 29/12/2026 |
| Barras apiladas por categoría, en una lista que se desliza de lado (`ColumnasAdapter`, `Grupos`, `BarraApiladaView`) | Pantalla (app) | `android/app/src/main/java/predicont/espoch/pantallas/detalle/`, `android/app/src/main/res/layout/item_columna.xml`, `android/app/src/main/res/layout/item_leyenda.xml` | HU-22 (TI-22.1) | 29/12/2026 |
| Dos textos lado a lado; si no entran, el segundo baja a otra línea (`DosPartesLayout`) | Pantalla (app) | `android/app/src/main/java/predicont/espoch/pantallas/detalle/DosPartesLayout.kt`, `android/app/src/main/res/values/attrs.xml` | HU-22 (TI-22.1) | 29/12/2026 |
| Descuento de un periodo, de una categoría o de un producto (`descuentoDe`), y la diferencia con su flecha de `TextoConFlecha` (`TextView.mostrar`); el archivo es de HU-23 | Función (app) | `android/app/src/main/java/predicont/espoch/pantallas/comun/Periodos.kt` | HU-22 (TI-22.1) | 29/12/2026 |
| Plegable: un título que abre y cierra lo que se le ponga adentro (`PlegableLayout`, atributo `titulo`) | Pantalla (app) | `android/app/src/main/java/predicont/espoch/pantallas/comun/PlegableLayout.kt`, `android/app/src/main/res/layout/vista_plegable.xml`, `android/app/src/main/res/values/attrs.xml` | HU-24 (TI-24.1) | 29/12/2026 |
| Pestaña "Confiabilidad", con el medidor, el porqué, los niveles y "Ver cómo se calculó" (`ConfiabilidadFragment`) | Pantalla (app) | `android/app/src/main/java/predicont/espoch/pantallas/confiabilidad/ConfiabilidadFragment.kt`, `android/app/src/main/res/layout/fragment_confiabilidad.xml`, `android/app/src/main/res/layout/vista_calculo.xml`, `android/app/src/main/res/layout/fila_calculo.xml`, `android/app/src/main/res/layout/item_razon.xml`, `android/app/src/main/res/layout/item_nivel.xml`, `android/app/src/main/res/values/textos_confiabilidad.xml` | HU-24 (TI-24.1) | 29/12/2026 |
| Lo que se lee y se dibuja en "Confiabilidad", y los límites de los niveles en la app (`Nivel`, `confiabilidad`, `porcentajeR2`, `masAlejado`, `comparacion`, `escala`, `calculo`, `queSignifica`) | Función (app) | `android/app/src/main/java/predicont/espoch/pantallas/confiabilidad/Confiabilidad.kt` | HU-24 (TI-24.1) | 29/12/2026 |
| Medidor del R², con el texto al lado o debajo (`MedidorView`, `MedidorConTexto`) | Pantalla (app) | `android/app/src/main/java/predicont/espoch/pantallas/confiabilidad/MedidorView.kt` | HU-24 (TI-24.1) | 29/12/2026 |
| Barras de lo vendido, en una lista que se desliza de lado, con la línea de tendencia encima (`BarrasAdapter`, `BarraVendidaView`, `LineaTendencia`) | Pantalla (app) | `android/app/src/main/java/predicont/espoch/pantallas/confiabilidad/`, `android/app/src/main/res/layout/item_barra.xml` | HU-24 (TI-24.1) | 29/12/2026 |
| Números de Inicio y datos de las tarjetas de empresas, sin una consulta por empresa (`numeros_panel`, `tarjetas_empresas`) | Servicio | `core/servicios.py` | F-A15 (TI-00.6) | 29/12/2026 |
| Empresa fijada en la sesión (URL `empresa_fijar`, `empresa_soltar`; `_cargar_empresa_fijada`, `CLAVE_EMPRESA_FIJADA`) | Vista | `web/views.py`, `web/urls.py` | F-A18 (TI-00.6) | 30/12/2026 |
| Datos para elegir una empresa, sin una consulta por empresa (`categorias_por_empresa`, `historial_por_empresa`, `precios_por_empresa`) | Servicio | `core/servicios.py` | F-A19 (TI-00.6) | 30/12/2026 |
| Categorías que ya no admiten productos, leídas juntas (`categorias_con_datos_como_linea`) | Servicio | `core/servicios.py` | F-A19 (TI-00.6) | 30/12/2026 |
| Totales y mejor periodo del historial, periodo anterior y nombre sugerido (`resumen_historial`, `periodo_anterior`, `sugerir_etiqueta`) | Servicio | `core/servicios.py` | F-A19 (TI-00.6) | 30/12/2026 |
| Plantillas comunes de "Categorías y productos", "Historial de ventas", "Precios" y, para elegir empresa, "Proyección", "Participación", "Descuentos", "Contado y crédito", "Disponibilidad" y "Resumen": elegir empresa, cabecera de categoría y casilla | Plantilla | `web/templates/web/empresas/elegir.html`, `web/templates/web/categorias/_cabecera.html`, `web/templates/web/_casilla.html` | F-A19, F-A21, F-A22, F-A23 y F-A24 (TI-00.6) | 30/12/2026; modificado el 31/12/2026 |
| Pestaña "Gráficos", con los botones por categoría y producto (`GraficosFragment`), y lo elegido (`GraficosViewModel`, `Seleccion`) | Pantalla (app) | `android/app/src/main/java/predicont/espoch/pantallas/graficos/`, `android/app/src/main/res/layout/fragment_graficos.xml`, `android/app/src/main/res/layout/boton_grafico.xml`, `android/app/src/main/res/values/textos_graficos.xml` | HU-23 (TI-23.1, TI-23.2) | 30/12/2026 |
| Qué periodos cuentan como vendidos, sumas de una categoría o de un producto y diferencia con el último vendido (`yaVendidos`, `unidadesDe`, `ventasBrutasDe`, `Diferencia`) | Función (app) | `android/app/src/main/java/predicont/espoch/pantallas/comun/Periodos.kt` | HU-23 (TI-23.1) | 30/12/2026 |
| Lo que se lee y se dibuja en la tendencia de la app (`tendencia`, `pregunta`, `motivoSinReparto`, `marcas`, `nombresQueSeVen`) | Función (app) | `android/app/src/main/java/predicont/espoch/pantallas/graficos/Tendencia.kt` | HU-23 (TI-23.1) | 30/12/2026 |
| Gráfico de tendencia de la app, que se toca o se arrastra (`TendenciaView`) | Pantalla (app) | `android/app/src/main/java/predicont/espoch/pantallas/graficos/TendenciaView.kt` | HU-23 (TI-23.1) | 30/12/2026 |
| Qué parte es cada categoría y cada producto, en unidades y en dinero (`circulo`, `todasLasFilas`) | Función (app) | `android/app/src/main/java/predicont/espoch/pantallas/graficos/Circulo.kt` | HU-23 (TI-23.2) | 30/12/2026 |
| Gráfico circular que se toca (`CirculoView`), con su lista al lado o debajo (`CirculoConLista`) | Pantalla (app) | `android/app/src/main/java/predicont/espoch/pantallas/graficos/CirculoView.kt`, `android/app/src/main/res/layout/vista_circulo.xml`, `android/app/src/main/res/layout/fila_circulo.xml` | HU-23 (TI-23.2) | 30/12/2026 |
| "Ver cómo se calculó" de "Gráficos" (`cuenta`), dentro de `PlegableLayout` | Función y pantalla (app) | `android/app/src/main/java/predicont/espoch/pantallas/graficos/Cuenta.kt`, `android/app/src/main/res/layout/vista_cuenta.xml` | HU-23 (TI-23.1) | 30/12/2026 |
| Guardar o quitar los valores de referencia de a y b (`guardar_valores_referencia`) y su proyección al lado de la oficial, con la diferencia (`obtener_proyeccion_referencia`) | Servicio | `core/servicios.py` | HU-34 (TI-34.1) | 30/12/2026 |
| Casilla de un número con coma decimal (`CampoReferencia`) y formulario de los valores de referencia (`ReferenciaForm`) | Formulario | `web/forms.py` | HU-34 (TI-34.2) | 30/12/2026 |
| Sección "Comparar con otros valores", para "Proyección de unidades" (`_datos_referencia`, `_guardar_referencia`, `_aviso_referencia`) | Vista y plantilla | `web/views.py`, `web/templates/web/proyeccion/_referencia.html` | HU-34 (TI-34.2) | 30/12/2026 |
| Partes de "Proyección": encabezado con pestañas, elegir empresa, fila para proyectar, lista por periodo y tabla por categoría y producto | Plantilla | `_encabezado.html`, `empresas.html`, `_fila_proyectar.html`, `_lista_periodos.html`, `_por_categoria.html` y `_tabla_lineas.html`, en `web/templates/web/proyeccion/` | F-A21 (TI-00.6) | 30/12/2026 |
| Lo último consultado, con su fecha y hora (`UltimosDatos`, `DatosCompletos`, `Fechado`) | Datos (app) | `android/app/src/main/java/predicont/espoch/datos/UltimosDatos.kt` | HU-25 (TI-25.1) | 30/12/2026 |
| Cifrado con Android Keystore (`Cifrador`) y un archivo cifrado por cada dato guardado (`AlmacenDatos`, `DatosCifrados`) | Datos (app) | `android/app/src/main/java/predicont/espoch/datos/local/` | HU-25 (TI-25.1) | 30/12/2026 |
| Qué dice el aviso cuando no se pudo consultar, de cuándo son los datos y si lleva botón (`Aviso`, `avisoDe`, `avisoDeEspera`) | Función (app) | `android/app/src/main/java/predicont/espoch/pantallas/comun/Aviso.kt`, `android/app/src/main/res/values/textos_avisos.xml` | HU-25 (TI-25.1) | 30/12/2026 |
| Recuadro del aviso, con "Reintentar" (`AvisoView`) | Pantalla (app) | `android/app/src/main/java/predicont/espoch/pantallas/comun/AvisoView.kt`, `android/app/src/main/res/layout/vista_aviso.xml`, `android/app/src/main/res/drawable/ic_sin_conexion.xml` | HU-25 (TI-25.1) | 30/12/2026 |
| Reglas de una contraseña nueva y cambio de la temporal, para la web y la API (`validar_clave_nueva`, `cambiar_clave_temporal`, `MENSAJE_CLAVE_REPETIDA`) | Servicio | `core/servicios.py` | HU-35 (TI-35.1) | 28/12/2026 |
| Cambiar la contraseña temporal (`POST /api/sesion/clave/`, URL `sesion_clave`, `CrearClave`, `CrearClaveSerializer`, `AVISO_CLAVE_PROPIA`); desde IT-02, con límite de intentos | Endpoint | `api/views.py`, `api/serializers.py`, `api/urls.py` | HU-35 (TI-35.1), IT-02 (TI-02.3) | 28/12/2026; modificado el 02/01/2027 |
| Formulario para cambiar la contraseña, con las reglas de la API (`CambiarClaveForm`) | Formulario | `web/forms.py` | HU-35 (TI-35.1) | 28/12/2026 |
| "Crea tu contraseña" (`CrearClaveFragment`, `CrearClaveViewModel`), con sus láminas de consejos (`consejo_larga`, `consejo_mezcla`, `consejo_datos`, `consejo_tuya`) | Pantalla (app) | `android/app/src/main/java/predicont/espoch/pantallas/sesion/`, `android/app/src/main/res/layout/formulario_crear_clave.xml`, `android/app/src/main/res/layout/item_regla.xml`, `android/app/src/main/res/values/textos_crear_clave.xml`, `android/app/src/main/res/drawable/` | HU-35 (TI-35.2) | 30/12/2026 |
| Reglas de la contraseña nueva que revisa la app (`reglas`, `ReglaClave`) | Función (app) | `android/app/src/main/java/predicont/espoch/pantallas/sesion/ReglasClave.kt` | HU-35 (TI-35.2) | 30/12/2026 |
| Reporte del resumen en PDF (`generar_reporte`, `partes_reporte`); recibe textos ya listos | Función | `web/reporte.py` | HU-17 (TI-17.1) | 31/12/2026 |
| Descarga del reporte (URL `resumen_reporte`), con sus datos, avisos y nombre del archivo (`_datos_reporte`, `_avisos_reporte`, `_nombre_reporte`) | Vista | `web/views.py`, `web/urls.py` | HU-17 (TI-17.1, TI-17.2) | 31/12/2026 |
| Gráfico de tendencia para el PDF, con su leyenda (`dibujar_tendencia`), desde lo que da `_datos_grafico` | Función | `web/reporte.py` | HU-17 (TI-17.2) | 31/12/2026 |
| Gráfico circular de "Participación" en SVG, con su lista y los productos de una categoría con `&categoria=<id>` (`_datos_circulo`) | Vista y plantilla | `web/views.py`, `web/templates/web/participacion/_grafico.html` | HU-16 (TI-16.1) | 31/12/2026 |
| Límite de intentos por usuario y dirección, con el motivo del 429 (`LimiteSesion`, `DemasiadosIntentos`, `ConLimiteDeIntentos`, `direccion_cliente`, `usuario_enviado`) | Función | `api/limites.py`, `config/settings.py` | IT-02 (TI-02.3) | 02/01/2027 |
| Ajustes de producción, solo con `DEBUG` apagado: archivos estáticos con WhiteNoise, HTTPS detrás del proxy y cookies seguras | Configuración | `config/settings.py` | IT-02 (TI-02.4) | 02/01/2027 |
| Construcción en Render, con saltos de línea LF | Script | `build.sh`, `.gitattributes` | IT-02 (TI-02.4) | 02/01/2027 |
| Superadministrador inicial, solo si no hay ninguno (`crear_superadmin_inicial` y el comando `crear_superadmin`) | Servicio y comando | `core/servicios.py`, `core/management/commands/crear_superadmin.py` | IT-02 (TI-02.4) | 02/01/2027 |
| Firma del APK final, con los datos de `android/keystore.properties`, que no se sube (`faltaFirma`) | Configuración (app) | `android/app/build.gradle.kts`, `.gitignore` | IT-02 (TI-02.5) | 02/01/2027 |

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
| 22/12/2026 | En modo calculado, el remanente va a la última línea con ventas; las líneas sin ventas reciben 0 | Equipo; se informa al PO en la Sprint Review conjunta de los Sprints 2 y 3, porque ajusta su respuesta sobre el remanente |
| 22/12/2026 | Al guardar un precio, un descuento, el % de contado o la participación, los montos se recalculan solos; si falta un precio, quedan vacíos | Equipo |
| 22/12/2026 | El contador ve solo sus empresas y la que crea se le asigna sola; el superadministrador ve todas; el gerente consulta desde la app | Equipo |
| 22/12/2026 | La API usa `simplejwt` y `drf-spectacular`; los datos que no se pueden calcular van en `null` | Equipo |
| 22/12/2026 | El Caso 2 de la guía entra como Caso 3 del grupo | Equipo |
| 22/12/2026 | El contador crea gerentes y los asigna solo a sus empresas; un gerente puede tener varias; solo el superadministrador cambia la contraseña de otros o desactiva usuarios | Equipo |
| 22/12/2026 | La sesión de la app dura 30 días sin usarla | Equipo |
| 22/12/2026 | El CP-10 de la guía se cumple en el Sprint 3 con una segunda tabla de valores de referencia; el oficial sigue siendo el calculado | Equipo |
| 22/12/2026 | Si falta un dato, se bloquea solo lo que depende de él y se avisa cuál es | Equipo |
| 23/12/2026 | La contraseña que pone otra persona es temporal, y el usuario debe cambiarla en la web antes de usar el sistema | Equipo |
| 24/12/2026 | Si el remanente sale negativo al proyectar, se guarda solo el total de cada periodo, sin reparto ni montos y con un aviso; al guardar porcentajes o cambiar de modo, no se guarda nada | Equipo (D-A4); se informa al PO en la Sprint Review conjunta de los Sprints 2 y 3 |
| 24/12/2026 | La última línea con ventas se determina por las unidades del historial. Los botones de modo de participación también recalculan | Equipo (D-A4) |
| 24/12/2026 | Si al pulsar "usar calculada" o "usar manual" no se puede repartir por cualquier motivo (falta un % o no hay ventas) y hay una proyección vigente, el modo no cambia, se conserva el reparto anterior y se muestra el motivo | Equipo, plan de HU-13 |
| 24/12/2026 | En modo manual, el remanente va a la última línea con porcentaje mayor que 0; las líneas con 0 % reciben 0. Cambia el CP-10 | Equipo; se informa al PO en la Sprint Review conjunta de los Sprints 2 y 3, porque ajusta su respuesta sobre el remanente |
| 26/12/2026 | Sprint 3 con 44 puntos: se agrega HU-34, valores de referencia (3 puntos), y HU-23 y HU-25 vuelven de la reserva, porque la rúbrica final evalúa el gráfico de tendencia y el manejo de errores de la app. Reparto: Anthony HU-11, HU-34, IT-02 y HU-24; Heidy HU-28, HU-31, HU-10 y HU-23; Rosa HU-20, HU-21, HU-22 y HU-25 | Equipo, Sprint Planning 3 |
| 26/12/2026 | Los valores de referencia de a y b se escriben los dos o ninguno; su proyección se ve en una tabla con la oficial y la diferencia, y no se guarda | Equipo, especificación de HU-34 |
| 26/12/2026 | La disponibilidad se compara con el total de la empresa en cada periodo y se ve solo en la web | Equipo, especificación de HU-28 |
| 26/12/2026 | El aviso de recálculo también sale al agregar una categoría o un producto; se quita solo al proyectar otra vez. Se agrega el CP-27 | Equipo, especificación de HU-31 |
| 26/12/2026 | La app usa pantallas en XML con ViewBinding y fragments, como la práctica de la materia, y un menú inferior con cuatro pestañas (Resumen, Gráficos, Por mes y Confiabilidad) | Equipo, especificación de HU-20 |
| 26/12/2026 | La app guarda la última consulta de cada empresa y la borra al cerrar la sesión. Se agrega el CP-28 | Equipo, especificación de HU-25 |
| 26/12/2026 | Límite de 5 intentos de inicio de sesión por minuto en la API (CP-29). La web y la API se publican en Render desde `develop` y pasan a `main` con la entrega aceptada | Equipo, especificación de IT-02 |
| 26/12/2026 | El gerente crea su contraseña en la app cuando la suya es temporal, sin pasar por la web. Se agrega HU-35 (3 puntos, voto unánime) y el Sprint 3 pasa de 44 a 47 puntos; Heidy hace la API y Rosa la pantalla. Se agrega el CP-30 | Equipo, por WhatsApp |
| 26/12/2026 | Maquetas de la app aprobadas (sección 8). La app explica con preguntas y gráficos, deja las fórmulas en "Ver cómo se calculó" y solo hace cuentas para mostrar. Los gráficos se ven por categoría y producto, en unidades y en dinero. Un botón "Mis empresas" reemplaza a la flecha, la pestaña del detalle se llama según el tipo de periodo y todo se acomoda al tamaño del celular. Se agregan el CP-32, el CP-33 y el CP-34 | Anthony, maquetas de la app |
| 26/12/2026 | La API entrega lo que marca la tendencia en cada periodo vendido (`tendencia`), para explicar la confiabilidad. Se calcula en HU-11 y lo usa también HU-10. Se agrega el CP-31 | Anthony, maquetas de la app |
| 26/12/2026 | Los gráficos de la app usan MPAndroidChart 3.1.0 | Anthony, maquetas de la app |
| 26/12/2026 | Los periodos proyectados siguen el nombre que usa la empresa: T6 y T7, Mayo y Junio. Si los nombres no siguen un orden, queda "Periodo 6". Precisa la decisión del 22/12 (D-A2). Se agregan TI-11.3 y el CP-35 | Anthony (D-A5); se informa al PO en la Sprint Review conjunta de los Sprints 2 y 3 |
| 30/12/2026 | La Sprint Review 2, prevista para el 29/12, no se realizó. Se presenta junto con la del Sprint 3, y ahí se informan al PO las decisiones pendientes | Anthony |
| 30/12/2026 | Heidy, que ya terminó sus historias, adelanta dos de la reserva: primero HU-17, exportar el resumen, y después HU-16, gráfico de participación en la web. No pertenecen al Sprint 3, que sigue en 47 puntos. El resumen se exporta como un reporte en PDF | Equipo; se informa al PO en la Sprint Review conjunta de los Sprints 2 y 3 |
| 30/12/2026 | En el reporte de HU-17, el detalle por categoría y producto lleva solo el total de todos los periodos, en unidades y ventas brutas, y la alerta de disponibilidad sale cuando no alcanza | Equipo, respuestas provisionales (D-H8 y D-H9); las ratifica el PO en la Sprint Review conjunta de los Sprints 2 y 3 |
| 31/12/2026 | Se genera un solo APK, y otro únicamente si la app cambia, en lugar de uno de prueba y uno final | Anthony |
| 02/01/2027 | `main` guarda la versión estable y Render publica desde ahí, ya no desde `develop`. Se unieron a `main` las entregas de los Sprints 2 y 3 (#54 y #97) antes de la Sprint Review; la aceptación del Product Owner se registra ese día | Anthony |
| 02/01/2027 | La base de datos de Render usa PostgreSQL 18, porque Render avisa que la 19 aún no es estable. En las computadoras del grupo sigue la 19 | Anthony |
| 02/01/2027 | Los trimestres con año siguen en el año siguiente: después de "T4 2025", "T1 2026". Las semanas con año siguen como "Periodo" y su número, porque hay años de 52 y de 53 semanas. Precisa D-A5 y amplía el CP-35 (F-A25) | Anthony |
