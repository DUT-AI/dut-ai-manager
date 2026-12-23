"""US3: end-to-end cutover smoke test across Gateway, Worker and PostgreSQL."""

from __future__ import annotations

import asyncio
import json
from datetime import UTC, datetime, timedelta
from typing import Any
from zoneinfo import ZoneInfo

import httpx
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker
from worker_app.container import build_container
from worker_app.outbox_relay import OutboxRelayRunner
from worker_app.registry import build_registry

from app.auth.infrastructure.model import AccountModel
from app.billing.infrastructure.model import InvoiceModel
from app.chatbot.infrastructure.llm_client import LLMClient
from app.chatbot.infrastructure.models import ChatMessageModel, ChatSessionModel
from app.core.config import settings
from app.homework.infrastructure.quiz_api import QuizApiClient
from app.main import create_app
from app.meeting.infrastructure.model import (
    MeetingModel,
    MeetingParticipantModel,
)
from app.permission_request.infrastructure.model import PermissionRequestModel
from app.rbac.infrastructure.model import RoleModel, UserRoleModel
from app.reminder.infrastructure.model import NotificationModel
from app.shared.infrastructure.email_service import EmailService
from app.shared.infrastructure.outbox_model import OutboxEventModel
from app.user.infrastructure.model import UserModel
from tests.integration.helpers import (
    seed_admin,
    seed_role_permissions,
)

_VN_TZ = ZoneInfo("Asia/Ho_Chi_Minh")


async def _drain_outbox_async(max_rounds: int = 20) -> int:
    container = await build_container()
    try:
        session_factory = await container.get(
            async_sessionmaker[AsyncSession]
        )
        runner = OutboxRelayRunner(
            container=container,
            registry=build_registry(),
            session_factory=session_factory,
            batch_size=100,
        )
        processed = 0
        for _ in range(max_rounds):
            count = await runner.run_once(batch_size=100)
            processed += count
            if count == 0:
                break
        return processed
    finally:
        await container.close()


def _json_data(response: httpx.Response) -> Any:
    body = response.json()
    assert isinstance(body, dict), body
    assert body.get("is_success") is True, body
    return body.get("data")


async def _request(
    client: httpx.AsyncClient,
    method: str,
    path: str,
    *,
    token: str | None = None,
    payload: dict[str, object] | None = None,
    params: dict[str, object] | None = None,
    headers: dict[str, str] | None = None,
) -> httpx.Response:
    request_headers = dict(headers or {})
    if token is not None:
        request_headers["Authorization"] = f"Bearer {token}"
    return await client.request(
        method,
        path,
        json=payload,
        params=params,
        headers=request_headers,
    )


async def _login(
    client: httpx.AsyncClient, email: str, password: str
) -> str:
    response = await client.post(
        "/api/v1/auth/login",
        json={"email": email, "password": password},
    )
    assert response.status_code == 200, response.text
    data = _json_data(response)
    return str(data["access_token"])


def _count_rows(session_factory, model_cls, *conditions: Any) -> int:
    with session_factory() as session:
        stmt = select(func.count()).select_from(model_cls)
        if conditions:
            stmt = stmt.where(*conditions)
        return int(session.scalar(stmt) or 0)


