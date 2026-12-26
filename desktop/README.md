# Gestor de Ventas · App de escritorio

Aplicación de escritorio (Python + PySide6) que lleva los procesos de `app.py` (ventas, unir stock,
informe Excel y ventas del mes) a una interfaz gráfica, organizada por **informes** independientes,
con **login**, **base de datos SQLite**, **historial** por informe, **nuevos productos** y un
**Excel base generado por código** desde una plantilla editable que conserva el formato original.

## Requisitos e instalación

```powershell
# Desde la carpeta desktop/
..\.venv\Scripts\python.exe -m pip install -r requirements.txt
```

## Ejecutar

```powershell
..\.venv\Scripts\python.exe main.py
```

### Verificación de licencia
Antes de mostrar el login (y al volver a abrirlo tras cerrar sesión), la app consulta el contenido
actual de `licencias.json` en el repositorio `eliecer-j/licencias`. Usa la API de contenidos de GitHub
con un parámetro único anticaché y, como respaldo, la URL raw
`https://raw.githubusercontent.com/eliecer-j/licencias/refs/heads/main/licencias.json`.

- Si `achek_001_ventas_informe` es `true`, continúa.
- Si es `false`, está ausente o la respuesta no es válida, muestra **Licencia vencida** y el correo
  de contacto `eliecerjp47@gmail.com`, y se cierra.
- Si la API de GitHub falla por SSL, timeout o error de red, intenta automáticamente la URL raw de
  respaldo antes de asumir que no hay conexión.
- Solo si también falla la URL raw por red/SSL, muestra **No hay internet. No se puede continuar.**
  y se cierra.
- Por lo tanto, la app requiere conexión a internet al iniciarse.

### Credenciales iniciales

- Usuario: `admin`
- Contraseña: `admin123`

El usuario se crea automáticamente en `data/app.db` (SQLite) la primera vez. Las contraseñas se guardan
con hash PBKDF2-SHA256. Desde el menú de usuario (arriba a la derecha) se pueden crear, eliminar y
restablecer usuarios (solo administradores); cualquier usuario puede cambiar su propia contraseña.

## Flujo guiado por informes

La aplicación funciona como un **asistente paso a paso** (estilo Typeform): se muestra una sola
pantalla a la vez, con una acción principal y avance automático al completar cada paso. No hace falta
conocer el orden de los módulos.

1. Al iniciar sesión se abre **Mis informes** (inicio): lista de informes con fecha, estado
   (`Sin iniciar`, `En curso`, `Completo`) y última actividad. Las acciones disponibles son
   **Nuevo informe**, **Continuar informe** / **Ver resumen**, **Abrir carpeta**, **Historial** y
   **Eliminar**.
2. **＋ Nuevo informe** entra al asistente en el paso **Datos del informe**:
   - Fecha, nombre sugerido `informe_<YYYY-MM-DD>` (si ya existe, `_2`, `_3`, …) y descripción opcional.
   - Al crear se crea el registro en SQLite y la carpeta propia:
     ```
     data/reportes/<nombre>/
     ├── test_stock.txt              # copia del stock para este informe
     ├── ventas_mod/                 # entrada y salidas de Ventas
     ├── resultado/resultado.csv
     ├── informes/                   # base_0_<fecha>_modificado.xlsx
     ├── ventas_compilatorio/
     └── backups/
     ```
3. El asistente continúa en este orden:
   - **Ventas**: seleccionar el archivo de ventas y generar `montos.csv`, `sucursales.csv`, `ventas.csv`.
   - **Unir stock**: revisar/editar `test_stock.txt` (Bloc de notas) y generar `resultado/resultado.csv`.
   - **Productos nuevos** *(se omite si no hay)*: productos de `resultado.csv` que aún no están en el
     Excel base; se pueden agregar al catálogo o continuar sin agregarlos.
   - **Informe Excel**: generar `informes/base_0_<fecha>_modificado.xlsx` con la hoja `modificado`.
   - **Listo**: resumen con métricas, archivos principales y accesos a Abrir, carpeta, archivos,
     historial, productos nuevos o crear otro informe.
4. Al abrir un informe existente, el asistente calcula qué pasos ya están completos según los archivos
   de su carpeta y entra directamente al primer paso pendiente (o al resumen si ya está completo).
   Se puede volver atrás para revisar o repetir un paso.
