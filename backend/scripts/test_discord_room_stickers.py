"""Test script: send sample notifications per category with random Discord custom emojis to a room.

Usage (from ``backend/``):
    uv run python scripts/test_discord_room_stickers.py
    uv run python scripts/test_discord_room_stickers.py --room-id 123456789012345678
    uv run python scripts/test_discord_room_stickers.py --per-category 2 --delay 1.0
"""

from __future__ import annotations

import argparse
import asyncio
import sys
from pathlib import Path

# Ensure `app` is importable when executed directly as `python scripts/...`
_BACKEND_DIR = Path(__file__).resolve().parent.parent
if str(_BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(_BACKEND_DIR))

from app.core.config import settings  # noqa: E402
from app.shared.infrastructure.discord_service import DiscordService  # noqa: E402
from app.shared.infrastructure.notification.discord_channel import (  # noqa: E402
    DEFAULT_CATEGORY_EMOJIS,
    DiscordNotificationChannel,
)
from app.shared.infrastructure.notification_payload import (  # noqa: E402
    NotificationCategory,
    NotificationLevel,
    NotificationPayload,
)

SAMPLE_NOTIFICATIONS: dict[NotificationCategory, list[dict[str, object]]] = {
    NotificationCategory.BONUS_POINT: [
        {
            "title": "🌟 [TEST #1] CỘNG ĐIỂM THƯỞNG",
            "content": "Chúc mừng thành viên nhận +5 điểm thưởng vì hoàn thành xuất sắc bài tập tuần!",
            "level": NotificationLevel.SUCCESS,
            "action_url": "/bonus-points",
            "fields": [
                {"name": "👤 Thành viên", "value": "Nguyễn Văn A", "inline": True},
                {"name": "🎯 Điểm cộng", "value": "+5 điểm", "inline": True},
            ],
        },
        {
            "title": "🌟 [TEST #2] CỘNG ĐIỂM THƯỞNG",
            "content": "Ghi nhận +3 điểm thưởng hỗ trợ chia sẻ kiến thức trong buổi sinh hoạt.",
            "level": NotificationLevel.SUCCESS,
            "action_url": "/bonus-points",
            "fields": [
                {"name": "👤 Thành viên", "value": "Trần Thị B", "inline": True},
                {"name": "🎯 Điểm cộng", "value": "+3 điểm", "inline": True},
            ],
        },
    ],
    NotificationCategory.VIOLATION: [
        {
            "title": "⚠️ [TEST #1] GHI NHẬN VI PHẠM",
            "content": "Phát hiện 1 lượt vắng sinh hoạt không phép cần xử lý.",
            "level": NotificationLevel.CRITICAL,
            "action_url": "/violations",
            "fields": [
                {"name": "👤 Thành viên", "value": "Lê Văn C", "inline": True},
                {"name": "📌 Lý do", "value": "Vắng không phép", "inline": True},
            ],
        },
        {
            "title": "⚠️ [TEST #2] GHI NHẬN VI PHẠM",
            "content": "Bài tập tuần này đã quá hạn nộp và chưa có đơn xin gia hạn.",
            "level": NotificationLevel.WARNING,
            "action_url": "/violations",
            "fields": [
                {"name": "👤 Thành viên", "value": "Phạm Thị D", "inline": True},
                {"name": "📌 Lý do", "value": "Quá hạn bài tập", "inline": True},
            ],
        },
    ],
    NotificationCategory.BILLING: [
        {
            "title": "💳 [TEST #1] HÓA ĐƠN QUỸ CLB",
            "content": "Hóa đơn quỹ tháng này đã được tạo. Vui lòng hoàn tất chuyển khoản đúng hạn.",
            "level": NotificationLevel.INFO,
            "action_url": "/billing",
            "fields": [
                {"name": "💰 Số tiền", "value": "50.000đ", "inline": True},
                {"name": "⏰ Hạn thanh toán", "value": "30/12/2026", "inline": True},
            ],
        },
        {
            "title": "💳 [TEST #2] NHẮC THANH TOÁN QUỸ",
            "content": "Còn 2 ngày nữa là hết hạn đóng quỹ CLB tháng này.",
            "level": NotificationLevel.WARNING,
            "action_url": "/billing",
            "fields": [
                {"name": "💰 Số tiền", "value": "50.000đ", "inline": True},
                {"name": "📌 Trạng thái", "value": "Chưa thanh toán", "inline": True},
            ],
        },
    ],
    NotificationCategory.HOMEWORK: [
        {
            "title": "📚 [TEST #1] BÀI TẬP MỚI ĐƯỢC GIAO",
            "content": "Bạn vừa được giao bài tập mới: Xây dựng Pipeline RAG cơ bản.",
            "level": NotificationLevel.INFO,
            "action_url": "/homeworks",
            "fields": [
                {"name": "⏰ Hạn nộp", "value": "23:59 Chủ nhật", "inline": True},
                {"name": "📂 Chủ đề", "value": "LLM & RAG", "inline": True},
            ],
        },
        {
            "title": "📚 [TEST #2] NHẮC HẠN NỘP BÀI TẬP",
            "content": "Còn 24 giờ nữa là hết hạn nộp bài tập tuần này. Kiểm tra lại repo trước khi nộp nhé!",
            "level": NotificationLevel.WARNING,
            "action_url": "/homeworks",
            "fields": [
                {"name": "⏰ Hạn nộp", "value": "23:59 ngày mai", "inline": True},
                {"name": "📌 Trạng thái", "value": "Chưa nộp", "inline": True},
            ],
        },
    ],
    NotificationCategory.MEETING: [
        {
            "title": "📅 [TEST #1] BUỔI SINH HOẠT MỚI",
            "content": "Buổi sinh hoạt tuần này: Thực hành Fine-tuning LLM tại phòng Lab.",
            "level": NotificationLevel.INFO,
            "action_url": "/meetings",
            "fields": [
                {"name": "🕒 Thời gian", "value": "17:30 - 19:30 Thứ 3", "inline": True},
                {"name": "📍 Địa điểm", "value": "Lab DUT AI", "inline": True},
            ],
        },
        {
            "title": "📅 [TEST #2] NHẮC LỊCH SINH HOẠT",
            "content": "Còn 30 phút nữa đến giờ điểm danh buổi sinh hoạt. Mọi người nhớ đến đúng giờ nhé!",
            "level": NotificationLevel.INFO,
            "action_url": "/meetings",
            "fields": [
                {"name": "🕒 Bắt đầu", "value": "17:30 hôm nay", "inline": True},
                {"name": "✅ Điểm danh", "value": "Mở tại phòng Lab", "inline": True},
            ],
        },
    ],
    NotificationCategory.PERMISSION_REQUEST: [
        {
            "title": "📋 [TEST #1] ĐƠN XIN PHÉP MỚI: XIN ĐI TRỄ",
            "content": "Thành viên Nguyễn Văn A vừa nộp 01 đơn xin phép đi trễ.",
            "level": NotificationLevel.WARNING,
            "action_url": "/permissions",
            "fields": [
                {"name": "👤 Người yêu cầu", "value": "Nguyễn Văn A", "inline": True},
                {"name": "📝 Lý do", "value": "Kẹt xe đột xuất", "inline": False},
            ],
        },
        {
            "title": "📋 [TEST #2] ĐƠN XIN PHÉP MỚI: VẮNG SINH HOẠT",
            "content": "Thành viên Trần Thị B vừa nộp 01 đơn xin vắng sinh hoạt.",
            "level": NotificationLevel.WARNING,
            "action_url": "/permissions",
            "fields": [
                {"name": "👤 Người yêu cầu", "value": "Trần Thị B", "inline": True},
                {"name": "📝 Lý do", "value": "Trùng lịch thi giữa kỳ", "inline": False},
            ],
        },
    ],
    NotificationCategory.DUTY: [
        {
            "title": "🧹 [TEST #1] PHÂN CÔNG TRỰC NHẬT PHÒNG LAB",
            "content": "Nhóm bạn được phân công trực nhật phòng Lab sau buổi sinh hoạt tuần này.",
            "level": NotificationLevel.INFO,
            "action_url": "/duties",
            "fields": [
                {"name": "👥 Nhóm trực", "value": "Team Gen 2 - Thứ 3", "inline": True},
                {"name": "📅 Ngày trực", "value": "22/12/2026", "inline": True},
            ],
        },
        {
            "title": "🧹 [TEST #2] NHẮC NỘP ẢNH TRỰC NHẬT",
            "content": "Nhớ chụp ảnh minh chứng và nộp trên hệ thống sau khi dọn dẹp phòng Lab nhé!",
            "level": NotificationLevel.WARNING,
            "action_url": "/duties",
            "fields": [
                {"name": "👥 Nhóm trực", "value": "Team Gen 2 - Thứ 3", "inline": True},
                {"name": "📌 Trạng thái", "value": "Chưa nộp minh chứng", "inline": True},
            ],
        },
    ],
    NotificationCategory.SYSTEM: [
        {
            "title": "🔔 [TEST #1] THÔNG BÁO HỆ THỐNG",
            "content": "Hệ thống DUT AI Manager vừa cập nhật tính năng thông báo mới.",
            "level": NotificationLevel.INFO,
            "action_url": "/",
        },
        {
            "title": "🔔 [TEST #2] BẢO TRÌ ĐỊNH KỲ",
            "content": "Hệ thống sẽ bảo trì nhanh trong 5 phút vào lúc 00:00 tối nay.",
            "level": NotificationLevel.INFO,
            "action_url": "/",
        },
    ],
}


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Gửi thông báo test kèm random custom emoji vào Discord room."
    )
    parser.add_argument(
        "--room-id",
        default=settings.DISCORD_PERMISSION_ROOM_ID,
        help="Discord channel/room ID (mặc định lấy DISCORD_PERMISSION_ROOM_ID từ .env).",
    )
    parser.add_argument(
        "--guild-id",
        default=settings.DISCORD_GUILD_ID,
        help="Discord server/guild ID (mặc định lấy DISCORD_GUILD_ID từ .env).",
    )
    parser.add_argument(
        "--per-category",
        type=int,
        default=2,
        help="Số lượng thông báo gửi cho mỗi category (mặc định: 2).",
    )
    parser.add_argument(
        "--delay",
        type=float,
        default=1.0,
        help="Thời gian nghỉ (giây) giữa mỗi tin nhắn để tránh rate limit (mặc định: 1.0).",
    )
    return parser.parse_args()


