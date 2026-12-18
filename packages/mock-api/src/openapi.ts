/**
 * `contracts/openapi.json`'u okur ve route tablosunu üretir (#44, ADR-0002).
 *
 * Mock'un uçları sözleşmeden gelir: handler'ı yazılmamış uç da tabloda vardır ve 501 döner.
 * Böylece backend'e yeni bir uç eklendiğinde mock kırılmaz.
 */
import { readFileSync } from "node:fs";
import { fileURLToPath } from "node:url";

export const DEFAULT_SPEC_PATH = fileURLToPath(new URL("../../../contracts/openapi.json", import.meta.url));

const METHODS = ["get", "post", "put", "patch", "delete"] as const;

interface SpecOperation {
  security?: unknown[];
}

export interface OpenApiSpec {
  info: { version: string };
  paths: Record<string, Partial<Record<(typeof METHODS)[number], SpecOperation>>>;
}

export interface Operation {
  method: string;
  path: string;
  /** Sözleşmede `security` yoksa uç açıktır (giriş, kayıt, health...). */
  secured: boolean;
}

export function loadSpec(path: string = DEFAULT_SPEC_PATH): OpenApiSpec {
  return JSON.parse(readFileSync(path, "utf8")) as OpenApiSpec;
}

export function listOperations(spec: OpenApiSpec): Operation[] {
  const operations: Operation[] = [];
  for (const [path, item] of Object.entries(spec.paths)) {
    for (const method of METHODS) {
      const operation = item[method];
      if (!operation) continue;
      operations.push({
        method: method.toUpperCase(),
        path,
        secured: Array.isArray(operation.security) && operation.security.length > 0,
      });
    }
  }
  return operations;
}

interface CompiledPath {
  template: string;
  regex: RegExp;
  names: string[];
  /** Şablondaki parametre sayısı: sabit yollar (`/communities/mine`) önce denenir. */
  paramCount: number;
  operations: Map<string, Operation>;
}

export type RouteMatch =
  | { kind: "found"; operation: Operation; params: Record<string, string> }
  | { kind: "method-not-allowed" }
  | { kind: "not-found" };

export class Router {
  private readonly paths: CompiledPath[];

  constructor(operations: readonly Operation[]) {
    const byTemplate = new Map<string, CompiledPath>();
    for (const operation of operations) {
      let compiled = byTemplate.get(operation.path);
      if (!compiled) {
        const names: string[] = [];
        const pattern = operation.path
          .split(/(\{[^}]+\})/)
          .map((part) => {
            const param = /^\{([^}]+)\}$/.exec(part);
            if (param) {
              names.push(param[1]!);
              return "([^/]+)";
            }
            return part.replace(/[.*+?^${}()|[\]\\]/g, "\\$&");
          })
          .join("");
        compiled = {
          template: operation.path,
          regex: new RegExp(`^${pattern}/?$`),
          names,
          paramCount: names.length,
          operations: new Map(),
        };
        byTemplate.set(operation.path, compiled);
      }
      compiled.operations.set(operation.method, operation);
    }
    this.paths = [...byTemplate.values()].sort((a, b) => a.paramCount - b.paramCount);
  }

  match(method: string, pathname: string): RouteMatch {
    let pathMatched = false;
    for (const compiled of this.paths) {
      const result = compiled.regex.exec(pathname);
      if (!result) continue;
      const operation = compiled.operations.get(method);
      if (!operation) {
        pathMatched = true;
        continue;
      }
      const params: Record<string, string> = {};
      compiled.names.forEach((name, index) => {
        params[name] = decodeURIComponent(result[index + 1]!);
      });
      return { kind: "found", operation, params };
    }
    return pathMatched ? { kind: "method-not-allowed" } : { kind: "not-found" };
  }
}
