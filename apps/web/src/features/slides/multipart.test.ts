/* @vitest-environment node */
import { type components, createApiClient } from "@hiveitu/shared";
import { describe, expect, it } from "vitest";

import { multipart } from "./multipart";

const json = (status: number, body: unknown) =>
  new Response(JSON.stringify(body), { status, headers: { "Content-Type": "application/json" } });

describe("multipart upload through the shared client", () => {
  it("lets the browser write the boundary and replays the form after a token refresh", async () => {
    const seen: Request[] = [];
    let access = "old";
    const client = createApiClient({
      baseUrl: "http://api.test",
      getAccessToken: () => access,
      getRefreshToken: () => "refresh",
      setTokens: (tokens) => {
        access = tokens.accessToken;
      },
      clearTokens: () => {},
      onUnauthorized: () => {},
      fetch: async (request) => {
        if (request.url.endsWith("/api/v1/auth/refresh")) {
          return json(200, { access_token: "new", refresh_token: "r2", token_type: "bearer" });
        }
        seen.push(request);
        return seen.length === 1
          ? json(401, { error: { code: "TOKEN_EXPIRED", message: "x" } })
          : json(201, { id: 6 });
      },
    });

    const file = new File(["%PDF-1.4 test"], "slayt.pdf", { type: "application/pdf" });
    const result = await client.POST("/api/v1/slides/courses/{course_id}/documents", {
      params: { path: { course_id: 42 } },
      body: multipart<components["schemas"]["Body_slides_add_course_document"]>({ title: "Hafta 1", share_consent: "true", file }),
    });

    expect(result.response.status).toBe(201);
    expect(seen).toHaveLength(2);
    for (const request of seen) {
      expect(request.headers.get("Content-Type")).toMatch(/^multipart\/form-data; boundary=/);
    }
    const replayed = seen[1] as Request;
    expect(replayed.headers.get("Authorization")).toBe("Bearer new");
    const form = await replayed.formData();
    expect(form.get("title")).toBe("Hafta 1");
    expect(form.get("share_consent")).toBe("true");
    const sentFile = form.get("file") as File;
    expect(sentFile.name).toBe("slayt.pdf");
    expect(await sentFile.text()).toBe("%PDF-1.4 test");
  });
});
