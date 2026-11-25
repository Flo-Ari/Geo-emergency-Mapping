import { defineConfig } from '@playwright/test'
export default defineConfig({ testDir: './tests/e2e', outputDir: '../artifacts/playwright', use: { baseURL: process.env.BASE_URL || 'http://127.0.0.1:8088', viewport: { width: 1440, height: 1080 } }, reporter: 'list' })
