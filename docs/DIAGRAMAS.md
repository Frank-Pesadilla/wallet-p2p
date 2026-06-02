# Diagramas técnicos — Wallet-P2P

Documentación visual de la arquitectura **real implementada y validada** en el proyecto Wallet-P2P (rama `mejora-defensa-final`). Los diagramas se basan en el código, `docker-compose.yml`, `init.sql` y resultados de pruebas documentados. No incluyen componentes no desplegados (por ejemplo, Kubernetes).

---

## 1. Introducción

Wallet-P2P es una billetera digital distribuida que expone una API REST a través de **NGINX** como API Gateway. Las transferencias P2P las procesan dos réplicas de **financial-service** con idempotencia en **Redis** y persistencia en **PostgreSQL**. Los eventos de transferencia aprobada se publican en **RabbitMQ** y los consume **audit-service** para el historial en la tabla `transactions`. La observabilidad usa **Prometheus** y **Grafana**; las pruebas de carga usan **k6**; el CI construye imágenes con **GitHub Actions**.

Estos diagramas apoyan la defensa universitaria y complementan `docs/REPORTE_FINAL.md`, `docs/EVIDENCIAS.md` y `deployment/oracle-vm/README_DEPLOY_ORACLE.md`.

---

## 2. Diagrama de casos de uso

Representa las capacidades observables del sistema desde los actores externos. El registro de auditoría ocurre de forma asíncrona tras una transferencia exitosa.

```mermaid
flowchart TB
    subgraph Actores
        U((Usuario / Cliente))
        A((Administrador / Evaluador))
        SA((Sistema de auditoria))
    end

    subgraph Sistema_Wallet_P2P
        UC1[Consultar estado del sistema]
        UC2[Consultar saldo]
        UC3[Realizar transferencia P2P]
        UC4[Registrar evento de auditoria]
        UC5[Validar integridad financiera]
        UC6[Monitorear metricas]
        UC7[Ejecutar backup manual]
        UC8[Restaurar base de datos manualmente]
    end

    U --> UC1
    U --> UC2
    U --> UC3
    A --> UC1
    A --> UC2
    A --> UC5
    A --> UC6
    A --> UC7
    A --> UC8
    UC3 -.->|dispara evento| UC4
    SA --> UC4
    UC4 --> SA
```

**Notas:** UC4 no es invocado directamente por el usuario; lo ejecuta **audit-service** al consumir mensajes de RabbitMQ. UC7 y UC8 usan `pg_dump` / `psql` vía scripts PowerShell (`scripts/`) o comandos bash documentados en la VM; el backup **no es automático**.

---

## 3. Diagrama de arquitectura general

Vista de despliegue lógico con Docker Compose. El frontend es un proceso aparte (React + Vite); el resto corre en contenedores.

```mermaid
flowchart TB
    subgraph Cliente
        USR[Usuario / Cliente]
        K6[k6 stress_test]
    end

    FE[Frontend React + Vite]

    subgraph API_Gateway
        NGX[NGINX :80]
    end

    subgraph Microservicios
        FS1[financial-service-1 :8001]
        FS2[financial-service-2 :8001]
        USVC[user-service :8003]
        AUD[audit-service :8002]
    end

    subgraph Datos
        PG[(PostgreSQL wallet-postgres)]
        RDS[(Redis wallet-redis)]
        RMQ[(RabbitMQ wallet-rabbitmq)]
    end

    subgraph Observabilidad
        PROM[Prometheus :9090]
        GRAF[Grafana :3000]
    end

    USR --> FE
    USR --> NGX
    K6 --> NGX
    FE -->|HTTP API| NGX

    NGX -->|balanceo least_conn| FS1
    NGX -->|balanceo least_conn| FS2
    NGX --> USVC

    FS1 --> PG
    FS2 --> PG
    FS1 --> RDS
    FS2 --> RDS
    FS1 --> RMQ
    FS2 --> RMQ
    USVC --> PG
    USVC --> RDS

    RMQ -->|cola audit.queue| AUD
    AUD --> PG

    PROM -->|scrape /metrics| FS1
    PROM -->|scrape /metrics| FS2
    PROM -->|scrape /metrics| USVC
    GRAF --> PROM
```

