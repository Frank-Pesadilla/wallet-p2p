# Reporte Final — Wallet-P2P

**Proyecto:** Wallet-P2P — Billetera digital distribuida  
**Autor:** Francisco Pesadilla / Frank-Pesadilla  
**Repositorio:** [github.com/Frank-Pesadilla/wallet-p2p](https://github.com/Frank-Pesadilla/wallet-p2p)  
**Rama oficial:** `main`  
**Fecha del reporte:** 30 de mayo de 2026  
**Despliegue evaluado:** Local con Docker Compose (máquina del desarrollador)

---

## Resumen ejecutivo

Wallet-P2P es una plataforma de transferencias P2P implementada como sistema de microservicios. El proyecto demuestra consistencia financiera bajo concurrencia, alta disponibilidad con dos réplicas de `financial-service`, mensajería asíncrona para auditoría, observabilidad con Prometheus y Grafana, y pipeline CI/CD con GitHub Actions.

Las fases técnicas 1 a 5 fueron completadas y validadas:

| Fase | Commit | Resultado principal |
|------|--------|---------------------|
| 1 — Concurrencia | `26985d6` | Handler `deadlock-safe-v2`, HTTP 409 controlado, SUM(balance) constante |
| 2 — Infraestructura | `1a05340` | Healthchecks, NGINX DNS dinámico, sin Exit 3 ni 502 en pruebas estables |
| 3 — Documentación/CI | `de9106c`, `59f569c` | README, checklist, GitHub Actions en verde |
| 4 — Carga final | — | 68.766 requests, `server_errors: 0.00%`, integridad preservada |
| 5 — Caos | — | 1 error transitorio de 45.191 requests, recuperación automática, integridad preservada |

El sistema cumple los objetivos de la rúbrica académica para arquitectura distribuida, prueba de estrés y tolerancia a fallos parcial.

---

## Objetivo del proyecto

Desarrollar una billetera digital que permita transferencias entre cuentas demostrando:

1. **Consistencia financiera** — transacciones ACID, sin pérdida ni creación de dinero.
2. **Concurrencia segura** — bloqueos pesimistas ordenados y manejo de deadlocks.
3. **Idempotencia** — protección contra reintentos duplicados vía Redis.
4. **Alta disponibilidad** — dos réplicas de `financial-service` detrás de NGINX.
5. **Desacoplamiento** — historial de transacciones vía RabbitMQ sin bloquear la transferencia.
6. **Observabilidad** — métricas Prometheus y dashboards Grafana.
7. **CI/CD** — build automatizado en GitHub Actions sobre rama `main`.
8. **Resistencia a carga** — prueba k6 final con ramp-up a 300 VUs.

---

## Arquitectura implementada

```
[Cliente / k6] → [NGINX :80]
                    ├─→ [financial-service-1/2 :8001] → PostgreSQL 15
                    │         ↓ publica evento
                    │    [RabbitMQ] → [audit-service :8002] → PostgreSQL (transactions)
                    └─→ [user-service :8003] ← Redis 7 (caché saldo)
                              ↓
                    [Prometheus :9090] → [Grafana :3000]
```

**Patrón:** microservicios desacoplados orquestados con Docker Compose. NGINX actúa como API Gateway con balanceo `least_conn` y resolución DNS dinámica de contenedores Docker.

**Despliegue actual:** local en la estación de trabajo del desarrollador. El stack requiere que Docker Desktop esté en ejecución; no opera de forma autónoma con la máquina apagada.

---

## Componentes principales

| Componente | Tecnología | Rol |
|------------|------------|-----|
| financial-service ×2 | FastAPI, asyncpg | Transferencias, idempotencia, bloqueos SQL |
| user-service | FastAPI, asyncpg, Redis | Consulta de saldo con caché |
| audit-service | FastAPI, aio-pika | Consumer RabbitMQ → historial |
| PostgreSQL 15 | postgres:15-alpine | Cuentas y transacciones |
| Redis 7 | redis:7-alpine | Idempotencia + caché de saldo |
| RabbitMQ 3 | rabbitmq:3-management | Eventos `transactions.approved` |
| NGINX | nginx:alpine | Gateway puerto 80 |
| Prometheus | prom/prometheus | Scraping `/metrics` |
| Grafana | grafana/grafana | Visualización |
| k6 | v2.0.0 | Pruebas de carga |

---

## Flujo de transferencia

1. Cliente envía `POST /api/v1/transfer/` con header `X-Idempotency-Key` y cuerpo `{sender_id, receiver_id, amount}`.
2. NGINX enruta a `financial-service-1` o `financial-service-2` (balanceo).
3. **Redis:** se adquiere clave de idempotencia (`SET NX EX 300`). Duplicado → HTTP 409.
4. **PostgreSQL (transacción):**
   - Ordena IDs: `sorted([sender_id, receiver_id])`.
   - Bloquea ambas cuentas: `FOR UPDATE NOWAIT`.
   - Valida existencia (404) y saldo suficiente (422).
   - Actualiza saldos emisor y receptor en la misma transacción.
5. **Redis:** persiste respuesta de idempotencia e invalida caché de saldos.
6. **RabbitMQ:** publica evento persistente hacia `audit.queue`.
7. **audit-service:** consume el evento e inserta registro en `transactions`.

---

## Estrategia de consistencia

- **ACID en PostgreSQL:** débito y crédito ocurren en una sola transacción SQL.
- **Tipo NUMERIC(18,6):** saldos sin errores de punto flotante.
- **Invariante verificada:** `SUM(balance) FROM accounts` debe permanecer en **1750.000000** (seed inicial: 1000 + 500 + 250).
- **Verificación post-prueba:** ejecutada antes y después de k6 final y prueba de caos; valor constante en ambos casos.

---

## Idempotencia

- Header obligatorio: `X-Idempotency-Key`.
- Implementación: `SET idempotency:{key} NX EX 300` en Redis.
- Request duplicada con la misma clave → HTTP **409** `"Duplicate request"`.
- En conflictos de concurrencia (lock/deadlock), la clave se elimina para permitir reintento con la misma clave.

---

## Control de concurrencia

Handler version: **`deadlock-safe-v2`** (visible en `GET /health`).

| Escenario | Respuesta HTTP | Comportamiento |
|-----------|----------------|----------------|
| Transferencia exitosa | 200 | Saldos actualizados, evento publicado |
| Saldo insuficiente | 422 | Transacción revertida, clave Redis liberada |
| Cuenta inexistente | 404 | Transacción revertida, clave Redis liberada |
| Lock no disponible (`LockNotAvailableError`) | 409 | `"Account locked or deadlock detected, retry later"` |
| Deadlock PostgreSQL (`DeadlockDetectedError`, sqlstate `40P01`/`55P03`) | 409 | Mismo mensaje; clave Redis liberada |
| Idempotencia duplicada | 409 | `"Duplicate request"` |

**Importante para la defensa:** HTTP **409** en transferencias concurrentes es una respuesta **controlada y esperada**, no un error del sistema. k6 está configurado para aceptar 200, 409 y 422 como respuestas válidas; solo 5xx cuentan como `server_errors`.

**Mecanismo anti-deadlock:** bloqueo de ambas cuentas en orden ascendente de ID dentro de la misma transacción, evitando el ciclo clásico A→B / B→A.

---

## Alta disponibilidad

- Dos réplicas: `financial-service-1` y `financial-service-2`.
- NGINX con `least_conn`, `proxy_next_upstream` y resolución DNS dinámica (`resolver 127.0.0.11`, `zone`, `resolve`).
- Healthchecks Docker: NGINX no arranca hasta que ambos financial-services y user-service reportan healthy.
- Durante la prueba de caos, `financial-service-2` siguió operando mientras `financial-service-1` estaba detenido.

---

## Tolerancia a fallos

**Prueba de caos ejecutada:**

1. Iniciar k6 perfil `final`.
2. Durante la prueba: `docker stop wallet-financial-service-1`.
3. Recuperación: `docker start wallet-financial-service-1`.
4. Verificar healthchecks y SUM(balance).

**Resultado:**

| Métrica | Valor |
|---------|-------|
| http_reqs | 45.191 |
| checks_succeeded | 99,99% (2 checks fallidos) |
| server_errors | **0,00%** (1 de 45.191) |
| p95 latency | 1,23 s |
| financial-service-1 post-recuperación | Up (healthy) |
| financial-service-2 durante caos | Up (healthy) |
| SUM(balance) antes/después | 1750.000000 / 1750.000000 |

**Interpretación:** durante la ventana en que una réplica estuvo caída, **1 request** recibió error de servidor (5xx). Es un fallo **transitorio** atribuible a la indisponibilidad momentánea de un upstream, no a corrupción de datos. El sistema continuó procesando transferencias vía la réplica restante y se recuperó al reiniciar la réplica caída. No hubo pérdida de integridad financiera.

---

## Observabilidad

| Herramienta | URL | Uso |
|-------------|-----|-----|
| Prometheus | http://localhost:9090 | Targets UP, métricas HTTP, latencia |
| Grafana | http://localhost:3000 | Dashboards (admin/admin) |
| RabbitMQ Management | http://localhost:15672 | Colas, consumers (guest/guest) |
| `/metrics` | Por servicio | prometheus-fastapi-instrumentator |

Scrape configurado en `prometheus/prometheus.yml` para `financial-service-1`, `financial-service-2` y `user-service`.

---

## CI/CD

- Workflow: `.github/workflows/main.yml`
- Trigger: `push` y `pull_request` en rama **`main`**
- Jobs paralelos: build Docker de `financial-service`, `user-service`, `audit-service`
- Estado verificado: runs #2 a #4 en verde (commits `1a05340`, `de9106c`, `59f569c`)

El CI valida que las imágenes Docker construyen correctamente, incluyendo la verificación de build del fix `deadlock-safe-v2` en el Dockerfile de financial-service.

---

## Prueba de carga final (Fase 4)

**Comando:**

```bash
k6 run -e TEST_PROFILE=final stress_test/stress_test.js
```

**Perfil:** ramp-up a 300 VUs (30s → 100, 90s → 300, 30s → 0).

### Métricas registradas

| Métrica | Resultado |
|---------|-----------|
| http_reqs | **68.766** |
| iterations | 68.766 |
| checks_succeeded | **100,00%** |
| checks_failed | **0** |
| server_errors | **0,00%** (0 de 68.766) |
| http_req_failed | **0,00%** |
| avg duration | 248,5 ms |
| p95 | 685,09 ms |
| max | 2,56 s |
| VUs max | 300 |
| duration | 2m 30s |
| SUM(balance) antes | 1750.000000 |
| SUM(balance) después | 1750.000000 |

**Conclusión Fase 4:** el sistema procesó más de 68.000 transferencias concurrentes sin errores 5xx y sin alterar la suma total de saldos.

---

## Prueba de caos (Fase 5)

Ver sección [Tolerancia a fallos](#tolerancia-a-fallos). Resumen: 1 error transitorio de 45.191 requests durante caída controlada de una réplica; recuperación completa; integridad financiera intacta.

---

## Resultados finales

| Criterio | Estado |
|----------|--------|
| Microservicios independientes | ✅ |
| Consistencia financiera (SUM balance) | ✅ 1750.000000 constante |
| Idempotencia Redis | ✅ |
| Concurrencia deadlock-safe-v2 | ✅ |
| Alta disponibilidad (2 réplicas + NGINX) | ✅ |
| Mensajería RabbitMQ → audit | ✅ |
| Observabilidad Prometheus/Grafana | ✅ |
| CI/CD GitHub Actions en main | ✅ |
| k6 final (>50k requests, 0% server_errors) | ✅ 68.766 requests |
| Prueba de caos con recuperación | ✅ (1 error transitorio documentado) |

---

## Incidentes encontrados y correcciones

| Incidente | Fase | Causa | Corrección |
|-----------|------|-------|------------|
| HTTP 500 por deadlock PostgreSQL | Pre-Fase 1 | Bloqueo solo en emisor; `DeadlockDetectedError` no capturada | Fase 1: bloqueo ordenado + handler 409 (`26985d6`) |
| Exit 3 financial-service al arrancar | Pre-Fase 2 | RabbitMQ no listo; race condition startup | Fase 2: healthcheck AMQP puerto 5672, reintentos startup, depends_on healthy (`1a05340`) |
| HTTP 502 NGINX tras reinicio contenedor | Pre-Fase 2 | DNS estático en upstreams | Fase 2: `resolver 127.0.0.11` + `zone`/`resolve` |
| 1 server_error en prueba de caos | Fase 5 | Réplica detenida durante burst de carga | Comportamiento esperado transitorio; réplica alternativa absorbió carga; sin acción correctiva adicional |

---

## Limitaciones actuales

1. **Despliegue local únicamente** — Docker Compose en máquina del desarrollador; requiere Docker Desktop activo.
2. **Sin backup automático** — no hay snapshots programados de PostgreSQL ni replicación.
3. **Sin orquestador de producción** — no se implementó Kubernetes ni swarm.
4. **CI limitado a build** — GitHub Actions no ejecuta k6 ni pruebas de integración en pipeline.
5. **Caché de saldo eventual** — user-service puede servir saldo cacheado hasta invalidación (TTL 30s).
6. **Publicación RabbitMQ best-effort post-commit** — si falla el publish tras commit SQL, la transferencia queda aprobada pero el audit puede retrasarse (se loguea error, no se revierte la transferencia).

---

## Mejoras futuras

1. **Despliegue en VM o cloud** — migrar el stack Docker Compose a una instancia remota accesible para demo sin depender de la laptop del presentador.
2. **Backups automáticos** — pg_dump programado o snapshots de volumen PostgreSQL.
3. **CI ampliado** — ejecutar k6 reduced en pipeline y smoke tests post-build.
4. **Dashboard Grafana FastAPI** — importar dashboard ID 14514.
5. **Healthcheck audit-service** — integrar en depends_on de NGINX si se expone vía gateway.
6. **Outbox pattern** — garantizar entrega de eventos audit con reintentos persistentes.

---

## Conclusión

Wallet-P2P cumple los objetivos técnicos del proyecto universitario: arquitectura de microservicios funcional, consistencia financiera verificada bajo carga de más de 68.000 requests, manejo controlado de concurrencia mediante HTTP 409, alta disponibilidad demostrada con prueba de caos, observabilidad integrada y CI/CD operativo en GitHub Actions.

El único error de servidor registrado en pruebas fue **transitorio y esperable** durante la caída controlada de una réplica, sin impacto en la integridad de los saldos. El sistema está listo para defensa académica con la documentación de evidencias en `docs/EVIDENCIAS.md`.

---

*Documentos relacionados:* [EVIDENCIAS.md](./EVIDENCIAS.md) · [CHECKLIST_DEMO.md](./CHECKLIST_DEMO.md) · [COMANDOS_VALIDACION.md](./COMANDOS_VALIDACION.md)
