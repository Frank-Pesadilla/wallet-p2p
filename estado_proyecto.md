# Informe de traspaso — Wallet-P2P

**Fecha de actualización:** 30 de mayo de 2026  
**Repositorio:** `c:\Users\franc\wallet-p2p`  
**Rama oficial:** `main`  
**Commits de referencia:**

| Commit | Descripción |
|--------|-------------|
| `26985d6` | Fase 1 — Fix deadlocks y concurrencia (`deadlock-safe-v2`) |
| `1a05340` | Fase 2 — NGINX readiness, healthchecks, RabbitMQ startup retry |
| `de9106c` | Fase 3 — Documentación CI/demo y comandos de validación |

**CI/CD:** GitHub Actions workflow **CI** en verde para `1a05340` (run #2) y `de9106c` (run #3).

---

## 1. Arquitectura y objetivo

### Objetivo del proyecto

Wallet-P2P es una **billetera digital distribuida** para transferencias P2P entre cuentas, desarrollada como proyecto universitario. Debe demostrar:

- Microservicios independientes (no monolito)
- Consistencia financiera (ACID, idempotencia, bloqueos SQL)
- Alta disponibilidad (2 réplicas de `financial-service` + NGINX)
- Desacoplamiento asíncrono (RabbitMQ → audit)
- Observabilidad (Prometheus + Grafana)
- Prueba de estrés (k6, perfil `final` ~50.000 requests)
- CI/CD (GitHub Actions sobre rama `main`)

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

- Bloqueo pesimista ordenado: `sorted({sender_id, receiver_id})` + `FOR UPDATE NOWAIT`
- Captura de `DeadlockDetectedError`, `LockNotAvailableError`, `PostgresError` (sqlstate `40P01`/`55P03`) → HTTP 409
- Constante `TRANSFER_HANDLER_VERSION = "deadlock-safe-v2"`
- Verificación de build en Dockerfile (`grep DeadlockDetectedError` + `deadlock-safe-v2`)
- `/health` expone `transfer_handler`

**Validado:** k6 reduced y medium con `server_errors: 0.00%`; SUM(balance) constante.

### Fase 2 — NGINX readiness e infraestructura ✅ (`1a05340`)

- `nginx/nginx.conf`: `resolver 127.0.0.11`, upstreams con `zone` + `resolve`, timeouts, `proxy_next_upstream`
- `docker-compose.yml`: healthchecks HTTP en financial-service-1/2 y user-service; RabbitMQ verifica puerto 5672; NGINX espera servicios healthy
- `financial-service/main.py`: reintentos de startup RabbitMQ (15 intentos, 2s entre intentos)

**Validado:** `docker compose up --build -d` sin Exit 3 en financial-services; reinicio de contenedores sin 502; k6 medium 0.00% server_errors.

### Fase 3 — Documentación y CI/demo ✅ (`de9106c`)

- `README.md` — quickstart y referencia del proyecto
- `docs/CHECKLIST_DEMO.md` — guía paso a paso para defensa
- `docs/COMANDOS_VALIDACION.md` — comandos copy/paste
- `estado_proyecto.md` — alineado con rama `main` y estado real
- `.github/workflows/main.yml` — ya configurado sobre `main` (sin cambios necesarios)

---

## 3. Stack tecnológico

| Componente | Versión / imagen | Uso |
|------------|------------------|-----|
| Python | 3.11-slim | Runtime de microservicios |
| FastAPI | 0.115.6 | API REST |
| PostgreSQL | 15-alpine | Cuentas y transacciones |
| Redis | 7-alpine | Idempotencia + caché saldo |
| RabbitMQ | 3-management-alpine | Eventos → audit-service |
| NGINX | alpine | Gateway puerto 80 |
| Prometheus | latest | `:9090` |
| Grafana | latest | `:3000` (admin/admin) |
| k6 | v2.0.0 (local) | Pruebas de carga |

---

## 4. CI/CD

- Workflow: `.github/workflows/main.yml`
- Trigger: push y pull_request hacia rama **`main`**
- Jobs: build Docker de `financial-service`, `user-service` y `audit-service`
- Estado verificado: **CI #2 en verde** para `1a05340`, **CI #3 en verde** para `de9106c`

---

## 5. Estado de pruebas k6

| Perfil | Comando | Estado |
|--------|---------|--------|
| reduced | `k6 run -e TEST_PROFILE=reduced stress_test/stress_test.js` | ✅ Validado post-Fase 1/2 (`server_errors: 0.00%`) |
| medium | `k6 run -e TEST_PROFILE=medium stress_test/stress_test.js` | ✅ Validado post-Fase 2 (`server_errors: 0.00%`) |
| final | `k6 run -e TEST_PROFILE=final stress_test/stress_test.js` | ⏳ Pendiente re-validación en esta versión (Fase 4/5) |

> **Nota histórica:** En sesiones anteriores se ejecutó k6 final con ~57k requests y thresholds OK. Ese resultado no se re-validó automáticamente tras los commits `26985d6` y `1a05340`. Debe ejecutarse antes de la defensa.

---

## 6. Próximos pasos (roadmap)

### Fase 4 — Prueba final y entrega

1. Ejecutar k6 final y documentar resultados
2. Prueba de caos: k6 final + `docker stop wallet-financial-service-1` a mitad
3. Capturas Grafana/Prometheus
4. Verificar integridad post-caos: `SELECT SUM(balance) FROM accounts;`
5. Completar reporte PDF en `/docs`
6. Tag `v1.0.0-final` si lo exige la rúbrica

### Fase 5 — Mejoras opcionales

- Importar dashboard Grafana FastAPI (ID 14514)
- Añadir `.gitignore` (`__pycache__`, `.env`, `*.pyc`)
- Despliegue en VM/cloud (mejora futura; actualmente solo Docker Compose local)

---

## Comandos de verificación rápida

Ver `docs/COMANDOS_VALIDACION.md` para la lista completa.

```powershell
docker compose up --build -d
docker compose ps
curl http://localhost/health
curl http://localhost/api/v1/users/balance/1
k6 run -e TEST_PROFILE=reduced stress_test/stress_test.js
docker exec wallet-postgres psql -U wallet -d wallet -c "SELECT SUM(balance) FROM accounts;"
```

> No usar `docker compose down -v` en demo normal — elimina volúmenes y datos.

---

## Nota para el próximo Agente

- Rama oficial: **`main`** (no `master`)
- Fix `deadlock-safe-v2` está commiteado en `26985d6`
- Infraestructura readiness commiteada en `1a05340`
- CI verde en GitHub Actions para `1a05340`
- k6 **final** pendiente de re-validación documentada
- Documentación de referencia: `README.md`, `docs/CHECKLIST_DEMO.md`, `.especificacion.md`