**Endpoints expuestos vía NGINX:** `GET /health`, `POST /api/v1/transfer/`, `GET /api/v1/users/balance/{account_id}`.

---

## 4. Diagrama de componentes

Responsabilidades principales de cada pieza del stack real.

```mermaid
flowchart LR
    subgraph Presentacion
        C1[Frontend\nInterfaz visual dashboard]
    end

    subgraph Gateway
        C2[NGINX\nAPI Gateway y balanceo\nentre financial-service-1/2]
    end

    subgraph Aplicacion
        C3[financial-service\nTransferencias P2P\nConcurrencia SQL\nIdempotencia Redis\nPublicacion eventos]
        C4[user-service\nConsulta saldos\nCache Redis TTL 30s]
        C5[audit-service\nConsumer RabbitMQ\nPersistencia transactions]
    end

    subgraph Persistencia_Mensajeria
        C6[(PostgreSQL\nCuentas y transacciones)]
        C7[(Redis\nIdempotencia y cache saldo)]
        C8[(RabbitMQ\nExchange transactions.approved)]
    end

    subgraph Observabilidad
        C9[Prometheus\nRecoleccion metricas]
        C10[Grafana\nVisualizacion]
    end

    subgraph Pruebas_CI
        C11[k6\nPruebas de carga]
        C12[GitHub Actions\nBuild imagenes Docker]
    end

    subgraph Operacion
        C13[Scripts backup/restore\nRespaldo manual PostgreSQL]
        C14[Documentacion VM Oracle\nDespliegue externo]
    end

    C1 --> C2
    C2 --> C3
    C2 --> C4
    C3 --> C6
    C3 --> C7
    C3 --> C8
    C4 --> C6
    C4 --> C7
    C8 --> C5
    C5 --> C6
    C9 --> C3
    C9 --> C4
    C10 --> C9
    C11 --> C2
    C13 --> C6
```

---

## 5. Diagrama de secuencia — caso crítico: transferencia P2P

Flujo principal validado en producción local y pruebas k6. Incluye rama alternativa **HTTP 409** (conflicto controlado).

```mermaid
sequenceDiagram
    autonumber
    actor U as Usuario
    participant FE as Frontend
    participant NGX as NGINX
    participant FS as financial-service
    participant RDS as Redis
    participant PG as PostgreSQL
    participant RMQ as RabbitMQ
    participant AUD as audit-service

    U->>FE: Ingresa origen, destino, monto, X-Idempotency-Key
    FE->>NGX: POST /api/v1/transfer/ + header + JSON body
    NGX->>FS: Proxy (least_conn replica)

    FS->>RDS: SET idempotency:{key} NX (processing)
    alt Clave duplicada o en proceso
        RDS-->>FS: No adquirida
        FS-->>NGX: 409 Duplicate request
        NGX-->>FE: 409
        FE-->>U: Conflicto controlado (UI)
    else Clave nueva
        RDS-->>FS: OK
        FS->>PG: BEGIN + SELECT accounts FOR UPDATE NOWAIT (orden id)
        alt Bloqueo / deadlock
            PG-->>FS: LockNotAvailable / Deadlock
            FS->>RDS: DELETE clave idempotencia
            FS-->>NGX: 409 Account locked or deadlock
            NGX-->>FE: 409
            FE-->>U: Conflicto controlado (reintentar)
        else Transaccion OK
            PG-->>FS: Saldos actualizados
            FS->>RDS: Guardar respuesta idempotencia + invalidar cache balance
            FS->>RMQ: Publish exchange transactions.approved
            RMQ-->>AUD: Mensaje audit.queue
            AUD->>PG: INSERT transactions ON CONFLICT DO NOTHING
            FS-->>NGX: 200 TransferResponse approved
            NGX-->>FE: JSON transaction_id, amount, status
            FE-->>U: Transferencia exitosa
        end
    end
```

