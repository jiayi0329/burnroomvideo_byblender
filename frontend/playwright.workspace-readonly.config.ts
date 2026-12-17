import { defineConfig } from '@playwright/test'

export default defineConfig({
  testDir: './e2e-live',
  testMatch: ['workspace-layout.spec.ts', 'model-assets-readonly.spec.ts', 'room8.spec.ts'],
  workers: 1, retries: 0, timeout: 90000, reporter: 'list',
  outputDir: '../release/out/workspace-final-readonly/browser',
  use: { baseURL: 'http://127.0.0.1:5184', channel: 'msedge', headless: true,
    viewport: { width: 1440, height: 1000 }, trace: 'retain-on-failure', screenshot: 'only-on-failure' },
  webServer: { command: 'node node_modules/vite/bin/vite.js --config vite.asset-recovery.config.ts',
    url: 'http://127.0.0.1:5184', reuseExistingServer: false },
})
