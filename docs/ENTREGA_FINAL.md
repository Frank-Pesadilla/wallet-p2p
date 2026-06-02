# Documentación técnica final del proyecto: Wallet-P2P

**Billetera digital distribuida basada en microservicios**

*Documento para defensa universitaria y conversión a PDF*

---

## 1. Portada

**Universidad Mariano Gálvez de Guatemala**  
Facultad de Ingeniería en Sistemas de Información  
Centro Universitario de Huehuetenango

---

### Título del documento

**Documentación técnica final del proyecto: Wallet-P2P**

*Billetera digital distribuida basada en microservicios*

---

| Campo | Valor |
|-------|--------|
| **Proyecto** | Wallet-P2P |
| **Curso** | Base de Datos II |
| **Docente** | Ing. Kelvin Castillo |
| **Autor** | Francisco Estuardo Franco Velásquez |
| **Carné** | 4490-23-21356 |
| **Repositorio** | https://github.com/Frank-Pesadilla/wallet-p2p.git |
| **Rama oficial** | `main` |
| **Tag final** | `v1.1.0-final` |
| **Fecha de entrega** | 02/06/2026 |

---

## 2. Índice

1. [Portada](#1-portada)  
2. [Índice](#2-índice)  
3. [Introducción](#3-introducción)  
4. [Problema que se está atacando](#4-problema-que-se-está-atacando)  
5. [Alcance del proyecto](#5-alcance-del-proyecto)  
6. [Casos de uso](#6-casos-de-uso)  
7. [Diagramas requeridos](#7-diagramas-requeridos)  
8. [Arquitectura del sistema](#8-arquitectura-del-sistema)  
9. [Modelo de datos](#9-modelo-de-datos)  
10. [Reglas críticas de negocio](#10-reglas-críticas-de-negocio)  
11. [Estrategia de consistencia](#11-estrategia-de-consistencia)  
12. [Estrategia de disponibilidad y resiliencia](#12-estrategia-de-disponibilidad-y-resiliencia)  
13. [Observabilidad y monitoreo](#13-observabilidad-y-monitoreo)  
14. [Pruebas realizadas](#14-pruebas-realizadas)  
15. [Dificultades encontradas](#15-dificultades-encontradas)  
16. [Conclusiones](#16-conclusiones)  
17. [Anexos](#17-anexos)  
    - 17.1 [Evidencias obligatorias (mínimas)](#171-evidencias-obligatorias-mínimas)  
    - 17.2 [Evidencias opcionales (observabilidad)](#172-evidencias-opcionales-observabilidad)  

---

## 3. Introducción

**Wallet-P2P** es una billetera digital implementada como **sistema de microservicios** para transferencias entre cuentas (peer-to-peer). El proyecto fue desarrollado en el marco de una asignatura de arquitectura de software / sistemas distribuidos, con énfasis en **consistencia financiera**, **concurrencia segura**, **desacoplamiento por mensajería** y **observabilidad**.

El sistema se despliega localmente con **Docker Compose**: un API Gateway **NGINX** expone los endpoints HTTP; dos réplicas de **financial-service** procesan transferencias; **user-service** consulta saldos con caché en **Redis**; **audit-service** persiste el historial consumiendo eventos de **RabbitMQ**; **PostgreSQL** almacena cuentas y transacciones; **Prometheus** y **Grafana** permiten monitoreo.

En la rama oficial **`main`** (tag **`v1.1.0-final`**) se integran las capacidades documentadas para la entrega: **backup y restore manual** de PostgreSQL (`scripts/backup_db.ps1`, `scripts/restore_db.ps1`), **frontend** React + Vite, **documentación de despliegue** en VM externa (Oracle Cloud como referencia en `deployment/oracle-vm/`), y **diagramas técnicos** en `docs/DIAGRAMAS.md`.

**Alcance general de este documento:** describir la solución implementada y validada, sus limitaciones honestas y las evidencias disponibles, sin atribuir capacidades no presentes en el código (Kubernetes, backup automático, alta disponibilidad total).

---

## 4. Problema que se está atacando

### 4.1 Necesidad que resuelve

Las aplicaciones financieras deben mover valor entre cuentas de forma **atómica** y **consistente**, incluso cuando múltiples clientes envían transferencias al mismo tiempo. Wallet-P2P demuestra cómo diseñar ese flujo en una arquitectura **distribuida** (varios servicios, colas, caché y réplicas) manteniendo un **invariante financiero** verificable: la suma global de saldos no debe alterarse por transferencias internas válidas.

### 4.2 Actores

| Actor | Rol |
|-------|-----|
| **Usuario / Cliente** | Consulta saldo, solicita transferencias (UI, curl o k6) |
| **Administrador / Evaluador** | Verifica health, métricas, integridad SQL, backups |
| **Sistema de auditoría** | `audit-service` consume eventos y registra `transactions` |

### 4.3 Operación crítica

**Realizar transferencia P2P** (`POST /api/v1/transfer/`): implica validar idempotencia, bloquear cuentas, actualizar saldos en una transacción SQL y publicar evento de auditoría. Un error de diseño aquí podría duplicar débitos, dejar saldos negativos o perder trazabilidad.

### 4.4 Impacto de una falla

| Tipo de falla | Impacto |
|---------------|---------|
| Fallo en transferencia sin controles | Saldos inconsistentes, doble gasto, pérdida de confianza |
| Caída de un microservicio | Indisponibilidad parcial o total según el componente |
| Caída de la VM o del host | **El sistema deja de estar disponible** hasta que se levante Docker Compose de nuevo |
| Pérdida de base de datos sin backup | Pérdida de cuentas e historial; el backup del proyecto es **manual** |

---

## 5. Alcance del proyecto

### 5.1 Funcionalidades implementadas

| Funcionalidad | Medio |
|---------------|--------|
| Consultar estado del sistema | `GET /health` vía NGINX |
| Consultar saldo por cuenta | `GET /api/v1/users/balance/{account_id}` |
| Transferencia P2P | `POST /api/v1/transfer/` + `X-Idempotency-Key` |
| Auditoría asíncrona | RabbitMQ → `audit-service` → tabla `transactions` |
| Idempotencia y caché | Redis |
| Observabilidad | Prometheus, Grafana, `/metrics` |
| Pruebas de carga | k6 (`stress_test/stress_test.js`) |
| CI/CD | GitHub Actions (build imágenes Docker) |
| Backup / restore manual | `scripts/backup_db.ps1`, `restore_db.ps1`, bash en VM |
| Frontend de demostración | React + Vite (`frontend/`) |
| Documentación VM cloud | `deployment/oracle-vm/` |

### 5.2 Componentes desarrollados

- Microservicios: `financial-service` (×2 réplicas), `user-service`, `audit-service`
- Infraestructura: PostgreSQL, Redis, RabbitMQ, NGINX, Prometheus, Grafana
- Orquestación: `docker-compose.yml` (raíz del repositorio)
- Cliente de carga: k6
- Frontend y scripts operativos de respaldo

### 5.3 Fuera de alcance

| Tema | Estado |
|------|--------|
| Kubernetes / orquestación en clúster | No implementado |
| Backup automático programado | No implementado |
| Failover automático de PostgreSQL | No implementado |
| Alta disponibilidad total (multi-VM, multi-región) | No implementado |
| Autenticación / autorización de usuarios | No implementado |
| Patrón Outbox para mensajería | No implementado (mejora futura) |
| Despliegue OCI en producción | Documentado; **no necesariamente validado** en Oracle Cloud real |

### 5.4 Limitaciones conocidas

- El stack **no opera** si la máquina host o la VM están apagadas o si Docker no está en ejecución.
- Credenciales por defecto (demo): PostgreSQL `wallet/wallet`, RabbitMQ `guest/guest`, Grafana `admin/admin`.
- HTTP **409** en transferencias concurrentes es respuesta **controlada**, no necesariamente error catastrófico.
- El frontend en modo dev puede enfrentar **CORS** si el API y la UI están en orígenes distintos sin proxy (ver `frontend/README.md`).
- Las métricas citadas en este documento provienen de **pruebas documentadas**; no se extrapolan valores no medidos.

---

## 6. Casos de uso

| ID | Caso de uso | Actor principal | Prioridad |
|----|-------------|-----------------|-----------|
| UC-01 | Consultar estado del sistema | Usuario / Evaluador | Alta |
| UC-02 | Consultar saldo | Usuario | Alta |
| UC-03 | **Realizar transferencia P2P** | Usuario | **Crítica** |
| UC-04 | Registrar evento de auditoría | Sistema (audit-service) | Alta |
| UC-05 | Validar integridad financiera | Evaluador | Alta |
| UC-06 | Monitorear métricas | Evaluador | Media |
| UC-07 | Ejecutar backup manual | Evaluador | Media |
| UC-08 | Restaurar base de datos manualmente | Evaluador | Media |

**Caso crítico — UC-03 Realizar transferencia P2P**

- **Precondición:** stack levantado; cuentas existentes; header `X-Idempotency-Key` presente.
- **Flujo resumido:** cliente → NGINX → financial-service → Redis (idempotencia) → PostgreSQL (transacción) → RabbitMQ → audit-service.
- **Postcondición exitosa:** saldos actualizados; respuesta 200; evento auditado; SUM(balance) invariante si solo hay transferencias internas válidas.
- **Excepciones controladas:** 409 (duplicado, lock, deadlock), 422 (saldo insuficiente), 404 (cuenta inexistente).

Diagrama de casos de uso: [DIAGRAMAS.md §2](./DIAGRAMAS.md#2-diagrama-de-casos-de-uso).

---

## 7. Diagramas requeridos

Los diagramas en notación **Mermaid** están en **[docs/DIAGRAMAS.md](./DIAGRAMAS.md)**. Para PDF, exportar o capturar las figuras desde GitHub, VS Code o [mermaid.live](https://mermaid.live).

| Diagrama solicitado | Ubicación en DIAGRAMAS.md |
|---------------------|---------------------------|
| Casos de uso | §2 |
| Secuencia del caso crítico (transferencia P2P) | §5 |
| Arquitectura general | §3 |
| Componentes | §4 |
| Flujo asíncrono (RabbitMQ) | §6 |
| Modelo entidad-relación | §9 |
| Backup y restore manual | §8 |
| Resiliencia ante caída de réplica | §7 |

**Resumen del caso crítico (secuencia):** el usuario envía la transferencia con `X-Idempotency-Key`; financial-service valida idempotencia en Redis; ejecuta transacción con bloqueo ordenado en PostgreSQL; publica en RabbitMQ; audit-service persiste en `transactions`; respuesta 200 al cliente. Rama alternativa: **409** sin corrupción de datos.

---

## 8. Arquitectura del sistema

### 8.1 Vista lógica

```
[Usuario / k6 / Frontend] → [NGINX :80 API Gateway]
        ├─→ [financial-service-1 / financial-service-2] → PostgreSQL, Redis, RabbitMQ
        └─→ [user-service] → PostgreSQL, Redis
[RabbitMQ] → [audit-service] → PostgreSQL
[Prometheus] → scrape /metrics → [Grafana]
```

### 8.2 Componentes

| Componente | Tecnología | Responsabilidad |
|------------|------------|-----------------|
| **Frontend** | React + Vite | Dashboard: health, saldo, transferencia, enlaces |
| **NGINX** | nginx:alpine | API Gateway, balanceo `least_conn` entre financial-1/2 |
| **financial-service-1/2** | FastAPI, asyncpg | Transferencias, idempotencia, concurrencia, eventos |
| **user-service** | FastAPI, Redis | Saldo con caché TTL 30 s |
| **audit-service** | FastAPI, aio-pika | Consumer `audit.queue` |
| **PostgreSQL** | 15-alpine | `accounts`, `transactions` |
| **Redis** | 7-alpine | Idempotencia + caché saldo |
| **RabbitMQ** | 3-management | Exchange `transactions.approved` |
| **Prometheus** | latest | Scraping métricas |
| **Grafana** | latest | Visualización |
| **Docker Compose** | v2 | Orquestación local / VM |
| **k6** | v2.x | Pruebas de carga y caos |
| **GitHub Actions** | workflow CI | Build imágenes en push/PR a `main` |
| **Despliegue VM** | Ubuntu + Compose | Guía Oracle Cloud (`deployment/oracle-vm/`) |

### 8.3 Endpoints expuestos (vía NGINX)

| Método | Ruta | Servicio backend |
|--------|------|------------------|
| GET | `/health` | financial-service |
| POST | `/api/v1/transfer/` | financial-service |
| GET | `/api/v1/users/balance/{account_id}` | user-service |

**Transferencia — contrato:**

```http
POST /api/v1/transfer/
X-Idempotency-Key: <uuid>
Content-Type: application/json

{"sender_id": 1, "receiver_id": 2, "amount": "0.010000"}
```

---

## 9. Modelo de datos

Fuente: `microservices/financial-service/init.sql`.

### 9.1 Tabla `accounts`

| Columna | Tipo | Restricción |
|---------|------|-------------|
| `id` | SERIAL | **PRIMARY KEY** |
| `owner_name` | VARCHAR(255) | NOT NULL |
| `balance` | NUMERIC(18,6) | NOT NULL, DEFAULT 0, CHECK >= 0 |
| `created_at` | TIMESTAMPTZ | NOT NULL, DEFAULT NOW() |

**Seed inicial:** Alice 1000, Bob 500, Charlie 250 → **SUM(balance) = 1750.000000**.

### 9.2 Tabla `transactions`

| Columna | Tipo | Restricción |
|---------|------|-------------|
| `id` | UUID | **PRIMARY KEY**, DEFAULT gen_random_uuid() |
| `sender_id` | INTEGER | **FK → accounts(id)** |
| `receiver_id` | INTEGER | **FK → accounts(id)** |
| `amount` | NUMERIC(18,6) | NOT NULL, CHECK > 0 |
| `status` | VARCHAR(50) | NOT NULL |
| `idempotency_key` | VARCHAR(255) | **UNIQUE** |
| `created_at` | TIMESTAMPTZ | NOT NULL, DEFAULT NOW() |

### 9.3 Relaciones

- `transactions.sender_id` → `accounts.id`
- `transactions.receiver_id` → `accounts.id`

### 9.4 Justificación

- **accounts** concentra el **saldo actual** (lectura rápida para transferencias y consultas).
- **transactions** registra el **historial** vía auditoría asíncrona, con `idempotency_key` única para evitar duplicados en el log.
- **NUMERIC(18,6)** evita errores de coma flotante en dinero.
- No se definieron tablas adicionales en el repositorio; el ER no inventa entidades extra.

Diagrama ER: [DIAGRAMAS.md §9](./DIAGRAMAS.md#9-modelo-entidad-relación).

---

## 10. Reglas críticas de negocio

| Regla | Implementación |
|-------|----------------|
| No duplicar transferencias críticas con la misma clave | Redis `SET NX` + `idempotency_key` UNIQUE en `transactions` |
| No permitir saldo inconsistente (negativo) | CHECK `balance >= 0`; validación de saldo suficiente antes de débito |
| No modificar la suma global por transferencias internas | Débito y crédito del mismo `amount` en una transacción SQL |
| No confirmar transferencias incompletas | Rollback en excepción; liberación de clave Redis en error |
| Mantener idempotencia | Header obligatorio `X-Idempotency-Key`; respuesta cacheada en Redis |
| Registrar auditoría cuando aplique | Publicación RabbitMQ tras éxito; consumer inserta en `transactions` |
| Emisor y receptor distintos | Validación 422 si `sender_id == receiver_id` |

---

## 11. Estrategia de consistencia

### 11.1 Transacciones y bloqueos

- Operaciones de débito/crédito en **una transacción PostgreSQL** (ACID).
- Cuentas bloqueadas en **orden ascendente de ID** (`sorted([sender_id, receiver_id])`) con `FOR UPDATE NOWAIT` para reducir deadlocks y fallar rápido ante contención.
- Handler documentado: **`deadlock-safe-v2`** (visible en `/health`).

### 11.2 Manejo de conflictos HTTP 409

Respuesta **controlada** ante:

- Clave de idempotencia duplicada (`"Duplicate request"`).
- Bloqueo no disponible o deadlock (`"Account locked or deadlock detected, retry later"`).

k6 acepta 200, 409 y 422 como respuestas válidas; los **5xx** se contabilizan como `server_errors`.

### 11.3 Redis

- Idempotencia: `SET idempotency:{key} NX EX 300`.
- Tras transferencia exitosa: invalidación de caché `balance:{id}` en user-service.

### 11.4 Validación del invariante

```sql
SELECT SUM(balance) FROM accounts;
```

**Resultado de referencia documentado:** `1750.000000` antes y después de k6 final, prueba de caos y backup/restore validado.

### 11.5 Mejora futura (no implementada)

- **Patrón Outbox** para garantizar publicación atómica evento + persistencia: mencionado como evolución posible; hoy el evento se publica **después** del commit SQL (ver `transfer.py`).

---

## 12. Estrategia de disponibilidad y resiliencia

### 12.1 Réplicas de aplicación

- **financial-service-1** y **financial-service-2** detrás de NGINX (`least_conn`, `proxy_next_upstream`).
- Esto aporta **resiliencia parcial a nivel de réplica de servicio**, no alta disponibilidad total del sistema.

### 12.2 Prueba de caos documentada

| Hecho | Resultado |
|-------|-----------|
| Acción | `docker stop wallet-financial-service-1` durante carga k6 |
| financial-service-2 | Siguió operando (healthy) |
| Requests en esa ventana | 45.191 total; **1 request fallida transitoria** |
| server_errors | 0,00% (1 de 45.191 en métrica documentada) |
| Corrupción de datos | **No** hubo |
| SUM(balance) | 1750.000000 antes y después |

### 12.3 Despliegue en VM / cloud

- Documentación en `deployment/oracle-vm/README_DEPLOY_ORACLE.md` permite ejecutar el sistema **fuera de la laptop**, reduciendo dependencia del equipo personal del desarrollador.
- **Limitación:** una sola VM con Compose; **si la VM o el host se apagan, el sistema cae** hasta reinicio manual.
- **No** hay failover automático de PostgreSQL ni backup automático.

### 12.4 Backup manual

- Procedimiento: `pg_dump` / `psql` o scripts en `scripts/`.
- Restore validado con `SUM(balance) = 1750.000000` en documentación de pruebas de la rama de mejora.

---

## 13. Observabilidad y monitoreo

| Herramienta | URL local | Uso |
|-------------|-----------|-----|
| Health API | http://localhost/health | Estado servicio, DB, `transfer_handler` |
| Prometheus | http://localhost:9090 | Targets UP, métricas HTTP |
| Grafana | http://localhost:3000 | Dashboards (admin/admin) |
| RabbitMQ Management | http://localhost:15672 | Colas, exchange (guest/guest) |
| Docker | `docker compose ps` | Estado y healthchecks de contenedores |

**Métricas de aplicación:** endpoints `/metrics` (prometheus-fastapi-instrumentator) en financial-service y user-service; configuración en `prometheus/prometheus.yml`.

**Evidencias sugeridas:** capturas de Prometheus targets UP, Grafana con datasource, cola `audit.queue` — ver `docs/EVIDENCIAS.md`.

**Nota:** no se reportan aquí métricas de negocio inventadas; las cifras de carga provienen de **k6** (sección 14).

---

## 14. Pruebas realizadas

| Prueba | Procedimiento / referencia | Resultado documentado |
|--------|---------------------------|------------------------|
| Health endpoint | `curl http://localhost/health` | `status: ok`, `transfer_handler: deadlock-safe-v2` |
| Balance endpoint | `GET /api/v1/users/balance/1` | JSON con `account_id`, `balance`, `cached` |
| Transferencia P2P | `POST /api/v1/transfer/` + idempotency | 200 approved o 409/422 controlados |
| k6 perfil final | `k6 run -e TEST_PROFILE=final stress_test/stress_test.js` | 68.766 requests; checks 100%; server_errors 0%; p95 685,09 ms |
| Integridad post-k6 | `SUM(balance)` | 1750.000000 |
| Prueba de caos | stop financial-service-1 durante k6 | Réplica 2 operativa; 1 fallo transitorio / 45.191; sin corrupción |
| Backup / restore | `scripts/backup_db.ps1` / restore | Archivo `.sql` en `backups/`; SUM 1750.000000 tras restore |
| Frontend | `npm run dev` en `frontend/` | Health, saldo y transferencia vía UI |
| CI/CD | GitHub Actions workflow | Build Docker en verde (rama `main` documentada) |
| Despliegue VM | Guía Oracle | Documentado; ejecución real en OCI **opcional** |

Comandos detallados: `docs/COMANDOS_VALIDACION.md`, `docs/CHECKLIST_DEMO.md`.

---

## 15. Dificultades encontradas

| Dificultad | Enfoque de solución |
|------------|---------------------|
| **Deadlocks** en transferencias concurrentes | Bloqueo ordenado por ID; handler `deadlock-safe-v2` |
| Contención de filas | `FOR UPDATE NOWAIT` + HTTP 409 en lugar de espera indefinida |
| **409** mal interpretado como fallo | Documentado como conflicto controlado; k6 acepta 409 |
| Readiness / healthchecks | Dependencias en Compose; NGINX espera financial y user healthy |
| NGINX y réplica caída | `proxy_next_upstream`; 1 error transitorio bajo caos |
| Scripts PowerShell | Errores de parseo por Unicode; reescritura ASCII + `docker inspect` |
| ExecutionPolicy Windows | Ejecución con `-ExecutionPolicy Bypass` |
| Frontend CORS | Proxy Vite en dev; `VITE_API_BASE_URL` documentado |
| Despliegue VM | Puertos OCI, firewall, CORS; guía sin validar todo en OCI real |
| Mensajería sin Outbox | Evento post-commit; riesgo teórico documentado como mejora futura |

---

## 16. Conclusiones

Wallet-P2P demuestra una **arquitectura de microservicios** funcional para transferencias P2P con **consistencia financiera verificable** (`SUM(balance) = 1750.000000` en las pruebas documentadas), **idempotencia** vía Redis, **auditoría asíncrona** con RabbitMQ y **observabilidad** con Prometheus y Grafana.

La prueba de carga final (**68.766** peticiones, **100%** checks, **0%** server_errors documentados) y la prueba de caos (caída de **financial-service-1** con continuidad de la réplica 2 y **sin corrupción de datos**) sustentan el diseño ante concurrencia y fallo parcial de réplica.

Las capacidades integradas en **`main`** (tag **`v1.1.0-final`**) — backup manual, frontend, diagramas y guía de VM — fortalecen la **operación y la defensa**, sin convertir el proyecto en un sistema de producción con alta disponibilidad total, backup automático ni orquestación en clúster.

**Limitación central:** el sistema depende de que la **máquina host o la VM estén encendidas** y Docker en ejecución; apagar el entorno implica indisponibilidad hasta recuperación manual.

El proyecto cumple el objetivo académico de integrar **API Gateway, microservicios, datos, mensajería, métricas y pruebas de estrés** en un entregable coherente y defendible.

---

## 17. Anexos

Las capturas deben ser insertadas antes de exportar a PDF o adjuntadas como evidencia visual complementaria.

### 17.1 Evidencias obligatorias (mínimas)

**[ESPACIO PARA CAPTURA: Docker compose ps]**

<img width="921" height="388" alt="image" src="https://github.com/user-attachments/assets/b56e99d3-1026-4444-8f5b-d142c6a4846e" />


---

**[ESPACIO PARA CAPTURA: Health endpoint]**

<img width="921" height="225" alt="image" src="https://github.com/user-attachments/assets/3cb1988b-e723-47e7-89ca-0f987419b0c3" />


---

**[ESPACIO PARA CAPTURA: Frontend dashboard]**

<img width="921" height="395" alt="image" src="https://github.com/user-attachments/assets/5a79520f-20ba-4e08-8702-c3533ba3a63a" />


---

**[ESPACIO PARA CAPTURA: Consulta de saldo]**

<img width="441" height="455" alt="image" src="https://github.com/user-attachments/assets/396bd6f6-8c79-49f2-9305-e70af3bfd63b" />


---

**[ESPACIO PARA CAPTURA: Transferencia P2P]**

<img width="921" height="458" alt="image" src="https://github.com/user-attachments/assets/235e0cc2-85d4-40cd-adb9-2613ced0bff1" />


---

**[ESPACIO PARA CAPTURA: Backup generado]**

<img width="921" height="524" alt="image" src="https://github.com/user-attachments/assets/f67f0b3c-1b87-49a9-9091-1fde23a20296" />


---

**[ESPACIO PARA CAPTURA: Restore + SUM(balance)]**

<img width="921" height="479" alt="image" src="https://github.com/user-attachments/assets/8bf32f68-ffa3-47fb-bbf6-96ccdfdda653" />


---

**[ESPACIO PARA CAPTURA: GitHub repo/tag final]**

<img width="921" height="458" alt="image" src="https://github.com/user-attachments/assets/4f0fe0f9-c437-420d-8194-6d9a37dc07b9" />


---

### 17.2 Evidencias opcionales (observabilidad)

_Incluir solo si se desea ampliar la evidencia de monitoreo; no son obligatorias para la defensa mínima._

**[ESPACIO PARA CAPTURA: Prometheus]**

<img width="921" height="479" alt="image" src="https://github.com/user-attachments/assets/8db7b565-4696-4fb1-b219-1a447405094b" />


---

**[ESPACIO PARA CAPTURA: Grafana]**

<img width="921" height="478" alt="image" src="https://github.com/user-attachments/assets/7c4df264-ed1c-46f4-89c7-b1ff2620579f" />


---

**[ESPACIO PARA CAPTURA: RabbitMQ]**

<img width="921" height="376" alt="image" src="https://github.com/user-attachments/assets/5652ecee-a1f4-4180-8d90-8ddd1837ac7d" />

---

## Referencias documentales

| Documento | Ruta |
|-----------|------|
| README principal | `README.md` |
| Estado del proyecto | `estado_proyecto.md` |
| Reporte técnico | `docs/REPORTE_FINAL.md` |
| Evidencias | `docs/EVIDENCIAS.md` |
| Diagramas | `docs/DIAGRAMAS.md` |
| Comandos | `docs/COMANDOS_VALIDACION.md` |
| Demo en vivo | `docs/CHECKLIST_DEMO.md` |
| Backup | `scripts/README_BACKUP.md` |
| VM Oracle | `deployment/oracle-vm/README_DEPLOY_ORACLE.md` |
| Frontend | `frontend/README.md` |
| Esquema SQL | `microservices/financial-service/init.sql` |

---

*Fin del documento ENTREGA_FINAL — Wallet-P2P*
