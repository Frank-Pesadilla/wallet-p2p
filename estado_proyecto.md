# Informe de traspaso — Wallet-P2P

**Fecha:** 27 de mayo de 2026  
**Repositorio:** `c:\Users\franc\wallet-p2p`  
**Commit actual:** `ebeaf38` — *Entrega final Wallet-P2P* (rama `master`)  
**Elaborado por:** Agente Cursor (modo Agente, sesión completa)

---

## 1. Arquitectura y objetivo

### Objetivo del proyecto

Wallet-P2P es una **billetera digital distribuida** para transferencias P2P entre cuentas, desarrollada como proyecto universitario. Debe demostrar:

- Microservicios independientes (no monolito)
- Consistencia financiera (ACID, idempotencia, bloqueos SQL)
- Alta disponibilidad (2 réplicas de `financial-service` + NGINX)
- Desacoplamiento asíncrono (RabbitMQ → audit)
- Observabilidad (Prometheus + Grafana)
- Prueba de estrés (k6, ~50.000 requests)
- CI/CD (GitHub Actions)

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

### Estructura de carpetas (no modificar)

| Carpeta | Rol |
|---------|-----|
| `nginx/` | API Gateway (equivalente a `/gateway` del plan docente) |
| `microservices/financial-service/` | Transferencias, idempotencia Redis, bloqueos SQL |
| `microservices/audit-service/` | Consumer RabbitMQ → historial en PostgreSQL |
| `microservices/user-service/` | Consulta de saldo con caché Redis |
| `prometheus/` | Scraping de métricas |
| `grafana/provisioning/` | Datasource Prometheus |
| `stress_test/` | Script k6 |
| `docs/` | PDFs de referencia (`WalletP2P_Plan_Ejecucion.pdf`, `Proyecto final.pdf`) |

### Endpoints principales (vía NGINX)

| Método | Ruta | Servicio |
|--------|------|----------|
| GET | `/health` | financial-service |
| POST | `/api/v1/transfer/` | financial-service (requiere `X-Idempotency-Key`) |
| GET | `/api/v1/users/balance/{id}` | user-service |

---

## 2. Archivos modificados o creados por el Agente

### Infraestructura y orquestación

- `docker-compose.yml` — 11 servicios: postgres, redis, rabbitmq, financial×2, user, audit, nginx, prometheus, grafana
- `nginx/nginx.conf` — upstreams, balanceo `least_conn`, rutas API
- `prometheus/prometheus.yml` — scrape financial×2 y user-service
- `grafana/provisioning/datasources/datasource.yml` — datasource Prometheus

### financial-service

- `microservices/financial-service/Dockerfile`
- `microservices/financial-service/requirements.txt`
- `microservices/financial-service/init.sql` — tablas `accounts`, `transactions`, seed 3 cuentas
- `microservices/financial-service/app/main.py`
- `microservices/financial-service/app/database.py`
- `microservices/financial-service/app/models.py`
- `microservices/financial-service/app/routers/transfer.py`
- `microservices/financial-service/app/__init__.py`

### user-service

- `microservices/user-service/Dockerfile`
- `microservices/user-service/requirements.txt`
- `microservices/user-service/app/main.py`
- `microservices/user-service/app/routers/accounts.py`
- `microservices/user-service/app/__init__.py`

### audit-service

- `microservices/audit-service/Dockerfile`
- `microservices/audit-service/requirements.txt`
- `microservices/audit-service/app/main.py`
- `microservices/audit-service/app/consumer.py`
- `microservices/audit-service/app/__init__.py`

### Pruebas, CI y documentación

- `stress_test/stress_test.js` — k6 con perfiles `reduced`, `medium`, `final` y métrica `server_errors`
- `.github/workflows/main.yml` — build Docker de los 3 microservicios
- `.especificacion.md` — especificación técnica del sistema
- `.cursorrules` — reglas de consistencia del proyecto

### Documentos de referencia (preexistentes, no editados)

- `docs/WalletP2P_Plan_Ejecucion.pdf`
- `docs/Proyecto final.pdf`

---

## 3. Dependencias e infraestructura

### Stack tecnológico

