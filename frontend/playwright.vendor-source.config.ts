import { defineConfig } from '@playwright/test'
import base from './playwright.asset-recovery.config.ts'

export default defineConfig({ ...base, testMatch: 'vendor-source-preview.spec.ts',
  outputDir: '../release/out/vendor-source-browser-preview', timeout: 90000 })