def _report_missing_emojis(guild_emojis: dict[str, tuple[str, bool]]) -> None:
    missing: list[str] = []
    for names in DEFAULT_CATEGORY_EMOJIS.values():
        for name in names:
            if not DiscordService._lookup_normalized(guild_emojis, name) and name not in missing:
                missing.append(name)
    if missing:
        print(f"⚠️ Các emoji chưa tìm thấy trên server: {', '.join(missing)}")


async def _send_category_samples(
    channel: DiscordNotificationChannel,
    *,
    room_id: str,
    category: NotificationCategory,
    samples: list[dict[str, object]],
    per_category: int,
    delay: float,
) -> tuple[int, int]:
    pool = DEFAULT_CATEGORY_EMOJIS.get(category, ())
    print(f"\n--- Category: {category.value} ({len(pool)} emojis) ---")
    sent_ok = 0
    sent_fail = 0

    for idx in range(per_category):
        sample = samples[idx % len(samples)]
        payload = NotificationPayload(
            user_id=0,
            title=str(sample["title"]),
            content=str(sample["content"]),
            category=category,
            level=sample["level"],  # type: ignore[arg-type]
            action_url=str(sample["action_url"]),
            fields=sample.get("fields"),  # type: ignore[arg-type]
        )
        result = await channel.send_room(room_id=room_id, payload=payload)
        if result.success:
            sent_ok += 1
            print(f"  ✅ [{idx + 1}/{per_category}] {payload.title} -> {result.status}")
        else:
            sent_fail += 1
            print(
                f"  ❌ [{idx + 1}/{per_category}] {payload.title} -> "
                f"{result.status}: {result.error_message}"
            )
        if delay > 0:
            await asyncio.sleep(delay)

    return sent_ok, sent_fail


