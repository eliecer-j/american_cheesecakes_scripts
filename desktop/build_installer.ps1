param(
    [string]$InnoSetupPath = ""
)

$ErrorActionPreference = "Stop"
Set-Location $PSScriptRoot

$py = Join-Path (Split-Path $PSScriptRoot -Parent) ".venv\Scripts\python.exe"
if (-not (Test-Path $py)) {
    $py = "python"
}

Write-Host "1/2 Empaquetando la aplicación con PyInstaller..."
& $py -m PyInstaller --noconfirm --clean desktop.spec
if ($LASTEXITCODE -ne 0) {
    throw "PyInstaller falló o no está instalado. Instálalo con: `"$py`" -m pip install pyinstaller"
}

if (-not $InnoSetupPath) {
    $candidatos = @(
        "${env:ProgramFiles(x86)}\Inno Setup 6\ISCC.exe",
        "$env:ProgramFiles\Inno Setup 6\ISCC.exe"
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
& $InnoSetupPath "installer.iss"
if ($LASTEXITCODE -ne 0) {
    throw "Inno Setup falló."
}

Write-Host "Listo. Instalador generado en: dist\GestorDeVentas_Setup.exe"
