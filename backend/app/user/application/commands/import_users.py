"""ImportUsersCommandHandler — bulk import users with per-row error reporting."""

from __future__ import annotations

from datetime import UTC, datetime

from loguru import logger

from app.shared.domain.exceptions import DomainError, ValidationDomainError
from app.shared.domain.unit_of_work import AsyncUnitOfWork
from app.user.application.dtos import UserImportResult
from app.user.application.ports import UserRepositoryPort
from app.user.application.user_import_parser import UserImportParser
from app.user.domain.entity import User


class ImportUsersCommandHandler:
    def __init__(
        self,
        repository: UserRepositoryPort,
        unit_of_work: AsyncUnitOfWork,
        parser: UserImportParser | None = None,
    ) -> None:
        self._repository = repository
        self._uow = unit_of_work
        self._parser = parser or UserImportParser()

    async def execute(
        self, *, filename: str | None, content: bytes
    ) -> UserImportResult:
        rows = self._parser.parse_file(filename, content)
        errors: list[str] = []
        success_count = 0
        seen_emails: set[str] = set()

        for row in rows:
            if row.validation_error:
                errors.append(f"Row {row.row_num}: {row.validation_error}")
                continue
            if row.email in seen_emails:
                errors.append(
                    f"Row {row.row_num}: Duplicate email in import file ({row.email})"
                )
                continue

            async with self._uow:
                existing = await self._repository.get_by_email(row.email)
                if existing is not None:
                    errors.append(
                        f"Row {row.row_num}: Email already exists ({row.email})"
                    )
                    continue

                try:
                    user = User.register(
                        name=row.name,
                        email=row.email,
                        phone_number=row.phone_number,
                    )
                    user.created_at = datetime.now(UTC)
                    user.updated_at = datetime.now(UTC)
                    saved = await self._repository.add(user)
                    self._uow.track(saved, aggregate_type="user")
                    await self._uow.commit()
                    seen_emails.add(row.email)
                    success_count += 1
                except (DomainError, Exception) as exc:  # noqa: BLE001
                    message = (
                        exc.message if isinstance(exc, DomainError) else str(exc)
                    )
                    if "validation error" in message.lower():
                        message = "Invalid data format"
                    logger.warning(
                        f"Error importing row {row.row_num}: {message}"
                    )
                    errors.append(f"Row {row.row_num}: {message}")

        if not rows:
            raise ValidationDomainError("File import rỗng")

        return UserImportResult(
            total=len(rows),
            success_count=success_count,
            error_count=len(errors),
            errors=errors,
        )


__all__ = ["ImportUsersCommandHandler"]
