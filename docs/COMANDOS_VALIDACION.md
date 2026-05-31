# Comandos de validación — Wallet-P2P

Referencia copy/paste para verificación local y antes de la demo.

---

## Git

```powershell
# Estado del repositorio
git status

# Rama actual
git branch

# Confirmar rama main
git branch --show-current

# Últimos commits
git log -5 --oneline

# Push a main
git push origin main
```

---

## Levantar stack

```powershell
# Arranque normal (conserva volúmenes)
docker compose up --build -d

# Estado de contenedores
docker compose ps

# Reset completo SOLO cuando se necesite borrar datos
docker compose down -v
docker compose up --build -d
```

---

## Health y balance

```powershell
curl http://localhost/health
curl http://localhost/api/v1/users/balance/1
curl http://localhost/api/v1/users/balance/2
curl http://localhost/api/v1/users/balance/3
```

---

## Pruebas k6

```powershell
k6 run -e TEST_PROFILE=reduced stress_test/stress_test.js
k6 run -e TEST_PROFILE=medium stress_test/stress_test.js
k6 run -e TEST_PROFILE=final stress_test/stress_test.js
```

---

## Integridad financiera

```powershell
docker exec wallet-postgres psql -U wallet -d wallet -c "SELECT SUM(balance) FROM accounts;"
docker exec wallet-postgres psql -U wallet -d wallet -c "SELECT id, balance FROM accounts ORDER BY id;"
```

---

## Logs

```powershell
docker logs wallet-nginx --tail 100
docker logs wallet-financial-service-1 --tail 100
docker logs wallet-financial-service-2 --tail 100
docker logs wallet-user-service --tail 50
docker logs wallet-rabbitmq --tail 30
```

Buscar 502 en NGINX:

```powershell
docker logs wallet-nginx 2>&1 | Select-String " 502 "
```

---

## Pruebas de resiliencia (Fase 2)

```powershell
# Reiniciar financial-service-1 y verificar health vía NGINX
docker restart wallet-financial-service-1
Start-Sleep -Seconds 10
curl http://localhost/health

# Reiniciar user-service y verificar balance vía NGINX
docker restart wallet-user-service
Start-Sleep -Seconds 10
curl http://localhost/api/v1/users/balance/1
```

---

## Confirmar fix deadlock-safe-v2 en contenedor

```powershell
docker exec wallet-financial-service-1 grep "DeadlockDetectedError" /app/app/routers/transfer.py
docker exec wallet-financial-service-1 grep "deadlock-safe-v2" /app/app/routers/transfer.py
```

---

## Transferencia manual de prueba

```powershell
Invoke-RestMethod -Uri "http://localhost/api/v1/transfer/" -Method POST `
  -Headers @{"X-Idempotency-Key"=[guid]::NewGuid(); "Content-Type"="application/json"} `
  -Body '{"sender_id":1,"receiver_id":2,"amount":"0.010000"}'
```

---

## Observabilidad

| Servicio | URL |
|----------|-----|
| Prometheus | http://localhost:9090 |
| Grafana | http://localhost:3000 (admin/admin) |
| RabbitMQ Management | http://localhost:15672 (guest/guest) |

---

## GitHub Actions

Tras push a `main`, verificar en GitHub → Actions → workflow **CI**.

Commits de referencia:

- `26985d6` — Fix deadlocks y concurrencia en transferencias
- `1a05340` — Fortalecer NGINX readiness y healthchecks