5. Cada ejecución guarda `informe_id` en el historial, registra sus salidas en `archivos_informe` y
   escribe los archivos dentro de la carpeta del informe activo (los informes no se mezclan).

### Herramientas secundarias

La barra superior reemplaza la antigua barra lateral. El menú **Herramientas** contiene:
**Archivos del informe**, **Historial**, **Productos nuevos**, **Base Excel**, **Ventas del Mes** y
**Ajustes**. El menú de usuario contiene **Cambiar contraseña**, **Usuarios** (admin) y
**Cerrar sesión**. Estas herramientas quedan fuera del camino principal para no exigir conocer todos
los módulos.

### Migración inicial

La primera vez que se ejecuta esta versión, si no existe ningún informe, se crea automáticamente
`informe_<fecha de hoy>` en `data/reportes/` y se copian allí los archivos existentes de
`data/ventas_mod`, `data/resultado`, `data/base/informes` y `data/ventas_compilatorio`; el historial
anterior sin informe queda asociado a ese informe inicial. La operación es idempotente.

## Secciones del informe activo

| Sección | Qué hace |
|---|---|
| 🧾 **Ventas** | Genera `montos.csv`, `sucursales.csv` y `ventas.csv` en `ventas_mod/` del informe. |
| 🔗 **Unir Stock** | Une `ventas.csv` con el `test_stock.txt` del informe y genera `resultado/resultado.csv`. Incluye el botón **📝 Abrir en Bloc de notas** para editar el stock desde la app. |
| 📊 **Informe Excel** | Llena la hoja `base_0_navidad` con `resultado.csv` y guarda `informes/base_0_<fecha>_modificado.xlsx` con **únicamente la hoja modificada** (`modificado`). Lista productos sin datos y sobrantes. |
| 🆕 **Nuevos productos** | Detecta productos del merge que no están en el Excel base, los inserta en la sección elegida, actualiza el mapeo JSON y regenera el Excel base. También permite **agregar secciones nuevas** al Excel base (nombre, estilo/plantilla y posición), tanto en la herramienta como en el paso del asistente guiado; la sección se crea vacía y luego se le agregan productos. |
| 📗 **Base Excel** | Ver la estructura del catálogo maestro, renombrar/agregar/eliminar productos, **agregar secciones nuevas** (clonando encabezado/estilo de otra sección), **eliminar secciones completas** (encabezado, productos y subtotales, ajustando fórmulas y sin poder borrar la sección de totales) e **importar cambios hechos manualmente en `base_0.xlsx`** hacia la plantilla. Renombrar/eliminar e importar sincronizan automáticamente `gemini-code.json` (con respaldo en `data/json/backups/`). Cada edición regenera automáticamente el Excel base con respaldo; si hay cambios externos o falta el `.xlsx`, aparece la acción contextual **Descartar y reconstruir / Reconstruir Excel base**. |
| 📁 **Archivos del informe** | Archivos generados en el informe activo agrupados por proceso, con Abrir / Abrir carpeta. |
| 🕘 **Historial** | Ejecuciones del informe activo (o de todos los informes), con filtros, detalle, log, abrir salidas y eliminar/limpiar. |

Todos los procesos corren en segundo plano (no congelan la ventana) y registran su ejecución en el
historial, tanto si terminan bien (`ok`) como si fallan (`error`).

### Módulos independientes

- **📅 Ventas del Mes**: genera la tabla pivotada por sucursal y fecha a partir del `.xlsx` de movimientos de caja.
  No pertenece a ningún informe; su salida se guarda en la ruta configurada en Ajustes
  (por defecto `data/ventas_compilatorio/resultados.xlsx`). Su historial es global (`informe_id` vacío) y se
  consulta en Historial → «Todos los informes».
- **⚙️ Ajustes**: parametriza la aplicación (tabla SQLite `ajustes`):
  - **Informes**: prefijo del nombre (`informe_`) y stock semilla para nuevos informes.
  - **Informe Excel**: prefijo y sufijo del archivo exportado, hoja base de la plantilla y nombre de la hoja
    exportada (solo se exporta esa hoja, por defecto `modificado`).
  - **Base Excel**: activar/desactivar respaldo automático al regenerar.
  - **Historial**: máximo de ejecuciones a conservar (20–5000).
  - **Ventas del Mes**: archivo de salida por defecto.
  - **Datos**: ubicación de la carpeta de datos y accesos directos.

## Catálogo maestro vs. informes

