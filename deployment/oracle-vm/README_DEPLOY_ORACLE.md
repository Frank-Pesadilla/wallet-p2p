# Despliegue de Wallet-P2P en VM externa (Oracle Cloud)

Guia operativa para ejecutar el stack completo en una maquina virtual Linux, preferiblemente **Oracle Cloud Infrastructure (OCI)**, usando el mismo `docker-compose.yml` de la raiz del repositorio.

---

## 1. Proposito del despliegue externo

Este despliegue permite **ejecutar el sistema en una VM externa**, reduciendo la dependencia de la laptop del desarrollador para demostraciones, pruebas compartidas o defensa universitaria.

**Que problema resuelve:**

- El profesor o el equipo puede acceder al API y herramientas de observabilidad sin depender de tu red local.
- La demo puede repetirse desde una IP publica conocida.
- Los datos y contenedores viven en la VM, no en un entorno efimero de tu PC.

**Que no resuelve:**

- No agrega alta disponibilidad total del sistema.
- No agrega failover automatico de PostgreSQL.
- No agrega backup automatico (el respaldo sigue siendo **manual**, ver `scripts/README_BACKUP.md`).

---

## 2. Requisitos de la VM

| Requisito | Detalle |
|-----------|---------|
| SO | **Ubuntu 22.04 LTS** (o 24.04) recomendado |
| CPU / RAM | Minimo practico: 2 vCPU, 4 GB RAM (el build de imagenes consume recursos) |
| Disco | >= 30 GB |
| Docker | Motor Docker instalado |
| Docker Compose | Plugin `docker compose` (v2) |
| Git | Para clonar el repositorio |
| Red | IP publica (OCI) o tunel controlado para acceso externo |
| Acceso | Usuario con `sudo` y SSH |

### Puertos a exponer en la VM (Security List / firewall)

| Puerto | Servicio | Uso |
|--------|----------|-----|
| **80** | NGINX (API Gateway) | API REST, `/health`, transferencias y saldos |
| **3000** | Grafana | Dashboards (credenciales por defecto del compose: admin/admin) |
| **9090** | Prometheus | Consulta de metricas (sin inventar dashboards) |
| **15672** | RabbitMQ Management | UI de colas (guest/guest en entorno demo) |
| **5173** | Frontend Vite (opcional) | Solo si ejecutas `npm run dev` en la VM; no es obligatorio para el backend |
| **22** | SSH | Administracion (restringir origen en produccion real) |

Puertos **no** expuestos al host por el compose actual (solo red interna Docker): PostgreSQL (5432), Redis (6379), AMQP (5672) de aplicaciones internas.

---

## 3. Pasos generales de despliegue

### 3.1 Crear la VM en Oracle Cloud

1. En OCI: Compute -> Instances -> Create instance.
2. Imagen: Ubuntu 22.04/24.04.
3. Asignar VCN, subnet y **IP publica**.
4. Descargar clave SSH o configurar acceso.
5. En **Security List** de la subnet, abrir ingress TCP: 22, 80, 3000, 9090, 15672 (y 5173 solo si usaras frontend en dev).
6. En la VM (si usas `ufw`), permitir los mismos puertos.

### 3.2 Conectarse por SSH

```bash
ssh -i ~/.ssh/tu_clave.pem ubuntu@<IP_PUBLICA_VM>
```

### 3.3 Instalar Docker y Git

Ver comandos copiables en [`comandos_vm.md`](comandos_vm.md).

### 3.4 Clonar repositorio y rama

```bash
git clone https://github.com/Frank-Pesadilla/wallet-p2p.git
cd wallet-p2p
git checkout mejora-defensa-final
```

Tag de referencia estable original: `v1.0.0-final`. Rama de mejora para defensa: `mejora-defensa-final`.

### 3.5 Levantar backend (compose original)

Desde la raiz del repo (no modificar `docker-compose.yml`):

```bash
docker compose up --build -d
```

> Evitar `docker compose down -v` en una demo con datos: borra el volumen de PostgreSQL.

### 3.6 Validar contenedores

```bash
docker compose ps
```

Todos los servicios criticos deben estar `running` o `healthy` (nginx depende de financial y user healthy).

### 3.7 Validar health dentro de la VM

```bash
curl -s http://localhost/health
```

Respuesta esperada (campos reales del financial-service):

```json
{
  "status": "ok",
  "service": "financial-service",
  "db": "connected",
  "transfer_handler": "deadlock-safe-v2"
}
```

### 3.8 Validar desde navegador (IP publica)

Sustituir `<IP_PUBLICA_VM>`:

- API / health: `http://<IP_PUBLICA_VM>/health`
- Balance ejemplo: `http://<IP_PUBLICA_VM>/api/v1/users/balance/1`

### 3.9 Backup manual en la VM (Linux)

Los scripts `scripts/backup_db.ps1` estan orientados a Windows. En Ubuntu use los comandos de la seccion 6 de este documento o en `comandos_vm.md` (equivalente bash con `pg_dump`).

---

## 4. Despliegue del frontend

El frontend **no** forma parte del `docker-compose.yml` actual. Opciones:

### Opcion A — Desarrollo temporal (`npm run dev`, puerto 5173)

1. Instalar Node.js 18+ en la VM.
2. En `frontend/`:

   ```bash
   npm install
   cp .env.example .env
   ```

