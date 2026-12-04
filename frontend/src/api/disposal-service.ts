import { request } from './client'
import type { ActionResult } from '@/data/types'

/** 处置凭证：同轮事件按办理时间排列，并给出当前仍可办理的动作。 */
export type DisposalVoucher = {
  处置编号: string
  租约编号: string
  轮次: number
  凭证状态: string
  停机结果: string
  执行器确认: boolean
  再派占用: boolean
  可再派: boolean
  可办理动作: string[]
  回收记录id: number
  事件: DisposalEvent[]
}

export type DisposalEvent = {
  id: number
  办理序号: number
  处置编号: string
  租约编号: string
  轮次: number
  事件类型: string
  办理时间: string
  负责人: string
  来源模块: string
  来源记录: number | null
  附注: string
}

export async function loadDisposalView(leaseNo = ''): Promise<DisposalVoucher[]> {
  const query = new URLSearchParams()
  if (leaseNo) query.set('lease_no', leaseNo)
  const suffix = query.toString() ? `?${query.toString()}` : ''
  const response = await request(`/api/disposal/view${suffix}`)
  if (!response.ok) throw new Error('处置视图读取失败')
  const payload = await response.json()
  return (payload.items ?? []) as DisposalVoucher[]
}

export async function loadVoucher(number: string): Promise<DisposalVoucher> {
  const response = await request(`/api/disposal/voucher/${encodeURIComponent(number)}`)
  if (!response.ok) throw new Error('处置凭证查询失败')
  return (await response.json()) as DisposalVoucher
}

export async function redispatch(
  number: string,
  values: Record<string, string> = {},
): Promise<ActionResult & { entry?: Record<string, unknown> | null }> {
  const response = await request('/api/disposal/redispatch', {
    method: 'POST',
    body: JSON.stringify({ 处置编号: number, values }),
  })
  return await response.json()
}