async def main() -> int:
    args = parse_args()
    room_id = (args.room_id or "").strip()
    guild_id = (args.guild_id or "").strip()

    if not settings.DISCORD_BOT_TOKEN.strip():
        print("❌ Thiếu DISCORD_BOT_TOKEN trong .env.")
        return 1
    if not room_id:
        print(
            "❌ Thiếu room ID. Hãy truyền --room-id hoặc cấu hình "
            "DISCORD_PERMISSION_ROOM_ID trong .env."
        )
        return 1
    if guild_id:
        settings.DISCORD_GUILD_ID = guild_id

    discord_service = DiscordService()
    channel = DiscordNotificationChannel(discord_service)

    try:
        print(f"🔎 Đang lấy danh sách custom emoji từ Discord server (room_id={room_id})...")
        guild_emojis = await discord_service.get_guild_emojis(
            guild_id=guild_id or None,
            force_refresh=True,
        )
        print(f"✅ Tìm thấy {len(guild_emojis)} custom emoji trên server.")
        _report_missing_emojis(guild_emojis)

        total_ok = 0
        total_fail = 0
        for category, samples in SAMPLE_NOTIFICATIONS.items():
            ok, fail = await _send_category_samples(
                channel,
                room_id=room_id,
                category=category,
                samples=samples,
                per_category=args.per_category,
                delay=args.delay,
            )
            total_ok += ok
            total_fail += fail

        print(f"\n📊 Hoàn tất: {total_ok} thành công, {total_fail} thất bại.")
        return 0 if total_fail == 0 else 1
    finally:
        if discord_service._session and not discord_service._session.closed:
            await discord_service._session.close()


if __name__ == "__main__":
    raise SystemExit(asyncio.run(main()))
