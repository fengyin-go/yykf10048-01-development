<template>
  <article class="voucher-panel" :data-testid="`panel-${voucher.处置编号}`">
    <header class="voucher-head">
      <div>
        <h3 class="voucher-title">{{ voucher.处置编号 }}</h3>
        <p class="voucher-meta">
          租约 <strong>{{ voucher.租约编号 }}</strong> · 第 {{ voucher.轮次 }} 轮 ·
          凭证状态 <span class="tag" :data-status="voucher.凭证状态">{{ voucher.凭证状态 }}</span>
        </p>
      </div>
      <div class="voucher-flags">
        <span class="tag" :data-ok="voucher.执行器确认">执行器{{ voucher.执行器确认 ? '已确认停机' : '尚未确认' }}</span>
        <span class="tag" :data-ok="voucher.可再派">{{ voucher.可再派 ? '可再派' : '不可再派' }}</span>
      </div>
    </header>

    <p class="shutdown-result">停机结果：{{ voucher.停机结果 }}</p>

    <div class="timeline-wrap">
      <h4 class="timeline-title">本轮处置事件（按办理时间排列）</h4>
      <ol class="event-list">
        <li v-for="event in voucher.事件" :key="event.id" class="event-row" :data-testid="`event-${event.id}`">
          <span class="event-seq">{{ event.办理序号 }}</span>
          <span class="event-time">{{ event.办理时间 }}</span>
          <span class="event-type" :data-event="event.事件类型">{{ event.事件类型 }}</span>
          <span class="event-owner">{{ event.负责人 || '—' }}</span>
          <span class="event-note">{{ event.附注 || '—' }}</span>
        </li>
        <li v-if="!voucher.事件.length" class="empty-state">本轮暂无处置事件</li>
      </ol>
    </div>

    <footer class="voucher-actions">
      <span class="actions-label">仍可办理：</span>
      <template v-if="voucher.可办理动作.length">
        <button
          v-for="action in voucher.可办理动作"
          :key="action"
          class="btn"
          type="button"
          :data-testid="`voucher-action-${voucher.处置编号}-${action}`"
          @click="handleAction(action)"
        >
          {{ action }}
        </button>
      </template>
      <span v-else class="muted-text">当前没有可办理动作</span>
      <span v-if="errorText" class="error-text">{{ errorText }}</span>
      <span v-if="okText" class="notice-text">{{ okText }}</span>
    </footer>
  </article>
</template>

<script setup lang="ts">
import { ref } from 'vue'

import { redispatch, type DisposalVoucher } from '@/api/disposal-service'
import { runAction } from '@/api/backend-service'

const props = defineProps<{ voucher: DisposalVoucher }>()
const emit = defineEmits<{ (event: 'changed'): void }>()

const errorText = ref('')
const okText = ref('')

async function handleAction(action: string) {
  errorText.value = ''
  okText.value = ''
  try {
    if (action === '再派分配') {
      const result = await redispatch(props.voucher.处置编号, {})
      if (!result.ok) throw new Error(result.message)
      okText.value = result.message
    } else {
      // 停机回写、回收确认都落在对应的超时回收记录上。
      const result = await runAction('timeout', props.voucher.回收记录id, action)
      if (!result.ok) throw new Error(result.message)
      okText.value = result.message
    }
    emit('changed')
  } catch (error) {
    errorText.value = error instanceof Error ? error.message : '操作失败'
  }
}
</script>
