<template>
  <section class="page" data-module="disposal">
    <header class="page-head">
      <div>
        <h2>处置视图</h2>
        <p class="page-desc">
          把同一轮租约分配的延期、停机通知与回收放在一起看；每张处置凭证只含同轮事件，按办理时间排列。
        </p>
      </div>
      <div class="page-actions">
        <button class="btn" data-testid="refresh-disposal" type="button" @click="reload">刷新视图</button>
      </div>
    </header>

    <form class="filter-bar" @submit.prevent="reload">
      <label class="filter-item">
        <span>租约编号</span>
        <input v-model="leaseNo" data-testid="disposal-lease-filter" placeholder="按租约编号筛选，如 L31" />
      </label>
      <button class="btn primary" data-testid="disposal-query" type="submit">查询处置视图</button>
      <button class="btn ghost" type="button" @click="clearLeaseFilter">清空条件</button>
      <label class="filter-item">
        <span>按原编号查凭证</span>
        <input v-model="lookupNumber" data-testid="voucher-lookup-input" placeholder="如 DISP-L31-R1" />
      </label>
      <button class="btn" data-testid="voucher-lookup" type="button" @click="lookupVoucher">查凭证</button>
    </form>

    <p v-if="errorMessage" class="error-text" role="alert">{{ errorMessage }}</p>

    <div v-if="lookedUp" class="voucher-card" data-testid="looked-up-voucher">
      <VoucherPanel :voucher="lookedUp" @changed="onPanelChanged" />
    </div>

    <div v-if="!vouchers.length" class="table-scroll">
      <p class="empty-state">暂无处置凭证，可先在超时回收中登记回收开立凭证。</p>
    </div>

    <div
      v-for="voucher in vouchers"
      :key="voucher.处置编号"
      class="voucher-card"
      :data-testid="`voucher-${voucher.处置编号}`"
    >
      <VoucherPanel :voucher="voucher" @changed="onPanelChanged" />
    </div>
  </section>
</template>

<script setup lang="ts">
import { onMounted, ref } from 'vue'

import {
  loadDisposalView,
  loadVoucher,
  type DisposalVoucher,
} from '@/api/disposal-service'
import VoucherPanel from '@/views/VoucherPanel.vue'

const vouchers = ref<DisposalVoucher[]>([])
const lookedUp = ref<DisposalVoucher | null>(null)
const leaseNo = ref('')
const lookupNumber = ref('')
const errorMessage = ref('')

async function reload() {
  errorMessage.value = ''
  try {
    vouchers.value = await loadDisposalView(leaseNo.value.trim())
    if (lookedUp.value) {
      lookedUp.value = await loadVoucher(lookedUp.value.处置编号)
    }
  } catch (error) {
    errorMessage.value = error instanceof Error ? error.message : '处置视图读取失败'
  }
}

function clearLeaseFilter() {
  leaseNo.value = ''
  void reload()
}

async function lookupVoucher() {
  errorMessage.value = ''
  const number = lookupNumber.value.trim()
  if (!number) {
    errorMessage.value = '请输入处置编号'
    return
  }
  try {
    lookedUp.value = await loadVoucher(number)
  } catch (error) {
    lookedUp.value = null
    errorMessage.value = error instanceof Error ? error.message : '凭证不存在'
  }
}

function onPanelChanged() {
  void reload()
}

onMounted(reload)
</script>
