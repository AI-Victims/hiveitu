/**
 * `@hiveitu/shared`: `contracts/openapi.json`'dan üretilen tipler ve tipli API istemcisi (ADR-0002).
 * `src/generated/` üretilir (`pnpm contract:generate`); elle düzenlenmez.
 */
export type { components, operations, paths } from "./generated/api";
export {
  createApiClient,
  type ApiClient,
  type ApiClientOptions,
  type ApiErrorResponse,
  type AuthTokens,
  type UnauthorizedReason,
} from "./client/createApiClient";
