# Wallet-P2P — Frontend (Fase 2)

Dashboard visual minimo para demostracion universitaria. Consume **solo** los endpoints expuestos por el API Gateway NGINX en `http://localhost`.

## 1. Requisitos

- [Node.js](https://nodejs.org/) 18 o superior (incluye npm)
- Stack Wallet-P2P levantado con Docker Compose:
  ```bash
  docker compose up -d
  ```
- NGINX respondiendo en puerto 80 (`curl http://localhost/health`)

## 2. Instalacion

```bash
cd frontend
npm install
cp .env.example .env
```

## 3. Ejecucion local

```bash
npm run dev
```

Abrir en el navegador: **http://localhost:5173**

Build de produccion (archivos estaticos):

```bash
npm run build
npm run preview
```

## 4. Variables de entorno

| Variable | Descripcion | Ejemplo |
|----------|-------------|---------|
| `VITE_API_BASE_URL` | URL base del API Gateway (NGINX) | `http://localhost` |

Archivo de referencia: `.env.example`

### CORS y proxy en desarrollo

NGINX no expone cabeceras CORS para otro origen. Por eso, con `npm run dev`:

- **Recomendado:** dejar `VITE_API_BASE_URL` vacio en `.env` para usar rutas relativas y el **proxy de Vite** hacia `http://localhost`.
- Si define `VITE_API_BASE_URL=http://localhost`, el navegador puede bloquear peticiones por CORS al ejecutar el frontend en el puerto 5173.

El proxy de Vite reenvia `/health` y `/api` al API Gateway (ver `vite.config.js`).

## 5. Endpoints consumidos

Todos pasan por NGINX (`VITE_API_BASE_URL` o proxy):

| Metodo | Ruta | Uso en UI |
|--------|------|-----------|
| GET | `/health` | Estado del sistema (financial-service) |
| GET | `/api/v1/users/balance/{account_id}` | Consulta de saldo (user-service) |
| POST | `/api/v1/transfer/` | Transferencia P2P (financial-service) |

### Transferencia — contrato real

- **Header obligatorio:** `X-Idempotency-Key`
- **Body JSON:**
  ```json
  {
    "sender_id": 1,
    "receiver_id": 2,
    "amount": "0.010000"
  }
  ```
- **Respuesta exitosa (200):** `transaction_id`, `sender_id`, `receiver_id`, `amount`, `status`
- **HTTP 409:** conflicto controlado (duplicado idempotente o bloqueo/deadlock)

## 6. Limitaciones

- Solo demostracion local; no sustituye un portal de produccion.
- No modifica ni despliega el backend; depende de Docker Compose ya levantado.
- No incluye autenticacion ni autorizacion.
- No muestra metricas inventadas; enlaces a Prometheus/Grafana son externos.
- Enlaces a Prometheus, Grafana y RabbitMQ abren herramientas del stack, no datos embebidos en la UI.
- Sin persistencia de historial de transferencias en el navegador.

## Enlaces del stack (no consumidos por fetch)

| Herramienta | URL |
|-------------|-----|
| API Gateway | http://localhost |
| Prometheus | http://localhost:9090 |
| Grafana | http://localhost:3000 |
| RabbitMQ Management | http://localhost:15672 |

Repositorio: https://github.com/Frank-Pesadilla/wallet-p2p
