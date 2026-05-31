# Informe de traspaso — Wallet-P2P

**Fecha de actualización:** 30 de mayo de 2026  
**Repositorio:** `c:\Users\franc\wallet-p2p`  
**Rama oficial:** `main`  
**Estado del proyecto:** ✅ **Entrega técnica completada** (Fases 1–5)

**Commits de referencia:**

| Commit | Descripción |
|--------|-------------|
| `26985d6` | Fase 1 — Fix deadlocks y concurrencia (`deadlock-safe-v2`) |
| `1a05340` | Fase 2 — NGINX readiness, healthchecks, RabbitMQ startup retry |
| `de9106c` | Fase 3 — Documentación CI/demo y comandos de validación |
| `59f569c` | Fase 3 — Actualización estado_proyecto |
| *(pendiente)* | Fase 6 — Reporte final y evidencias (este commit) |

**CI/CD:** GitHub Actions workflow **CI** en verde sobre rama `main` (runs #2–#4 verificados).

---

## 1. Arquitectura y objetivo

### Objetivo del proyecto

Wallet-P2P es una **billetera digital distribuida** para transferencias P2P entre cuentas, desarrollada como proyecto universitario.

### Diagrama lógico

```
[Cliente / k6] → [NGINX :80]
                    ├─→ [financial-service-1/2 :8001] → PostgreSQL 15
                    │         ↓ publica evento
                    │    [RabbitMQ] → [audit-service :8002] → PostgreSQL (transactions)
                    └─→ [user-service :8003] ← Redis 7 (caché saldo)
                              ↓
                    [Prometheus :9090] → [Grafana :3000]
```

### Endpoints principales (vía NGINX)

| Método | Ruta | Servicio |
|--------|------|----------|
| GET | `/health` | financial-service |
| POST | `/api/v1/transfer/` | financial-service (requiere `X-Idempotency-Key`) |
| GET | `/api/v1/users/balance/{id}` | user-service |

---

## 2. Fases completadas

### Fase 1 — Concurrencia financiera ✅ (`26985d6`)

- Bloqueo pesimista ordenado + `FOR UPDATE NOWAIT`
- `DeadlockDetectedError` / `LockNotAvailableError` / sqlstate `40P01`/`55P03` → HTTP 409
- `TRANSFER_HANDLER_VERSION = "deadlock-safe-v2"`

### Fase 2 — NGINX readiness e infraestructura ✅ (`1a05340`)

- DNS dinámico Docker, healthchecks, RabbitMQ puerto 5672, reintentos startup
- Sin Exit 3 al arrancar; sin 502 en pruebas estables

### Fase 3 — Documentación y CI/demo ✅ (`de9106c`, `59f569c`)

- README, CHECKLIST_DEMO, COMANDOS_VALIDACION
- GitHub Actions en verde sobre `main`

### Fase 4 — Prueba de carga final ✅

**Comando:** `k6 run -e TEST_PROFILE=final stress_test/stress_test.js`

| Métrica | Resultado |
|---------|-----------|
| http_reqs | **68.766** |
| checks_succeeded | **100,00%** (0 failed) |
| server_errors | **0,00%** (0 de 68.766) |
| http_req_failed | 0,00% |
| avg duration | 248,5 ms |
| p95 | 685,09 ms |
| max | 2,56 s |
| VUs max | 300 |
| duration | 2m 30s |
| SUM(balance) antes | 1750.000000 |
| SUM(balance) después | 1750.000000 |

### Fase 5 — Prueba de caos ✅

**Procedimiento:** k6 final + `docker stop wallet-financial-service-1` + `docker start wallet-financial-service-1`

| Métrica | Resultado |
|---------|-----------|
| http_reqs | **45.191** |
| checks_succeeded | 99,99% (2 checks failed) |
| server_errors | **0,00%** (1 de 45.191) |
| http_req_failed | 0,00% |
| p95 | 1,23 s |
| financial-service-1 post-recuperación | Up (healthy) |
| financial-service-2 durante caos | Up (healthy) |
| SUM(balance) antes | 1750.000000 |
| SUM(balance) después | 1750.000000 |

**Interpretación:** 1 request fallida transitoria durante caída de réplica; sin corrupción de datos; sistema recuperado.

---

## 3. Documentación de entrega

| Documento | Contenido |
|-----------|-----------|
| `docs/REPORTE_FINAL.md` | Reporte técnico completo para defensa |
| `docs/EVIDENCIAS.md` | Checklist de capturas y métricas de referencia |
| `docs/CHECKLIST_DEMO.md` | Guía paso a paso demo en vivo |
| `docs/COMANDOS_VALIDACION.md` | Comandos copy/paste |
| `README.md` | Quickstart del proyecto |

---

## 4. CI/CD

- Workflow: `.github/workflows/main.yml`
- Trigger: push y pull_request hacia **`main`**
- Jobs: build Docker de los 3 microservicios

---

## 5. Pendientes post-entrega

| Item | Prioridad | Notas |
|------|-----------|-------|
| Empaquetado PDF/carpeta de capturas | Según rúbrica | Ver `docs/EVIDENCIAS.md` checklist |
| Tag `v1.0.0-final` | Opcional | Si lo exige el curso |
| Despliegue VM/cloud | Mejora futura | Actualmente solo Docker Compose local |
| Backups automáticos PostgreSQL | Mejora futura | No implementado |
| Dashboard Grafana FastAPI (ID 14514) | Opcional | |

---

## Comandos de verificación rápida

```powershell
docker compose up --build -d
docker compose ps
curl http://localhost/health
k6 run -e TEST_PROFILE=reduced stress_test/stress_test.js
docker exec wallet-postgres psql -U wallet -d wallet -c "SELECT SUM(balance) FROM accounts;"
```

> No usar `docker compose down -v` en demo normal.

---

## Nota para el evaluador

- Despliegue: **local Docker Compose** (requiere máquina encendida con Docker Desktop).
- HTTP **409** en transferencias = conflicto de concurrencia **controlado**, no error del sistema.
- Reporte completo: **`docs/REPORTE_FINAL.md`**
