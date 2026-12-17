import { defineConfig } from '@playwright/test'
export default defineConfig({
  testDir: './acceptance-tests', testMatch: 'model-asset-recovery.spec.ts',
  retries: 0, workers: 1, timeout: 120000, reporter: 'list',
  outputDir: '../release/out/model-asset-readonly-recovery/browser',
  use: { baseURL: 'http://127.0.0.1:5184', channel: 'msedge', headless: true,
    viewport: { width: 1440, height: 1000 }, trace: 'retain-on-failure', screenshot: 'only-on-failure' },
  webServer: { command: 'node node_modules/vite/bin/vite.js --config vite.asset-recovery.config.ts',
    url: 'http://127.0.0.1:5184', reuseExistingServer: false },
})
