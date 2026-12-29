# SF3500 Manager

<div align="center">
  <img src="docs/banner.png" alt="SF3500 Manager banner" width="100%">
</div>

<div align="center">

[![Python](https://img.shields.io/badge/Python-3.12+-3776AB?style=for-the-badge&logo=python&logoColor=white)](https://www.python.org/)
[![Textual](https://img.shields.io/badge/Textual-TUI-087EA4?style=for-the-badge&logo=terminal&logoColor=white)](https://textual.textualize.io/)
[![Platform](https://img.shields.io/badge/Windows-11-0078D4?style=for-the-badge&logo=windows&logoColor=white)](https://www.microsoft.com/windows)
[![License](https://img.shields.io/badge/Licencia-MIT-2EA44F?style=for-the-badge)](https://opensource.org/licenses/MIT)
[![Version](https://img.shields.io/badge/Versi%C3%B3n-0.1.0-7950F2?style=for-the-badge)](pyproject.toml)

[![GitHub repo](https://img.shields.io/badge/GitHub-IngSystemCix%2Fsf3500--manager-181717?style=for-the-badge&logo=github)](https://github.com/IngSystemCix/sf3500-manager)
[![Stars](https://img.shields.io/github/stars/IngSystemCix/sf3500-manager?style=for-the-badge&logo=github)](https://github.com/IngSystemCix/sf3500-manager/stargazers)
[![Issues](https://img.shields.io/github/issues/IngSystemCix/sf3500-manager?style=for-the-badge&logo=github)](https://github.com/IngSystemCix/sf3500-manager/issues)
[![Last commit](https://img.shields.io/github/last-commit/IngSystemCix/sf3500-manager?style=for-the-badge&logo=git&logoColor=white)](https://github.com/IngSystemCix/sf3500-manager/commits)

</div>

---

**SF3500 Manager** es una aplicación de terminal interactiva diseñada para administrar y analizar las tarjetas SD de consolas portátiles SF3500. Detecta dispositivos de almacenamiento, identifica la estructura típica de la consola y genera un inventario detallado sin modificar el contenido de la tarjeta.

## Características

- **Detección automática de unidades:** lista unidades extraíbles y unidades con estructura compatible con SF3500.
- **Identificación de dispositivos:** muestra volumen, etiqueta, formato, capacidad, espacio utilizado y disponible.
- **Reconocimiento de carpetas:** analiza los directorios conocidos de Atari, FC, GB, GBA, GBC, GG, MAME, Mega Drive, PS, SFC, SMS y otros sistemas.
- **Inventario detallado:** cuenta archivos, calcula tamaños y detecta CSV de portadas e imágenes por sistema.
- **Interfaz TUI moderna:** navegación rápida desde una terminal con paneles organizados y atajos de teclado.
- **Análisis en segundo plano:** evita bloquear la interfaz mientras recorre el contenido de la tarjeta.
- **Operación segura:** la aplicación excluye enlaces simbólicos, directorios `img` del recorrido de juegos y la carpeta protegida `rootfs`.

> [!NOTE]
> Actualmente el proyecto está enfocado en Windows. La detección de tipo de unidad y la lectura de etiquetas utilizan APIs de Windows.

## Vista general

### Pantalla principal

La pantalla inicial permite seleccionar cualquier unidad detectada y consultar su información antes de abrir el análisis.

<div align="center">
  <img src="docs/pantalla_principal.png" alt="Selector de dispositivos de SF3500 Manager" width="100%">
</div>

### Análisis del almacenamiento

El dashboard presenta los sistemas encontrados, la cantidad de archivos, el espacio ocupado, la presencia de `filelist.csv` y las portadas disponibles.

<div align="center">
  <img src="docs/analisis_del_sd.png" alt="Dashboard de análisis de la tarjeta SD" width="100%">
</div>

## Requisitos

- Windows
- Python 3.12 o superior
- Una consola o tarjeta SD con estructura compatible
- Terminal con soporte de Unicode y colores

## Instalación

### Opción recomendada: `uv`

Clona el repositorio e instala las dependencias del proyecto:

```powershell
git clone https://github.com/IngSystemCix/sf3500-manager.git
cd sf3500-manager
uv sync
```

Ejecuta la aplicación:

```powershell
uv run sf3500
```

### Instalación con `pip`

Puedes crear un entorno virtual e instalar el paquete directamente desde el repositorio:

```powershell
py -3.12 -m venv .venv
.venv\Scripts\activate
python -m pip install --upgrade pip
python -m pip install -e .
sf3500
```

## Uso

1. Conecta la tarjeta SD o unidad externa al equipo.
2. Ejecuta `sf3500`.
3. Selecciona una unidad desde la tabla de dispositivos.
4. Pulsa **Seleccionar** o presiona `Enter` para abrir el dashboard.
5. Revisa los sistemas detectados y los totales del inventario.
6. Pulsa `R` para actualizar las unidades o repetir el análisis.

### Atajos de teclado

| Tecla | Acción |
|---|---|
| `R` | Actualizar unidades o analizar nuevamente |
| `Enter` | Seleccionar la unidad resaltada |
| `Escape` | Volver al selector de dispositivos |
| `Q` | Cerrar la aplicación |

## Directorios reconocidos

SF3500 Manager reconoce la siguiente estructura dentro de la unidad:

| Directorio | Sistema |
|---|---|
| `atari` | Atari |
| `fc` | FC |
| `gb` | Game Boy |
| `gba` | Game Boy Advance |
| `gbc` | Game Boy Color |
| `gg` | Game Gear |
| `mame` | MAME |
| `md` | Mega Drive |
| `ngpc` | Neo Geo Pocket Color |
| `pce` | PC Engine |
| `ps` | PlayStation |
| `sfc` | Super Nintendo |
| `sms` | Sega Master System |
| `wsc` | WonderSwan Color |
| `ebook` | Ebook |
| `movie` | Películas |
| `music` | Música |
| `photo` | Fotos |
| `bgm` | Música de fondo |

Los directorios `roms` y `cubegm` se incluyen como pendientes de clasificación; `rootfs` se trata como protegido y no se analiza.

## Arquitectura

El proyecto aplica una separación básica por responsabilidades:

```text
src/sf3500_manager/
├── application/
│   └── services/       # Casos de uso de alto nivel
├── domain/
│   └── models/         # Modelos de análisis y sistemas
├── infrastructure/
│   └── storage/        # Detección de unidades y recorrido de archivos
├── presentation/
│   ├── app.py          # Aplicación principal Textual
│   └── screens/        # Selector y dashboard
├── cli.py              # Punto de entrada de consola
└── __main__.py         # Ejecución como módulo
```

## Desarrollo

Instala las dependencias de desarrollo y ejecuta las herramientas disponibles:

```powershell
uv sync
uv run ruff check .
uv run mypy src
uv run pytest
```

Para abrir el proyecto como módulo directamente:

```powershell
uv run python -m sf3500_manager
```

## Estado del proyecto

La versión actual permite:

- [x] Detectar unidades extraíbles y compatibles.
- [x] Mostrar información de almacenamiento.
- [x] Analizar sistemas y carpetas conocidas.
- [x] Contar archivos y calcular tamaños.
- [x] Detectar `filelist.csv` y portadas.
- [ ] Gestionar transferencias de ROMs.
- [ ] Validar imágenes y metadatos.
- [ ] Incorporar compatibilidad multiplataforma.

## Contribuir

Las contribuciones son bienvenidas:

1. Haz un fork del repositorio.
2. Crea una rama descriptiva: `git checkout -b feature/nueva-funcion`.
3. Realiza cambios pequeños y comprobables.
4. Ejecuta Ruff, MyPy y Pytest.
5. Abre un Pull Request explicando el problema y la solución.

Si encuentras un error o tienes una idea, puedes abrir una incidencia en [GitHub Issues](https://github.com/IngSystemCix/sf3500-manager/issues).

## Autor

Desarrollado por [IngSystemCix](https://github.com/IngSystemCix).

## Licencia

Este proyecto se distribuye bajo la licencia [MIT](https://opensource.org/licenses/MIT).