# Respaldo y restauración manual — PostgreSQL (Wallet-P2P)

## 1. Propósito del respaldo

Este procedimiento permite **exportar y recuperar** el estado lógico de la base de datos PostgreSQL del proyecto Wallet-P2P cuando se ejecuta con Docker Compose. Es útil ante:

- Borrado accidental de datos o tablas.
- Corrupción lógica tras pruebas o experimentos.
- Necesidad de volver a un punto conocido antes de una demo o defensa.

El respaldo se realiza con **`pg_dump`** (formato SQL plano) y la restauración con **`psql`**, ejecutados dentro del contenedor `wallet-postgres`.

---

## 2. Cómo ejecutar el backup

### Requisitos

- Docker Desktop (o motor Docker) en ejecución.
- Stack levantado: `docker compose up -d`
- Contenedor PostgreSQL activo: `wallet-postgres`

### Comando

Desde la raíz del repositorio:

```powershell
.\scripts\backup_db.ps1
```

### Qué hace el script

1. Comprueba que `wallet-postgres` esté en estado **running**.
2. Ejecuta `pg_dump` sobre la base `wallet` (usuario `wallet`).
3. Guarda el archivo en `backups/` con nombre `wallet_backup_YYYYMMDD_HHmmss.sql`.
4. Muestra la ruta y el tamaño del archivo en consola.

**El proceso de backup no borra datos** en la base en ejecución; solo lee y exporta.

### Acceso manual equivalente (referencia)

```powershell
docker exec wallet-postgres pg_dump -U wallet -d wallet --no-owner --no-acl -f /tmp/manual.sql
docker cp wallet-postgres:/tmp/manual.sql .\backups\manual.sql
```

---

## 3. Cómo ejecutar el restore

### Comando

```powershell
.\scripts\restore_db.ps1 -BackupFile .\backups\wallet_backup_YYYYMMDD_HHmmss.sql
```

También puede indicarse solo el nombre del archivo si está en `backups/`:

```powershell
.\scripts\restore_db.ps1 -BackupFile wallet_backup_YYYYMMDD_HHmmss.sql
```

### Qué hace el script

1. Valida que el archivo de respaldo exista.
2. Comprueba que `wallet-postgres` esté activo.
3. Muestra una **advertencia** de que la restauración puede sobrescribir datos.
4. Pide confirmación escribiendo **`SI`** (mayúsculas).
5. Copia el `.sql` al contenedor y lo aplica con `psql -f`.

Los archivos generados por `backup_db.ps1` incluyen directivas `--clean` / `--if-exists` en el volcado, necesarias para que una restauración sobre una base ya poblada pueda recrear objetos de forma coherente. Eso **solo tiene efecto al ejecutar el restore**, no durante el backup.

### Restauración manual equivalente (referencia)

```powershell
docker cp .\backups\wallet_backup_YYYYMMDD_HHmmss.sql wallet-postgres:/tmp/restore.sql
docker exec wallet-postgres psql -U wallet -d wallet -v ON_ERROR_STOP=1 -f /tmp/restore.sql
```

---

## 4. Cómo validar integridad financiera

Tras un restore, verifique que la suma global de saldos sea la esperada:

```powershell
docker exec wallet-postgres psql -U wallet -d wallet -c "SELECT SUM(balance) FROM accounts;"
```

En el estado de referencia documentado del proyecto:

```text
SUM(balance) = 1750.000000
```

Detalle por cuenta:

```powershell
docker exec wallet-postgres psql -U wallet -d wallet -c "SELECT id, balance FROM accounts ORDER BY id;"
```

Opcionalmente, compruebe el API vía NGINX:

```powershell
curl http://localhost/health
curl http://localhost/api/v1/users/balance/1
```

---

## 5. Limitaciones

| Aspecto | Alcance real |
|--------|----------------|
| Tipo de respaldo | **Manual** — debe ejecutarse a propósito |
| Automatización | **No** hay backup programado ni cron en este entregable |
| Replicación | **No** — un solo nodo PostgreSQL en Compose |
| Alta disponibilidad / failover | **No** — no sustituye un cluster gestionado |
| RPO/RTO empresarial | **No** definidos; no es solución de producción crítica |
| Archivos en `backups/` | No se versionan dumps en Git (solo `.gitkeep`); guarde copias fuera del repo si lo necesita |

---

## 6. Frase de defensa

> El sistema cuenta con un procedimiento manual de respaldo y restauración para PostgreSQL, útil ante pérdida lógica de datos. No sustituye una solución de alta disponibilidad ni backup automático.

---

## Contexto técnico del proyecto

| Parámetro | Valor |
|-----------|--------|
| Servicio Compose | `postgres` |
| Contenedor | `wallet-postgres` |
| Imagen | `postgres:15-alpine` |
| Base de datos | `wallet` |
| Usuario | `wallet` |
| Versión estable de referencia | tag Git `v1.0.0` |

Scripts relacionados: `scripts/backup_db.ps1`, `scripts/restore_db.ps1`.
