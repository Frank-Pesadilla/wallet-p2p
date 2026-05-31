# Checklist de evidencias — Wallet-P2P

Guía para recopilar capturas de pantalla y salidas de terminal antes de la defensa universitaria.

> **Nota:** Este documento lista las evidencias **requeridas**. Las capturas deben tomarse en la máquina local durante una sesión de demo. No se incluyen imágenes embebidas en el repositorio; el empaquetado final (PDF o carpeta `docs/evidencias/`) queda pendiente según la rúbrica del curso.

---

## Instrucciones generales

- Resolución mínima recomendada: 1920×1080.
- Incluir fecha visible en terminal o barra del sistema cuando sea posible.
- Nombrar archivos de forma descriptiva: `01-github-repo.png`, `02-actions-verde.png`, etc.
- Guardar salidas de k6 completas como `.txt` además de captura.

---

## Checklist de capturas

### Repositorio y CI/CD

| # | Evidencia | Comando / URL | Qué debe verse | ☐ |
|---|-----------|---------------|----------------|---|
| 1 | GitHub repo | https://github.com/Frank-Pesadilla/wallet-p2p | Rama `main`, commits Fase 1–5 | ☐ |
| 2 | GitHub Actions verde | Actions → workflow CI | Run exitoso en `main` (commit reciente) | ☐ |

### Stack en ejecución

| # | Evidencia | Comando | Qué debe verse | ☐ |
|---|-----------|---------|----------------|---|
| 3 | docker compose ps healthy | `docker compose ps` | financial-1/2, user-service, postgres, redis, rabbitmq → `(healthy)` | ☐ |
| 4 | Health deadlock-safe-v2 | `curl http://localhost/health` | `"transfer_handler":"deadlock-safe-v2"` | ☐ |
| 5 | Balance cuenta 1 | `curl http://localhost/api/v1/users/balance/1` | JSON con `account_id` y `balance` | ☐ |

### Observabilidad

| # | Evidencia | URL | Qué debe verse | ☐ |
|---|-----------|-----|----------------|---|
| 6 | Prometheus targets | http://localhost:9090/targets | financial-service-1/2 y user-service UP | ☐ |
| 7 | Grafana | http://localhost:3000 | Login o dashboard con datasource Prometheus | ☐ |
| 8 | RabbitMQ Management | http://localhost:15672 | Cola `audit.queue`, exchange `transactions.approved` | ☐ |

### Fase 4 — k6 final

| # | Evidencia | Comando | Qué debe verse | ☐ |
|---|-----------|---------|----------------|---|
| 9 | SUM(balance) antes k6 final | `docker exec wallet-postgres psql -U wallet -d wallet -c "SELECT SUM(balance) FROM accounts;"` | `1750.000000` | ☐ |
| 10 | k6 final — resumen | `k6 run -e TEST_PROFILE=final stress_test/stress_test.js` | http_reqs: **68766**, server_errors: **0.00%**, checks 100% | ☐ |
| 11 | SUM(balance) después k6 final | Mismo comando SQL | `1750.000000` (igual que antes) | ☐ |

**Métricas de referencia (Fase 4 aprobada):**

```
http_reqs:        68766
server_errors:    0.00%  (0 out of 68766)
checks_succeeded: 100.00%
p95:              685.09ms
VUs max:          300
duration:         2m30s
```

### Fase 5 — Prueba de caos

| # | Evidencia | Comando / acción | Qué debe verse | ☐ |
|---|-----------|------------------|----------------|---|
| 12 | SUM(balance) antes caos | SQL SUM(balance) | `1750.000000` | ☐ |
| 13 | k6 final iniciado | Terminal con k6 corriendo | Perfil `final`, VUs ramping | ☐ |
| 14 | docker stop financial-1 | `docker stop wallet-financial-service-1` | Contenedor detenido | ☐ |
| 15 | docker compose ps durante caos | `docker compose ps` | FS-1 Exited/Stopped; FS-2 Up (healthy) | ☐ |
| 16 | docker start financial-1 | `docker start wallet-financial-service-1` | Contenedor reiniciado | ☐ |
| 17 | FS-1 healthy post-recuperación | `docker compose ps` | FS-1 Up (healthy) | ☐ |
| 18 | k6 caos — resumen | Salida final k6 | server_errors: **0.00%** (1/45191), checks 99.99% | ☐ |
| 19 | SUM(balance) después caos | SQL SUM(balance) | `1750.000000` | ☐ |

**Métricas de referencia (Fase 5 aprobada):**

```
http_reqs:        45191
server_errors:    0.00%  (1 out of 45191)
checks_succeeded: 99.99%  (2 checks failed)
p95:              1.23s
SUM(balance):     1750.000000 → 1750.000000
```

**Nota para la defensa:** el único `server_error` ocurrió durante la ventana en que `financial-service-1` estaba detenido. Es un fallo transitorio de disponibilidad, no corrupción de datos.

### Logs

| # | Evidencia | Comando | Qué debe verse | ☐ |
|---|-----------|---------|----------------|---|
| 20 | Logs NGINX | `docker logs wallet-nginx --tail 100` | Solo 200/409 en prueba estable; sin 502 masivos | ☐ |
| 21 | Logs financial-service-1 | `docker logs wallet-financial-service-1 --tail 100` | 200 OK y 409 Conflict; sin 500 | ☐ |
| 22 | Logs financial-service-2 | `docker logs wallet-financial-service-2 --tail 100` | Tráfico durante caos (FS-2 absorbió carga) | ☐ |

---

## Empaquetado sugerido para entrega

Si la rúbrica exige PDF o carpeta de evidencias:

```
docs/evidencias/
├── 01-github-repo.png
├── 02-actions-verde.png
├── 03-compose-ps-healthy.png
├── ...
├── k6-final-output.txt
├── k6-caos-output.txt
└── README.txt  (índice de capturas)
```

**Estado:** empaquetado PDF/carpeta → pendiente según requisito del curso.

---

## Verificación rápida pre-defensa

```powershell
git branch --show-current          # main
docker compose ps                  # healthy
curl http://localhost/health       # deadlock-safe-v2
docker exec wallet-postgres psql -U wallet -d wallet -c "SELECT SUM(balance) FROM accounts;"
```

---

*Reporte técnico completo:* [REPORTE_FINAL.md](./REPORTE_FINAL.md)
