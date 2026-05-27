import http from "k6/http";
import { check, sleep } from "k6";
import { Rate } from "k6/metrics";
import { uuidv4 } from "https://jslib.k6.io/k6-utils/1.4.0/index.js";

// Para k6, estas respuestas son esperadas/controladas.
// 200 = transferencia aprobada
// 409 = bloqueo/idempotencia/concurrencia controlada
// 422 = saldo insuficiente controlado
http.setResponseCallback(http.expectedStatuses(200, 409, 422));

const PROFILE = __ENV.TEST_PROFILE || "reduced";
const BASE_URL = __ENV.BASE_URL || "http://localhost";

export const server_errors = new Rate("server_errors");

const profiles = {
  reduced: {
    scenarios: {
      reduced_test: {
        executor: "shared-iterations",
        vus: 10,
        iterations: 50,
        maxDuration: "1m",
      },
    },
    thresholds: {
      server_errors: ["rate<0.01"],
    },
  },

  medium: {
    scenarios: {
      medium_test: {
        executor: "shared-iterations",
        vus: 50,
        iterations: 1000,
        maxDuration: "5m",
      },
    },
    thresholds: {
      server_errors: ["rate<0.01"],
    },
  },

  final: {
    scenarios: {
      final_test: {
        executor: "ramping-vus",
        stages: [
          { duration: "30s", target: 100 },
          { duration: "90s", target: 300 },
          { duration: "30s", target: 0 },
        ],
        gracefulRampDown: "30s",
      },
    },
    thresholds: {
      server_errors: ["rate<0.01"],
      http_req_duration: ["p(95)<5000"],
    },
  },
};

if (!profiles[PROFILE]) {
  throw new Error(
    `TEST_PROFILE inválido: ${PROFILE}. Usa reduced, medium o final.`
  );
}

export const options = profiles[PROFILE];

console.log(`[Wallet-P2P k6] Perfil activo: ${PROFILE}`);
console.log(`[Wallet-P2P k6] Base URL: ${BASE_URL}`);

function buildTransferPayload() {
  const pairs = [
    { sender_id: 1, receiver_id: 2 },
    { sender_id: 2, receiver_id: 3 },
    { sender_id: 3, receiver_id: 1 },
  ];

  const pair = pairs[(__VU + __ITER) % pairs.length];

  return JSON.stringify({
    sender_id: pair.sender_id,
    receiver_id: pair.receiver_id,
    amount: "0.010000",
  });
}

export default function () {
  const payload = buildTransferPayload();

  const params = {
    headers: {
      "Content-Type": "application/json",
      "X-Idempotency-Key": uuidv4(),
    },
    timeout: "10s",
  };

  const response = http.post(`${BASE_URL}/api/v1/transfer/`, payload, params);

  const isServerError = [500, 502, 503, 504].includes(response.status);
  server_errors.add(isServerError);

  check(response, {
    "status controlado 200, 409 o 422": (r) =>
      r.status === 200 || r.status === 409 || r.status === 422,

    "no hay error de servidor 5xx": (r) =>
      r.status !== 500 &&
      r.status !== 502 &&
      r.status !== 503 &&
      r.status !== 504,
  });

  sleep(0.1);
}