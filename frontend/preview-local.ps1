$ErrorActionPreference = 'Stop'
Set-Location -LiteralPath $PSScriptRoot
$viteEntry = Join-Path $PSScriptRoot 'node_modules/vite/bin/vite.js'
if (-not (Test-Path -LiteralPath $viteEntry)) { throw 'Run npm install in the project directory first.' }
$previewProcess = Start-Process -FilePath (Get-Command node.exe).Source -ArgumentList @('node_modules/vite/bin/vite.js','preview','--host','127.0.0.1','--port','4179','--strictPort') -WorkingDirectory $PSScriptRoot -WindowStyle Hidden -PassThru
Start-Sleep -Seconds 3
if ($previewProcess.HasExited) { throw 'The preview could not start on port 4179. Use npm run dev for another port.' }
Write-Output "maḥṣūl preview at http://127.0.0.1:4179/ (PID $($previewProcess.Id))"

