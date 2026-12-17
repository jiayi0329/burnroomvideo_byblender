import { defineConfig } from '@playwright/test'
export default defineConfig({
  testDir: './acceptance-tests', testMatch: 'model-asset-window.spec.ts', workers: 1, retries: 0,
  timeout: 900000, reporter: 'list', outputDir: '../release/out/model-asset-acceptance-browser',
  use: { baseURL: 'http://127.0.0.1:5183', channel: 'msedge', headless: true, viewport: { width: 1440, height: 1000 } },
  webServer: { command: 'node node_modules/vite/bin/vite.js --config vite.asset-acceptance.config.ts', url: 'http://127.0.0.1:5183', reuseExistingServer: false },
})
