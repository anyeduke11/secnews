import { defineConfig } from 'vitest/config'

/** 仅运行 design-demo 纯 Node 守卫测试，不触碰 src 全局覆盖率基线。 */
export default defineConfig({
  test: {
    globals: true,
    environment: 'node',
    include: ['design-demo/tests/**/*.test.ts'],
    reporters: ['default'],
  },
})
