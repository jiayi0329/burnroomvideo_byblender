import { defineConfig } from '@playwright/test'
export default defineConfig({
  testDir: './verification-tests',
  workers: 1,
  reporter: 'list',
  outputDir: '../data/test-reports/cpu-glb-browser',
  use: { baseURL: 'http://127.0.0.1:4174', channel: 'msedge', headless: true },
  webServer: {
    command: 'npm.cmd run dev:cpu-trial',
    url: 'http://127.0.0.1:4174/verification/cpu-trial.html',
    reuseExistingServer: true,
    env: { ROOM_CPU_TRIAL_RECEIPT: process.env.ROOM_CPU_TRIAL_RECEIPT ?? '' },
  },
})
