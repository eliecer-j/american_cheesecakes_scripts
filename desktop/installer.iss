; Inno Setup script para Gestor de Ventas
; Requiere Inno Setup 6+ (https://jrsoftware.org/isinfo.php)
;
; Antes de compilar este script hay que generar el ejecutable con PyInstaller:
;   ..\.venv\Scripts\python.exe -m pip install pyinstaller
;   pyinstaller desktop.spec
; o simplemente ejecutar:  .\build_installer.ps1
;
; Resultado: dist\GestorDeVentas_Setup.exe
;
; Notas:
; - Se instala por usuario en %LocalAppData%\Programs\GestorDeVentas (no requiere administrador)
;   para que la app pueda escribir su carpeta data\ (SQLite, informes, respaldos) sin problemas.
; - La carpeta data\ de distribución se toma de los archivos maestros del proyecto,
;   NO de dist\GestorDeVentas\data (así no se empaquetan usuarios, informes ni respaldos locales).
; - El ejecutable y sus dependencias se generan con PyInstaller en dist\GestorDeVentas.
; - En actualizaciones, los archivos de datos existentes no se sobrescriben.

#define MyAppName "Gestor de Ventas"
#define MyAppVersion "1.2.0"
#define MyAppPublisher "Eliecer"
#define MyAppExeName "GestorDeVentas.exe"

[Setup]
AppId={{8E6C1F6B-5C9E-4B9E-9C7A-6C9D5E4A1B23}
AppName={#MyAppName}
AppVersion={#MyAppVersion}
AppVerName={#MyAppName} {#MyAppVersion}
AppPublisher={#MyAppPublisher}
DefaultDirName={userpf}\GestorDeVentas
DefaultGroupName={#MyAppName}
DisableProgramGroupPage=yes
; Instalación por usuario: la app escribe en {app}\data
PrivilegesRequired=lowest
OutputDir=dist
OutputBaseFilename=GestorDeVentas_Setup
Compression=lzma2
SolidCompression=yes
WizardStyle=modern
SetupIconFile=assets\gestor_ventas.ico
UninstallDisplayIcon={app}\{#MyAppExeName}
CloseApplications=yes
RestartApplications=no
SetupLogging=yes
VersionInfoVersion=1.2.0.0
VersionInfoProductName={#MyAppName}

[Languages]
Name: "spanish"; MessagesFile: "compiler:Languages\Spanish.isl"

[Tasks]
Name: "desktopicon"; Description: "Crear un acceso directo en el escritorio"; GroupDescription: "Accesos directos:"; Flags: unchecked

[Files]
; Ejecutable y dependencias de PyInstaller 6 (carpeta _internal)
Source: "dist\GestorDeVentas\{#MyAppExeName}"; DestDir: "{app}"; Flags: ignoreversion
Source: "dist\GestorDeVentas\_internal\*"; DestDir: "{app}\_internal"; Flags: ignoreversion recursesubdirs createallsubdirs

; Datos maestros iniciales limpios. onlyifdoesntexist evita perder datos al actualizar.
Source: "data\base\base_0.xlsx"; DestDir: "{app}\data\base"; Flags: onlyifdoesntexist
Source: "data\plantilla\base_0.json"; DestDir: "{app}\data\plantilla"; Flags: onlyifdoesntexist
Source: "data\json\gemini-code.json"; DestDir: "{app}\data\json"; Flags: onlyifdoesntexist
Source: "data\test_stock.txt"; DestDir: "{app}\data"; Flags: onlyifdoesntexist

[Dirs]
Name: "{app}\data"
Name: "{app}\data\base"
Name: "{app}\data\base\backups"
Name: "{app}\data\base\informes"
Name: "{app}\data\plantilla"
Name: "{app}\data\plantilla\backups"
Name: "{app}\data\json"
Name: "{app}\data\resultado"
Name: "{app}\data\ventas_mod"
Name: "{app}\data\ventas_compilatorio"
Name: "{app}\data\reportes"

[Icons]
Name: "{userprograms}\{#MyAppName}"; Filename: "{app}\{#MyAppExeName}"
Name: "{userdesktop}\{#MyAppName}"; Filename: "{app}\{#MyAppExeName}"; Tasks: desktopicon

[Run]
Filename: "{app}\{#MyAppExeName}"; Description: "Iniciar {#MyAppName}"; Flags: nowait postinstall skipifsilent
