from fastapi import Request, status
from fastapi.responses import JSONResponse
import asyncpg

class FlowerAppException(Exception):
    def __init__(self, message: str, status_code: int = status.HTTP_400_BAD_REQUEST):
        self.message = message
        self.status_code = status_code
        super().__init__(message)

class NotFoundError(FlowerAppException):
    def __init__(self, message: str = "Запрашиваемый ресурс не найден"):
        super().__init__(message=message, status_code=status.HTTP_404_NOT_FOUND)

class InsufficientStockError(FlowerAppException):
    def __init__(self, message: str = "Недостаточно остатков на складе для оформления заказа"):
        super().__init__(message=message, status_code=status.HTTP_409_CONFLICT)

async def app_exception_handler(request: Request, exc: FlowerAppException):
    return JSONResponse(
        status_code=exc.status_code,
        content={"success": False, "error": exc.message}
    )

async def asyncpg_exception_handler(request: Request, exc: asyncpg.PostgresError):

    message = exc.message or "Значение параметра не соответствует типу PostgreSQL"
    status_code = status.HTTP_400_BAD_REQUEST

    if isinstance(exc, asyncpg.UniqueViolationError):
        message = f"Нарушение уникальности: {exc.detail or exc.message}"
        status_code = status.HTTP_409_CONFLICT
    elif isinstance(exc, asyncpg.ForeignKeyViolationError):
        message = f"Нарушение внешнего ключа: {exc.detail or exc.message}"
    elif isinstance(exc, asyncpg.CheckViolationError):
        message = f"Нарушение бизнес-ограничения CHECK: {exc.message}"
    elif isinstance(exc, asyncpg.RaiseError):
        message = f"Исключение бизнес-логики БД: {exc.message}"

    return JSONResponse(
        status_code=status_code,
        content={"success": False, "error": message, "pg_code": getattr(exc, 'sqlstate', None)}
    )
