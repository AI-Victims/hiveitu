/**
 * `pnpm mock` giriş noktası (#44). Node 22.18+ TypeScript'i doğrudan çalıştırır (type stripping).
 *
 * Ortam: `MOCK_PORT` (varsayılan 4010), `MOCK_HOST` (varsayılan 0.0.0.0).
 */
import { networkInterfaces } from "node:os";

import { DEMO_PASSWORD, DEMO_USERS } from "./seed/users.ts";
import { startMockServer } from "./server.ts";

function lanAddresses(): string[] {
  return Object.values(networkInterfaces())
    .flat()
    .filter((info) => info && info.family === "IPv4" && !info.internal)
    .map((info) => info!.address);
}

const port = Number(process.env.MOCK_PORT ?? 4010);
const host = process.env.MOCK_HOST ?? "0.0.0.0";
const server = await startMockServer({ port, host });

const lines = [
  `HiveITU mock API: ${server.url}  (sözleşme: contracts/openapi.json)`,
  ...lanAddresses().map((ip) => `  Telefon (Expo Go): EXPO_PUBLIC_API_URL=http://${ip}:${server.port}`),
  `Demo hesaplar (şifre: ${DEMO_PASSWORD}):`,
  ...Object.entries(DEMO_USERS).map(([role, user]) => `  ${role.padEnd(9)} ${user.email}`),
  "Handler'ı olmayan uçlar 501 NOT_MOCKED döner. Sıfırla: POST /__mock/reset",
];
console.log(lines.join("\n"));

for (const signal of ["SIGINT", "SIGTERM"] as const) {
  process.once(signal, () => {
    void server.close().then(() => process.exit(0));
  });
}
