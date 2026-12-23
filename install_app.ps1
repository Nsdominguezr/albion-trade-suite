$ErrorActionPreference = "Stop"

$RepoDir = Split-Path -Parent $MyInvocation.MyCommand.Path
Set-Location $RepoDir

if (-not (Test-Path ".venv")) {
    Write-Host "[Albion Trade Suite] Creando entorno virtual .venv..."
    python -m venv .venv
}

& ".venv\Scripts\pip.exe" install -q -r requirements-desktop.txt

$PythonW = Join-Path $RepoDir ".venv\Scripts\pythonw.exe"
$DesktopPy = Join-Path $RepoDir "desktop.py"
$IconFile = Join-Path $RepoDir "static\icon.ico"
$StartMenu = [Environment]::GetFolderPath("Programs")
$DesktopPath = [Environment]::GetFolderPath("Desktop")

$WshShell = New-Object -ComObject WScript.Shell

foreach ($Folder in @($StartMenu, $DesktopPath)) {
    $Shortcut = $WshShell.CreateShortcut((Join-Path $Folder "Albion Trade Suite.lnk"))
    $Shortcut.TargetPath = $PythonW
    $Shortcut.Arguments = "`"$DesktopPy`""
    $Shortcut.WorkingDirectory = $RepoDir
    if (Test-Path $IconFile) {
        $Shortcut.IconLocation = $IconFile
    }
    $Shortcut.Description = "Dashboard local de mercado, arbitraje y crafteo para Albion Online"
    $Shortcut.Save()
}

Write-Host "Instalado en el Menu Inicio y Escritorio como 'Albion Trade Suite'."
