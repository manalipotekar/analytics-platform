import { expect, test, vi } from "vitest";
import { apiFetch } from "./api";

test("parallel 401s trigger only one token refresh", async () => {
  let refreshed = false;
  let refreshCalls = 0;
  vi.stubGlobal("fetch", async (url: string) => {
    if (url === "/api/auth/refresh/") {
      refreshCalls++;
      refreshed = true;
      return Response.json({ access: "new" });
    }
    return refreshed ? Response.json({}) : new Response(null, { status: 401 });
  });
  await Promise.all([apiFetch("/a"), apiFetch("/b")]);
  expect(refreshCalls).toBe(1);
});
