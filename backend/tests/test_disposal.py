# 处置视图与处置凭证端到端叙事测试：覆盖 L30 已回收、L31 停机待回执、L32 跨席办理。
import pytest

from app.services import SERVICES
from app.services.disposal import DisposalService, voucher_number
from app.store import store


def _lease_service():
    return SERVICES["lease"]


def _timeout_service():
    return SERVICES["timeout"]


def _disposal():
    return DisposalService()


def _make_lease(lease_no, at, round_no=1, owner="执行器-W1", task="批量计算"):
    entry, missing = _lease_service().create_entry(
        {
            "租约编号": lease_no,
            "任务类型": task,
            "分配时间": at,
            "过期时间": at,
            "负责人": owner,
            "附注": "",
            "轮次": round_no,
        },
        at=at,
    )
    assert not missing
    return entry


class TestDisposalNarrative:
    def test_l31_extension_stays_same_round_and_three_events_ordered(self):
        # L31 先登记，再走延期登记、延期确认；延期不换轮，处置视图按时间排列本轮三个事件。
        _make_lease("L31", "2026-12-04 20:00:00")
        lease = next(r for r in store.rows("lease") if r["租约编号"] == "L31")
        assert lease["轮次"] == 1
        assert lease["处置编号"] == "DISP-L31-R1"

        # 延期登记：仅记录意向，不产生处置事件，也不换轮。
        reg, msg = _lease_service().run_action(lease["id"], "延期登记", at="2026-12-04 20:05:00")
        assert reg is not None
        assert reg["轮次"] == 1

        # 延期确认迟到，但仍计入本轮。
        ext, msg = _lease_service().run_action(lease["id"], "延期确认", at="2026-12-04 20:10:00")
        assert ext is not None
        assert ext["轮次"] == 1

        # 夜班依据处置凭证发出停机通知（超时回收登记即开立凭证）。
        timeout, missing = _timeout_service().create_entry(
            {
                "租约编号": "L31",
                "超时时长": "30m",
                "回收时间": "2026-12-04 20:20:00",
                "回收原因": "延期确认迟到",
                "负责人": "夜班经办人",
                "附注": "",
            },
            at="2026-12-04 20:20:00",
        )
        assert not missing
        assert timeout["处置编号"] == "DISP-L31-R1"

        events = _disposal().round_events("L31", 1)
        assert [e["事件类型"] for e in events] == ["租约分配", "延期确认", "停机通知"]
        times = [e["办理时间"] for e in events]
        assert times == sorted(times)

    def test_l30_voucher_unchanged_while_l31_pending(self):
        # L30 已完整回收，其凭证内容在 L31 待回执期间保持不变。
        _make_lease("L30", "2026-12-04 19:00:00", owner="执行器-W0")
        t30, _ = _timeout_service().create_entry(
            {
                "租约编号": "L30",
                "超时时长": "30m",
                "回收时间": "2026-12-04 19:20:00",
                "回收原因": "执行器失联",
                "负责人": "夜班经办人",
            },
            at="2026-12-04 19:20:00",
        )
        _timeout_service().run_action(t30["id"], "停机回写", at="2026-12-04 19:25:00")
        done, msg = _timeout_service().run_action(t30["id"], "回收确认", at="2026-12-04 19:30:00")
        assert done["status"] == "已确认"

        before = _disposal().voucher_by_number("DISP-L30-R1")
        assert before["凭证状态"] == "已确认"
        assert [e["事件类型"] for e in before["事件"]] == ["租约分配", "停机通知", "停机回写", "回收确认"]

        # 此刻 L31 仍待回执（尚未停机回写），L30 凭证不得被串改。
        t31 = _disposal().find_voucher_row("DISP-L31-R1")
        assert t31["执行器确认"] is False
        after = _disposal().voucher_by_number("DISP-L30-R1")
        assert after == before

    def test_unconfirmed_lease_blocks_reclaim_but_l32_still_processable(self):
        # 执行器尚未确认的租约不能算释放：L31 回收确认被拦下。
        t31 = _disposal().find_voucher_row("DISP-L31-R1")
        blocked, msg = _timeout_service().run_action(t31["id"], "回收确认")
        assert blocked is None
        assert "不能视为释放" in msg

        # L31 不会作为可再派槽位。
        voucher = _disposal().voucher_by_number("DISP-L31-R1")
        assert voucher["可再派"] is False
        assert "再派分配" not in voucher["可办理动作"]

        # 另一个值班席仍可独立办理 L32，且成功。
        l32 = _make_lease("L32", "2026-12-04 21:00:00", owner="执行器-W2")
        assert l32["轮次"] == 1
        t32, missing = _timeout_service().create_entry(
            {
                "租约编号": "L32",
                "超时时长": "15m",
                "回收时间": "2026-12-04 21:15:00",
                "回收原因": "短时回收",
                "负责人": "白班经办人",
            },
            at="2026-12-04 21:15:00",
        )
        assert not missing

        # L31 依旧不能再派，L32 办理不影响 L31 凭证。
        voucher31 = _disposal().voucher_by_number("DISP-L31-R1")
        assert voucher31["可再派"] is False
        entry, msg = _disposal().redispatch("DISP-L31-R1", {})
        assert entry is None

        # L32 在另一值班席独立完成停机回写与回收，全程不依赖 L31 的回执。
        ack32, _ = _timeout_service().run_action(t32["id"], "停机回写", at="2026-12-04 21:20:00")
        assert ack32["执行器确认"] is True
        done32, msg = _timeout_service().run_action(t32["id"], "回收确认", at="2026-12-04 21:25:00")
        assert done32["status"] == "已确认"
        voucher32 = _disposal().voucher_by_number("DISP-L32-R1")
        assert voucher32["可再派"] is True
        # L31 仍停在待回执，未被 L32 的进展带动。
        assert _disposal().voucher_by_number("DISP-L31-R1")["可再派"] is False

    def test_reconnect_writeback_then_confirm_and_single_redispatch(self):
        # 执行器重新接入，凭旧处置编号确认原停机。
        t31 = _disposal().find_voucher_row("DISP-L31-R1")
        ack, msg = _timeout_service().run_action(t31["id"], "停机回写", at="2026-12-04 22:00:00")
        assert ack["执行器确认"] is True
        assert ack["停机结果"] == "已停机释放"

        # 重复回写只保留一份回执。
        again, _ = _timeout_service().run_action(t31["id"], "停机回写")
        assert again["id"] == t31["id"]
        assert sum(1 for e in _disposal().round_events("L31", 1) if e["事件类型"] == "停机回写") == 1

        # 凭旧编号确认真实释放结果，回收接口随之允许一次新分配。
        done, msg = _timeout_service().run_action(t31["id"], "回收确认", at="2026-12-04 22:05:00")
        assert done["status"] == "已确认"
        voucher = _disposal().voucher_by_number("DISP-L31-R1")
        assert voucher["可再派"] is True

        new_lease, msg = _disposal().redispatch(
            "DISP-L31-R1",
            {"分配时间": "2026-12-04 22:10:00", "办理时间": "2026-12-04 22:10:00"},
        )
        assert new_lease is not None
        assert new_lease["租约编号"] == "L31"
        assert new_lease["轮次"] == 2
        assert "一次新分配" in msg

        # 同一凭证只允许一次新分配。
        dup, msg = _disposal().redispatch("DISP-L31-R1", {})
        assert dup is None
        assert "不能重复再派" in msg

        # 新轮次是独立凭证，旧凭证仍按原编号可查，且不含第 2 轮事件。
        old = _disposal().voucher_by_number("DISP-L31-R1")
        assert old["轮次"] == 1
        assert all(e["轮次"] == 1 for e in old["事件"])
        new = _disposal().voucher_by_number("DISP-L32-R1")
        assert new["租约编号"] == "L32"
        round2 = _disposal().round_events("L31", 2)
        assert [e["事件类型"] for e in round2] == ["租约分配", "再派分配"]

    def test_duplicate_reclaim_submission_keeps_single_voucher(self):
        # 按原编号重复提交回收只保留一份处置凭证。
        number = voucher_number("L32", 1)
        first = _disposal().find_voucher_row(number)
        repeat, missing = _timeout_service().create_entry(
            {
                "租约编号": "L32",
                "超时时长": "15m",
                "回收时间": "2026-12-04 21:30:00",
                "回收原因": "重复提交",
                "负责人": "白班经办人",
                "处置编号": number,
            },
            at="2026-12-04 21:30:00",
        )
        assert not missing
        assert repeat["id"] == first["id"]
        rows = [r for r in store.rows("timeout") if r.get("处置编号") == number]
        assert len(rows) == 1
        notices = [e for e in _disposal().round_events("L32", 1) if e["事件类型"] == "停机通知"]
        assert len(notices) == 1

    def test_view_groups_rounds_and_filters_by_lease(self):
        view = _disposal().disposal_view()
        numbers = {v["处置编号"] for v in view}
        assert {"DISP-L30-R1", "DISP-L31-R1", "DISP-L32-R1"} <= numbers
        only31 = _disposal().disposal_view(lease_no="L31")
        assert {v["处置编号"] for v in only31} == {"DISP-L31-R1"}
        # 每个凭证的事件都严格限定在同一轮。
        for voucher in view:
            assert all(e["轮次"] == voucher["轮次"] for e in voucher["事件"])
