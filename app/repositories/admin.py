from app.core.request_status import AdminStatus, AdminRole
from app.utils.emails import normalize_email
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, func, update
from app.models.admin import AdminDetails, AuthenticationDetailsAdmin
from typing import Optional, List
from datetime import date

from app.utils.dates import utcnow


class AdminRepository:
    """
    Repository for admin data access.
    """

    def __init__(self, session: AsyncSession):
        self.session = session

    async def get_by_id(self, admin_id: str) -> Optional[AdminDetails]:
        """Get admin by ID."""
        query = select(AdminDetails).where(AdminDetails.id == admin_id)
        result = await self.session.execute(query)
        return result.scalar_one_or_none()

    async def get_by_email(self, email: str) -> Optional[AdminDetails]:
        """Get admin by email (case-insensitive)."""
        query = select(AdminDetails).where(func.lower(AdminDetails.email) == normalize_email(email))
        result = await self.session.execute(query)
        return result.scalar_one_or_none()

    async def exists_by_email(self, email: str) -> bool:
        """Check if admin with email exists (case-insensitive)."""
        query = select(func.count()).where(func.lower(AdminDetails.email) == normalize_email(email))
        result = await self.session.execute(query)
        return result.scalar() > 0

    async def exists_by_registration_number(self, reg_number: str) -> bool:
        """Check if admin with registration number exists."""
        query = select(func.count()).where(
            AdminDetails.vec_registration_number == reg_number
        )
        result = await self.session.execute(query)
        return result.scalar() > 0

    async def count_active(self, exclude_id: Optional[str] = None) -> int:
        """Number of active admins, optionally not counting one of them."""
        query = select(func.count()).select_from(AdminDetails).where(
            AdminDetails.active_status == AdminStatus.ACTIVE
        )
        if exclude_id is not None:
            query = query.where(AdminDetails.id != exclude_id)
        return (await self.session.execute(query)).scalar() or 0

    async def lock_management_accounts(self, actor_id: str, target_id: str) -> dict[str, AdminDetails]:
        # Serialize changes to the active super-admin set. Stable order also handles
        # two administrators modifying each other in independent transactions.
        query = (select(AdminDetails).where(
            AdminDetails.id.in_([actor_id, target_id]) |
            ((AdminDetails.role == AdminRole.SUPER_ADMIN) & (AdminDetails.active_status == AdminStatus.ACTIVE))
        ).order_by(AdminDetails.id).with_for_update().execution_options(populate_existing=True))
        return {account.id: account for account in (await self.session.scalars(query)).all()}

    async def count_active_super_admins(self, exclude_id: Optional[str] = None) -> int:
        query = select(func.count()).select_from(AdminDetails).where(
            AdminDetails.active_status == AdminStatus.ACTIVE,
            AdminDetails.role == AdminRole.SUPER_ADMIN,
        )
        if exclude_id is not None:
            query = query.where(AdminDetails.id != exclude_id)
        return (await self.session.execute(query)).scalar() or 0

    async def get_all_active(
        self, limit: int | None = None, ids: list[str] | None = None
    ) -> List[AdminDetails]:
        """Get all active admins."""
        query = select(AdminDetails).where(AdminDetails.active_status == AdminStatus.ACTIVE)
        query = query.order_by(AdminDetails.id)
        if ids is not None:
            query = query.where(AdminDetails.id.in_(ids))
        if limit is not None:
            query = query.limit(limit)
        result = await self.session.execute(query)
        return list(result.scalars().all())

    async def get_all(
        self,
        offset: int = 0,
        limit: int = 20,
        active_only: bool = False,
    ) -> tuple[List[AdminDetails], int]:
        """Get all admins with pagination."""
        query = select(AdminDetails)

        if active_only:
            query = query.where(AdminDetails.active_status == AdminStatus.ACTIVE)

        # Count
        count_query = select(func.count()).select_from(AdminDetails)
        if active_only:
            count_query = count_query.where(AdminDetails.active_status == AdminStatus.ACTIVE)
        count_result = await self.session.execute(count_query)
        total = count_result.scalar()

        # Paginated
        query = query.offset(offset).limit(limit).order_by(AdminDetails.created_at.desc(), AdminDetails.id.asc())
        result = await self.session.execute(query)
        admins = list(result.scalars().all())

        return admins, total

    async def create(self, admin: AdminDetails) -> AdminDetails:
        """Create a new admin."""
        self.session.add(admin)
        await self.session.flush()
        return admin

    async def update(self, admin: AdminDetails) -> AdminDetails:
        """Update admin details."""
        await self.session.merge(admin)
        await self.session.flush()
        return admin

    async def update_last_login(self, admin_id: str) -> None:
        """Update admin's last login time."""
        stmt = (
            update(AdminDetails)
            .where(AdminDetails.id == admin_id)
            .values(last_login_date=utcnow())
        )
        await self.session.execute(stmt)

    async def increment_approved_count(self, admin_id: str) -> None:
        """Increment admin's approved donation count."""
        stmt = (
            update(AdminDetails)
            .where(AdminDetails.id == admin_id)
            .values(approved_donation_count=AdminDetails.approved_donation_count + 1)
        )
        await self.session.execute(stmt)

    async def increment_closed_count(self, admin_id: str) -> None:
        """Increment admin's closed requests count."""
        stmt = (
            update(AdminDetails)
            .where(AdminDetails.id == admin_id)
            .values(closed_requests_count=AdminDetails.closed_requests_count + 1)
        )
        await self.session.execute(stmt)

    async def log_authentication(
        self, auth_id: str, name: str, login_date: date, login_time
    ) -> None:
        """Log admin authentication event."""
        auth_log = AuthenticationDetailsAdmin(
            auth_id=auth_id,
            name=name,
            login_date=login_date,
            login_time=login_time,
        )
        self.session.add(auth_log)

    async def update_password(self, admin_id: str, hashed_password: str) -> None:
        """Update admin password."""
        stmt = (
            update(AdminDetails)
            .where(AdminDetails.id == admin_id)
            .values(password=hashed_password)
        )
        await self.session.execute(stmt)
