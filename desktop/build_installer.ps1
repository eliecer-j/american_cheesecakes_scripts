param(
    [string]$InnoSetupPath = ""
)

$ErrorActionPreference = "Stop"
Set-Location $PSScriptRoot

$py = Join-Path (Split-Path $PSScriptRoot -Parent) ".venv\Scripts\python.exe"
if (-not (Test-Path $py)) {
    $py = "python"
}

# Limpiar salidas y restos de compilaciones anteriores (PyInstaller, Nuitka, instaladores viejos)
$distDir = Join-Path $PSScriptRoot "dist"
$stageDir = Join-Path $distDir "GestorDeVentas"
$setupExe = Join-Path $distDir "GestorDeVentas_Setup.exe"
$buildDir = Join-Path $PSScriptRoot "build"
foreach ($ruta in @($stageDir, $setupExe, $buildDir, (Join-Path $distDir "main.build"), (Join-Path $distDir "main.dist"))) {
    if (Test-Path $ruta) {
        Remove-Item -Recurse -Force $ruta
    }
}
foreach ($ruta in @((Join-Path $PSScriptRoot "nuitka-crash-report.xml"))) {
    if (Test-Path $ruta) {
        Remove-Item -Force $ruta
    }
}
if (Test-Path $distDir) {
    Get-ChildItem -Path $distDir -Directory -Filter "*.dist" -ErrorAction SilentlyContinue |
        ForEach-Object { Remove-Item -Recurse -Force $_.FullName }
}

# Comprobar PyInstaller sin que el stderr de Python corte el script
$ErrorActionPreference = "Continue"
& $py -m PyInstaller --version 2>$null
$pyinstallerOk = ($LASTEXITCODE -eq 0)
$ErrorActionPreference = "Stop"
if (-not $pyinstallerOk) {
    throw "No está instalado PyInstaller. Instálalo con: `"$py`" -m pip install pyinstaller"
}

Write-Host "1/2 Empaquetando la aplicación con PyInstaller..."
$ErrorActionPreference = "Continue"
& $py -m PyInstaller --noconfirm --clean desktop.spec
$codigoPyInstaller = $LASTEXITCODE
$ErrorActionPreference = "Stop"
if ($codigoPyInstaller -ne 0) {
    throw "PyInstaller falló."
}

$exe = Join-Path $stageDir "GestorDeVentas.exe"
if (-not (Test-Path $exe)) {
    throw "No se encontró el ejecutable compilado: $exe"
}

if (-not $InnoSetupPath) {
    $candidatos = @(
        "${env:ProgramFiles(x86)}\Inno Setup 6\ISCC.exe",
        "$env:ProgramFiles\Inno Setup 6\ISCC.exe",
        "$env:LOCALAPPDATA\Programs\Inno Setup 6\ISCC.exe"
    )
    $cmd = Get-Command iscc.exe -ErrorAction SilentlyContinue
    if ($cmd) {
        $candidatos += $cmd.Source
    }
    foreach ($c in $candidatos) {
        if ($c -and (Test-Path $c)) {
            $InnoSetupPath = $c
            break
        }
    }
}

if (-not $InnoSetupPath -or -not (Test-Path $InnoSetupPath)) {
    Write-Host "No se encontró ISCC.exe de Inno Setup 6."
    Write-Host "Abre installer.iss con Inno Setup y pulsa Compile, o pasa la ruta con -InnoSetupPath."
    exit 1
}

Write-Host "2/2 Compilando el instalador con Inno Setup..."
$ErrorActionPreference = "Continue"
& $InnoSetupPath "installer.iss"
$codigoInno = $LASTEXITCODE
$ErrorActionPreference = "Stop"
if ($codigoInno -ne 0) {
    throw "Inno Setup falló."
}

Write-Host "Listo. Instalador generado en: dist\GestorDeVentas_Setup.exe"
