// 流式 POST 工具（Step 16 首次引入，Step 19 找货直接复用）
//
// 为什么不用 EventSource：
//   EventSource 只支持 GET，带不了请求体，也加不上 Authorization 头。
//   但我们的流式接口全是 POST（要传标题、描述），所以只能用 fetch + ReadableStream 手解析。
//
// 解析规则按 SSE 规范的最小实现：
//   - 事件之间用空行分隔（兼容 \n 和 \r\n）
//   - 一个事件里可能有多行 data:，按规范要用 \n 拼起来（我们的后端只发一行，但别写死）
//   - data 是 JSON：{delta} 文本增量 / {logId} 调用编号 / {error} 错误 / [DONE] 结束标记

import { getToken } from './token'

/** 事件分隔符：空行（允许 \r\n） */
const EVENT_SEP = /\r?\n\r?\n/

/**
 * 发起一个流式 POST 请求并逐帧回调。
 *
 * @param {string} url        以 /api 开头的相对路径
 * @param {object} body       请求体，会被 JSON.stringify
 * @param {object} handlers
 * @param {(text: string) => void}  handlers.onDelta  收到一块文本
 * @param {(logId: number) => void} handlers.onLogId  收到本次调用的 log 主键（采纳回写要用）
 * @param {(msg: string) => void}   handlers.onError  出错
 * @param {() => void}              handlers.onDone   收到 [DONE]，正常结束
 * @param {(obj: object) => void}   handlers.onFrame  收到任意一帧（解析后的对象），
 *                                                     Step 19 找货用它拿 stage/step/items
 * @param {AbortSignal}             handlers.signal   用于取消（用户关页面 / 重新点按钮）
 */
export async function streamPost(url, body, handlers = {}) {
  const { onDelta, onLogId, onError, onDone, onFrame, signal } = handlers

  let resp
  try {
    const token = getToken()
    resp = await fetch(url, {
      method: 'POST',
      headers: {
        'Content-Type': 'application/json',
        Accept: 'text/event-stream',
        ...(token ? { Authorization: 'Bearer ' + token } : {})
      },
      body: JSON.stringify(body),
      signal
    })
  } catch (e) {
    // 主动取消不算错误
    if (e.name === 'AbortError') return
    onError?.(e.message || '网络异常')
    return
  }

  if (!resp.ok) {
    // 后端在流开始前就拒了（503 没配 key / 401 未登录），此时没有事件流可读
    if (resp.status === 401) {
      onError?.('登录已过期，请重新登录')
    } else if (resp.status === 503) {
      onError?.('AI 暂不可用，请稍后重试')
    } else {
      onError?.(`请求失败（${resp.status}）`)
    }
    return
  }

  if (!resp.body) {
    onError?.('当前浏览器不支持流式响应')
    return
  }

  const reader = resp.body.getReader()
  const decoder = new TextDecoder('utf-8')
  let buf = ''
  let finished = false

  const dispatch = (rawEvent) => {
    const payload = rawEvent
      .split(/\r?\n/)
      .filter((line) => line.startsWith('data:'))
      .map((line) => line.slice(5).trimStart())
      .join('\n')

    if (!payload) return
    if (payload === '[DONE]') {
      finished = true
      onDone?.()
      return
    }

    let obj
    try {
      obj = JSON.parse(payload)
    } catch {
      return // 不认识就丢，不要让一帧坏数据打断整段
    }

    if (obj.error) {
      finished = true
      onError?.(obj.error)
      return
    }

    // 通用回调先走：找货的 stage/step/items 都靠它。
    // 放在具体分支前面，是因为一帧里可能既有 stage 又有别的东西
    onFrame?.(obj)

    if (obj.logId != null) {
      onLogId?.(obj.logId)
    } else if (obj.delta) {
      onDelta?.(obj.delta)
    }
  }

  try {
    for (;;) {
      const { done, value } = await reader.read()
      if (done) break

      buf += decoder.decode(value, { stream: true })

      let match
      while ((match = EVENT_SEP.exec(buf)) !== null) {
        const rawEvent = buf.slice(0, match.index)
        buf = buf.slice(match.index + match[0].length)
        dispatch(rawEvent)
      }
    }

    // 流结束时缓冲区可能还剩最后一帧（后端没补空行），别丢
    if (buf.trim()) {
      dispatch(buf)
    }

    if (!finished) {
      onError?.('生成意外中断，请重试')
    }
  } catch (e) {
    if (e.name === 'AbortError') return
    // 已经收到 [DONE] 说明业务上正常结束了，连接被对端关闭引发的异常不算错误。
    // 浏览器里 read() 收尾会返回 {done:true}，但 Node 的 fetch（undici）在服务端
    // 关闭连接时会抛 "terminated" —— 这里兜住，避免误报「生成中断」。
    if (finished) return
    onError?.(e.message || '流式读取失败')
  }
}