**Contrato HTTP real:**

- Header: `X-Idempotency-Key` (obligatorio)
- Body: `{ "sender_id": int, "receiver_id": int, "amount": "0.010000" }`

---

## 6. Diagrama de flujo asíncrono con RabbitMQ

Desacoplamiento entre la confirmación de la transferencia y el registro histórico en `transactions`.

```mermaid
flowchart LR
    A[financial-service\ntransferencia aprobada] -->|publish JSON| B[Exchange\ntransactions.approved\ntopic]
    B -->|routing key audit| C[Cola\audit.queue]
    C -->|consume| D[audit-service]
    D -->|INSERT| E[(PostgreSQL\ntabla transactions)]
    D -->|ack/nack| C
```

**Contenido típico del mensaje:** `transaction_id`, `sender_id`, `receiver_id`, `amount`, `idempotency_key`, `timestamp` (ver `transfer.py` y `consumer.py`).

---

## 7. Diagrama de resiliencia ante caída de réplica

NGINX balancea con `least_conn` entre **financial-service-1** y **financial-service-2**. Si una réplica cae, la otra puede seguir atendiendo tráfico.

```mermaid
flowchart TB
    C[Cliente / k6 / Frontend] --> NGX[NGINX API Gateway]
    NGX --> FS1[financial-service-1]
    NGX --> FS2[financial-service-2]

    FS1 -.->|healthy| NGX
    FS2 -.->|healthy| NGX

    FS1 --> PG[(PostgreSQL)]
    FS2 --> PG
    FS1 --> RDS[(Redis)]
    FS2 --> RDS

    subgraph Escenario_caos_validado
        X[Se apaga wallet-financial-service-1]
        FS2b[financial-service-2 sigue operando]
        R[1 request fallida transitoria de 45,191 en prueba documentada]
        OK[Sin corrupcion de datos\nSUM balance intacto]
    end

    X -.-> FS1
    NGX --> FS2b
    FS2b --> OK
```

**Alcance honesto:** esto es **resiliencia parcial a nivel de réplica de aplicación** detrás del gateway, no alta disponibilidad total de infraestructura. Si caen PostgreSQL, Redis, RabbitMQ o la VM completa, el sistema deja de funcionar hasta recuperación manual. **No hay failover automático de base de datos.**

---

## 8. Diagrama de backup y restore manual

Procedimiento documentado en `scripts/README_BACKUP.md`. **No es backup automático.**

```mermaid
flowchart TB
    subgraph Backup_manual
        PG1[(PostgreSQL\nwallet-postgres)]
        DUMP[pg_dump dentro del contenedor]
        FILE[Archivo .sql en backups/\nwallet_backup_YYYYMMDD_HHmmss.sql]
        PG1 --> DUMP --> FILE
    end

    subgraph Restore_manual_con_confirmacion
        FILE2[Archivo .sql seleccionado]
        PSQL[psql -f restore\nadvertencia sobrescritura]
        PG2[(PostgreSQL)]
        FILE2 --> PSQL --> PG2
    end

    subgraph Validacion
        VAL[SELECT SUM balance FROM accounts]
        REF[Referencia conocida:\n1750.000000 con seed inicial]
        PG2 --> VAL --> REF
    end

    FILE -.->|copia segura fuera del repo| OPS[Operador / Evaluador]
```

En Windows: `scripts/backup_db.ps1` y `scripts/restore_db.ps1`. En VM Linux: comandos bash en `deployment/oracle-vm/comandos_vm.md`.

---

## 9. Modelo entidad-relación

Esquema definido en `microservices/financial-service/init.sql`. **No existen otras tablas** en el repositorio del proyecto.

