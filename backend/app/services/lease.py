"""租约分配领域服务：字段、状态和动作来自业务配置，数据处理骨架由基类复用。

同一租约在一次分配到回收之间属于同一「轮次」：延期不换轮，只有依据处置凭证
再派资源时才开启下一轮。租约侧的延期事件写入处置领域，供处置视图按时间排列。
"""
from __future__ import annotations

from app.services.base import BaseModuleService
from app.services.disposal import DisposalService, EVENT_ALLOCATE, EVENT_EXTEND, now_text, voucher_number


class LeaseService(BaseModuleService):
    def after_create(self, entry):
        from app.store import store
        ttype = entry.get("任务类型", "")
        for row in store.rows("quota"):
            if row.get("配额名称", "") == ttype:
                rem = int(row.get("剩余额度", 0))
                if rem <= 0:
                    entry["abnormal"] = True
                    entry["附注"] = "配额已用完"
                else:
                    row["剩余额度"] = str(rem - 1)
                break

    def after_action(self, entry, action):
        from app.store import store
        if action == "回收确认" or entry.get("status") == "已撤回":
            dr = store.rows("deadletter")
            did = max((int(r.get("id", 0)) for r in dr), default=0) + 1
            dr.append({"id": did, "死信编号": f"DL-{entry['id']}",
                "原始队列": entry.get("任务类型", ""), "失败原因": "租约超时未确认",
                "重投次数": 0, "负责人": entry.get("负责人", ""), "附注": "",
                "status": "草稿", "pending": True, "abnormal": True})

    def create_entry(self, values, at=None):
        entry, missing = super().create_entry(values)
        if entry is not None:
            DisposalService().record_event(
                lease_no=str(entry["租约编号"]),
                round_no=int(entry.get("轮次", 1)),
                event_type=EVENT_ALLOCATE,
                owner=str(entry.get("负责人", "")),
                source_module="lease",
                source_record=entry.get("id"),
                note=str(entry.get("附注", "")),
                # 分配事件以租约登记的分配时间为准，保证处置视图按真实办理时间排列。
                at=at or str(entry.get("分配时间") or "") or now_text(),
            )
        return entry, missing

    def _create_entry(self, values):
        missing = [
            field for field in self.REQUIRED_FIELDS
            if not str(values.get(field) or "").strip()
        ]
        if missing:
            return None, missing
        rows = self.store_rows()
        # 同一租约编号沿用最大轮次；再派时由处置服务显式指定下一轮，缺省视为第 1 轮。
        round_no = int(values.get("轮次") or 1)
        entry = {"id": max((int(row.get("id", 0)) for row in rows), default=0) + 1}
        entry.update({field: values.get(field) for field in self.LIST_FIELDS})
        entry["轮次"] = round_no
        entry["处置编号"] = voucher_number(str(entry.get("租约编号", "")), round_no)
        entry["status"] = self.STATUS_ORDER[0]
        entry["pending"] = True
        entry["abnormal"] = False
        rows.append(entry)
        self.after_create(entry)
        return entry, []

    def run_action(self, entry_id, action, at=None):
        entry, message = super().run_action(entry_id, action)
        if entry is not None and action == "延期确认":
            DisposalService().record_event(
                lease_no=str(entry["租约编号"]),
                round_no=int(entry.get("轮次", 1)),
                event_type=EVENT_EXTEND,
                owner=str(entry.get("负责人", "")),
                source_module="lease",
                source_record=entry.get("id"),
                note="延期确认迟到，仍计入本轮",
                at=at,
            )
        return entry, message

    @staticmethod
    def store_rows():
        from app.store import store
        return store.rows("lease")

    MODULE = "lease"
    ENTITY = "租约"
    OPERATION_TERM = "租约确认"
    ACTION_HOLD = None
    LIST_FIELDS = ["租约编号", "任务类型", "分配时间", "过期时间", "负责人", "附注"]
    REQUIRED_FIELDS = ["租约编号", "任务类型", "分配时间"]
    STATUS_ORDER = ["草稿", "待确认", "已确认", "已撤回"]
    # 延期登记/确认都不换轮：先登记、后确认，租约保持在待确认直到租约确认完成。
    ACTION_RULES = {
        "租约确认": "已确认",
        "提交确认": "待确认",
        "撤回记录": "已撤回",
        "延期登记": "待确认",
        "延期确认": "待确认",
    }
    NEGATIVE_ACTIONS = ["撤回记录"]
