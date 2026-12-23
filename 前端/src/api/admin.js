// 管理端 · 举报处理 + 用户管理（Step 20）
import request from '../utils/request'

// ---------- 举报 ----------

/**
 * 举报列表（按商品聚合）
 *
 * 每条记录是一件商品，里面挂着所有举报人的理由。
 * reportCount 就是真实举报人数（后端已去重，同一人 3 天内只算 1 个）。
 *
 * @param {{status?:'PENDING'|'HANDLED'|'IGNORED', page?:number, size?:number}} params
 * @returns {Promise<{records:Array<{
 *   itemId:number, title:string, coverUrl:string|null, price:number,
 *   itemStatus:string, canOffSale:boolean, reportCount:number, latestTime:string,
 *   reports:Array<{id:number, reporterId:number, reporterName:string, reason:string, time:string}>
 * }>, total:number, page:number, size:number, pages:number}>}
 */
export function getReportList(params) {
  return request.get('/admin/report/list', { params })
}

/**
 * 处置举报。
 *
 * 注意是按 itemId 处置，不是按某条举报：
 * 一次操作会把该商品所有待处理的举报一起结掉。
 *
 * @param {{itemId:number, action:'OFF_SALE'|'IGNORE', result?:string}} data
 *        OFF_SALE = 举报属实，商品下架（商品必须还在售，交易中的不行）
 *        IGNORE   = 举报不成立，只关举报
 */
export function handleReport(data) {
  return request.post('/admin/report/handle', data)
}

// ---------- 用户管理 ----------

/**
 * 用户列表
 * @param {{keyword?:string, status?:1|0, page?:number, size?:number}} params
 *        status 1=正常 0=封禁，不传表示都要
 */
export function getAdminUserList(params) {
  return request.get('/admin/user/list', { params })
}

/**
 * 封禁用户。副作用：名下在售商品全部下架（交易中的不动）。
 * 封禁后这个人下一个请求就会被挡住，不用等 token 过期。
 * @param {number} userId
 */
export function banUser(userId) {
  return request.post(`/admin/user/${userId}/ban`)
}

/**
 * 解封用户。商品不会自动恢复，卖家要自己重新上架。
 * @param {number} userId
 */
export function unbanUser(userId) {
  return request.post(`/admin/user/${userId}/unban`)
}