- **Global (catálogo maestro):** `data/plantilla/base_0.json`, `data/base/base_0.xlsx`,
  `data/json/gemini-code.json`, `data/base/backups/`, `data/plantilla/backups/`,
  `data/json/backups/` y la marca de sincronización `data/plantilla/base_0.sync.json`.
- El mapeo `gemini-code.json` se sincroniza automáticamente al renombrar/eliminar productos o
  secciones desde Base Excel y al importar cambios desde Excel (detecta renombrados por fila y
  elimina equivalencias de productos que ya no existen). Antes de modificarlo se guarda un respaldo
  en `data/json/backups/`.
- Los productos nuevos agregados desde cualquier informe actualizan el catálogo maestro (plantilla,
  Excel y JSON), por lo que estarán disponibles en ese informe y en los futuros. Los archivos ya
  generados de otros informes no se modifican.

## Datos y base de datos SQLite

```
data/
├── app.db                       # SQLite: usuarios, informes, historial, archivos_informe
├── plantilla/base_0.json        # Modelo declarativo del Excel base (catálogo maestro)
├── plantilla/base_0.sync.json   # Marca de sincronización Excel <-> plantilla
├── plantilla/backups/           # Respaldos de la plantilla antes de importar desde Excel
├── base/base_0.xlsx             # Excel base regenerado desde la plantilla
├── base/backups/                # Respaldos automáticos antes de regenerar
├── base/informes/               # (legado) informes previos a la migración
├── json/gemini-code.json        # Mapeo nombre Excel -> nombre merge (catálogo maestro)
├── json/backups/                # Respaldos del mapeo antes de renombrar/eliminar/importar
├── test_stock.txt               # Stock semilla para nuevos informes
├── resultado/                   # (legado) datos previos a la migración
├── ventas_mod/                  # (legado) datos previos a la migración
├── ventas_compilatorio/         # (legado) datos previos a la migración
└── reportes/
    ├── informe_2026-12-22/      # un espacio de trabajo por informe
    └── informe_2026-12-22_2/
```

### Tablas SQLite (`data/app.db`)

- `usuarios`: `id`, `usuario` (único), `nombre`, `rol` (`admin`/`usuario`), `password_hash`, `creado`,
  `actualizado`.
- `informes`: `id`, `nombre` (único, sin distinguir mayúsculas), `fecha_reporte`, `descripcion`,
  `creado_por`, `creado_en`, `carpeta`, `estado`.
- `historial`: `id`, `uid`, `fecha`, `proceso`, `estado`, `usuario`, `duracion`, `entradas` (JSON),
  `salidas` (JSON), `resumen`, `log`, `extra` (JSON), `informe_id` (FK a `informes`; `NULL` para módulos
  independientes como Ventas del Mes).
- `archivos_informe`: `id`, `informe_id` (FK con `ON DELETE CASCADE`), `proceso`, `ruta`, `nombre`,
  `categoria` (`salida`/`respaldo`), `fecha`.
- `ajustes`: `clave`, `valor`, `actualizado` (parámetros editables desde ⚙️ Ajustes).

Las bases creadas con versiones anteriores se migran automáticamente (`ALTER TABLE historial ADD
COLUMN informe_id` y creación de tablas nuevas) sin perder usuarios ni historial.

## Excel base generado por código

- `data/base/base_0.xlsx` se construye con `app/core/excel_base/generador.py` a partir de
  `data/plantilla/base_0.json` (extraído con `tools/extraer_plantilla.py`).
- El modelo conserva valores, fórmulas (incluidas las originales), estilos, celdas combinadas, anchos
  de columna, alturas de fila, área de impresión y configuración de página.
- Al agregar, renombrar o eliminar un producto o sección, `app/core/excel_base/operaciones.py` ajusta
  fórmulas, subtotales, totales y rangos combinados; luego se **regenera automáticamente** el libro
  completo y se crea un respaldo. No hay un botón fijo de regenerar: la acción **Reconstruir Excel base**
  aparece solo si falta el `.xlsx` o si la plantilla quedó pendiente de regenerar.
- Si se edita `base_0.xlsx` fuera de la app, el aviso ofrece **Importar cambios detectados** (conservar
  lo editado) o **Descartar y reconstruir** (volver a la plantilla actual, con respaldo previo).
