"""Unit tests for the billing command handlers (CQRS application layer).

The legacy ``app.billing.application.use_cases`` module was replaced by
per-command handlers under ``app/billing/application/commands/`` plus the
``AsyncUnitOfWork`` contract, so every test drives the modern handler with an
in-memory repository, a real read projection and the shared
``FakeAsyncUnitOfWork`` double.
"""

from datetime import date
from unittest.mock import AsyncMock, MagicMock

import pytest

from app.billing.application.commands.create_invoice import (
    CreateInvoiceCommandHandler,
)
from app.billing.application.commands.generate_violation_invoices import (
    GenerateViolationInvoicesCommandHandler,
)
from app.billing.application.commands.update_invoice import (
    UpdateInvoiceCommandHandler,
)
from app.billing.contracts import InvoiceCreatedEvent
from app.billing.domain.entity import (
    FundCode,
    Invoice,
    InvoiceItem,
    InvoiceItemType,
    InvoiceStatus,
)
from app.billing.schemas import (
    InvoiceCreate,
    InvoiceItemCreate,
    InvoiceResponseDto,
    InvoiceUpdate,
    MonthlyInvoiceCreate,
)
from app.core.principal import AuthPrincipal, PrincipalType
from app.shared.domain.exceptions import EntityNotFoundError, ValidationDomainError
from app.team.contracts import TeamSummaryDto
from app.user.contracts import UserSummaryDto
from tests.fixtures.async_uow import FakeAsyncUnitOfWork


class FakeInvoiceRepository:
    """In-memory stand-in for :class:`InvoiceRepositoryPort`."""

    def __init__(self, invoices: list[Invoice] | None = None) -> None:
        self.stored: dict[int, Invoice] = {}
        self.added: list[Invoice] = []
        self.updated: list[Invoice] = []
        self._next_id = 1
        for invoice in invoices or []:
            self.stored[int(invoice.id)] = invoice
            self._next_id = max(self._next_id, int(invoice.id) + 1)

    async def add(self, invoice: Invoice) -> Invoice:
        invoice.assign_id(self._next_id)
        self._next_id += 1
        self.stored[int(invoice.id)] = invoice
        self.added.append(invoice)
        return invoice

    async def update(self, invoice: Invoice) -> Invoice:
        self.stored[int(invoice.id)] = invoice
        self.updated.append(invoice)
        return invoice

    async def get_by_id(self, invoice_id: int) -> Invoice | None:
        return self.stored.get(invoice_id)


class FakeReadPort:
    """Projects persisted aggregates through the real ``InvoiceResponseDto``."""

    def __init__(self, repository: FakeInvoiceRepository) -> None:
        self._repository = repository

    async def get_invoice_by_id(self, invoice_id: int) -> InvoiceResponseDto | None:
        invoice = self._repository.stored.get(invoice_id)
        if invoice is None:
            return None
        return InvoiceResponseDto.from_domain(invoice)


@pytest.fixture
def invoice_repository() -> FakeInvoiceRepository:
    return FakeInvoiceRepository()


@pytest.fixture
def read_port(invoice_repository: FakeInvoiceRepository) -> FakeReadPort:
    return FakeReadPort(invoice_repository)


@pytest.fixture
def uow() -> FakeAsyncUnitOfWork:
    return FakeAsyncUnitOfWork()


@pytest.fixture
def actor() -> AuthPrincipal:
    return AuthPrincipal(
        actor_id=99,
        actor_type=PrincipalType.USER,
        name="Admin",
        is_superuser=True,
    )


def _pending_invoice(**overrides: object) -> Invoice:
    data: dict = {
        "id": 1,
        "user_id": 10,
        "team_id": 5,
        "amount": 20000,
        "reference_code": "DUT123456",
        "billing_period": date(2026, 9, 1),
        "status": InvoiceStatus.PENDING,
        "items": [
            InvoiceItem(
                id=7,
                invoice_id=1,
                item_type=InvoiceItemType.VIOLATION,
                amount=20000,
            )
        ],
    }
    data.update(overrides)
    return Invoice(**data)


# ==============================================================================
# Invoice aggregate — fund codes replace the legacy team mandate
# ==============================================================================


