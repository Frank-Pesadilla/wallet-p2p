import { useState } from 'react';
import { apiUrl, fetchBalance, fetchHealth, postTransfer } from './api.js';

const ARCHITECTURE = [
  { id: 'frontend', name: 'Frontend', role: 'Dashboard React + Vite', layer: 'ui' },
  { id: 'nginx', name: 'NGINX API Gateway', role: 'Puerto 80', layer: 'gateway' },
  { id: 'fin1', name: 'financial-service-1', role: 'Transferencias P2P', layer: 'service' },
  { id: 'fin2', name: 'financial-service-2', role: 'Replica HA', layer: 'service' },
  { id: 'user', name: 'user-service', role: 'Consulta de saldo', layer: 'service' },
  { id: 'audit', name: 'audit-service', role: 'Auditoria RabbitMQ', layer: 'service' },
  { id: 'pg', name: 'PostgreSQL', role: 'wallet-postgres', layer: 'data' },
  { id: 'redis', name: 'Redis', role: 'Idempotencia y cache', layer: 'data' },
  { id: 'rabbit', name: 'RabbitMQ', role: 'Eventos audit', layer: 'data' },
  { id: 'prom', name: 'Prometheus', role: 'Metricas :9090', layer: 'obs' },
  { id: 'graf', name: 'Grafana', role: 'Dashboards :3000', layer: 'obs' },
];

const QUICK_LINKS = [
  { label: 'API Gateway', href: 'http://localhost' },
  { label: 'Prometheus', href: 'http://localhost:9090' },
  { label: 'Grafana', href: 'http://localhost:3000' },
  { label: 'RabbitMQ Management', href: 'http://localhost:15672' },
  { label: 'GitHub repo', href: 'https://github.com/Frank-Pesadilla/wallet-p2p' },
];

function formatJson(value) {
  if (value === null || value === undefined) return '';
  return JSON.stringify(value, null, 2);
}

function newIdempotencyKey() {
  if (typeof crypto !== 'undefined' && crypto.randomUUID) {
    return crypto.randomUUID();
  }
  return `key-${Date.now()}`;
}

function statusClass(kind) {
  if (kind === 'ok') return 'status-ok';
  if (kind === 'conflict') return 'status-conflict';
  return 'status-error';
}

