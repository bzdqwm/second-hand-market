// 举报接口（Step 20）
import request from '../utils/request'

/**
 * 提交举报。
 *
 * 后端做了 3 天幂等：同一人对同一件商品，3 天内重复提交不会报错，
 * 也不会多写一条记录。所以前端不用自己判重，重复点两次体验上也是「成功」。
 *
 * @param {{itemId:number, reason:string}} data
 * @returns {Promise<void>}
 */
export function submitReport(data) {
  return request.post('/report', data)
}
