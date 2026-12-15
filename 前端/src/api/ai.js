// AI 相关接口（都是 Java 透传给 Python 的）
import request from '../utils/request'

/**
 * 根据标题猜类目
 * @param {{title:string, description?:string, topK?:number}} data
 * @returns {Promise<{
 *   title: string,
 *   hit: {categoryId:number, name:string, path:string, score:number} | null,
 *   candidates: Array<{categoryId:number, name:string, path:string, score:number}>,
 *   matched: boolean,
 *   threshold: number
 * }>}
 */
export function recognizeCategory(data) {
  return request.post('/ai/category', data)
}

/**
 * 标记某次文案生成被采用（Step 16）
 *
 * 只在用户点「采用」时调。logId 来自流式响应的 {"logId": 123} 帧。
 * 不传文本——采纳率统计只关心「用没用」，不关心用户又改了什么。
 */
export function markDescribeAccepted(logId) {
  return request.post('/ai/describe/accepted', { logId })
}