export default function App() {
  const [health, setHealth] = useState(null);
  const [healthError, setHealthError] = useState('');
  const [healthLoading, setHealthLoading] = useState(false);

  const [accountId, setAccountId] = useState('1');
  const [balance, setBalance] = useState(null);
  const [balanceError, setBalanceError] = useState('');
  const [balanceLoading, setBalanceLoading] = useState(false);

  const [senderId, setSenderId] = useState('1');
  const [receiverId, setReceiverId] = useState('2');
  const [amount, setAmount] = useState('0.010000');
  const [idempotencyKey, setIdempotencyKey] = useState(() => newIdempotencyKey());
  const [transferResult, setTransferResult] = useState(null);
  const [transferError, setTransferError] = useState('');
  const [transferKind, setTransferKind] = useState('');
  const [transferLoading, setTransferLoading] = useState(false);

  const apiBaseDisplay = import.meta.env.VITE_API_BASE_URL?.trim() || '(proxy Vite / rutas relativas)';

  async function handleCheckHealth() {
    setHealthLoading(true);
    setHealthError('');
    setHealth(null);
    try {
      const result = await fetchHealth();
      if (result.ok && result.data) {
        setHealth(result.data);
      } else {
        setHealthError(
          result.data?.detail
            ? formatJson(result.data)
            : `HTTP ${result.status}: ${formatJson(result.data)}`,
        );
      }
    } catch (err) {
      setHealthError(
        `No se pudo conectar al API Gateway (${apiUrl('/health')}). Verifique Docker Compose y NGINX en puerto 80. Detalle: ${err.message}`,
      );
    } finally {
      setHealthLoading(false);
    }
  }

  async function handleCheckBalance() {
    const id = accountId.trim();
    if (!id || Number.isNaN(Number(id)) || Number(id) <= 0) {
      setBalanceError('Ingrese un ID de cuenta valido (entero mayor que 0).');
      setBalance(null);
      return;
    }
    setBalanceLoading(true);
    setBalanceError('');
    setBalance(null);
    try {
      const result = await fetchBalance(id);
      if (result.ok && result.data) {
        setBalance(result.data);
      } else {
        setBalanceError(
          result.data?.detail
            ? String(result.data.detail)
            : `HTTP ${result.status}: ${formatJson(result.data)}`,
        );
      }
    } catch (err) {
      setBalanceError(
        `Error de conexion al consultar saldo. Verifique el stack. Detalle: ${err.message}`,
      );
    } finally {
      setBalanceLoading(false);
    }
  }

  async function handleTransfer() {
    const key = idempotencyKey.trim();
    if (!key) {
      setTransferError('El header X-Idempotency-Key es obligatorio.');
      setTransferKind('error');
      return;
    }
    setTransferLoading(true);
    setTransferError('');
    setTransferResult(null);
    setTransferKind('');
    try {
      const result = await postTransfer({
        senderId: senderId.trim(),
        receiverId: receiverId.trim(),
        amount: amount.trim(),
        idempotencyKey: key,
      });
      setTransferResult({ status: result.status, body: result.data });
      if (result.ok) {
        setTransferKind('ok');
      } else if (result.status === 409) {
        setTransferKind('conflict');
        setTransferError(
          'Conflicto controlado (HTTP 409): concurrencia o solicitud duplicada. Puede reintentar con otra X-Idempotency-Key.',
        );
      } else {
        setTransferKind('error');
        setTransferError(
          result.data?.detail
            ? String(result.data.detail)
            : `La transferencia fallo con HTTP ${result.status}.`,
        );
      }
    } catch (err) {
      setTransferKind('error');
      setTransferError(`Error de conexion: ${err.message}`);
    } finally {
      setTransferLoading(false);
    }
  }

  return (
    <div className="app">
      <header className="header">
        <div>
          <h1>Wallet-P2P</h1>
          <p className="subtitle">Billetera digital distribuida basada en microservicios</p>
        </div>
        <span className="env-badge">Local / Docker Compose</span>
      </header>

      <p className="api-hint">
        API base: <code>{apiBaseDisplay}</code>
      </p>

      <div className="grid">
        <section className="card">
          <h2>Estado del sistema</h2>
          <p className="hint">GET {apiUrl('/health')}</p>
          <button type="button" onClick={handleCheckHealth} disabled={healthLoading}>
            {healthLoading ? 'Verificando...' : 'Verificar estado'}
          </button>
          {health && (
            <div className={`result ${statusClass('ok')}`}>
              <dl className="kv">
                <dt>status</dt>
                <dd>{health.status}</dd>
                <dt>service</dt>
                <dd>{health.service}</dd>
                <dt>db</dt>
                <dd>{health.db}</dd>
                <dt>transfer_handler</dt>
                <dd>{health.transfer_handler}</dd>
              </dl>
            </div>
          )}
          {healthError && <pre className={`result ${statusClass('error')}`}>{healthError}</pre>}
        </section>

        <section className="card">
          <h2>Consulta de saldo</h2>
          <p className="hint">GET {apiUrl('/api/v1/users/balance/{id}')}</p>
          <label className="field">
            <span>ID de cuenta</span>
            <input
              type="number"
              min="1"
              value={accountId}
              onChange={(e) => setAccountId(e.target.value)}
            />
          </label>
          <button type="button" onClick={handleCheckBalance} disabled={balanceLoading}>
            {balanceLoading ? 'Consultando...' : 'Consultar saldo'}
          </button>
          {balance && (
            <div className={`result ${statusClass('ok')}`}>
              <dl className="kv">
                <dt>account_id</dt>
                <dd>{balance.account_id}</dd>
                <dt>balance</dt>
                <dd>{balance.balance}</dd>
                <dt>cached</dt>
                <dd>{String(balance.cached)}</dd>
              </dl>
            </div>
          )}
          {balanceError && <pre className={`result ${statusClass('error')}`}>{balanceError}</pre>}
        </section>

        <section className="card card-wide">
          <h2>Transferencia P2P</h2>
          <p className="hint">
            POST {apiUrl('/api/v1/transfer/')} — header <code>X-Idempotency-Key</code>
          </p>
          <div className="form-row">
            <label className="field">
              <span>Cuenta origen (sender_id)</span>
              <input
                type="number"
                min="1"
                value={senderId}
                onChange={(e) => setSenderId(e.target.value)}
              />
            </label>
            <label className="field">
              <span>Cuenta destino (receiver_id)</span>
              <input
                type="number"
                min="1"
                value={receiverId}
                onChange={(e) => setReceiverId(e.target.value)}
              />
            </label>
            <label className="field">
              <span>Monto (amount)</span>
              <input
                type="text"
                value={amount}
                onChange={(e) => setAmount(e.target.value)}
                placeholder="0.010000"
              />
            </label>
          </div>
          <label className="field">
            <span>X-Idempotency-Key</span>
            <div className="inline-actions">
              <input
                type="text"
                value={idempotencyKey}
                onChange={(e) => setIdempotencyKey(e.target.value)}
              />
              <button
                type="button"
                className="btn-secondary"
                onClick={() => setIdempotencyKey(newIdempotencyKey())}
              >
                Generar UUID
              </button>
            </div>
          </label>
          <button type="button" onClick={handleTransfer} disabled={transferLoading}>
            {transferLoading ? 'Procesando...' : 'Realizar transferencia'}
          </button>
          {transferError && (
            <pre className={`result ${statusClass(transferKind === 'conflict' ? 'conflict' : 'error')}`}>
              {transferError}
            </pre>
          )}
          {transferResult && (
            <div className={`result ${statusClass(transferKind)}`}>
              <p className="result-title">Respuesta HTTP {transferResult.status}</p>
              <pre>{formatJson(transferResult.body)}</pre>
            </div>
          )}
        </section>

        <section className="card card-wide">
          <h2>Arquitectura del sistema</h2>
          <div className="arch-grid">
            {ARCHITECTURE.map((item) => (
              <article key={item.id} className={`arch-card arch-${item.layer}`}>
                <h3>{item.name}</h3>
                <p>{item.role}</p>
              </article>
            ))}
          </div>
        </section>

        <section className="card card-wide">
          <h2>Enlaces rapidos</h2>
          <div className="links">
            {QUICK_LINKS.map((link) => (
              <a key={link.href} href={link.href} target="_blank" rel="noreferrer">
                {link.label}
              </a>
            ))}
          </div>
        </section>
      </div>

      <footer className="footer">
        Fase 2 — Frontend de demostracion. Consume solo endpoints expuestos por NGINX.
      </footer>
    </div>
  );
}
