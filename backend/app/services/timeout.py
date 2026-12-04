"""超时回收领域服务：处置凭证在登记时开立，并驱动停机回写与回收确认。

关键约束：
- 处置编号由「租约编号 + 轮次」确定性生成，按原编号重复提交回收只保留一份凭证；
- 凭证只汇聚同一轮分配产生的处置事件，跨轮事件不得串入；
- 执行器尚未确认停机（停机回写未到）时租约不能视为释放，回收确认被拦下；
- 回收确认后才允许依据凭证再派一次资源，且同一凭证只能再派一次。
"""
from __future__ import annotations

from app.services.base import BaseModuleService
from app.services.disposal import (
    DisposalService,
    EVENT_RECLAIM,
    EVENT_SHUTDOWN_ACK,
    EVENT_SHUTDOWN_NOTICE,
    now_text,
    voucher_number,
)


class TimeoutService(BaseModuleService):
    def create_entry(self, values, at=None):
        disposal = DisposalService()
        lease_no = str(values.get("租约编号", "")).strip()
        round_no = disposal.current_round(lease_no) if lease_no else 1
        number = str(values.get("处置编号", "")).strip() or voucher_number(lease_no, round_no)

        with self._transaction():
            existing = disposal.find_voucher_row(number)
            if existing is not None:
                # 按原编号重复提交：直接回传同一份处置凭证，不再新增记录或事件。
                return existing, []
            entry, missing = self._open_entry(values, lease_no, round_no, number)
        if entry is not None:
            disposal.record_event(
                lease_no=lease_no,
                round_no=round_no,
                event_type=EVENT_SHUTDOWN_NOTICE,
                owner=str(entry.get("负责人", "")),
                source_module="timeout",
                source_record=entry.get("id"),
                note="夜班已用处置凭证发出停机通知，等待执行器回执",
                at=at or values.get("回收时间") or now_text(),
            )
        return entry, missing

    def _open_entry(self, values, lease_no, round_no, number):
        missing = [
            field for field in self.REQUIRED_FIELDS
            if not str(values.get(field) or "").strip()
        ]
        if missing:
            return None, missing
        rows = self._rows()
        entry = {"id": max((int(row.get("id", 0)) for row in rows), default=0) + 1}
        entry.update({field: values.get(field) for field in self.LIST_FIELDS})
        entry["轮次"] = round_no
        entry["处置编号"] = number
        entry["执行器确认"] = False
        entry["停机结果"] = "待回执"
        entry["再派占用"] = False
        entry["status"] = self.STATUS_ORDER[0]
        entry["pending"] = True
        entry["abnormal"] = False
        rows.append(entry)
        self.after_create(entry)
        return entry, []

    def run_action(self, entry_id, action, at=None):
        disposal = DisposalService()
        if action == "停机回写":
            with self._transaction():
                entry = self._find(entry_id)
                if entry is None:
                    return None, f"{self.ENTITY} {entry_id} 不存在或已归档"
                if entry.get("执行器确认", False):
                    return entry, "停机结果已回写，回执仅保留一份"
                entry["执行器确认"] = True
                entry["停机结果"] = "已停机释放"
                entry["pending"] = entry.get("status") not in ("已确认", self.STATUS_ORDER[-1])
                snapshot = dict(entry)
            disposal.record_event(
                lease_no=str(snapshot["租约编号"]),
                round_no=int(snapshot.get("轮次", 1)),
                event_type=EVENT_SHUTDOWN_ACK,
                owner=str(snapshot.get("负责人", "")),
                source_module="timeout",
                source_record=snapshot.get("id"),
                note="执行器确认原停机，槽位真实释放",
                at=at,
            )
            return snapshot, "停机结果已回写处置待办"

        if action == "回收确认":
            entry = self._find(entry_id)
            if entry is None:
                return None, f"{self.ENTITY} {entry_id} 不存在或已归档"
            if not entry.get("执行器确认", False):
                # 执行器可能已释放槽位也可能尚未收到通知，回执未到前不算释放。
                return None, "执行器尚未确认停机，租约不能视为释放，回收确认暂不可办理"

        entry, message = super().run_action(entry_id, action)
        if entry is not None and action == "回收确认":
            disposal.record_event(
                lease_no=str(entry["租约编号"]),
                round_no=int(entry.get("轮次", 1)),
                event_type=EVENT_RECLAIM,
                owner=str(entry.get("负责人", "")),
                source_module="timeout",
                source_record=entry.get("id"),
                note=f"凭 {entry.get('处置编号')} 确认真实释放结果",
                at=at,
            )
        return entry, message

    @staticmethod
    def _rows():
        from app.store import store
        return store.rows("timeout")

    @staticmethod
    def _find(entry_id):
        from app.store import store
        return store.find("timeout", entry_id)

    @staticmethod
    def _transaction():
        from app.store import store
        return store.edit("timeout")

    MODULE = "timeout"
    ENTITY = "超时回收"
    OPERATION_TERM = "回收确认"
    ACTION_HOLD = None
    LIST_FIELDS = [
        "租约编号", "超时时长", "回收时间", "回收原因", "负责人", "附注",
        "处置编号", "轮次", "执行器确认", "停机结果", "再派占用",
    ]
    REQUIRED_FIELDS = ["租约编号", "超时时长", "回收时间"]
    STATUS_ORDER = ["草稿", "待确认", "已确认", "已撤回"]
    ACTION_RULES = {
        "回收确认": "已确认",
        "提交确认": "待确认",
        "撤回记录": "已撤回",
        "停机回写": "待确认",
    }
    NEGATIVE_ACTIONS = ["撤回记录"]
