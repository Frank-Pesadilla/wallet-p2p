# Wallet-P2P

Billetera digital distribuida basada en microservicios para transferencias P2P entre cuentas. Proyecto universitario orientado a demostrar consistencia financiera, alta disponibilidad, mensajería asíncrona, observabilidad y CI/CD.

## Arquitectura general

```
[Cliente / k6] → [NGINX :80]
                    ├─→ [financial-service-1/2 :8001] → PostgreSQL 15
                    │         ↓ publica evento
                    │    [RabbitMQ] → [audit-service :8002] → PostgreSQL (transactions)
                    └─→ [user-service :8003] ← Redis 7 (caché saldo)
                              ↓
                    [Prometheus :9090] → [Grafana :3000]
```

NGINX actúa como API Gateway y balancea tráfico entre dos réplicas de `financial-service`.

## Stack tecnológico

| Capa | Tecnología |
|------|------------|
| Backend | Python 3.11, FastAPI, uvicorn, asyncpg |
| Base de datos | PostgreSQL 15 |
| Caché / idempotencia | Redis 7 |
| Mensajería | RabbitMQ 3 |
| Gateway | NGINX |
| Orquestación | Docker Compose |
| Métricas | Prometheus |
| Dashboards | Grafana |
| Pruebas de carga | k6 |
| CI/CD | GitHub Actions |

## Microservicios

| Servicio | Puerto interno | Responsabilidad |
|----------|----------------|-----------------|
| **financial-service** | 8001 | Transferencias P2P, idempotencia Redis, bloqueos SQL, publicación de eventos |
| **user-service** | 8003 | Consulta de saldo con caché Redis |
| **audit-service** | 8002 | Consumer RabbitMQ → historial de transacciones en PostgreSQL |

## Infraestructura

| Componente | Uso |
|------------|-----|
| **PostgreSQL** | Cuentas, saldos y transacciones |
| **Redis** | Idempotencia de transferencias y caché de saldos |
| **RabbitMQ** | Eventos `transactions.approved` hacia audit-service |
| **NGINX** | API Gateway en puerto 80 |
| **Prometheus** | Scraping de métricas `/metrics` |
| **Grafana** | Visualización (admin/admin por defecto) |

## Requisitos previos

- [Docker Desktop](https://www.docker.com/products/docker-desktop/)
- Docker Compose (incluido en Docker Desktop)
- [k6](https://grafana.com/docs/k6/latest/set-up/install-k6/) (para pruebas de carga)
- Git

## Cómo levantar el proyecto

```bash
docker compose up --build -d
```

> **Importante:** No uses `docker compose down -v` en una demo normal. Ese comando elimina volúmenes (incluida la base de datos) y borra los datos de las cuentas.

## Cómo verificar servicios

```bash
docker compose ps
curl http://localhost/health
curl http://localhost/api/v1/users/balance/1
```

La respuesta de `/health` debe incluir `"transfer_handler":"deadlock-safe-v2"`.

## Cómo ejecutar pruebas k6

```bash
k6 run -e TEST_PROFILE=reduced stress_test/stress_test.js
k6 run -e TEST_PROFILE=medium stress_test/stress_test.js
k6 run -e TEST_PROFILE=final stress_test/stress_test.js
```

| Perfil | Descripción |
|--------|-------------|
| `reduced` | 50 iteraciones, 10 VUs — verificación rápida |
| `medium` | 1000 iteraciones, 50 VUs — carga moderada |
| `final` | Ramp-up a 300 VUs — prueba de estrés (68.766 requests validados en Fase 4) |

## Cómo validar integridad financiera

La suma total de saldos debe permanecer constante (1750.000000 con el seed inicial):

```bash
docker exec wallet-postgres psql -U wallet -d wallet -c "SELECT SUM(balance) FROM accounts;"
```

## Puertos expuestos

| Servicio | Puerto |
|----------|--------|
| NGINX (API) | 80 |
| Prometheus | 9090 |
| Grafana | 3000 |
| RabbitMQ Management | 15672 |

## CI/CD

GitHub Actions (`.github/workflows/main.yml`) construye las imágenes Docker de los tres microservicios en cada push y pull request hacia la rama **main**.

## Documentación adicional

- `docs/REPORTE_FINAL.md` — reporte técnico de entrega (Fases 1–5, métricas, conclusiones)
- `docs/EVIDENCIAS.md` — checklist de capturas para la defensa
- `estado_proyecto.md` — informe de traspaso y roadmap
- `docs/CHECKLIST_DEMO.md` — guía paso a paso para la defensa
- `docs/COMANDOS_VALIDACION.md` — comandos copy/paste para validación
- `.especificacion.md` — especificación técnica detallada

## Despliegue actual y mejoras futuras

El despliegue actual es **local con Docker Compose** en la máquina del desarrollador. Una mejora futura razonable sería desplegar el mismo stack en una VM o servicio cloud, junto con backups automáticos de PostgreSQL, sin cambiar la arquitectura de microservicios.
