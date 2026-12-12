import contextvars

from dishka import AsyncContainer

_request_container_context: contextvars.ContextVar[AsyncContainer | None] = (
    contextvars.ContextVar("request_container_context", default=None)
)

_app_container: AsyncContainer | None = None


def set_app_container(container: AsyncContainer) -> None:
    global _app_container
    _app_container = container


def get_app_container() -> AsyncContainer | None:
    return _app_container


def set_request_container(container: AsyncContainer):
    return _request_container_context.set(container)


def get_request_container() -> AsyncContainer | None:
    return _request_container_context.get()
