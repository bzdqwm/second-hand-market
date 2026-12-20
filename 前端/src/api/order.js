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

/** 我买到的 */
export function getBoughtOrders(params) {
  return request.get('/order/bought', { params })
}

/** 我卖出的 */
export function getSoldOrders(params) {
  return request.get('/order/sold', { params })
}

/** 订单详情 */
export function getOrderDetail(id) {
  return request.get(`/order/${id}`)
}

/** 模拟付款（只有买家能调） */
export function payOrder(id) {
  return request.post(`/order/${id}/pay`)
}

/** 发货（只有卖家能调） */
export function shipOrder(id) {
  return request.post(`/order/${id}/ship`)
}

/** 确认收货（只有买家能调） */
export function confirmOrder(id) {
  return request.post(`/order/${id}/confirm`)
}

/** 取消订单（买卖双方都能调） */
export function cancelOrder(id) {
  return request.post(`/order/${id}/cancel`)
}

/** 订单状态 -> 中文。和后端 OrderStatus.label() 保持一致 */
export const ORDER_STATUS_TEXT = {
  UNPAID: '待付款',
  PAID: '待发货',
  SHIPPED: '已发货',
  COMPLETED: '已完成',
  CANCELLED: '已取消'
}

/** 订单状态 -> el-tag 的 type */
export const ORDER_STATUS_TYPE = {
  UNPAID: 'warning',
  PAID: 'primary',
  SHIPPED: '',
  COMPLETED: 'success',
  CANCELLED: 'info'
}

/** 筛选条用的状态列表 */
export const ORDER_FILTERS = [
  { value: '', label: '全部' },
  { value: 'UNPAID', label: '待付款' },
  { value: 'PAID', label: '待发货' },
  { value: 'SHIPPED', label: '已发货' },
  { value: 'COMPLETED', label: '已完成' },
  { value: 'CANCELLED', label: '已取消' }
]