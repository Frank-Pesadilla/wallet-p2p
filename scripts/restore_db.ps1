# restore_db.ps1 - Restauracion manual PostgreSQL (Wallet-P2P)
# Uso: .\scripts\restore_db.ps1 -BackupFile .\backups\wallet_backup_YYYYMMDD_HHmmss.sql

param(
    [Parameter(Mandatory = $true)]
    [string]$BackupFile
)

$ErrorActionPreference = 'Stop'

$ContainerName = 'wallet-postgres'
$DbUser = 'wallet'
$DbName = 'wallet'
$ContainerRestorePath = '/tmp/restore.sql'

$ProjectRoot = Split-Path -Parent $PSScriptRoot
$BackupsDir = Join-Path $ProjectRoot 'backups'

function Get-ResolvedBackupPath {
    param([string]$InputPath)

    if ([System.IO.Path]::IsPathRooted($InputPath)) {
        if (Test-Path -LiteralPath $InputPath) {
            return (Resolve-Path -LiteralPath $InputPath).Path
        }
        return $null
    }

    $candidates = @(
        (Join-Path (Get-Location).Path $InputPath),
        (Join-Path $ProjectRoot $InputPath),
        (Join-Path $BackupsDir $InputPath)
    )

    foreach ($candidate in $candidates) {
        if (Test-Path -LiteralPath $candidate) {
            return (Resolve-Path -LiteralPath $candidate).Path
        }
    }

    return $null
}

Write-Host '=== Wallet-P2P - Restauracion manual PostgreSQL ==='

$backupPath = Get-ResolvedBackupPath -InputPath $BackupFile
if (-not $backupPath) {
    Write-Host ('[ERROR] No se encontro el archivo: ' + $BackupFile) -ForegroundColor Red
    Write-Host '        Ejemplo: .\scripts\restore_db.ps1 -BackupFile .\backups\wallet_backup_20260101_120000.sql'
    exit 1
}

Write-Host ('[INFO] Archivo de respaldo: ' + $backupPath)
Write-Host '[INFO] Verificando contenedor wallet-postgres...'

$state = & docker inspect -f '{{.State.Running}}' $ContainerName 2>$null
if ($LASTEXITCODE -ne 0 -or $state -ne 'true') {
    Write-Host '[ERROR] El contenedor wallet-postgres no esta en ejecucion.' -ForegroundColor Red
    Write-Host '        Levante el stack: docker compose up -d' -ForegroundColor Yellow
    exit 1
}

Write-Host ''
Write-Host 'ADVERTENCIA: la restauracion puede SOBRESCRIBIR datos existentes.' -ForegroundColor Yellow
Write-Host ('            Base de datos: ' + $DbName)
Write-Host '            No es replicacion ni failover.'
Write-Host ''
Write-Host 'Se recomienda pausar escrituras antes de restaurar.'
Write-Host ''

$confirm = Read-Host 'Escriba SI (mayusculas) para continuar'
if ($confirm -ne 'SI') {
    Write-Host '[INFO] Restauracion cancelada.'
    exit 0
}

Write-Host '[INFO] Copiando respaldo al contenedor...'
$dockerDest = $ContainerName + ':' + $ContainerRestorePath
& docker cp $backupPath $dockerDest
if ($LASTEXITCODE -ne 0) {
    Write-Host '[ERROR] docker cp fallo.' -ForegroundColor Red
    exit $LASTEXITCODE
}

Write-Host '[INFO] Restaurando con psql...'
& docker exec $ContainerName psql -U $DbUser -d $DbName -v ON_ERROR_STOP=1 -f $ContainerRestorePath
$restoreExit = $LASTEXITCODE

& docker exec $ContainerName rm -f $ContainerRestorePath | Out-Null

if ($restoreExit -ne 0) {
    Write-Host ('[ERROR] Restauracion fallo. Codigo: ' + $restoreExit) -ForegroundColor Red
    exit $restoreExit
}

Write-Host '[OK] Restauracion completada.' -ForegroundColor Green
Write-Host ''
Write-Host 'Valide integridad financiera con:'
Write-Host '  docker exec wallet-postgres psql -U wallet -d wallet -c "SELECT SUM(balance) FROM accounts;"'
Write-Host ''
Write-Host 'Referencia del proyecto: SUM(balance) = 1750.000000'
