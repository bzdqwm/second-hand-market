// 收货地址簿接口（Step 17 收银台用）
import request from '../utils/request'

/**
 * 我的地址列表，默认地址排第一。
 *
 * @returns {Promise<Array<{
 *   id:number, receiverName:string, receiverPhone:string,
 *   province:string, city:string, district:string, detail:string,
 *   telephone:string|null, email:string|null, tag:string|null,
 *   isDefault:boolean, fullAddress:string
 * }>>}
 */
export function getAddressList() {
  return request.get('/address/list')
}

/**
 * 新增地址。
 *
 * 不用传 isDefault 的话，第一条会自动变成默认地址（后端处理）。
 */
export function createAddress(data) {
  return request.post('/address', data)
}

export function updateAddress(id, data) {
  return request.put(`/address/${id}`, data)
}

export function deleteAddress(id) {
  return request.delete(`/address/${id}`)
}

/** 设为默认。后端会把其他地址的默认标记清掉，保证只有一个默认 */
export function setDefaultAddress(id) {
  return request.post(`/address/${id}/default`)
}

/** 地址标签选项，和京东保持一致 */
export const ADDRESS_TAGS = ['家', '公司', '学校']