- **Editar el Excel base por fuera:** la fuente de verdad es `data/plantilla/base_0.json`. Si abres
  `data/base/base_0.xlsx` en Excel y cambias fórmulas, totales, estilos, productos o secciones, entra a
  **Herramientas → Base Excel** y pulsa **📥 Importar cambios desde Excel base** (o **Importar cambios
  detectados** si la app muestra el aviso amarillo). La importación:
  1. Crea respaldos del Excel en `data/base/backups/` y de la plantilla en `data/plantilla/backups/`.
  2. Re-extrae la plantilla completa desde el Excel (valores, fórmulas, estilos, merges, configuración).
  3. Conserva los metadatos de productos agregados que sigan existiendo.
  4. Actualiza la marca de sincronización y registra la ejecución en el historial.
- La app detecta automáticamente si `base_0.xlsx` cambió fuera de ella comparando su hash con la marca
  de sincronización; si no importas los cambios, la siguiente regeneración desde la app sobrescribirá el
  Excel con la plantilla anterior (dejando respaldo).

## Pruebas

```powershell
..\.venv\Scripts\python.exe -m pytest tests -q
```

- `tests/test_paridad_excel.py`: paridad round-trip del Excel base (celda por celda, estilos, merges,
  dimensiones) y operaciones de inserción/eliminación de productos y secciones.
- `tests/test_core_paridad.py`: compara las salidas del core nuevo contra el `app.py` original.
- `tests/test_auth_historial.py`: login e historial sobre SQLite.
- `tests/test_nuevos_productos.py`: detección, agregado transaccional, regeneración y mapeo JSON.
- `tests/test_informes.py`: creación de informes, migración inicial, migración de esquema SQLite,
  aislamiento de archivos/historial entre informes y borrado.
- `tests/test_ajustes.py`: ajustes parametrizables (prefijo de informes, stock semilla, exportación de una
  sola hoja, respaldo automático, máximo de historial y salida de Ventas del Mes).
- `tests/test_importar_excel.py`: detección de cambios externos en `base_0.xlsx` y de plantilla pendiente
  de regenerar, importación hacia la plantilla con respaldos y conservación de metadatos/fórmulas.
- `tests/test_flujo.py`: estado del recorrido guiado (pasos completos, estado mostrado en el listado y
  reanudación en el primer paso pendiente).
- `tests/test_licencia.py`: verificación remota de licencia (activa, vencida, respuesta inválida, sin
  internet y timeout) sin acceso real a la red.
- `tests/test_mapeo_sync.py`: respaldo y sincronización de `gemini-code.json` al renombrar, eliminar
  o importar cambios del Excel base.

## Empaquetar y crear instalador (PyInstaller + Inno Setup)

Requisitos: **PyInstaller** en el entorno virtual e **Inno Setup 6**.

```powershell
..\.venv\Scripts\python.exe -m pip install pyinstaller
.\build_installer.ps1
```

Si `ISCC.exe` está en otra ruta:

```powershell
.\build_installer.ps1 -InnoSetupPath "C:\Program Files (x86)\Inno Setup 6\ISCC.exe"
```

El script:
1. Limpia salidas anteriores (`dist\GestorDeVentas`, instalador previo, `build\`, restos de Nuitka)
   para evitar empaquetar un ejecutable viejo.
2. Compila con `pyinstaller --noconfirm --clean desktop.spec` usando `main.py` y el icono
   `assets\gestor_ventas.ico`.
3. Compila `installer.iss` → `dist\GestorDeVentas_Setup.exe`.

Opción manual: ejecutar `pyinstaller desktop.spec` y luego abrir `installer.iss` en Inno Setup y
pulsar **Compile**.

El instalador queda en `dist\GestorDeVentas_Setup.exe` y:

- Instala por usuario en `%LocalAppData%\Programs\GestorDeVentas` (no requiere administrador).
- Incluye el ejecutable y las dependencias de PyInstaller (`GestorDeVentas.exe` + `_internal\`).
- Incluye solo los datos maestros limpios (`base_0.xlsx`, plantilla JSON, mapeo JSON y stock semilla);
  **no** empaqueta `app.db`, informes ni respaldos locales.
- Crea la estructura de carpetas `data\` necesaria para trabajar.
- En actualizaciones no sobrescribe los archivos de datos existentes (`onlyifdoesntexist`).
- Crea acceso directo en el menú de inicio y opcionalmente en el escritorio.
- Usa el icono personalizado de American Cheesecakes (`assets\gestor_ventas.ico`) para el instalador y para el ejecutable.
