# Builds dist\ZuelongBot.exe and puts a "Zuelooong Bot" shortcut on the desktop.
# Run from this folder:  powershell -ExecutionPolicy Bypass -File .\build.ps1
$ErrorActionPreference = "Stop"
Set-Location $PSScriptRoot

python -m pip install --quiet numpy==2.5.5 mss==10.2.0 pillow==13.0.0 pyinstaller==6.22.3
python -m tools.make_icon

python -m PyInstaller --noconfirm --clean --onefile --windowed `
    --name ZuelongBot `
    --icon assets\icon.ico `
    --add-data "assets;assets" `
    --exclude-module cv2 --exclude-module PIL --exclude-module matplotlib `
    main.py
if ($LASTEXITCODE -ne 0) { throw "PyInstaller failed" }

$exe = Join-Path $PSScriptRoot "dist\ZuelongBot.exe"
$desktop = [Environment]::GetFolderPath("Desktop")
$shell = New-Object -ComObject WScript.Shell
$lnk = $shell.CreateShortcut((Join-Path $desktop "Zuelooong Bot.lnk"))
$lnk.TargetPath = $exe
$lnk.WorkingDirectory = Split-Path $exe
$lnk.IconLocation = "$exe,0"
$lnk.Description = "Zuelooong arcade bot for Loomian Legacy"
$lnk.Save()
Write-Host "Built $exe and created the desktop shortcut 'Zuelooong Bot'."
