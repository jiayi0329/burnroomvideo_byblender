import { defineConfig } from '@playwright/test'
export default defineConfig({
  testDir: './verification-tests',
  testMatch: 'asset-flow.spec.ts',
  workers: 1,
  reporter: 'list',
  outputDir: '../data/test-reports/real-asset-flow',
  use: { baseURL: 'http://127.0.0.1:4177', channel: 'msedge', headless: true },
  webServer: [
    {
      command:
        'release\\out\\backend-test-env\\python.exe -B -m tools.integration.model_asset_readonly --data-root data/cpu/d1c222a5/f',
      cwd: '..',
      url: 'http://127.0.0.1:4176/api/model-assets/options',
      reuseExistingServer: false,
    },
    {
      command: 'npx.cmd vite --config vite.asset-flow.config.ts',
      url: 'http://127.0.0.1:4177/verification/asset-flow.html',
      reuseExistingServer: false,
    },
  ],
})