def test_invoice_defaults_to_fund_code_and_optional_team():
    """Fund code is the mandatory money bucket; the team link is optional."""
    invoice = Invoice(
        user_id=1,
        amount=50000,
        reference_code="DUT123456",
        billing_period=date(2026, 9, 1),
    )
    assert invoice.team_id is None
    assert invoice.fund_code == FundCode.DUT_AI.value

    scoped = Invoice.create(
        user_id=1,
        fund_code=FundCode.DUT_MAKER.value,
        billing_period=date(2026, 9, 1),
        items=[InvoiceItem(item_type=InvoiceItemType.FUND, amount=50000)],
        reference_code=" DUT123456 ",
    )
    assert scoped.fund_code == FundCode.DUT_MAKER.value
    assert scoped.reference_code == "DUT123456"
    assert scoped.amount == 50000


def test_invoice_create_requires_items_and_positive_total():
    """An invoice without lines or with a zero total is a domain violation."""
    with pytest.raises(ValidationDomainError):
        Invoice.create(
            user_id=1,
            fund_code=FundCode.DUT_AI.value,
            billing_period=date(2026, 9, 1),
            items=[],
            reference_code="DUT123456",
        )

    with pytest.raises(ValidationDomainError):
        Invoice.create(
            user_id=1,
            fund_code=FundCode.DUT_AI.value,
            billing_period=date(2026, 9, 1),
            items=[InvoiceItem(item_type=InvoiceItemType.FUND, amount=0)],
            reference_code="DUT123456",
        )


# ==============================================================================
# CreateInvoiceCommandHandler
# ==============================================================================


@pytest.mark.asyncio
async def test_create_invoice_custom_violation_amount(
    invoice_repository: FakeInvoiceRepository,
    read_port: FakeReadPort,
    uow: FakeAsyncUnitOfWork,
    actor: AuthPrincipal,
) -> None:
    """A custom VIOLATION line keeps the amount chosen by the operator."""
    handler = CreateInvoiceCommandHandler(invoice_repository, uow, read_port)

    invoices = await handler.execute(
        InvoiceCreate(
            items=[
                InvoiceItemCreate(
                    item_type=InvoiceItemType.VIOLATION,
                    amount=10000,
                    note="Custom",
                )
            ],
            billing_period=date(2026, 9, 1),
            user_id=1,
            team_id=5,
        ),
        actor,
    )

    assert len(invoices) == 1
    assert invoices[0].amount == 10000
    assert invoices[0].items[0].amount == 10000
    assert invoices[0].items[0].item_type == InvoiceItemType.VIOLATION

    stored = invoice_repository.stored[invoices[0].id]
    assert stored.team_id == 5
    assert stored.created_by == actor.actor_id
    assert stored.fund_code == FundCode.DUT_AI.value
    assert uow.commits == 1
    assert uow.tracked_types == ["billing"]
    assert len(uow.events_of(InvoiceCreatedEvent)) == 1
    assert uow.events_of(InvoiceCreatedEvent)[0].amount == 10000


@pytest.mark.asyncio
async def test_create_invoice_for_many_users(
    invoice_repository: FakeInvoiceRepository,
    read_port: FakeReadPort,
    uow: FakeAsyncUnitOfWork,
    actor: AuthPrincipal,
) -> None:
    """One aggregate per target member, duplicate ids collapsed."""
    handler = CreateInvoiceCommandHandler(invoice_repository, uow, read_port)

    invoices = await handler.execute(
        InvoiceCreate(
            user_ids=[10, 11, 10],
            items=[
                InvoiceItemCreate(item_type=InvoiceItemType.FUND, amount=50000)
            ],
            billing_period=date(2026, 10, 1),
        ),
        actor,
    )

    assert [dto.user_id for dto in invoices] == [10, 11]
    assert [dto.amount for dto in invoices] == [50000, 50000]
    assert len(invoice_repository.added) == 2
    assert uow.commits == 1


@pytest.mark.asyncio
async def test_create_invoice_defaults_violation_price(
    invoice_repository: FakeInvoiceRepository,
    read_port: FakeReadPort,
    uow: FakeAsyncUnitOfWork,
    actor: AuthPrincipal,
) -> None:
    """A VIOLATION line without amount falls back to the configured penalty."""
    handler = CreateInvoiceCommandHandler(invoice_repository, uow, read_port)

    invoices = await handler.execute(
        InvoiceCreate(
            user_id=1,
            items=[InvoiceItemCreate(item_type=InvoiceItemType.VIOLATION)],
            billing_period=date(2026, 9, 1),
        ),
        actor,
    )

    assert invoices[0].amount == 20000
    assert invoices[0].items[0].amount == 20000


