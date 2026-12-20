// 订单接口（Step 17）
import request from '../utils/request'

/**
 * 下单
 *
 * @param {{itemId:number, idemKey:string}} data
 *   idemKey 必须由前端在「点击购买」那一刻生成一次，重试时复用同一个；
 *   每次点击都重新生成的话，幂等就失效了（会生成多笔订单）。
 * @returns {Promise<{orderId:number, orderNo:string, itemId:number, amount:number, status:string}>}
 */
export function createOrder(data) {
  return request.post('/order', data)
}