```mermaid
erDiagram
    accounts {
        SERIAL id PK
        VARCHAR owner_name
        NUMERIC balance "CHECK balance >= 0"
        TIMESTAMPTZ created_at
    }

    transactions {
        UUID id PK
        INTEGER sender_id FK
        INTEGER receiver_id FK
        NUMERIC amount "CHECK amount > 0"
        VARCHAR status
        VARCHAR idempotency_key UK
        TIMESTAMPTZ created_at
    }

    accounts ||--o{ transactions : "sender_id"
    accounts ||--o{ transactions : "receiver_id"
```

| Tabla | Descripción |
|-------|-------------|
| **accounts** | Cuentas con saldo (`balance NUMERIC(18,6)`). Seed: Alice 1000, Bob 500, Charlie 250 → **SUM = 1750.000000**. |
| **transactions** | Historial de transferencias aprobadas; `id` UUID; `idempotency_key` UNIQUE; FK a `accounts` en `sender_id` y `receiver_id`. |

**Relaciones:**

- `transactions.sender_id` → `accounts.id`
- `transactions.receiver_id` → `accounts.id`

El financial-service actualiza `accounts.balance` en la transferencia; audit-service inserta filas en `transactions` de forma asíncrona.

---

## 10. Notas de defensa

### Conflictos HTTP 409

Los códigos **409** son **conflictos controlados**, no fallos catastróficos del sistema:

- Solicitud duplicada (`X-Idempotency-Key` ya usada).
- Bloqueo de fila (`FOR UPDATE NOWAIT`) o deadlock detectado (`deadlock-safe-v2`).

El cliente (frontend o k6) puede reintentar con otra clave de idempotencia. En la UI se muestran como advertencia, no como caída total.

### Alta disponibilidad parcial

Existen **dos réplicas** de financial-service balanceadas por NGINX. La prueba de caos documentada (apagar `wallet-financial-service-1`) demostró que **financial-service-2 siguió operando**, con una request fallida transitoria en un subconjunto de carga, **sin corrupción de datos**.

Esto **no** equivale a:

- Alta disponibilidad total del stack.
- Failover automático de PostgreSQL.
- Tolerancia a fallo de toda la VM o del clúster.

### Backup manual

El respaldo es un **procedimiento manual** (`pg_dump` / `psql` o scripts PowerShell). **No hay** backup programado ni replicación continua documentada en el proyecto.

### Despliegue en VM / cloud

La documentación en `deployment/oracle-vm/` permite ejecutar el sistema fuera de la laptop del desarrollador. **Reduce dependencia local**, pero sigue siendo **una VM con Docker Compose**, no un clúster HA. Si la VM se apaga, el sistema no está disponible hasta levantarlo de nuevo.

### Resultados de prueba (referencia, no inventados)

| Métrica / resultado | Valor documentado |
|---------------------|-------------------|
| k6 perfil final — requests | 68,766 |
| checks_succeeded | 100.00% |
| server_errors | 0.00% |
| http_req_failed | 0.00% |
| p95 latencia | 685.09 ms |
| Integridad SUM(balance) | 1750.000000 antes y después |
| Caos: réplica 1 apagada | réplica 2 operativa; 1 fallo transitorio / 45,191; sin corrupción |

### Mejoras futuras (no implementadas)

- Servir frontend estático detrás de NGINX en la misma VM.
- Backup automático y políticas de retención.
- CORS o proxy unificado para el dashboard remoto.
- Orquestación Kubernetes (explícitamente **fuera de alcance** actual).

---

## Referencias

| Recurso | Ubicación |
|---------|-----------|
| Esquema SQL | `microservices/financial-service/init.sql` |
| Transferencias | `microservices/financial-service/app/routers/transfer.py` |
| Balance | `microservices/user-service/app/routers/accounts.py` |
| NGINX | `nginx/nginx.conf` |
| Compose | `docker-compose.yml` |
| Backup | `scripts/README_BACKUP.md` |
| Despliegue VM | `deployment/oracle-vm/README_DEPLOY_ORACLE.md` |
