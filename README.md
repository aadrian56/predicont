# Predicont

Sistema de presupuesto de ventas del Grupo 3 (Computación Móvil y Presupuestos, ESPOCH Sede Morona Santiago). Calcula la proyección de ventas por mínimos cuadrados y el presupuesto de ventas por categorías y productos, para cualquier empresa. Tiene tres partes: Predicont Web (registro de datos, cálculo y revisión), Predicont API (servicio REST que consume la app) y Predicont Móvil (app Android de consulta, en la carpeta `android/`).

Equipo: Anthony Martínez (Scrum Master y desarrollador), Heidy Bacacela y Rosa Chimbolema (desarrolladoras).

La web y la API están publicadas en https://predicont.onrender.com/ y la app se descarga desde la página de [Releases](https://github.com/aadrian56/predicont/releases). El servidor se detiene si nadie lo usa: la primera visita puede tardar cerca de un minuto.

Al cierre del Sprint 3 funcionan la web, la API y la app. En la web: empresas, categorías, productos, historial y precios; proyección con gráfico de tendencia, valores de referencia, participación y distribución de unidades; ventas brutas, descuentos, ventas netas, contado y crédito; disponibilidad, resumen con indicadores y reporte descargable, y usuarios por rol. En la app, el gerente consulta el presupuesto de sus empresas con gráficos.

## 1. Estructura del proyecto

```
predicont/
├── config/      configuración de Django (settings, urls)
├── core/        modelos y servicios: usuarios, empresas, historial, precios, descuentos y proyecciones
├── calculos/    lógica en Python: mínimos cuadrados, participación, distribución, ventas e indicadores
├── web/         vistas y plantillas de la página web
├── api/         API REST con Django REST Framework
├── android/     app Android en Kotlin (se abre sola en Android Studio, sección 9)
├── fixtures/    script que carga los casos de prueba
├── docs/        diagrama entidad-relación
├── manage.py
├── requirements.txt
├── build.sh     construcción en Render
└── .env.example
```

Cada app corresponde a un frente del Sprint Backlog, así cada integrante trabaja casi siempre en su carpeta y se evitan conflictos. La app `calculos` no depende de la base de datos: recibe números y devuelve resultados, por eso se prueba sola y la usan tanto la web como la API.

## 2. Verificar qué tienes instalado

Antes de instalar nada, abre una PowerShell normal (no como administrador) y ejecuta estos comandos uno por uno:

```powershell
python --version
pip --version
git --version
psql --version
code --version
```

Las versiones del grupo son Python 3.13, PostgreSQL 19, Git y VS Code en cualquier versión reciente. Si un comando responde que "no se reconoce", falta instalarlo o no está en el PATH: sigue solo la parte de la sección 3 que corresponda.

Si `psql` no se reconoce, revisa si PostgreSQL está instalado de todos modos:

```powershell
Get-Service *postgres*
Test-Path "C:\Program Files\PostgreSQL"
```

Si aparece un servicio `postgresql-x64-19` y la carpeta existe (`True`), PostgreSQL está instalado y solo falta el PATH (sección 3.3, paso 5). Si no aparece nada y responde `False`, hay que instalarlo.

## 3. Instalar lo que falte

### 3.1 Python 3.13

Descárgalo de https://www.python.org/downloads/ eligiendo la versión 3.13. En la primera pantalla del instalador marca la casilla "Add python.exe to PATH" antes de pulsar Install. Cierra y abre PowerShell, y verifica con `python --version`.

### 3.2 Git y VS Code

Git se descarga de https://git-scm.com/download/win y se instala con las opciones por defecto. VS Code se descarga de https://code.visualstudio.com/. Después configura tu identidad de Git, con el mismo correo de tu cuenta de GitHub para que los commits se enlacen a tu perfil:

```powershell
git config --global user.name "Tu Nombre"
git config --global user.email "tu-correo-de-github"
```

### 3.3 PostgreSQL 19

Entra a https://www.postgresql.org/download/windows/, abre el enlace del instalador de EDB y descarga la versión 19 para Windows x86-64.

En "Select Components" deja marcados PostgreSQL Server y Command Line Tools, y desmarca Stack Builder. Este instalador ya no trae pgAdmin; no hace falta para el proyecto.

Cuando pida la contraseña del usuario `postgres`, anótala: la vas a poner en tu `.env`. Deja el puerto 5432 y el Locale en DEFAULT. Al final desmarca "Launch Stack Builder at exit" y pulsa Finish.

El instalador no agrega `psql` al PATH. Para hacerlo, ejecuta en PowerShell:

```powershell
$p = [Environment]::GetEnvironmentVariable("Path", "User")
[Environment]::SetEnvironmentVariable("Path", "$p;C:\Program Files\PostgreSQL\19\bin", "User")
```