3. En `.env` para acceso remoto al API en la misma VM:

   ```env
   VITE_API_BASE_URL=http://<IP_PUBLICA_VM>
   ```

   **Limitacion:** NGINX no envia cabeceras CORS; el navegador en otra maquina puede bloquear peticiones desde `:5173` hacia `:80`. Para demo remota, suele funcionar mejor abrir el frontend **en la misma VM** via tunel SSH o usar Opcion B.

4. Abrir puerto 5173 en OCI/`ufw` si accedes desde fuera.

   ```bash
   npm run dev -- --host 0.0.0.0
   ```

5. URL: `http://<IP_PUBLICA_VM>:5173`

### Opcion B — Build estatico (recomendado para demo estable)

```bash
cd frontend
npm install
# Build apuntando al API Gateway de la VM
echo "VITE_API_BASE_URL=http://<IP_PUBLICA_VM>" > .env
npm run build
```

Los archivos quedan en `frontend/dist/`. Servirlos con una herramienta simple (fase actual) o con NGINX adicional en una **fase futura** (no incluida en el compose original).

Ejemplo temporal con Python (solo demo):

```bash
cd frontend/dist
python3 -m http.server 8080 --bind 0.0.0.0
```

Abrir puerto 8080 en firewall si aplica. **CORS:** si el HTML se sirve desde `:8080` y el API desde `:80`, el navegador puede bloquear llamadas; para defensa, documentar acceso al API via la misma IP en pestanas separadas o planificar proxy/CORS en fase posterior.

---

## 5. Comandos de validacion

| Prueba | Comando |
|--------|---------|
| Health | `curl -s http://localhost/health` |
| Balance cuenta 1 | `curl -s http://localhost/api/v1/users/balance/1` |
| Integridad financiera | `docker exec wallet-postgres psql -U wallet -d wallet -c "SELECT SUM(balance) FROM accounts;"` |
| Referencia conocida | `SUM(balance) = 1750.000000` (con seed inicial, sin transferencias que alteren el total) |
| Logs NGINX | `docker logs wallet-nginx --tail 50` |
| Logs financial-1 | `docker logs wallet-financial-service-1 --tail 50` |

Transferencia manual de prueba (desde la VM):

```bash
curl -s -X POST http://localhost/api/v1/transfer/ \
  -H "Content-Type: application/json" \
  -H "X-Idempotency-Key: $(uuidgen)" \
  -d '{"sender_id":1,"receiver_id":2,"amount":"0.010000"}'
```

---

## 6. Backup manual en Linux (VM)

```bash
cd ~/wallet-p2p   # o ruta donde clono el repo
mkdir -p backups
TS=$(date +%Y%m%d_%H%M%S)
FILE="wallet_backup_${TS}.sql"
docker exec wallet-postgres pg_dump -U wallet -d wallet --no-owner --no-acl --clean --if-exists -f /tmp/$FILE
docker cp wallet-postgres:/tmp/$FILE ./backups/$FILE
docker exec wallet-postgres rm -f /tmp/$FILE
ls -la ./backups/$FILE
```

Documentacion completa: `scripts/README_BACKUP.md` (procedimiento y limitaciones).

---

## 7. Evidencias recomendadas para defensa

1. Captura OCI: instancia en estado **Running** con IP publica.
2. Terminal: `docker compose ps` con servicios healthy.
3. Navegador: `http://<IP>/health` con JSON completo.
4. Navegador: balance `/api/v1/users/balance/1`.
5. Opcional: dashboard frontend (5173 u 8080 con build estatico).
6. Prometheus `http://<IP>:9090` y Grafana `http://<IP>:3000` (sin inventar metricas; solo que responden).
7. Terminal: backup manual con archivo en `backups/` y tamano visible.
8. Anotar limitacion: si la VM se apaga, el sistema no esta disponible.

---

## 8. Limitaciones reales

| Tema | Realidad en este despliegue |
|------|-----------------------------|
| Disponibilidad | **Una sola VM.** Si la VM se apaga o se reinicia sin levantar compose, el sistema **no** esta disponible. |
| HA / failover DB | **No** hay replicacion PostgreSQL ni conmutacion automatica. |
| Backup | **Manual** (`pg_dump` / scripts). **No** hay backup programado en la VM. |
| Kubernetes | **No** se usa; solo Docker Compose. |
| Seguridad | Credenciales por defecto (wallet/wallet, guest/guest, admin/admin) aptas para **demo**, no para produccion. |
| CORS / frontend | El API Gateway actual no expone CORS; el frontend remoto puede requerir proxy o misma origen en fase futura. |
| Metricas | Prometheus/Grafana existen; **no** documentar cifras de rendimiento inventadas. |
| Ejemplo cloud compose | `deployment/docker-compose.cloud.example.yml` es **referencia NO validada** hasta probarla en OCI. |

---

## 9. Frase de defensa sugerida

> Este despliegue permite ejecutar Wallet-P2P en una VM externa (por ejemplo Oracle Cloud) con Docker Compose, reduciendo la dependencia de la laptop del desarrollador. Es un entorno de demostracion: no sustituye alta disponibilidad, failover de base de datos ni respaldo automatico.

---

## 10. Referencias internas

| Documento | Contenido |
|-----------|-----------|
| [`comandos_vm.md`](comandos_vm.md) | Comandos copy/paste para la VM |
| `docker-compose.yml` (raiz) | Compose **validado** del proyecto |
| `deployment/docker-compose.cloud.example.yml` | Ejemplo opcional, **no validado** |
| `scripts/README_BACKUP.md` | Backup/restore manual |
| `frontend/README.md` | Frontend React + Vite |
| `docs/COMANDOS_VALIDACION.md` | Validacion local ampliada |
