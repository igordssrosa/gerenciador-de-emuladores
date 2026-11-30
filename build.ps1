# Gera o .exe e o instalador em dist\.  Uso: powershell -File build.ps1
$ErrorActionPreference = "Stop"
Set-Location $PSScriptRoot

python -m unittest discover tests
if ($LASTEXITCODE -ne 0) { throw "Os testes falharam; nada foi gerado." }

pyinstaller gerenciador.spec --noconfirm
if ($LASTEXITCODE -ne 0) { throw "PyInstaller falhou." }

# O instalador é opcional: só gera se o Inno Setup estiver instalado.
$iscc = @("$env:LOCALAPPDATA\Programs\Inno Setup 6\ISCC.exe", "${env:ProgramFiles(x86)}\Inno Setup 6\ISCC.exe") |
    Where-Object { Test-Path $_ } | Select-Object -First 1
if ($iscc) { & $iscc installer\gerenciador.iss } else { Write-Warning "Inno Setup não encontrado: só o .exe foi gerado." }

# Hash de cada instalador. A atualização automática do app baixa este .sha256 e só instala se o hash bater;
# sem ele ao lado do instalador na release, o app RECUSA atualizar sozinho. Suba os DOIS arquivos na release.
Get-ChildItem dist -Filter "Instalar-GerenciadorEmuladores-*.exe" | ForEach-Object {
    $hash = (Get-FileHash $_.FullName -Algorithm SHA256).Hash.ToLower()
    [IO.File]::WriteAllText("$($_.FullName).sha256", "$hash  $($_.Name)`n", (New-Object Text.UTF8Encoding $false))
    Write-Host "SHA-256 gerado: $($_.Name).sha256"
}

Get-ChildItem dist | Select-Object Name, @{n="MB"; e={[math]::Round($_.Length/1MB,1)}}