Cierra PowerShell, abre una nueva y verifica con `psql --version` (debe decir 19.x) y `Get-Service *postgres*` (debe aparecer `postgresql-x64-19` en estado Running).

## 4. Clonar el repositorio y crear el entorno virtual

Clona el proyecto en una carpeta fuera de OneDrive, por ejemplo `C:\Users\tu-usuario\predicont`. OneDrive intenta sincronizar los miles de archivos de `.git` y del entorno virtual, y eso causa bloqueos y errores; el respaldo ya lo da GitHub.

```powershell
cd C:\Users\tu-usuario
git clone https://github.com/aadrian56/predicont.git
cd predicont
```

Crea y activa el entorno virtual, que guarda las librerías solo para este proyecto:

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
```

Si sale el error "la ejecución de scripts está deshabilitada en este sistema", ejecuta una sola vez el comando de abajo, responde S y vuelve a activar el entorno. Permite los scripts creados en tu PC, solo para tu usuario.

```powershell
Set-ExecutionPolicy -Scope CurrentUser RemoteSigned
```

Sabrás que el entorno está activo porque aparece `(.venv)` al inicio de la línea. Con el entorno activo, instala las librerías con las versiones exactas del grupo:

```powershell
python -m pip install --upgrade pip
pip install -r requirements.txt
```

Abre el proyecto en VS Code con `code .`. Si VS Code pregunta qué intérprete usar, elige el de `.venv`.

## 5. Crear la base de datos local y el archivo .env

Cada integrante tiene su propia base en su PC; la base nunca se sube a GitHub. Lo que se comparte son los modelos y las migraciones, y con ellos cada uno construye las mismas tablas. Crea la base (te pedirá la contraseña de `postgres`):

```powershell
psql -U postgres -c "CREATE DATABASE predicont ENCODING 'UTF8' TEMPLATE template0;"
```

Debe responder `CREATE DATABASE`. Ahora crea tu `.env` copiando la plantilla:

```powershell
Copy-Item .env.example .env
```

Genera una clave secreta propia y pégala en `SECRET_KEY` dentro del `.env`:

```powershell
python -c "import secrets; print(secrets.token_urlsafe(50))"
```

Usa este comando y no el generador de Django: ese incluye caracteres como `$` y `#` que `django-environ` interpreta de forma especial y rompen la clave.

En `DB_PASSWORD` escribe tu contraseña de `postgres`. Si tiene `#`, espacios o comillas, ponla entre comillas simples, por ejemplo `DB_PASSWORD='mi#clave'`. El `.env` está en el `.gitignore` y nunca se sube: cada integrante tiene el suyo.

## 6. Migrar y arrancar el servidor

Con `(.venv)` activo:

```powershell
python manage.py check
python manage.py migrate
python manage.py runserver
```

`check` debe responder `System check identified no issues`. `migrate` crea las tablas en tu PostgreSQL y muestra una lista de `Applying ... OK`. `runserver` arranca el servidor: abre http://127.0.0.1:8000/ en el navegador y debe aparecer la pantalla de inicio de sesión de Predicont. Para detenerlo, presiona Ctrl+C.

Para entrar, crea tu usuario:

```powershell
python manage.py createsuperuser
```

Ese usuario es superadministrador: ve todas las empresas en la web y también entra al panel de administración en http://127.0.0.1:8000/admin/, donde se crean los usuarios y se les asigna su rol y sus empresas.

Para cargar los casos de prueba:

```powershell
python manage.py shell -c "exec(open('fixtures/cargar_casos_prueba.py', encoding='utf-8').read())"
```

Carga los tres casos principales (Caso 1, Calzados Andinos; Caso 2, una distribuidora; Caso 3, la empresa de la guía) y otras empresas para comprobar casos especiales. Después pide la contraseña de tres usuarios de prueba, uno por rol: `superadmin_prueba`, `contador_prueba` y `gerente_prueba`. La contraseña no se ve al escribirla, y si la dejas vacía ese usuario no se crea. Se puede correr varias veces: lo que ya existe no se modifica.

Los casos se cargan sin proyección. Para ver el presupuesto, abre Proyección, elige la empresa, entra a "Ir a proyectar" y pulsa "Proyectar y guardar".

La documentación de la API está en http://127.0.0.1:8000/api/docs/. Necesita conexión a internet, porque la página carga su interfaz desde un servidor externo.

Para correr las pruebas automáticas:

```powershell
python manage.py test
```

Debe terminar en `OK`. Las pruebas usan una base temporal y no tocan tus datos.

## 7. Flujo de trabajo con Git

El repositorio tiene estas ramas:

```
main      versión estable, la que está publicada en Render
develop   integración del trabajo de las tres
anthony, heidy, rosa   rama personal de cada integrante
```

La primera vez, crea tu rama personal a partir de `develop` y súbela:

```powershell
git fetch origin
git checkout -b tu-nombre origin/develop
git push -u origin tu-nombre
```

