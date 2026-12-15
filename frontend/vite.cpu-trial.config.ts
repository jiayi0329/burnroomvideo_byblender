import { defineConfig } from 'vite'
import react from '@vitejs/plugin-react'
import tailwindcss from '@tailwindcss/vite'
import { fileURLToPath, URL } from 'node:url'
import { resolve } from 'node:path'
import { cpuTrialPreview } from './local/cpu-trial-preview.ts'
export default defineConfig({
  appType: 'mpa',
  plugins: [
    react(),
    tailwindcss(),
    cpuTrialPreview(process.env.ROOM_CPU_TRIAL_RECEIPT ?? '', resolve('..')),
  ],
  resolve: { alias: { '@': fileURLToPath(new URL('./src', import.meta.url)) } },
  server: { host: '127.0.0.1', port: 4174, strictPort: true, fs: { allow: [process.cwd()] } },
})
