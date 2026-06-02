/**
 * Cliente HTTP para el API Gateway (NGINX).
 * En desarrollo (npm run dev) usa rutas relativas y el proxy de Vite si VITE_API_BASE_URL esta vacio.
 */

function getBaseUrl() {
  const configured = import.meta.env.VITE_API_BASE_URL;
  if (configured === undefined || configured === null) {
    return '';
  }
  const trimmed = String(configured).trim();
  if (trimmed === '') {
    return '';
  }
  return trimmed.replace(/\/$/, '');
}

export function apiUrl(path) {
  const base = getBaseUrl();
  const normalizedPath = path.startsWith('/') ? path : `/${path}`;
  return base ? `${base}${normalizedPath}` : normalizedPath;
}

async function parseResponse(response) {
  const text = await response.text();
  let data = null;
  if (text) {
    try {
      data = JSON.parse(text);
    } catch {
      data = { raw: text };
    }
  }
  return { ok: response.ok, status: response.status, data };
}

export async function fetchHealth() {
  const response = await fetch(apiUrl('/health'));
  return parseResponse(response);
}

export async function fetchBalance(accountId) {
  const response = await fetch(apiUrl(`/api/v1/users/balance/${accountId}`));
  return parseResponse(response);
}

export async function postTransfer({ senderId, receiverId, amount, idempotencyKey }) {
  const response = await fetch(apiUrl('/api/v1/transfer/'), {
    method: 'POST',
    headers: {
      'Content-Type': 'application/json',
      'X-Idempotency-Key': idempotencyKey,
    },
    body: JSON.stringify({
      sender_id: Number(senderId),
      receiver_id: Number(receiverId),
      amount: String(amount),
    }),
  });
  return parseResponse(response);
}
