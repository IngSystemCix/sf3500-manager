# SF3500 Manager

<div align="center">
  <img src="docs/banner.png" alt="SF3500 Manager: administrador de tarjetas SD para la consola SF3500" width="100%">

  <p><strong>Explora, analiza y administra el catálogo de juegos de tu tarjeta SD desde una interfaz de terminal.</strong></p>

  <a href="https://github.com/IngSystemCix/sf3500-manager/actions/workflows/ci.yml">
    <img src="https://github.com/IngSystemCix/sf3500-manager/actions/workflows/ci.yml/badge.svg?branch=main" alt="Estado de integración continua">
  </a>
  <a href="https://github.com/IngSystemCix/sf3500-manager/releases">
    <img src="https://img.shields.io/github/v/release/IngSystemCix/sf3500-manager?label=release" alt="Última versión publicada">
  </a>
  <a href="https://github.com/IngSystemCix/sf3500-manager/blob/main/LICENSE">
    <img src="https://img.shields.io/github/license/IngSystemCix/sf3500-manager" alt="Licencia MIT">
  </a>
  <a href="https://www.python.org/">
    <img src="https://img.shields.io/badge/Python-3.12%2B-3776AB?logo=python&logoColor=white" alt="Python 3.12 o superior">
  </a>
</div>

---

## Descripción

**SF3500 Manager** es una aplicación de consola interactiva (TUI) para personas que mantienen la biblioteca de juegos de una consola portátil SF3500. Ayuda a identificar la tarjeta SD, revisar los sistemas y archivos presentes y administrar sus catálogos `filelist.csv` sin tener que editar esos archivos manualmente.

La aplicación presenta un flujo visual de selección de unidad, análisis, exploración de archivos y revisión del catálogo. La inspección no modifica el almacenamiento; las operaciones que sí escriben o eliminan información —como importar juegos, cambiar portadas, consolidar registros o eliminar juegos— se inician explícitamente desde el catálogo y muestran confirmaciones cuando corresponde.

## Capturas

### Selector de almacenamiento

Lista las unidades detectadas y muestra su formato, capacidad, espacio libre y coincidencias con la estructura SF3500.

<p align="center">
  <img src="docs/pantalla_principal.png" alt="Selector de unidades y datos de almacenamiento en la TUI" width="100%">
</p>

### Dashboard de análisis

Resume los sistemas encontrados, los archivos y el espacio contabilizados, además de la presencia de catálogos y portadas.

<p align="center">
  <img src="docs/analisis_del_sd.png" alt="Dashboard con el inventario de sistemas de la tarjeta SD" width="100%">
</p>

### Inspección de catálogo

Permite revisar las filas de `filelist.csv`, el estado de los archivos de juego y sus portadas; el panel lateral muestra la portada del registro seleccionado.

<p align="center">
  <img src="docs/preview_csv.png" alt="Inspector de filelist.csv con registros, estado de juegos y vista previa de portada" width="100%">
</p>

## Características

- **Detección de unidades:** reconoce unidades extraíbles y volúmenes cuya estructura contiene directorios SF3500 conocidos.
- **Análisis del contenido:** inventaría los sistemas reconocidos y presenta cantidades de archivos, tamaños, extensiones, catálogos y archivos de imagen.
- **Explorador:** lista los archivos y subdirectorios de cada sistema, filtra por nombre o extensión y muestra detalles del elemento seleccionado.
- **Inspección de CSV:** presenta una vista previa de archivos CSV con codificación, separador, encabezados, cantidad de filas y registros irregulares.
- **Revisión de `filelist.csv`:** muestra los registros, comprueba si están presentes los archivos de juego y las portadas asociadas, y detecta filas inválidas y duplicados.
- **Gestión de catálogo:** permite importar ROMs, cambiar el título visible, reemplazar o agregar portadas, revisar duplicados y consolidar registros.
- **Eliminación controlada:** permite seleccionar juegos, revisar el resumen y confirmar la eliminación de sus entradas y archivos asociados.
- **Importación con progreso:** verifica el formato de los archivos seleccionados, copia las ROMs al sistema correspondiente y actualiza el catálogo.
- **Conservación de copias:** las escrituras del catálogo generan un backup del CSV original.
- **Interfaz accesible por teclado:** navegación mediante tablas, diálogos, atajos y mensajes de estado.

## Tecnologías

| Tecnología | Uso |
|---|---|
| Python 3.12+ | Lenguaje y runtime |
| Textual | Interfaz de terminal interactiva |
| textual-image | Vista previa de imágenes dentro de la TUI |
| Pillow | Lectura, orientación y conversión de portadas a PNG |
| psutil | Detección de particiones y consulta del espacio de almacenamiento |
| platformdirs | Dependencia de ejecución declarada por el proyecto |
| uv | Gestión del entorno y las dependencias del proyecto |
| pytest y Ruff | Pruebas y revisión de calidad |
| PyInstaller | Empaquetado de la distribución portable de Windows |

## Requisitos

### Distribución portable

