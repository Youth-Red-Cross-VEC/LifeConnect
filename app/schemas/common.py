from pydantic import BaseModel, ConfigDict, Field
from typing import Optional, Any, Generic
from typing_extensions import TypeVar
from datetime import datetime


class BaseSchema(BaseModel):
    """Base schema with common configuration."""

    model_config = ConfigDict(from_attributes=True)


class MessageResponse(BaseModel):
    """Standard message response."""

    message: str
    success: bool = True


# Alias for semantic clarity
SuccessResponse = MessageResponse


class ErrorResponse(BaseModel):
    """Standard error response."""

    detail: str
    error_code: Optional[str] = None


Item = TypeVar("Item", default=Any)


class PaginatedResponse(BaseModel, Generic[Item]):
    """Paginated response wrapper."""

    items: list[Item]
    total: int
    page: int
    page_size: int
    next_page: int | None = None
    prev_page: int | None = None
    total_pages: int

    @classmethod
    def create(
        cls, items: list, total: int, page: int, page_size: int
    ) -> "PaginatedResponse":
        total_pages = (total + page_size - 1) // page_size
        return cls(
            items=items,
            total=total,
            page=page,
            page_size=page_size,
            total_pages=total_pages,
            next_page=page + 1 if page < total_pages else None,
            prev_page=page - 1 if page > 1 else None,
        )


class PaginationParams(BaseModel):
    """Pagination query parameters."""

    page: int = Field(default=1, ge=1, description="Page number")
    page_size: int = Field(
        default=20, ge=1, le=100, description="Items per page (max 100)"
    )

    @property
    def offset(self) -> int:
        return (self.page - 1) * self.page_size


class HealthResponse(BaseModel):
    """Health check response."""

    status: str
    database: str
    version: str
    timestamp: datetime


class CountSummary(BaseModel):
    total: int
    active: int


class RequestCounts(BaseModel):
    pending: int
    ongoing: int
    closed: int
    expired: int
    declined: int
    total: int


class TotalCount(BaseModel):
    total: int


class DashboardStats(BaseModel):
    requests: RequestCounts
    donors: CountSummary
    hospitals: TotalCount
    requests_by_blood_group: dict[str, int]


class RequestStats(BaseModel):
    by_status: dict[str, int]
    by_blood_group: dict[str, int]
    total: int


class MonthlyRequests(BaseModel):
    year: int
    month: int
    count: int