Antes de empezar a trabajar cada día, trae lo nuevo de `develop` y aplica las migraciones que hayan agregado las demás:

```powershell
git checkout tu-nombre
git pull origin develop
python manage.py migrate
```

Cada commit empieza con el ID de la tarea del tablero, así queda enlazado al Sprint Backlog. Agrega solo los archivos de tu tarea, por su nombre:

```powershell
git add calculos/servicios.py calculos/tests.py
git commit -m "TI-08.1: servicio de mínimos cuadrados"
git push
```

Cuando terminas una tarea, abre en GitHub un pull request de tu rama hacia `develop` y pide que otra integrante lo revise. Nadie sube cambios directamente a `main` ni a `develop`.

Los modelos los modifica una persona a la vez. Si dos personas crean migraciones al mismo tiempo en ramas distintas, se generan archivos con el mismo número y chocan al unirse.

## 8. Problemas comunes

`psql` no se reconoce después de instalar PostgreSQL: falta el PATH (sección 3.3) o no cerraste y abriste PowerShell después de agregarlo. Revisa con `dir "C:\Program Files\PostgreSQL"` que la carpeta sea `19`.

"La ejecución de scripts está deshabilitada": ejecuta `Set-ExecutionPolicy -Scope CurrentUser RemoteSigned` (sección 4).

`password authentication failed for user "postgres"`: la contraseña de `DB_PASSWORD` en tu `.env` no coincide con la que pusiste al instalar PostgreSQL.

`database "predicont" does not exist`: falta crear la base (sección 5).

`ModuleNotFoundError: No module named 'django'` o `'environ'`: el entorno virtual no está activo. Actívalo con `.\.venv\Scripts\Activate.ps1` y revisa que aparezca `(.venv)`.

`requirements.txt` aparece como archivo binario en GitHub: se generó con `>` en Windows PowerShell, que guarda en UTF-16. Si agregas una librería, regenera el archivo así:

```powershell
pip freeze | Set-Content -Encoding ascii requirements.txt
```

## 9. App Android

La app está en la carpeta `android/`. Para ejecutarla necesitas Android Studio 2026.2.2, el servidor local (sección 6) y un teléfono con Android 8.0 o más nuevo, o el emulador.

1. En Android Studio, usa File > Open y elige solo la carpeta `android/`, no todo el repositorio. La primera vez tarda, porque descarga las librerías y lo que falte del SDK.
2. Si Android Studio sugiere actualizar el Android Gradle Plugin, Gradle, Kotlin o alguna librería, no lo aceptes. Las versiones son las del grupo y están en `android/gradle/libs.versions.toml`.
3. Conecta el teléfono por USB con la depuración USB activada, o abre el emulador. Usa solo uno a la vez: con los dos, `adb` no sabe a cuál dirigirse.
4. Con el servidor funcionando, ejecuta este comando para que el teléfono llegue a tu PC. Hay que repetirlo cada vez que se desconecta el teléfono o se cierra el emulador:

```powershell
adb reverse tcp:8000 tcp:8000
```

5. Pulsa Run. La app consulta a http://127.0.0.1:8000/, que con el paso anterior es el servidor de tu PC.

Si `adb` no se reconoce, usa su ruta completa. Está en la carpeta `platform-tools` del SDK, y la ruta del SDK aparece en Android Studio, en Settings > Languages & Frameworks > Android SDK.

Para correr las pruebas y compilar desde la terminal:

```powershell
cd android
.\gradlew test                         # pruebas en la PC, sin teléfono
.\gradlew assembleDebug                # APK de desarrollo
.\gradlew connectedDebugAndroidTest    # prueba en el teléfono: necesita los pasos 3 y 4
```

El proyecto se compila con Java 21. Gradle lo busca en tu PC y, si no lo encuentra, lo descarga. Si `gradlew` responde que `JAVA_HOME` no está definida o no es válida, indícale una carpeta de Java 21 solo para esa ventana:

```powershell
$env:JAVA_HOME = "C:\ruta\de\tu\jdk-21"
```

### APK final

Lo genera solo Anthony, porque necesita la clave de firma. Para programar la app no hace falta: las pruebas y el APK de desarrollo funcionan sin ella.

La dirección del servidor publicado está en `urlApiRender`, en `android/gradle.properties`. Los datos de la clave van en `android/keystore.properties`, que nunca se sube, con estas cuatro líneas. La ruta se escribe con `/`:

```
storeFile=C:/ruta/de/la/clave.jks
storePassword=
keyAlias=
keyPassword=
```

```powershell
cd android
.\gradlew assembleRelease              # queda en app\build\outputs\apk\release\app-release.apk
```

Si falta la dirección o algún dato de la firma, el APK final no se genera y el error dice qué falta. Antes de instalarlo, desinstala del teléfono la versión de desarrollo: tiene otra firma y Android no permite instalar una sobre la otra.
