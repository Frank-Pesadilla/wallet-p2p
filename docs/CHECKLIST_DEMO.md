# Checklist de demo — Wallet-P2P

Guía paso a paso para la defensa universitaria. Ejecutar en orden.

---

## Paso 1: Verificar rama main y estado limpio

```powershell
git branch
git status
```

**Esperado:** rama `main`, working tree clean.

---

## Paso 2: Levantar stack

```powershell
docker compose up --build -d
```

Esperar 1–2 minutos hasta que los healthchecks pasen.

> No usar `docker compose down -v` antes de la demo salvo reset controlado.

---

## Paso 3: Verificar `docker compose ps`

```powershell
docker compose ps
```

**Esperado:**

- `wallet-financial-service-1` → Up (healthy)
- `wallet-financial-service-2` → Up (healthy)
- `wallet-user-service` → Up (healthy)
- `wallet-postgres`, `wallet-redis`, `wallet-rabbitmq` → Up (healthy)
- `wallet-nginx` → Up

---

## Paso 4: Probar health

```powershell
curl http://localhost/health
```

**Esperado:**

```json
{"status":"ok","service":"financial-service","db":"connected","transfer_handler":"deadlock-safe-v2"}
```

---

## Paso 5: Probar balance

```powershell
curl http://localhost/api/v1/users/balance/1
```

**Esperado:** JSON con `account_id`, `balance` y `cached`.

---

## Paso 6: Correr k6 reduced

```powershell
k6 run -e TEST_PROFILE=reduced stress_test/stress_test.js
```

**Esperado:** `server_errors: 0.00%`, threshold ✓.

---

## Paso 7: Correr k6 medium

```powershell
k6 run -e TEST_PROFILE=medium stress_test/stress_test.js
```

**Esperado:** `server_errors: 0.00%` (ideal) o menor a 1%.

---

## Paso 8: Validar SUM(balance)

```powershell
docker exec wallet-postgres psql -U wallet -d wallet -c "SELECT SUM(balance) FROM accounts;"
```

**Esperado:** `1750.000000` (o la suma inicial si no hubo reset de volúmenes).

---

## Paso 9: Abrir Prometheus

Navegador: [http://localhost:9090](http://localhost:9090)

Verificar targets `financial-service` y `user-service` en estado **UP**.

---

## Paso 10: Abrir Grafana

Navegador: [http://localhost:3000](http://localhost:3000)

Credenciales por defecto: `admin` / `admin`.

Verificar datasource Prometheus conectado.

---

## Paso 11: Prueba de caos (pendiente — Fase 5)

No ejecutar en la demo inicial salvo que esté ensayada.

Plan documentado:

1. Iniciar k6 final: `k6 run -e TEST_PROFILE=final stress_test/stress_test.js`
2. A mitad de la prueba: `docker stop wallet-financial-service-1`
3. Verificar que NGINX sigue enrutando al segundo financial-service
4. Capturar pantallas de Grafana antes/durante/después
5. Validar integridad: `SELECT SUM(balance) FROM accounts;`

---

## Paso 12: Mostrar GitHub Actions verde

1. Abrir el repositorio en GitHub
2. Pestaña **Actions**
3. Confirmar workflow **CI** en verde para la rama `main`
4. Commits de referencia:
   - `26985d6` — Fix deadlocks y concurrencia
   - `1a05340` — NGINX readiness y healthchecks

---

## Resumen de criterios de éxito

| Verificación | Criterio |
|--------------|----------|
| Health | `transfer_handler=deadlock-safe-v2` |
| k6 reduced | `server_errors: 0.00%` |
| k6 medium | `server_errors ≤ 1%` |
| Integridad | SUM(balance) constante |
| CI | GitHub Actions verde en `main` |
| Logs NGINX | Sin 502 durante pruebas estables |
