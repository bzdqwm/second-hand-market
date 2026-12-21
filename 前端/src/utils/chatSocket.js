// 聊天 WebSocket 连接管理（全局单例）
//
// 为什么做成单例而不是每个组件自己 new 一个：
//   ① 用户可能同时开着详情页的聊天抽屉和「我的」页的聊天 Tab，
//      两个组件各连一条会在服务端占两条连接，推送时还要去重
//   ② 顶栏要显示未读红点，它需要一个常驻连接，不能依赖某个页面活着
//
// 断线重连是这里最重要的一段：
//   WebSocket 断开是常态（切后台、休眠、网络抖动、后端重启），
//   断了之后必须自己重连，并且重连成功后要通知页面「你漏了几条消息」——
//   漏掉的那几条靠 REST 的 afterId 补，不是靠推送重放。
import { getToken } from './token'

/** 服务端推来的事件类型 */
export const WS_EVENT = {
  /** 收到别人发来的消息 */
  CHAT_MESSAGE: 'CHAT_MESSAGE',
  /** 自己发的消息，服务端确认已存好 */
  SENT: 'SENT',
  /** 服务端报错 */
  ERROR: 'ERROR'
}

class ChatSocket {
  constructor() {
    this.ws = null
    /** 连接状态：idle / connecting / open / closed */
    this.state = 'idle'
    /** type → Set<handler> */
    this.handlers = new Map()
    /** 重连成功后要执行的回调（页面用它补消息） */
    this.reconnectHandlers = new Set()
    this.retryCount = 0
    this.retryTimer = null
    /** 主动关闭时不重连 */
    this.manualClose = false
  }

  // ---------- 连接 ----------

  /** 建立连接。已连上或正在连就什么都不做（幂等） */
  connect() {
    const token = getToken()
    if (!token) {
      return
    }
    if (this.state === 'connecting' || this.state === 'open') {
      return
    }
    this.manualClose = false

    // 走当前页面的 host，开发时由 Vite 的 /ws 代理转给 8082。
    // 这样不用在代码里写死后端地址，部署到哪都能用。
    const proto = location.protocol === 'https:' ? 'wss:' : 'ws:'
    const url = `${proto}//${location.host}/ws/chat?token=${encodeURIComponent(token)}`

    this.state = 'connecting'
    try {
      this.ws = new WebSocket(url)
    } catch (e) {
      this.scheduleRetry()
      return
    }

    this.ws.onopen = () => {
      const wasReconnect = this.retryCount > 0
      this.state = 'open'
      this.retryCount = 0
      // 重连成功：通知页面补消息。首次连上不通知（页面自己会拉首屏）
      if (wasReconnect) {
        this.reconnectHandlers.forEach((fn) => {
          try {
            fn()
          } catch (e) {
            /* 某个页面回调出错不能影响别的页面 */
          }
        })
      }
    }

    this.ws.onmessage = (e) => {
      let payload
      try {
        payload = JSON.parse(e.data)
      } catch (err) {
        return
      }
      this.emit(payload.type, payload)
    }

    this.ws.onclose = () => {
      this.state = 'closed'
      this.ws = null
      if (!this.manualClose) {
        this.scheduleRetry()
      }
    }

    this.ws.onerror = () => {
      // onerror 之后一定会 onclose，重连逻辑放在 onclose 里，这里不做别的
    }
  }

  /** 指数退避：2s → 4s → 8s，最多 30s 一次。后端重启时不会把服务打爆 */
  scheduleRetry() {
    if (this.retryTimer) return
    this.retryCount += 1
    const delay = Math.min(2000 * Math.pow(2, this.retryCount - 1), 30000)
    this.retryTimer = setTimeout(() => {
      this.retryTimer = null
      this.connect()
    }, delay)
  }

  /** 主动断开（退出登录时调），不会触发重连 */
  close() {
    this.manualClose = true
    if (this.retryTimer) {
      clearTimeout(this.retryTimer)
      this.retryTimer = null
    }
    if (this.ws) {
      this.ws.close()
      this.ws = null
    }
    this.state = 'idle'
    this.retryCount = 0
  }

  // ---------- 发送 ----------

  /**
   * 发一条消息。
   *
   * @returns {boolean} true = 已经通过 WebSocket 发出去了；
   *                    false = 连接不通，调用方应该退回 REST 接口发
   */
  send({ sessionId, content, clientMsgId }) {
    if (this.state !== 'open' || !this.ws) {
      return false
    }
    try {
      this.ws.send(JSON.stringify({ sessionId, content, clientMsgId }))
      return true
    } catch (e) {
      return false
    }
  }

  // ---------- 事件订阅 ----------

  on(type, handler) {
    if (!this.handlers.has(type)) {
      this.handlers.set(type, new Set())
    }
    this.handlers.get(type).add(handler)
    // 返回取消订阅函数，组件卸载时调用，比手动 off 不容易漏
    return () => this.off(type, handler)
  }

  off(type, handler) {
    this.handlers.get(type)?.delete(handler)
  }

  /** 注册「重连成功」回调，用于补消息 */
  onReconnect(handler) {
    this.reconnectHandlers.add(handler)
    return () => this.reconnectHandlers.delete(handler)
  }

  emit(type, payload) {
    const set = this.handlers.get(type)
    if (!set) return
    set.forEach((fn) => {
      try {
        fn(payload)
      } catch (e) {
        console.error('[chatSocket] 处理事件出错', type, e)
      }
    })
  }
}

/** 全局唯一实例 */
const chatSocket = new ChatSocket()

export default chatSocket
