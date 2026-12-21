// 聊天接口（Step 18）
//
// 这些是 REST 部分：开会话、拉历史、发消息、标已读。
// 实时推送走 WebSocket（见 utils/chatSocket.js），两者配合：
//   REST 负责「把事情记下来」，WebSocket 负责「让对方立刻看到」。
import request from '../utils/request'

/**
 * 打开（或复用）某件商品的会话。
 *
 * 同一个买家对同一件货只会有一个会话，重复调返回同一个 id（后端靠唯一键保证）。
 *
 * @param {number} itemId 商品 id
 * @returns {Promise<number>} sessionId
 */
export function openChatSession(itemId) {
  return request.post('/chat/session', { itemId })
}

/**
 * 我的会话列表。
 *
 * @returns {Promise<Array<{
 *   id:number, itemId:number, itemTitle:string, itemCover:string|null,
 *   otherUserId:number, otherNickname:string, otherAvatar:string|null,
 *   iAmBuyer:boolean, lastMsgContent:string|null, lastMsgTime:string|null, unread:number
 * }>>}
 */
export function getChatSessions() {
  return request.get('/chat/session/list')
}

/**
 * 拉历史消息。
 *
 * @param {number} sessionId 会话 id
 * @param {object} [opts]
 * @param {number} [opts.afterId] 只要 id 大于它的消息（断线重连补消息用）
 * @param {number} [opts.limit=30]
 * @returns {Promise<Array<{
 *   id:number, sessionId:number, senderId:number, content:string,
 *   mine:boolean, flagged:boolean, flagTip:string|null, read:boolean, createTime:string
 * }>>}
 */
export function getChatMessages(sessionId, { afterId, limit = 30 } = {}) {
  const params = { limit }
  if (afterId) params.afterId = afterId
  return request.get(`/chat/${sessionId}/messages`, { params })
}

/**
 * 发一条消息（REST 通道）。
 *
 * @param {number} sessionId
 * @param {string} content
 * @param {string} clientMsgId 幂等键，重试时必须复用同一个值
 */
export function sendChatMessage(sessionId, content, clientMsgId) {
  return request.post(`/chat/${sessionId}/messages`, { content, clientMsgId })
}

/** 把别人发给我的消息标为已读，清红点 */
export function markChatRead(sessionId) {
  return request.post(`/chat/${sessionId}/read`)
}

/**
 * 生成消息幂等键。
 *
 * 为什么不用时间戳：同一毫秒可能连发两条，会撞。
 * crypto.randomUUID 浏览器原生支持（Chrome 92+），不需要额外依赖。
 */
export function newClientMsgId() {
  if (typeof crypto !== 'undefined' && crypto.randomUUID) {
    return crypto.randomUUID()
  }
  // 老浏览器兜底
  return Date.now().toString(36) + '-' + Math.random().toString(36).slice(2, 12)
}