| Componente | Versión / imagen | Uso |
|------------|------------------|-----|
| Python | 3.11-slim | Runtime de microservicios |
| FastAPI | 0.115.6 | API REST |
| uvicorn | 0.32.1 | Servidor ASGI |
| asyncpg | 0.29.0 | PostgreSQL async |
| redis | 5.2.1 | Idempotencia + caché |
| aio-pika | 9.4.3 | RabbitMQ |
| prometheus-fastapi-instrumentator | 7.0.0 | Métricas `/metrics` |
| PostgreSQL | 15-alpine | Cuentas y transacciones |
| Redis | 7-alpine | Idempotencia + caché saldo (TTL 30s) |
| RabbitMQ | 3-management-alpine | Eventos `transactions.approved` → `audit.queue` |
| NGINX | alpine | Gateway puerto 80 |
| Prometheus | latest | `:9090` |
| Grafana | latest | `:3000` (admin/admin) |
| k6 | v2.0.0 (local) | Pruebas de carga |

### Variables de entorno (docker-compose)

```
DATABASE_URL=postgresql://wallet:wallet@postgres:5432/wallet
REDIS_URL=redis://redis:6379/0
RABBITMQ_URL=amqp://guest:guest@rabbitmq:5672/
```

### Comando de arranque

```bash
docker compose up --build
```

---

## 4. Problemas resueltos en sesión

| Problema | Causa | Solución aplicada en sesión |
|----------|-------|----------------------------|
| MVP vacío (archivos en blanco) | Repo solo con estructura | Implementación completa en 3 fases |
| RabbitMQ no listo al startup | Race condition | Reintentos (10×) en `init_rabbitmq()` y consumer |
| **502 en `/api/v1/users/balance/`** | NGINX con IP obsoleta de `user-service` | Resolver Docker `127.0.0.11` + `zone`/`resolve` en upstreams *(ver bloqueos)* |
| k6 `http_req_failed` ~98% | k6 marca 4xx como fallo HTTP | Métrica custom `server_errors` + `http.expectedStatuses(200,409,422)` |
| k6 ignoraba `TEST_PROFILE` | Script con stages fijos 500 VUs | Perfiles con `scenarios` y `__ENV.TEST_PROFILE` |
| **HTTP 500 por deadlock** | Transferencias concurrentes 1→2, 2→3, 3→1 sin lock ordenado; `DeadlockDetectedError` no capturada | Bloqueo ordenado por ID + handler 409 *(ver bloqueos — no está en commit)* |
| Idempotencia | Requests duplicadas | `SET key NX EX 300` en Redis |
| Historial bloqueante | INSERT síncrono | Publicación RabbitMQ → audit-service con ack manual |
| Integridad financiera | — | Verificada: `SUM(balance) = 1750.000000` tras pruebas |

---

## 5. Estado actual y bloqueos

### Qué funciona (según última sesión del usuario)

- `docker compose up --build` levanta el stack completo
- Transferencias vía NGINX (`POST /api/v1/transfer/`)
- Consulta de saldo vía NGINX
- RabbitMQ: cola `audit.queue` vacía tras procesamiento
- Integridad: `SUM(balance) = 1750.000000`
- **Prueba k6 final** (terminal 1): ~57.936 requests, threshold `server_errors < 1%` **aprobado** (3 errores de 57.936 = 0.00%), `p(95) < 5000ms` OK
- Git: commit inicial `ebeaf38` en rama `master`, working tree limpio

### Bloqueos y riesgos críticos

#### ⚠️ 1. Fix de deadlock NO persistido en el código commiteado

El archivo **`microservices/financial-service/app/routers/transfer.py`** en disco y en el commit `ebeaf38` contiene la versión **antigua**:

- Solo bloquea al emisor (`FOR UPDATE NOWAIT` en una cuenta)
- Solo captura `LockNotAvailableError`
- **No importa ni captura `DeadlockDetectedError`**
- **No tiene bloqueo ordenado por ID**

Durante la sesión del Agente, este fix se aplicó varias veces y funcionó (10/10 corridas reduced con `server_errors: 0%`), pero **el archivo revirtió** antes del commit final. Si se reconstruyen contenedores desde el código actual, **puede reaparecer el HTTP 500 intermitente**.

**Verificación obligatoria:**

```powershell
docker exec wallet-financial-service-1 grep "DeadlockDetectedError" /app/app/routers/transfer.py
curl http://localhost/health
```

Si `grep` no devuelve nada, el contenedor no tiene el fix (o el código fuente no lo tiene).

#### ⚠️ 2. Fix de NGINX DNS tampoco está en el commit

`nginx/nginx.conf` commiteado **no incluye** `resolver 127.0.0.11` ni `zone`/`resolve`. Tras recrear contenedores puede reaparecer **502** en rutas de `user-service`.

#### ⚠️ 3. GitHub Actions no disparará en rama `master`

`.github/workflows/main.yml` escucha `main`, pero el repo usa `master`. Hay que renombrar rama o actualizar el workflow antes de push.

#### ⚠️ 4. Dockerfile sin verificación de build