def test_e2e_smoke_cutover_gateway_worker_and_principal_isolation(
    isolated_database,
    sync_session_factory,
    monkeypatch,
) -> None:
    admin = seed_admin(sync_session_factory)
    seed_role_permissions(
        sync_session_factory,
        role_name="teammate",
        permission_names=("meeting:read",),
    )
    sent_passwords: list[str] = []
    monkeypatch.setattr(
        EmailService,
        "send_new_account_email",
        lambda self, to_email, name, password: sent_passwords.append(password),
    )

    async def fake_get_lesson_metadata(
        self, lesson_slug: str
    ) -> dict[str, Any] | None:
        return {
            "slug": lesson_slug,
            "name": "Phase7 Smoke Homework",
            "has_coding": True,
            "has_game": False,
            "coding_count": 1,
            "game_question_count": 0,
            "is_ready": True,
        }

    async def fake_get_lesson_exercises(
        self, lesson_slug: str
    ) -> list[dict[str, Any]] | None:
        return [{"id": "smoke-ex-1", "title": "Smoke Exercise"}]

    monkeypatch.setattr(
        QuizApiClient, "get_lesson_metadata", fake_get_lesson_metadata
    )
    monkeypatch.setattr(
        QuizApiClient, "get_lesson_exercises", fake_get_lesson_exercises
    )

    llm_call_counter = [0]
    final_chat_content = "Bạn không có quyền xem dữ liệu của người khác."

    async def fake_count_tokens(
        self, messages: list[dict[str, object]]
    ) -> int:
        return max(1, len(messages) * 10)

    async def fake_stream_chat(
        self,
        messages: list[dict[str, object]],
        tools: list[dict[str, object]] | None = None,
        max_tokens: int = 20000,
        temperature: float = 0.3,
    ):
        llm_call_counter[0] += 1
        if llm_call_counter[0] == 1:
            yield {
                "type": "tool_calls_complete",
                "data": [
                    {
                        "id": "call_smoke_1",
                        "type": "function",
                        "function": {
                            "name": "get_user_violations",
                            "arguments": json.dumps(
                                {
                                    "user_id": admin["user_id"],
                                    "limit": 5,
                                },
                                ensure_ascii=False,
                            ),
                        },
                    }
                ],
            }
        else:
            yield {"type": "content", "data": final_chat_content}
            yield {"type": "done", "data": ""}

    monkeypatch.setattr(LLMClient, "count_tokens", fake_count_tokens)
    monkeypatch.setattr(LLMClient, "stream_chat", fake_stream_chat)

    now = datetime.now(UTC)
    now_vn = now.astimezone(_VN_TZ)
    month = now_vn.month
    year = now_vn.year
    today_vn = now_vn.date().isoformat()
    meeting_start = now + timedelta(days=1)
    meeting_end = meeting_start + timedelta(hours=2)
    homework_deadline = now + timedelta(days=2)
    duty_date = (now + timedelta(days=1)).date().isoformat()
    billing_period = f"{year}-{month:02d}-01"

    async def _run():
        app = create_app()
        try:
            async with httpx.AsyncClient(
                transport=httpx.ASGITransport(app=app),
                base_url="http://testserver",
            ) as client:
                admin_token = await _login(
                    client, admin["email"], admin["password"]
                )

                # 1. User creation + Worker provisioning.
                create_user_response = await _request(
                    client,
                    "POST",
                    "/api/v1/users",
                    token=admin_token,
                    payload={
                        "name": "Phase7 Smoke Member",
                        "email": "phase7.smoke.user@example.com",
                        "phone_number": "0901234567",
                    },
                )
                assert create_user_response.status_code == 200
                regular_user_id = int(
                    _json_data(create_user_response)["id"]
                )
                await _drain_outbox_async()
                assert len(sent_passwords) == 1
                regular_token = await _login(
                    client,
                    "phase7.smoke.user@example.com",
                    sent_passwords[0],
                )

                # 2. RBAC roles + team creation.
                roles_response = await _request(
                    client, "GET", "/api/v1/rbac/roles", token=admin_token
                )
                assert roles_response.status_code == 200
                role_names = {
                    role["name"] for role in _json_data(roles_response)
                }
                assert {"admin", "teammate"} <= role_names

                create_team_response = await _request(
                    client,
                    "POST",
                    "/api/v1/teams",
                    token=admin_token,
                    payload={
                        "team_name": "Phase7 Smoke Team",
                        "member_ids": [regular_user_id],
                    },
                )
                assert create_team_response.status_code == 200
                team_id = int(_json_data(create_team_response)["id"])

                # 3. Meeting, homework and duty creation.
                create_meeting_response = await _request(
                    client,
                    "POST",
                    "/api/v1/meetings",
                    token=admin_token,
                    payload={
                        "title": "Phase7 Smoke Meeting",
                        "start_time": meeting_start.isoformat(),
                        "end_time": meeting_end.isoformat(),
                        "require_check_in": True,
                        "enable_evaluation": False,
                        "trainer_ids": [admin["user_id"]],
                        "trainee_ids": [],
                    },
                )
                assert create_meeting_response.status_code == 201
                meeting_id = int(_json_data(create_meeting_response)["id"])

                create_homework_response = await _request(
                    client,
                    "POST",
                    "/api/v1/homeworks",
                    token=admin_token,
                    payload={
                        "title": "Phase7 Smoke Homework",
                        "link": "https://quiz.example/homeworks/smoke-homework",
                        "slug": "smoke-homework",
                        "requires_coding": True,
                        "requires_game": False,
                        "deadline": homework_deadline.isoformat(),
                        "assignee_ids": [regular_user_id],
                    },
                )
                assert create_homework_response.status_code == 201
                homework_id = int(_json_data(create_homework_response)["id"])

                create_duty_response = await _request(
                    client,
                    "POST",
                    "/api/v1/duties",
                    token=admin_token,
                    payload={
                        "duty_date": duty_date,
                        "team_ids": [team_id],
                        "responsible_ids": [regular_user_id],
                        "meeting_id": meeting_id,
                        "note": "Phase7 smoke duty",
                    },
                )
                assert create_duty_response.status_code == 201
                duty_id = int(_json_data(create_duty_response)["id"])

                # 4. Permission requests: auto-approved JOIN, manual OTHER approve/cancel/reject.
                join_response = await _request(
                    client,
                    "POST",
                    "/api/v1/permissions",
                    token=regular_token,
                    payload={
                        "category": "JOIN_MEETING",
                        "note": "Xin tham gia buổi sinh hoạt smoke",
                        "meeting_id": meeting_id,
                    },
                )
                assert join_response.status_code == 201
                join_detail = _json_data(join_response)
                assert join_detail["status"] == "APPROVED"

                meeting_detail_response = await _request(
                    client,
                    "GET",
                    f"/api/v1/meetings/{meeting_id}",
                    token=regular_token,
                )
                assert meeting_detail_response.status_code == 200
                meeting_detail = _json_data(meeting_detail_response)
                trainee_ids = {
                    participant["user_id"]
                    for participant in meeting_detail["trainees"]
                }
                assert regular_user_id in trainee_ids

                other_response = await _request(
                    client,
                    "POST",
                    "/api/v1/permissions",
                    token=regular_token,
                    payload={
                        "category": "OTHER",
                        "note": "Đơn xin phép khác smoke",
                    },
                )
                assert other_response.status_code == 201
                other_detail = _json_data(other_response)
                assert other_detail["status"] == "SUBMITTED"
                other_request_id = int(other_detail["id"])

                approve_response = await _request(
                    client,
                    "POST",
                    f"/api/v1/permissions/{other_request_id}/approve",
                    token=admin_token,
                    payload={"decision_note": "Duyệt đơn smoke"},
                )
                assert approve_response.status_code == 200
                assert _json_data(approve_response)["status"] == "APPROVED"

                cancel_response = await _request(
                    client,
                    "POST",
                    f"/api/v1/permissions/{other_request_id}/cancel",
                    token=regular_token,
                    payload={"cancel_reason": "Hủy đơn smoke"},
                )
                assert cancel_response.status_code == 200
                assert _json_data(cancel_response)["status"] == "CANCELLED"

                reject_response_submit = await _request(
                    client,
                    "POST",
                    "/api/v1/permissions",
                    token=regular_token,
                    payload={
                        "category": "OTHER",
                        "note": "Đơn xin phép bị từ chối smoke",
                    },
                )
                assert reject_response_submit.status_code == 201
                reject_detail = _json_data(reject_response_submit)
                assert reject_detail["status"] == "SUBMITTED"
                reject_request_id = int(reject_detail["id"])

                reject_response = await _request(
                    client,
                    "POST",
                    f"/api/v1/permissions/{reject_request_id}/reject",
                    token=admin_token,
                    payload={"decision_note": "Từ chối đơn smoke"},
                )
                assert reject_response.status_code == 200
                assert _json_data(reject_response)["status"] == "REJECTED"

                # 5. Violation ledger charge + waive + balance.
                violation_create_response = await _request(
                    client,
                    "POST",
                    "/api/v1/violations",
                    token=admin_token,
                    payload={
                        "user_ids": [regular_user_id],
                        "reason": "Vi phạm smoke",
                        "occurred_at": now.isoformat(),
                    },
                )
                assert violation_create_response.status_code == 201
                violation_entries = _json_data(violation_create_response)
                charge = violation_entries[0]
                assert charge["entry_type"] == "CHARGE"
                assert charge["weight_delta"] == 1
                charge_id = int(charge["id"])

                waiver_response = await _request(
                    client,
                    "POST",
                    f"/api/v1/violations/{charge_id}/waive",
                    token=admin_token,
                    payload={"reason": "Gỡ phạt smoke"},
                )
                assert waiver_response.status_code == 200
                waiver = _json_data(waiver_response)
                assert waiver["entry_type"] == "WAIVER"
                assert waiver["weight_delta"] == -1
                assert waiver["reference_entry_id"] == charge_id

                violation_balance_response = await _request(
                    client,
                    "GET",
                    f"/api/v1/violations/balance/{regular_user_id}",
                    token=admin_token,
                )
                assert violation_balance_response.status_code == 200
                violation_balance = _json_data(violation_balance_response)
                assert violation_balance["active_violation_count"] == 0
                assert violation_balance["total_charges"] == 1
                assert violation_balance["total_waivers"] == 1

                secret_reason = "Vi phạm bí mật của admin smoke"
                secret_violation_response = await _request(
                    client,
                    "POST",
                    "/api/v1/violations",
                    token=admin_token,
                    payload={
                        "user_ids": [admin["user_id"]],
                        "reason": secret_reason,
                        "occurred_at": now.isoformat(),
                    },
                )
                assert secret_violation_response.status_code == 201

                # 6. Bonus point ledger award + reverse + balance.
                bonus_create_response = await _request(
                    client,
                    "POST",
                    "/api/v1/bonus-points",
                    token=admin_token,
                    payload={
                        "user_ids": [regular_user_id],
                        "points": 5,
                        "activity_type": "CLUB_ACTIVITY",
                        "reason": "Hoạt động smoke",
                        "occurred_at": now.isoformat(),
                    },
                )
                assert bonus_create_response.status_code == 201
                bonus_entries = _json_data(bonus_create_response)
                award = bonus_entries[0]
                assert award["entry_type"] == "AWARD"
                assert award["points"] == 5
                award_id = int(award["id"])

                reversal_response = await _request(
                    client,
                    "POST",
                    f"/api/v1/bonus-points/{award_id}/reverse",
                    token=admin_token,
                    payload={"reason": "Hoàn tác điểm thưởng smoke"},
                )
                assert reversal_response.status_code == 200
                reversal = _json_data(reversal_response)
                assert reversal["entry_type"] == "REVERSAL"
                assert reversal["points"] == -5
                assert reversal["reference_entry_id"] == award_id

                bonus_balance_response = await _request(
                    client,
                    "GET",
                    f"/api/v1/bonus-points/balance/{regular_user_id}",
                    token=admin_token,
                )
                assert bonus_balance_response.status_code == 200
                bonus_balance = _json_data(bonus_balance_response)
                assert bonus_balance["net_points"] == 0

                # 7. Billing invoice + SePay webhook payment.
                invoice_create_response = await _request(
                    client,
                    "POST",
                    "/api/v1/billing",
                    token=admin_token,
                    payload={
                        "user_ids": [regular_user_id],
                        "fund_code": "DUT_AI",
                        "items": [
                            {
                                "item_type": "FUND",
                                "amount": 50000,
                                "note": "Quỹ smoke",
                            }
                        ],
                        "billing_period": billing_period,
                        "description": "Hóa đơn smoke",
                    },
                )
                assert invoice_create_response.status_code == 201
                invoices = _json_data(invoice_create_response)
                invoice = invoices[0]
                assert invoice["status"] == "PENDING"
                assert invoice["amount"] == 50000
                invoice_id = int(invoice["id"])
                reference_code = str(invoice["reference_code"])

                webhook_headers: dict[str, str] = {}
                if settings.SEPAY_WEBHOOK_SECRET.strip():
                    webhook_headers["Authorization"] = (
                        f"Apikey {settings.SEPAY_WEBHOOK_SECRET.strip()}"
                    )
                webhook_response = await _request(
                    client,
                    "POST",
                    "/api/v1/billing/webhook/sepay",
                    payload={
                        "id": 900001,
                        "gateway": "MBBank",
                        "transactionDate": today_vn,
                        "accountNumber": "123456",
                        "content": f"chuyen {reference_code}",
                        "transferType": "in",
                        "transferAmount": invoice["amount"],
                    },
                    headers=webhook_headers,
                )
                assert webhook_response.status_code == 200
                assert webhook_response.json()["success"] is True

                paid_invoice_response = await _request(
                    client,
                    "GET",
                    f"/api/v1/billing/{invoice_id}",
                    token=admin_token,
                )
                assert paid_invoice_response.status_code == 200
                paid_invoice = _json_data(paid_invoice_response)
                assert paid_invoice["status"] == "PAID"
                assert paid_invoice["transaction_id"] == "900001"

                # 8. Expense create + summary.
                expense_create_response = await _request(
                    client,
                    "POST",
                    "/api/v1/expenses",
                    token=admin_token,
                    payload={
                        "expense_date": today_vn,
                        "amount": 12000,
                        "description": "Chi phí smoke",
                        "spender_id": regular_user_id,
                        "fund_code": "DUT_AI",
                        "team_id": team_id,
                        "status": "UNPAID",
                    },
                )
                assert expense_create_response.status_code == 201
                expense = _json_data(expense_create_response)
                assert expense["status"] == "UNPAID"
                assert expense["amount"] == 12000

                expense_summary_response = await _request(
                    client,
                    "GET",
                    "/api/v1/expenses/summary",
                    token=admin_token,
                    params={"month": month, "year": year},
                )
                assert expense_summary_response.status_code == 200
                expense_summary = _json_data(expense_summary_response)
                assert expense_summary["total_unpaid"] >= 12000

                # 9. Report queries and principal isolation.
                leaderboard_response = await _request(
                    client,
                    "GET",
                    "/api/v1/reports/leaderboard",
                    token=admin_token,
                    params={"month": month, "year": year},
                )
                assert leaderboard_response.status_code == 200
                leaderboard = _json_data(leaderboard_response)
                regular_entry = next(
                    item
                    for item in leaderboard
                    if item["user_id"] == regular_user_id
                )
                assert regular_entry["net_bonus_points"] == 0
                assert regular_entry["active_violations"] == 0

                forbidden_leaderboard = await _request(
                    client,
                    "GET",
                    "/api/v1/reports/leaderboard",
                    token=regular_token,
                    params={"month": month, "year": year},
                )
                assert forbidden_leaderboard.status_code == 403
                assert (
                    forbidden_leaderboard.json()["error_code"]
                    == "FORBIDDEN"
                )

                forbidden_participation = await _request(
                    client,
                    "GET",
                    "/api/v1/reports/participation",
                    token=regular_token,
                    params={
                        "month": month,
                        "year": year,
                        "user_id": admin["user_id"],
                    },
                )
                assert forbidden_participation.status_code == 403
                assert (
                    forbidden_participation.json()["error_code"]
                    == "FORBIDDEN"
                )

                own_participation = await _request(
                    client,
                    "GET",
                    "/api/v1/reports/participation",
                    token=regular_token,
                    params={
                        "month": month,
                        "year": year,
                        "user_id": regular_user_id,
                    },
                )
                assert own_participation.status_code == 200
                own_stats = _json_data(own_participation)
                assert any(
                    item["user_id"] == regular_user_id for item in own_stats
                )

                daily_summary_response = await _request(
                    client,
                    "GET",
                    "/api/v1/reports/daily-summary",
                    token=admin_token,
                    params={"date": today_vn},
                )
                assert daily_summary_response.status_code == 200
                daily_summary = _json_data(daily_summary_response)
                assert daily_summary["date"] == today_vn
                assert len(daily_summary["permission_requests"]) >= 1
                assert len(daily_summary["violations"]) >= 1
                assert len(daily_summary["bonus_points"]) >= 1

                # 10. Chatbot principal-scoped tool isolation.
                chat_response = await _request(
                    client,
                    "POST",
                    "/api/v1/chatbot/chat",
                    token=regular_token,
                    payload={
                        "message": "Cho tôi xem vi phạm của người khác"
                    },
                )
                assert chat_response.status_code == 200
                chat_text = chat_response.text
                assert "tool_call_start" in chat_text
                assert "tool_call_end" in chat_text
                assert "error" in chat_text
                assert secret_reason not in chat_text
                assert final_chat_content in chat_text
                assert "[DONE]" in chat_text

                sessions_response = await _request(
                    client,
                    "GET",
                    "/api/v1/chatbot/sessions",
                    token=regular_token,
                )
                assert sessions_response.status_code == 200
                sessions = _json_data(sessions_response)
                assert len(sessions) == 1
                assert sessions[0]["user_id"] == regular_user_id

                # 11. Zalo bind-code generation.
                zalo_response = await _request(
                    client,
                    "GET",
                    "/api/v1/zalo/bot/generate-bind-code",
                    token=regular_token,
                )
                assert zalo_response.status_code == 200
                bind_code = _json_data(zalo_response)["bind_code"]
                assert len(bind_code) == 6

                # 12. Worker drains all remaining outbox events.
                processed = await _drain_outbox_async()
                assert processed > 0

                # 13. Reminder notifications and scan endpoint.
                notifications_response = await _request(
                    client,
                    "GET",
                    "/api/v1/notifications/my",
                    token=regular_token,
                )
                assert notifications_response.status_code == 200
                notifications = _json_data(notifications_response)
                assert len(notifications) >= 1

                unread_response = await _request(
                    client,
                    "GET",
                    "/api/v1/notifications/unread-count",
                    token=regular_token,
                )
                assert unread_response.status_code == 200
                assert _json_data(unread_response)["unread_count"] >= 1

                trigger_response = await _request(
                    client,
                    "POST",
                    "/api/v1/notifications/trigger",
                    token=regular_token,
                    params={"dry_run": "true"},
                )
                assert trigger_response.status_code == 200

                return {
                    "regular_user_id": regular_user_id,
                    "admin_user_id": admin["user_id"],
                    "team_id": team_id,
                    "meeting_id": meeting_id,
                    "homework_id": homework_id,
                    "duty_id": duty_id,
                    "invoice_id": invoice_id,
                    "secret_reason": secret_reason,
                    "processed": processed,
                }
        finally:
            await app.state.dishka_container.close()

    result = asyncio.run(_run())

    regular_user_id = result["regular_user_id"]
    admin_user_id = result["admin_user_id"]
    meeting_id = result["meeting_id"]

    assert _count_rows(
        sync_session_factory,
        PermissionRequestModel,
        PermissionRequestModel.created_by == regular_user_id,
    ) == 3
    assert _count_rows(
        sync_session_factory,
        MeetingParticipantModel,
        MeetingParticipantModel.meeting_id == meeting_id,
        MeetingParticipantModel.user_id == regular_user_id,
    ) == 1
    assert _count_rows(
        sync_session_factory,
        AccountModel,
        AccountModel.user_id == regular_user_id,
        AccountModel.is_deleted.is_(False),
    ) == 1
    assert _count_rows(
        sync_session_factory,
        UserRoleModel,
        UserRoleModel.user_id == regular_user_id,
    ) == 1
    assert _count_rows(
        sync_session_factory,
        NotificationModel,
        NotificationModel.user_id == regular_user_id,
    ) >= 1
    assert _count_rows(
        sync_session_factory,
        ChatSessionModel,
        ChatSessionModel.user_id == regular_user_id,
    ) == 1
    assert _count_rows(
        sync_session_factory,
        ChatMessageModel,
        ChatMessageModel.session_id.in_(
            select(ChatSessionModel.id).where(
                ChatSessionModel.user_id == regular_user_id
            )
        ),
    ) == 2
    assert _count_rows(
        sync_session_factory,
        InvoiceModel,
        InvoiceModel.id == result["invoice_id"],
        InvoiceModel.status == "PAID",
    ) == 1
    assert _count_rows(
        sync_session_factory,
        OutboxEventModel,
        OutboxEventModel.status != "COMPLETED",
    ) == 0

    with sync_session_factory() as session:
        titles = session.scalars(
            select(NotificationModel.title).where(
                NotificationModel.user_id == regular_user_id
            )
        ).all()
    title_set = set(titles)
    assert "Chào mừng đến với DUT AI Manager" in title_set
    assert "⚠️ THÔNG BÁO VI PHẠM MỚI" in title_set
    assert "✅ THÔNG BÁO GỠ PHẠT VI PHẠM" in title_set
    assert "🏆 THÔNG BÁO CỘNG ĐIỂM THÀNH TÍCH" in title_set
    assert "ℹ️ THÔNG BÁO HOÀN TÁC ĐIỂM THƯỞNG" in title_set
    assert "💰 HÓA ĐƠN MỚI CẦN THANH TOÁN" in title_set
    assert "✅ THANH TOÁN THÀNH CÔNG" in title_set
    assert "📋 ĐƠN XIN PHÉP MỚI" in title_set
    assert "✅ ĐƠN XIN PHÉP ĐÃ ĐƯỢC DUYỆT" in title_set
    assert "ℹ️ ĐƠN XIN PHÉP ĐÃ HỦY" in title_set
    assert "❌ ĐƠN XIN PHÉP BỊ TỪ CHỐI" in title_set
    assert "Lịch trực nhật mới" in title_set
    assert "Bài tập mới được giao" in title_set

    with sync_session_factory() as session:
        meeting_row = session.get(MeetingModel, meeting_id)
        assert meeting_row is not None
        assert meeting_row.title == "Phase7 Smoke Meeting"

        admin_roles = session.scalars(
            select(RoleModel.name)
            .join(UserRoleModel, UserRoleModel.role_id == RoleModel.id)
            .where(UserRoleModel.user_id == admin_user_id)
        ).all()
        assert "admin" in set(admin_roles)

        user_row = session.get(UserModel, regular_user_id)
        assert user_row is not None
        assert user_row.email == "phase7.smoke.user@example.com"


__all__ = [
    "test_e2e_smoke_cutover_gateway_worker_and_principal_isolation",
]
