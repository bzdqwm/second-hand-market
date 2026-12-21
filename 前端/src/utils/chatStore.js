// 聊天的全局状态 + 实时订阅
//
// 为什么需要全局状态：
//   右侧悬浮菜单在任何页面都显示，它上面的「消息」红点必须知道总未读数，
//   而总未读数来自 WebSocket 实时推送——不能指望某个页面组件去维护。
//
// 为什么不用 Pinia：
//   这里只需要一个跨组件共享的响应式对象，reactive 单例就够，
//   省掉 store 的样板代码，和 utils/chatSocket.js 的风格也一致。
import { reactive } from 'vue'
import { ElNotification } from 'element-plus'
import { getChatSessions } from '../api/chat'
import chatSocket, { WS_EVENT } from './chatSocket'
import { getToken } from './token'

const state = reactive({
  /** 所有会话的未读总数，右侧菜单红点用它 */
  unreadTotal: 0,
  /** 会话列表，聊天 Tab 和我自己的展示都用这份 */
  sessions: []
})

export const chatState = state

let offMessage = null
let offReconnect = null
let started = false

/**
 * 从服务端重算未读总数。
 *
 * 为什么要「重算」而不是本地加减：本地加减一旦算错（比如某条消息被标已读、
 * 或者用户在另一台设备上读过），红点就永远偏了，而且没法自愈。
 * 以服务端为准，本地只做「收到新消息时临时 +1」。
 */
export async function refreshUnread() {
  if (!getToken()) {
    state.unreadTotal = 0
    state.sessions = []
    return
  }
  try {
    const list = await getChatSessions()
    state.sessions = list || []
    state.unreadTotal = state.sessions.reduce((sum, s) => sum + (s.unread || 0), 0)
  } catch (e) {
    // 拉失败就保持原值，不要把红点清零——否则用户会以为没消息
  }
}

/** 从列表里找出这条会话的对端昵称，找不到就退回「新消息」 */
function otherName(sessionId) {
  const s = state.sessions.find((x) => x.id === sessionId)
  return s?.otherNickname || '新消息'
}

/**
 * 启动实时订阅。
 *
 * 幂等：重复调用不会重复订阅（App 里路由变化会反复触发）。
 * 必须在登录后才调，未登录时 getToken() 为空，chatSocket.connect() 自己会跳过。
 */
export function startChatRealtime() {
  if (!getToken() || started) return
  started = true
  chatSocket.connect()
  // 连上的同时拉一次未读数：刚登录/刚刷新页面时红点要靠这一下才对
  refreshUnread()

  offMessage = chatSocket.on(WS_EVENT.CHAT_MESSAGE, (payload) => {
    const msg = payload.data
    if (!msg) return

    // 红点 +1：服务端推来的都是「别人发给我的」，直接加
    state.unreadTotal += 1

    // 同步更新列表里对应的那条会话，并把它的摘要换成新消息。
    //
    // 三件事都必须在本地做，不能等刷新：
    //   ① 摘要要变成最新那条（否则列表上还是旧内容）
    //   ② 未读数要 +1（否则点进去之前看不出有未读）
    //   ③ 位置要挪到最上面（列表本来就是按最近聊过排序的）
    //
    // 为什么用 splice + unshift 而不是改完再 sort：数组是响应式的，
    // sort 是原地重排，Vue 能侦测到，但每次收到消息都全量排序没必要——
    // 新消息对应的会话必然是最新的，直接挪到 0 位就够了。
    const idx = state.sessions.findIndex((s) => s.id === msg.sessionId)
    if (idx >= 0) {
      const [target] = state.sessions.splice(idx, 1)
      target.lastMsgContent = msg.content
      target.lastMsgTime = msg.createTime
      target.unread = (target.unread || 0) + 1
      state.sessions.unshift(target)
    } else {
      // 列表里没有这条会话：说明是第一句话（之前没聊过），本地拼不出来，
      // 只能去服务端拉一次全量。这种情况一条会话只发生一次，代价可接受。
      refreshUnread()
    }

    // 页面不在聊天 Tab 上时弹一条轻提示。
    // 为什么不总是弹：用户正停在聊天页里，通知是噪音。
    const onChatTab =
      location.pathname === '/my' && new URLSearchParams(location.search).get('tab') === 'chat'
    if (!onChatTab) {
      ElNotification({
        title: otherName(msg.sessionId),
        message: msg.content,
        type: 'info',
        duration: 3500,
        position: 'bottom-right'
      })
    }
  })

  // 断线重连后重算一次：断线期间的消息推送是收不到的，只能靠服务端补
  offReconnect = chatSocket.onReconnect(() => {
    refreshUnread()
  })
}

/** 退出登录 / 换账号时停掉，避免把上一个账号的消息推到新账号头上 */
export function stopChatRealtime() {
  if (offMessage) {
    offMessage()
    offMessage = null
  }
  if (offReconnect) {
    offReconnect()
    offReconnect = null
  }
  chatSocket.close()
  started = false
  state.unreadTotal = 0
  state.sessions = []
}
