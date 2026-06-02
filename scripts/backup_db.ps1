# backup_db.ps1 - Respaldo manual PostgreSQL (Wallet-P2P)
# Solo exporta datos; no borra datos en la base en ejecucion.

$ErrorActionPreference = 'Stop'

$ContainerName = 'wallet-postgres'
$DbUser = 'wallet'
$DbName = 'wallet'

$ProjectRoot = Split-Path -Parent $PSScriptRoot
$BackupsDir = Join-Path $ProjectRoot 'backups'

if (-not (Test-Path -LiteralPath $BackupsDir)) {
    New-Item -ItemType Directory -Path $BackupsDir -Force | Out-Null
    Write-Host '[INFO] Carpeta backups/ creada.'
}

Write-Host '=== Wallet-P2P - Respaldo manual PostgreSQL ==='
Write-Host '[INFO] Verificando contenedor wallet-postgres...'

$state = & docker inspect -f '{{.State.Running}}' $ContainerName 2>$null
if ($LASTEXITCODE -ne 0 -or $state -ne 'true') {
    Write-Host '[ERROR] El contenedor wallet-postgres no esta en ejecucion.' -ForegroundColor Red
    Write-Host '        Levante el stack: docker compose up -d' -ForegroundColor Yellow
    exit 1
}

$timestamp = Get-Date -Format 'yyyyMMdd_HHmmss'
$fileName = 'wallet_backup_' + $timestamp + '.sql'
$backupPath = Join-Path $BackupsDir $fileName
$containerTmp = '/tmp/' + $fileName

Write-Host '[INFO] Ejecutando pg_dump en el contenedor...'
Write-Host ('[INFO] Base: ' + $DbName + ' Usuario: ' + $DbUser)

& docker exec $ContainerName pg_dump -U $DbUser -d $DbName --no-owner --no-acl --clean --if-exists -f $containerTmp
if ($LASTEXITCODE -ne 0) {
    Write-Host ('[ERROR] pg_dump fallo. Codigo: ' + $LASTEXITCODE) -ForegroundColor Red
    exit $LASTEXITCODE
}

Write-Host ('[INFO] Copiando al host: ' + $backupPath)
$dockerSource = $ContainerName + ':' + $containerTmp
& docker cp $dockerSource $backupPath
if ($LASTEXITCODE -ne 0) {
    Write-Host '[ERROR] docker cp fallo.' -ForegroundColor Red
    exit $LASTEXITCODE
}

& docker exec $ContainerName rm -f $containerTmp | Out-Null

$fileSize = (Get-Item -LiteralPath $backupPath).Length
Write-Host '[OK] Respaldo creado.' -ForegroundColor Green
Write-Host ('     Archivo: ' + $backupPath)
Write-Host ('     Tamano:  ' + $fileSize + ' bytes')
Write-Host ''
Write-Host 'Validacion sugerida despues de un restore:'
Write-Host '  docker exec wallet-postgres psql -U wallet -d wallet -c "SELECT SUM(balance) FROM accounts;"'
Write-Host ''
Write-Host 'Nota: respaldo manual; no es backup automatico.'
