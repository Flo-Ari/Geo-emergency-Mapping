import { defineConfig } from 'vitest/config'
export default defineConfig({
  cacheDir: '../files_for_dev/cache/vitest',
  test: {
    include: ['../files_for_dev/frontend/tests/**/*.test.ts'],
    coverage: { reportsDirectory: '../files_for_dev/artifacts/coverage' },
  },
})
