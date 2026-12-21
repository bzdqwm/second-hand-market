import { defineConfig } from 'vite'
import vue from '@vitejs/plugin-vue'

// Vite 配置
// 关键点：proxy —— 前端跑在 5173，Java 跑在 8082（8081 让给 exp3 的 Tomcat）
// 浏览器请求 /api/xxx 时，Vite 把它转发到 8082，这样就没有跨域问题
export default defineConfig({
  plugins: [vue()],
  server: {
    port: 5173,
    // 编辑器保存文件时会先写临时文件再改名，Vite 的文件监听会撞上被锁的
    // 临时文件，抛 EBUSY 直接把整个 dev server 干掉。下面把这些排除掉。
    watch: {
      ignored: [
        '**/*.tmp',
        '**/*.tmpdir/**',
        '**/.~*',
        '**/.*.js.*.tmpdir/**'
      ]
    },
    proxy: {
      '/api': {
        target: 'http://localhost:8082',
        changeOrigin: true
      },
      // WebSocket 也要代理，否则前端连 ws://localhost:5173/ws/chat 会 404。
      // ws: true 是必须的——Vite 收到握手请求后要把它转发成 WebSocket 升级，
      // 不加这个参数只会当成普通 HTTP 请求转过去，后端直接拒绝。
      '/ws': {
        target: 'ws://localhost:8082',
        ws: true
      }
    }
  }
})