La versión con `grep DeadlockDetectedError` en el Dockerfile (para fallar el build si falta el fix) **no está commiteada**.

#### Errores menores observados en terminal (no bloqueantes)

- `curl http://financial-service-1:8001/metrics` desde Windows falla (hostname solo resuelve dentro de la red Docker)
- Comando erróneo `docker up` (debe ser `docker compose up` o `docker start`)

### Estado de pruebas k6 (última ejecución conocida)

| Perfil | Comando | Resultado |
|--------|---------|-----------|
| reduced | `k6 run -e TEST_PROFILE=reduced stress_test/stress_test.js` | Intermitente: 0% o 2% server_errors según versión del contenedor |
| final | `k6 run -e TEST_PROFILE=final stress_test/stress_test.js` | ✓ Thresholds OK (~57k requests) |

---

## 6. Próximos pasos (roadmap para la próxima sesión)

### Prioridad 1 — Estabilizar financial-service (obligatorio antes de defensa)

1. **Re-aplicar y commitear** el fix definitivo en `transfer.py`:
   - Bloqueo ordenado: `sorted({sender_id, receiver_id})` + `FOR UPDATE NOWAIT`
   - `except (DeadlockDetectedError, LockNotAvailableError)` → HTTP 409
   - `except PostgresError` con sqlstate `40P01`/`55P03` → 409
   - `logger.exception` solo para errores no controlados
   - Constante `TRANSFER_HANDLER_VERSION = "deadlock-safe-v2"`

2. **Re-aplicar** handler global en `main.py` + `/health` con campo `transfer_handler`

3. **Agregar verificación en Dockerfile:**
   ```dockerfile
   RUN grep -q "DeadlockDetectedError" /app/app/routers/transfer.py
   ```

4. Rebuild forzado: `docker compose build --no-cache financial-service-1 financial-service-2`

### Prioridad 2 — NGINX y readiness

5. Restaurar `resolver 127.0.0.11` + `zone`/`resolve` en `nginx/nginx.conf`
6. Agregar healthchecks a `financial-service-1/2` y `user-service` en `docker-compose.yml`
7. NGINX `depends_on` con `condition: service_healthy`

### Prioridad 3 — Entrega universitaria

8. Alinear CI: cambiar workflow a `master` o renombrar rama a `main`
9. Push a GitHub y verificar Actions en verde
10. Ejecutar prueba de caos documentada:
    - k6 final + `docker stop wallet-financial-service-1` a mitad
    - Capturas Grafana antes/durante/después
11. Verificar integridad post-caos: `SELECT SUM(balance) FROM accounts;`
12. Completar reporte PDF en `/docs` (diagrama, diccionario de datos, evidencias k6/Grafana)
13. Tag `v1.0.0-final` si lo exige la rúbrica

### Prioridad 4 — Mejoras opcionales

14. Importar dashboard Grafana FastAPI (ID 14514)
15. Añadir `.gitignore` (`__pycache__`, `.env`, `*.pyc`)
16. README.md en raíz con quickstart de un comando

---

## Comandos de verificación rápida

```powershell
# Arranque
docker compose up --build -d
docker compose ps

# Health y versión del handler (cuando esté aplicado el fix)
curl http://localhost/health

# Transferencia
Invoke-RestMethod -Uri "http://localhost/api/v1/transfer/" -Method POST `
  -Headers @{"X-Idempotency-Key"=[guid]::NewGuid(); "Content-Type"="application/json"} `
  -Body '{"sender_id":1,"receiver_id":2,"amount":"0.010000"}'

# Saldo
curl http://localhost/api/v1/users/balance/1

# Integridad
docker exec wallet-postgres psql -U wallet -d wallet -c "SELECT SUM(balance) FROM accounts;"

# k6
k6 run -e TEST_PROFILE=reduced stress_test/stress_test.js
k6 run -e TEST_PROFILE=final stress_test/stress_test.js

# Confirmar fix en contenedor
docker exec wallet-financial-service-1 grep "DeadlockDetectedError" /app/app/routers/transfer.py
```

---

## Nota para el próximo Agente

Este proyecto **ya tiene un commit de entrega** (`ebeaf38`), pero el código commiteado **no incluye** las correcciones más críticas descubiertas al final de la sesión (deadlock → 500, NGINX DNS). La prioridad absoluta de la próxima sesión es **persistir esos fixes en Git** y verificar con `grep` dentro del contenedor + 10 corridas k6 reduced con `server_errors: 0.00%` antes de continuar con documentación o defensa.

Documentación de referencia detallada: `.especificacion.md` y `.cursorrules`.