@pytest.mark.asyncio
async def test_create_invoice_requires_at_least_one_member(
    invoice_repository: FakeInvoiceRepository,
    read_port: FakeReadPort,
    uow: FakeAsyncUnitOfWork,
    actor: AuthPrincipal,
) -> None:
    """Empty targets are rejected before any aggregate is built."""
    handler = CreateInvoiceCommandHandler(invoice_repository, uow, read_port)

    with pytest.raises(ValidationDomainError) as exc_info:
        await handler.execute(
            InvoiceCreate(
                user_ids=[],
                items=[
                    InvoiceItemCreate(item_type=InvoiceItemType.FUND, amount=50000)
                ],
                billing_period=date(2026, 9, 1),
            ),
            actor,
        )

    assert "chọn ít nhất 1 thành viên" in exc_info.value.message.lower()
    assert invoice_repository.added == []


@pytest.mark.asyncio
async def test_create_invoice_rejects_non_positive_total(
    invoice_repository: FakeInvoiceRepository,
    read_port: FakeReadPort,
    uow: FakeAsyncUnitOfWork,
    actor: AuthPrincipal,
) -> None:
    """Zero-value non-violation lines cannot produce an invoice."""
    handler = CreateInvoiceCommandHandler(invoice_repository, uow, read_port)

    with pytest.raises(ValidationDomainError):
        await handler.execute(
            InvoiceCreate(
                user_id=1,
                items=[InvoiceItemCreate(item_type=InvoiceItemType.OTHER, amount=0)],
                billing_period=date(2026, 9, 1),
            ),
            actor,
        )

    assert invoice_repository.added == []
    assert uow.commits == 0


@pytest.mark.asyncio
async def test_create_invoice_requires_read_projection(
    invoice_repository: FakeInvoiceRepository,
    uow: FakeAsyncUnitOfWork,
    actor: AuthPrincipal,
) -> None:
    """A missing read projection surfaces as ``EntityNotFoundError``."""
    empty_read_port = MagicMock()
    empty_read_port.get_invoice_by_id = AsyncMock(return_value=None)
    handler = CreateInvoiceCommandHandler(
        invoice_repository, uow, empty_read_port
    )

    with pytest.raises(EntityNotFoundError):
        await handler.execute(
            InvoiceCreate(
                user_id=1,
                items=[
                    InvoiceItemCreate(item_type=InvoiceItemType.FUND, amount=50000)
                ],
                billing_period=date(2026, 9, 1),
            ),
            actor,
        )

    assert len(invoice_repository.added) == 1


# ==============================================================================
# UpdateInvoiceCommandHandler
# ==============================================================================


@pytest.mark.asyncio
async def test_update_invoice_custom_violation_amount(
    uow: FakeAsyncUnitOfWork,
    actor: AuthPrincipal,
) -> None:
    """Replacing the lines recalculates the invoice total."""
    invoice_repository = FakeInvoiceRepository([_pending_invoice()])
    handler = UpdateInvoiceCommandHandler(
        invoice_repository, uow, FakeReadPort(invoice_repository)
    )

    updated = await handler.execute(
        1,
        InvoiceUpdate(
            items=[
                InvoiceItemCreate(
                    item_type=InvoiceItemType.VIOLATION,
                    amount=10000,
                    note="Test Violation",
                )
            ]
        ),
        actor,
    )

    assert updated.amount == 10000
    assert len(updated.items) == 1
    assert updated.items[0].amount == 10000
    assert updated.items[0].item_type == InvoiceItemType.VIOLATION

    stored = invoice_repository.stored[1]
    assert stored.updated_by == actor.actor_id
    assert stored.version > 1
    assert uow.commits == 1
    assert uow.tracked_types == ["billing"]


@pytest.mark.asyncio
async def test_update_invoice_missing_invoice_raises_entity_not_found(
    invoice_repository: FakeInvoiceRepository,
    read_port: FakeReadPort,
    uow: FakeAsyncUnitOfWork,
    actor: AuthPrincipal,
) -> None:
    handler = UpdateInvoiceCommandHandler(invoice_repository, uow, read_port)

    with pytest.raises(EntityNotFoundError):
        await handler.execute(
            404,
            InvoiceUpdate(
                items=[
                    InvoiceItemCreate(item_type=InvoiceItemType.FUND, amount=50000)
                ]
            ),
            actor,
        )

    assert invoice_repository.updated == []
    assert uow.commits == 0


# ==============================================================================
# GenerateViolationInvoicesCommandHandler
# ==============================================================================


def _violation_query(count: int) -> MagicMock:
    violation_query = MagicMock()
    violation_query.list_unbilled_active_charges = AsyncMock(
        return_value=[MagicMock() for _ in range(count)]
    )
    return violation_query


