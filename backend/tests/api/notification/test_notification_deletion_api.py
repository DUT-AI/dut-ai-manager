"""API tests for notification deletion and housekeeping endpoints."""

from __future__ import annotations

from datetime import UTC, datetime

from app.reminder.infrastructure.model import NotificationModel
from app.user.infrastructure.model import UserModel


def test_notification_deletion_api_flows(
    admin_client, db_session, mock_current_user
):
    user_id = mock_current_user.id
    other_user = (
        db_session.query(UserModel).filter(UserModel.id != user_id).first()
    )
    assert other_user is not None, "Cần có user thứ hai trong DB"
    other_user_id = other_user.id

    now = datetime.now(UTC)

    n1 = NotificationModel(
        user_id=user_id,
        title="My Unread Notification",
        content="Testing delete",
        is_read=False,
        created_at=now,
    )
    n2 = NotificationModel(
        user_id=user_id,
        title="My Read Notification 1",
        content="Testing read-all delete 1",
        is_read=True,
        read_at=now,
        created_at=now,
    )
    n3 = NotificationModel(
        user_id=user_id,
        title="My Read Notification 2",
        content="Testing read-all delete 2",
        is_read=True,
        read_at=now,
        created_at=now,
    )
    n4 = NotificationModel(
        user_id=other_user_id,
        title="Other User Read Notification",
        content="Should not be deleted",
        is_read=True,
        read_at=now,
        created_at=now,
    )
    db_session.add_all([n1, n2, n3, n4])
    db_session.commit()
    n1_id, n2_id, n3_id, n4_id = n1.id, n2.id, n3.id, n4.id

    try:
        res_other = admin_client.delete(f"/api/v1/notifications/{n4_id}")
        assert res_other.status_code == 404

        res_own = admin_client.delete(f"/api/v1/notifications/{n1_id}")
        assert res_own.status_code == 200
        assert res_own.json()["data"] is True
        db_session.expire_all()
        assert db_session.get(NotificationModel, n1_id) is None

        res_again = admin_client.delete(f"/api/v1/notifications/{n1_id}")
        assert res_again.status_code == 404

        res_read_all = admin_client.delete("/api/v1/notifications/read-all")
        assert res_read_all.status_code == 200
        deleted_count = res_read_all.json()["data"]
        assert deleted_count >= 2
        db_session.expire_all()
        assert db_session.get(NotificationModel, n2_id) is None
        assert db_session.get(NotificationModel, n3_id) is None
        assert db_session.get(NotificationModel, n4_id) is not None

        res_hk = admin_client.post(
            "/api/v1/notifications/housekeeping?retention_days=30"
        )
        assert res_hk.status_code == 200
        assert isinstance(res_hk.json()["data"], int)
    finally:
        leftover = db_session.get(NotificationModel, n4_id)
        if leftover is not None:
            db_session.delete(leftover)
            db_session.commit()
