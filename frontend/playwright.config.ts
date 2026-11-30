import { defineConfig } from '@playwright/test';

// Expects the API on :8000 and the web app on :3000 (docker compose up, or the dev servers).
export default defineConfig({
  testDir: 'e2e',
  timeout: 60_000,
  use: {
    baseURL: process.env.BASE_URL ?? 'http://localhost:3000',
    viewport: { width: 1360, height: 900 },
    screenshot: 'only-on-failure',
  },
  reporter: [['list']],
});
