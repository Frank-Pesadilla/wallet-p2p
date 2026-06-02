# Comandos VM — Wallet-P2P (Oracle Cloud / Ubuntu)

Guia copy/paste para una VM Ubuntu limpia. Sustituir `<IP_PUBLICA_VM>` donde aplique.

Repositorio: https://github.com/Frank-Pesadilla/wallet-p2p  
Rama de mejora: `mejora-defensa-final`

---

## 1. Actualizar paquetes

```bash
sudo apt-get update
sudo apt-get upgrade -y
```

---

## 2. Instalar Docker (motor + plugin Compose)

```bash
sudo apt-get install -y ca-certificates curl gnupg
sudo install -m 0755 -d /etc/apt/keyrings
curl -fsSL https://download.docker.com/linux/ubuntu/gpg | sudo gpg --dearmor -o /etc/apt/keyrings/docker.gpg
sudo chmod a+r /etc/apt/keyrings/docker.gpg

echo "deb [arch=$(dpkg --print-architecture) signed-by=/etc/apt/keyrings/docker.gpg] https://download.docker.com/linux/ubuntu $(. /etc/os-release && echo "$VERSION_CODENAME") stable" | sudo tee /etc/apt/sources.list.d/docker.list > /dev/null

sudo apt-get update
sudo apt-get install -y docker-ce docker-ce-cli containerd.io docker-buildx-plugin docker-compose-plugin
sudo usermod -aG docker $USER
```

Cerrar sesion SSH y volver a entrar para aplicar el grupo `docker`, o ejecutar con `sudo` delante de cada comando `docker`.

Verificar:

```bash
docker --version
docker compose version
```

---

## 3. Instalar Git

```bash
sudo apt-get install -y git
git --version
```

---

## 4. Clonar repositorio y checkout de rama

```bash
cd ~
git clone https://github.com/Frank-Pesadilla/wallet-p2p.git
cd wallet-p2p
git fetch --all
git checkout mejora-defensa-final
git branch --show-current
```

---

## 5. Levantar stack (compose original en raiz)

```bash
cd ~/wallet-p2p
docker compose up --build -d
```

Esperar 1-2 minutos en el primer arranque (build + healthchecks).

---

## 6. Estado de contenedores

```bash
docker compose ps
```

Verificar nombres conocidos: `wallet-nginx`, `wallet-postgres`, `wallet-financial-service-1`, `wallet-financial-service-2`, `wallet-user-service`, `wallet-prometheus`, `wallet-grafana`, `wallet-rabbitmq`.

---

## 7. Health (dentro de la VM)

```bash
curl -s http://localhost/health | python3 -m json.tool
```

---

## 8. Balance (dentro de la VM)

```bash
curl -s http://localhost/api/v1/users/balance/1 | python3 -m json.tool
curl -s http://localhost/api/v1/users/balance/2 | python3 -m json.tool
```

---

## 9. Validar desde fuera (navegador o otra PC)

```bash
curl -s http://<IP_PUBLICA_VM>/health
curl -s http://<IP_PUBLICA_VM>/api/v1/users/balance/1
```

---

## 10. Integridad financiera (PostgreSQL)

```bash
docker exec wallet-postgres psql -U wallet -d wallet -c "SELECT SUM(balance) FROM accounts;"
```

Referencia con seed inicial (sin alterar totales): `1750.000000`.

---

## 11. Backup manual (Linux, equivalente a scripts/backup_db.ps1)

```bash
cd ~/wallet-p2p
mkdir -p backups
TS=$(date +%Y%m%d_%H%M%S)
FILE="wallet_backup_${TS}.sql"
docker exec wallet-postgres pg_dump -U wallet -d wallet --no-owner --no-acl --clean --if-exists -f /tmp/$FILE
docker cp wallet-postgres:/tmp/$FILE ./backups/$FILE
docker exec wallet-postgres rm -f /tmp/$FILE
ls -lh ./backups/$FILE
```

No es backup automatico. Ver `scripts/README_BACKUP.md`.

---

## 12. Logs basicos

```bash
docker logs wallet-nginx --tail 80
docker logs wallet-financial-service-1 --tail 80
docker logs wallet-financial-service-2 --tail 80
docker logs wallet-user-service --tail 50
docker logs wallet-audit-service --tail 50
docker logs wallet-postgres --tail 30
```

---

## 13. Firewall local (opcional, ufw)

Solo si `ufw` esta activo:

```bash
sudo ufw allow 22/tcp
sudo ufw allow 80/tcp
sudo ufw allow 3000/tcp
sudo ufw allow 9090/tcp
sudo ufw allow 15672/tcp
# Solo si usa frontend dev en la VM:
# sudo ufw allow 5173/tcp
sudo ufw status
```

En OCI, repetir reglas en la **Security List** de la subnet.

---

## 14. Frontend opcional (VM)

### A — Modo dev (puerto 5173)

```bash
sudo apt-get install -y nodejs npm   # o Node 18+ via nvm
cd ~/wallet-p2p/frontend
npm install
echo "VITE_API_BASE_URL=http://<IP_PUBLICA_VM>" > .env
npm run dev -- --host 0.0.0.0
```

### B — Build estatico

```bash
cd ~/wallet-p2p/frontend
npm install
echo "VITE_API_BASE_URL=http://<IP_PUBLICA_VM>" > .env
npm run build
ls -la dist/
```

---

## 15. Detener / reiniciar (sin borrar volumen DB)

```bash
cd ~/wallet-p2p
docker compose stop
docker compose start
```

**Evitar en demo con datos:**

```bash
# docker compose down -v   # BORRA postgres_data
```

---

## 16. Transferencia de prueba (opcional)

```bash
curl -s -X POST http://localhost/api/v1/transfer/ \
  -H "Content-Type: application/json" \
  -H "X-Idempotency-Key: $(uuidgen)" \
  -d '{"sender_id":1,"receiver_id":2,"amount":"0.010000"}' | python3 -m json.tool
```

---

## 17. Enlaces de observabilidad (misma IP publica)

| Servicio | URL |
|----------|-----|
| API Gateway | http://<IP_PUBLICA_VM> |
| Prometheus | http://<IP_PUBLICA_VM>:9090 |
| Grafana | http://<IP_PUBLICA_VM>:3000 |
| RabbitMQ Management | http://<IP_PUBLICA_VM>:15672 |