def _user_query() -> MagicMock:
    user_query = MagicMock()
    user_query.get_summaries_by_ids = AsyncMock(
        return_value={
            10: UserSummaryDto(
                id=10,
                name="Alice",
                email="alice@test.com",
                avatar_url=None,
                timezone="Asia/Ho_Chi_Minh",
                is_active=True,
            )
        }
    )
    return user_query


def _team_query() -> MagicMock:
    team_query = MagicMock()
    team_query.get_team = AsyncMock(
        return_value=TeamSummaryDto(
            id=5,
            team_name="Engineering",
            leader_id=None,
            member_ids=(10,),
        )
    )
    return team_query


@pytest.mark.asyncio
async def test_generate_violation_invoices_executes_for_team_member(
    invoice_repository: FakeInvoiceRepository,
    read_port: FakeReadPort,
    uow: FakeAsyncUnitOfWork,
    actor: AuthPrincipal,
) -> None:
    """Violations + fund fee are combined into one monthly aggregate."""
    handler = GenerateViolationInvoicesCommandHandler(
        invoice_repository,
        uow,
        _violation_query(2),
        _team_query(),
        _user_query(),
        read_port,
    )

    result = await handler.execute(
        MonthlyInvoiceCreate(
            month=9,
            year=2026,
            team_id=5,
            user_ids=[10],
            violation_price=20000,
            fund_amount=50000,
            execute=True,
        ),
        actor,
    )

    assert result.preview.items[0].user_name == "Alice"
    assert result.preview.items[0].violation_count == 2
    assert result.preview.items[0].violation_amount == 40000
    assert result.preview.items[0].total_amount == 90000

    assert len(result.invoices) == 1
    invoice_dto = result.invoices[0]
    assert invoice_dto.user_id == 10
    assert invoice_dto.amount == 90000
    assert invoice_dto.team_id == 5
    assert invoice_dto.team_name == "Engineering"

    stored = invoice_repository.stored[invoice_dto.id]
    assert stored.user_name == "Alice"
    assert stored.billing_period == date(2026, 9, 1)
    assert stored.description == "Hóa đơn tháng 09/2026"
    assert [(i.item_type, i.amount) for i in stored.items] == [
        (InvoiceItemType.VIOLATION, 40000),
        (InvoiceItemType.FUND, 50000),
    ]
    assert uow.commits == 1
    assert uow.tracked_types == ["billing"]


@pytest.mark.asyncio
async def test_generate_violation_invoices_preview_does_not_persist(
    invoice_repository: FakeInvoiceRepository,
    read_port: FakeReadPort,
    uow: FakeAsyncUnitOfWork,
    actor: AuthPrincipal,
) -> None:
    """Dry-run previews the totals without staging any aggregate."""
    handler = GenerateViolationInvoicesCommandHandler(
        invoice_repository,
        uow,
        _violation_query(1),
        _team_query(),
        _user_query(),
        read_port,
    )

    result = await handler.execute(
        MonthlyInvoiceCreate(month=9, year=2026, user_ids=[10]),
        actor,
    )

    assert result.invoices == []
    assert result.preview.items[0].total_amount == 70000
    assert invoice_repository.added == []
    assert uow.commits == 0


@pytest.mark.asyncio
async def test_generate_violation_invoices_requires_members(
    invoice_repository: FakeInvoiceRepository,
    read_port: FakeReadPort,
    uow: FakeAsyncUnitOfWork,
    actor: AuthPrincipal,
) -> None:
    """No target members means the generation is rejected."""
    handler = GenerateViolationInvoicesCommandHandler(
        invoice_repository,
        uow,
        _violation_query(0),
        _team_query(),
        _user_query(),
        read_port,
    )

    with pytest.raises(ValidationDomainError) as exc_info:
        await handler.execute(
            MonthlyInvoiceCreate(month=9, year=2026, user_ids=[]),
            actor,
        )

    assert "chọn ít nhất 1 thành viên" in exc_info.value.message.lower()


@pytest.mark.asyncio
async def test_generate_violation_invoices_rejects_invalid_period(
    invoice_repository: FakeInvoiceRepository,
    read_port: FakeReadPort,
    uow: FakeAsyncUnitOfWork,
    actor: AuthPrincipal,
) -> None:
    """Month/year are validated before any port is called."""
    violation_query = _violation_query(0)
    handler = GenerateViolationInvoicesCommandHandler(
        invoice_repository,
        uow,
        violation_query,
        _team_query(),
        _user_query(),
        read_port,
    )

    with pytest.raises(ValidationDomainError):
        await handler.execute(
            MonthlyInvoiceCreate(month=13, year=2026, user_ids=[10]),
            actor,
        )

    violation_query.list_unbilled_active_charges.assert_not_awaited()
