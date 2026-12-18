$ErrorActionPreference = 'Stop'
$python = Join-Path $PSScriptRoot '.venv\Scripts\pythonw.exe'
$console = Join-Path $PSScriptRoot '.venv\Scripts\python.exe'
$worker = Join-Path $PSScriptRoot 'worker.py'
$panel = Join-Path $PSScriptRoot 'dashboard.py'
$ws = New-Object -ComObject WScript.Shell
function Set-RelayShortcut($File, $Script) {
    $link = $ws.CreateShortcut($File)
    $link.TargetPath = $python
    $link.WorkingDirectory = $PSScriptRoot
    $link.Arguments = '"' + $Script + '"'
    $link.Save()
}
& $console (Join-Path $PSScriptRoot 'setup_auto.py')
if ($LASTEXITCODE) {throw 'Hook setup failed'}
Set-RelayShortcut (Join-Path ([Environment]::GetFolderPath('Startup')) 'RelayVault Worker.lnk') $worker
Set-RelayShortcut (Join-Path ([Environment]::GetFolderPath('Programs')) 'RelayVault.lnk') $panel
Start-Process -FilePath $python -ArgumentList ('"'+$worker+'"') -WorkingDirectory $PSScriptRoot -WindowStyle Hidden
