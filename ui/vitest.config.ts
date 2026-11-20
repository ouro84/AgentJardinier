import { defineConfig } from "vitest/config";

// Vitest on the pure logic only (formatting, auth store, API client):
// zero network, stubbed browser globals. No e2e harness in M3 - the
// verdict is observed on the served app (ROADMAP M3).
export default defineConfig({
  test: {
    environment: "node",
    include: ["src/**/*.test.ts"],
  },
});