- Windows de 64 bits.
- No requiere instalar Python: la distribución incluye el ejecutable y sus dependencias.
- Una tarjeta SD o unidad con contenido SF3500 para utilizar las funciones de administración.

### Ejecución desde el código fuente

- Windows.
- Python 3.12 o superior.
- [uv](https://docs.astral.sh/uv/getting-started/installation/) para sincronizar las dependencias.

## Instalación y descarga

### Descargar la versión publicada

La versión **v0.1.0** está disponible como distribución portable para Windows x64:

**[Descargar SF3500 Manager v0.1.0 para Windows x64](https://github.com/IngSystemCix/sf3500-manager/releases/download/v0.1.0/SF3500-Manager-v0.1.0-windows-x64.zip)** · [Notas y archivos de la versión](https://github.com/IngSystemCix/sf3500-manager/releases/tag/v0.1.0)

1. Descarga el archivo `SF3500-Manager-v0.1.0-windows-x64.zip`.
2. Extrae el ZIP en una carpeta de tu elección.
3. Abre la carpeta extraída y ejecuta `SF3500-Manager.exe`.
4. Mantén juntos el ejecutable y la carpeta `_internal`; el ejecutable depende de los archivos incluidos en esa carpeta.

La aplicación se ejecuta en una ventana de terminal. Conecta la tarjeta SD y selecciónala desde la pantalla inicial.

### Obtener el código fuente

```powershell
git clone https://github.com/IngSystemCix/sf3500-manager.git
Set-Location sf3500-manager
```

## Guía de uso

1. **Conecta la tarjeta SD.** Ejecuta `SF3500-Manager.exe` si utilizas la distribución portable, o inicia la aplicación desde el entorno Python.
2. **Selecciona una unidad.** La pantalla inicial muestra las unidades detectadas y sus datos. Usa las flechas para cambiar la fila resaltada; `Enter` abre la unidad seleccionada. Pulsa `R` para volver a detectar las unidades.
3. **Revisa el dashboard.** El análisis se ejecuta en segundo plano. La tabla resume los directorios de sistemas encontrados; selecciona una fila y pulsa `Enter` para explorar ese directorio.
4. **Explora archivos.** Filtra por nombre o extensión. Al seleccionar `filelist.csv` se abre el inspector de catálogo; al seleccionar otro CSV se abre el inspector genérico de CSV.
5. **Administra el catálogo.** En el inspector de `filelist.csv`, selecciona el registro que quieres revisar y utiliza los atajos:

| Tecla | Acción |
|---|---|
| `R` | Volver a analizar el catálogo |
| `D` | Ver grupos de registros duplicados |
| `M` | Preparar la consolidación del catálogo |
| `X` | Seleccionar juegos para eliminar |
| `N` | Cambiar el título visible de un juego |
| `A` | Seleccionar o reemplazar una portada |
| `I` | Importar uno o más juegos |
| `Escape` | Volver a la pantalla anterior |
| `Q` | Salir de la aplicación |

Las operaciones de consolidación y eliminación requieren confirmación. La eliminación informa qué registros, juegos y portadas se verán afectados; las portadas ambiguas o compartidas se conservan.

### Importar juegos

En el inspector del catálogo, pulsa `I` e introduce las rutas completas de las ROMs separadas por punto y coma. Por ejemplo:

```text
C:\Juegos\Juego1.gba;C:\Juegos\Juego2.gba
```

La aplicación deriva los títulos de los nombres de archivo, copia los archivos al directorio del sistema y actualiza `filelist.csv`. La pantalla muestra el progreso de transferencia. La importación no extrae archivos ZIP; los formatos ZIP aceptados se copian como archivos de juego.

### Sistemas y formatos admitidos para importar

La extensión se valida según el directorio de sistema de destino:

| Directorio | Formatos admitidos |
|---|---|
| `atari` | `.a26`, `.bin`, `.rom`, `.zip` |
| `fc` | `.nes`, `.zip` |
| `gb` | `.gb`, `.zip` |
| `gba` | `.gba`, `.zip` |
| `gbc` | `.gbc`, `.zip` |
| `gg` | `.gg`, `.zip` |
| `mame` | `.zip` |
| `md` | `.md`, `.gen`, `.bin`, `.zip` |
| `ngpc` | `.ngp`, `.ngc`, `.zip` |
| `pce` | `.pce`, `.zip` |
| `ps` | `.iso`, `.pbp`, `.chd` |
| `sfc` | `.sfc`, `.smc`, `.zip` |
| `sms` | `.sms`, `.zip` |
| `wsc` | `.ws`, `.wsc`, `.zip` |

## Arquitectura

El código separa presentación, casos de uso, modelos de dominio e infraestructura:

```text
src/sf3500_manager/
├── application/
│   ├── models/             # Datos de importación
│   ├── ports/              # Contratos para acceso al catálogo
│   └── services/           # Análisis, importación y gestión de juegos
├── domain/
│   ├── models/             # Catálogos, sistemas, archivos y análisis
│   └── services/           # Validación de formatos de juego
├── infrastructure/
│   ├── csv/                # Lectura, escritura e inspección de CSV
│   ├── images/             # Conversión de portadas a PNG
│   └── storage/            # Detección de unidades y archivos
├── presentation/
│   ├── app.py              # Aplicación principal Textual
│   └── screens/            # Dashboard, explorador e inspectores
├── cli.py                  # Entrada de la consola sf3500
└── __main__.py             # Entrada para python -m sf3500_manager

packaging/entrypoint.py     # Entrada de PyInstaller
SF3500-Manager.spec         # Configuración del ejecutable
tests/
├── domain/services/        # Pruebas unitarias del dominio
├── integration/            # Flujos y validaciones de seguridad
└── unit/                   # Servicios, catálogos e imágenes
.github/workflows/
├── ci.yml                  # Validaciones en push y pull request
└── release.yml             # Compilación y publicación por tag
```

## Ejecutar desde el código fuente

Desde la raíz del repositorio, sincroniza las dependencias de ejecución y desarrollo:

```powershell
uv sync --locked --all-groups
```

Inicia la aplicación mediante el comando configurado en `pyproject.toml`:

```powershell
uv run --locked sf3500
```

También puedes ejecutarla como módulo:

```powershell
uv run --locked python -m sf3500_manager
```

## Pruebas

Ejecuta la suite completa:

```powershell
uv run --locked pytest
```

Las pruebas existentes cubren la validación de formatos por sistema, deduplicación y consolidación de catálogos, conversión y actualización de portadas, y el flujo de asociación de recursos. Las pruebas de integración incluyen entradas inválidas, colisiones, enlaces simbólicos, rutas fuera del directorio permitido, limpieza ante errores y restauración ante fallos.

Para ejecutar las mismas verificaciones de estilo y formato que utiliza CI:

```powershell
uv run --locked ruff check src/ tests/
uv run --locked ruff format --check src/ tests/
```

## Compilación y empaquetado

El proyecto utiliza PyInstaller en modo de distribución por carpeta: el ejecutable necesita los recursos empaquetados en `_internal`.

```powershell
uv sync --locked --all-groups
uv run --locked pyinstaller --clean --noconfirm SF3500-Manager.spec
```

El resultado se genera en:

```text
dist/SF3500-Manager/
├── SF3500-Manager.exe
└── _internal/
```

## CI/CD y publicación

El workflow de [integración continua](.github/workflows/ci.yml) se ejecuta en Windows cuando hay `push` o `pull_request` hacia `main` o `develop`, y también puede iniciarse manualmente. Instala Python 3.12 y las dependencias bloqueadas, comprueba Ruff y su formato, y ejecuta Pytest.

El workflow de [publicación](.github/workflows/release.yml) se activa al publicar un tag `v*`. Comprueba que el tag siga el formato `vX.Y.Z` y coincida con la versión de `pyproject.toml`; después vuelve a ejecutar las verificaciones, compila el ejecutable Windows, prepara el ZIP portable y genera un archivo SHA-256. Finalmente publica ambos archivos en GitHub Releases.

## Seguridad y validaciones

- El análisis de la tarjeta y la inspección de CSV son operaciones de lectura; `rootfs` se excluye del análisis de sistemas.
- Las funciones que modifican datos requieren una acción del usuario. La consolidación y eliminación presentan una pantalla de confirmación.
- El lector de `filelist.csv` detecta filas inválidas y evita rutas absolutas o nombres que escapen del directorio del catálogo. Importar, consolidar o eliminar se bloquea cuando hay filas inválidas.
- La importación valida que las ROMs existan, no sean enlaces simbólicos y tengan una extensión admitida para el sistema de destino. También rechaza colisiones de nombres y prepara los archivos antes de copiarlos.
- Las portadas admiten PNG, JPG, JPEG, WEBP y BMP como entrada y se convierten a PNG. La aplicación rechaza archivos inválidos, destinos en conflicto y portadas ambiguas.
- La asociación y modificación de recursos comprueba rutas dentro del directorio del sistema y no sigue enlaces simbólicos hacia directorios externos.
- Las modificaciones del catálogo generan una copia de respaldo. La escritura temporal se valida antes de reemplazar el CSV; las operaciones de importación y eliminación incorporan limpieza o restauración ante errores.

> **Importante:** la aplicación puede modificar o eliminar archivos cuando se ejecutan las acciones de importación, cambio de portada, consolidación o eliminación. Revisa la unidad seleccionada y las confirmaciones antes de continuar; conserva una copia de seguridad independiente de los datos importantes.

## Licencia

SF3500 Manager se distribuye bajo la licencia [MIT](LICENSE).

## Autor y enlaces

- **Autor:** [IngSystemCix](https://github.com/IngSystemCix)
- **Repositorio:** [github.com/IngSystemCix/sf3500-manager](https://github.com/IngSystemCix/sf3500-manager)
- **Versiones:** [GitHub Releases](https://github.com/IngSystemCix/sf3500-manager/releases)
- **Problemas y solicitudes:** [GitHub Issues](https://github.com/IngSystemCix/sf3500-manager/issues)
