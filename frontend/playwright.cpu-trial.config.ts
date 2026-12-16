import { defineConfig } from '@playwright/test'
const port = process.env.CPU_STATIC_SCAN === '1' ? 4175 : 4174
export default defineConfig({
  testDir: './verification-tests',
  testIgnore: 'asset-flow.spec.ts',
  workers: 1,
  reporter: 'list',
  outputDir: `../data/test-reports/cpu-glb-browser-${port}`,
  use: { baseURL: `http://127.0.0.1:${port}`, channel: 'msedge', headless: true },
  webServer: {
    command: `npm.cmd run dev:cpu-trial -- --port ${port}`,
    url: `http://127.0.0.1:${port}/verification/cpu-trial.html`,
    reuseExistingServer: true,
    env: { ROOM_CPU_TRIAL_RECEIPT: process.env.ROOM_CPU_TRIAL_RECEIPT ?? '' },
  },
})
