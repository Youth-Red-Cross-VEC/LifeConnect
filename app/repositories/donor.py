from app.utils.emails import normalize_email
from app.utils.search import LIKE_ESCAPE, escape_like
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import case, select, and_, or_, func, update, delete
from sqlalchemy.orm import selectinload
from app.models.donor import (
    DonorDetail,
    PersonalDetails,
    AddressDetails,
    DiseaseDetails,
    TermsAndConditions,
    AuthenticationDetailsDonor,
)
from typing import Optional, List
from datetime import datetime, date, timedelta

from app.config import get_settings
from app.utils.dates import utcnow
from app.utils import generate_personal_details_id, generate_address_id


class DonorRepository:
    """
    Repository for donor data access.
    
    Provides async CRUD operations with proper relationship loading.
    """

    def __init__(self, session: AsyncSession):
        self.session = session

    async def get_by_id(self, donor_id: str) -> Optional[DonorDetail]:
        """Get donor by ID with all related details."""
        query = (
            select(DonorDetail)
            .options(
                selectinload(DonorDetail.personal_details),
                selectinload(DonorDetail.address),
                selectinload(DonorDetail.disease),
            )
            .where(DonorDetail.id == donor_id)
        )
        result = await self.session.execute(query)
        return result.scalar_one_or_none()

    async def get_by_email(self, email: str) -> Optional[DonorDetail]:
        """Get donor by email (case-insensitive)."""
        query = select(DonorDetail).where(func.lower(DonorDetail.email) == normalize_email(email))
        result = await self.session.execute(query)
        return result.scalar_one_or_none()

    async def exists_by_email(self, email: str) -> bool:
        """Check if donor with email exists (case-insensitive)."""
        query = select(func.count()).where(func.lower(DonorDetail.email) == normalize_email(email))
        result = await self.session.execute(query)
        return result.scalar() > 0

    async def get_active_by_blood_group(
        self, blood_group: str, *, limit: Optional[int] = None, offset: int = 0
    ) -> List[DonorDetail]:
        """Get donors of this blood group who may donate now.

        A donor qualifies when the account is enabled (``active_status``), they are not in a
        donation cooldown (``is_available`` / ``last_donated_date``), and they have no declared
        disease. The disease filter is a medical decision and is deliberately not implemented.

        TODO(medical): exclude donors with a ``disease_details`` row once the exclusion list is
        agreed; today every registered donor has a (possibly empty) disease row.
        """
        cooldown_start = utcnow().date() - timedelta(days=get_settings().DONATION_COOLDOWN_DAYS)
        query = (
            select(DonorDetail)
            .options(
                selectinload(DonorDetail.personal_details),
                selectinload(DonorDetail.address),
            )
            .where(
                and_(
                    # Exact-match policy is intentional until medical staff approve a compatibility matrix.
                    DonorDetail.blood_group == blood_group,
                    DonorDetail.active_status == True,
                    DonorDetail.is_available == True,
                    or_(
                        DonorDetail.last_donated_date.is_(None),
                        DonorDetail.last_donated_date <= cooldown_start,
                    ),
                )
            )
        )
        if limit is not None:
            query = query.order_by(DonorDetail.id).limit(limit).offset(offset)
        result = await self.session.execute(query)
        return list(result.scalars().all())

    async def get_all(
        self,
        offset: int = 0,
        limit: int = 20,
        blood_group: Optional[str] = None,
        active_only: bool = False,
        name_search: Optional[str] = None,
    ) -> tuple[List[DonorDetail], int]:
        """
        Get all donors with pagination and filters.
        Returns (donors, total_count).
        """
        # Base query
        query = select(DonorDetail).options(
            selectinload(DonorDetail.address),
        )

        # Apply filters
        conditions = []
        if blood_group:
            conditions.append(DonorDetail.blood_group == blood_group)
        if active_only:
            conditions.append(DonorDetail.active_status == True)
        if name_search:
            conditions.append(DonorDetail.name.ilike(f"%{escape_like(name_search)}%", escape=LIKE_ESCAPE))

        if conditions:
            query = query.where(and_(*conditions))

        # Count query
        count_query = select(func.count()).select_from(DonorDetail)
        if conditions:
            count_query = count_query.where(and_(*conditions))
        count_result = await self.session.execute(count_query)
        total = count_result.scalar()

        # Paginated query
        query = query.offset(offset).limit(limit).order_by(DonorDetail.created_at.desc(), DonorDetail.id.asc())
        result = await self.session.execute(query)
        donors = list(result.scalars().all())

        return donors, total

    async def create(
        self,
        donor: DonorDetail,
        personal_details: PersonalDetails,
        address_details: AddressDetails,
        disease_details: DiseaseDetails,
        terms: TermsAndConditions,
    ) -> DonorDetail:
        """Create a new donor with all related details."""
        self.session.add(personal_details)
        self.session.add(address_details)
        self.session.add(disease_details)
        self.session.add(terms)
        self.session.add(donor)
        await self.session.flush()
        return donor

    async def update(self, donor: DonorDetail) -> DonorDetail:
        """Update donor details."""
        await self.session.merge(donor)
        await self.session.flush()
        return donor

    async def isolate_shared_profile(self, donor: DonorDetail, *, contact: bool, address: bool) -> None:
        """Copy legacy shared rows before applying this donor's own edits."""
        for relation, foreign_key, model, new_id, changed in (
            ("personal_details", "personal_details_id", PersonalDetails, generate_personal_details_id, contact),
            ("address", "address_id", AddressDetails, generate_address_id, address),
        ):
            if not changed:
                continue
            others = await self.session.scalar(select(func.count()).select_from(DonorDetail).where(
                getattr(DonorDetail, foreign_key) == getattr(donor, foreign_key), DonorDetail.id != donor.id,
            ))
            if others:
                original = getattr(donor, relation)
                values = {column.name: getattr(original, column.name) for column in model.__table__.columns
                          if column.name not in {"id", "created_at", "updated_at"}}
                owned = model(id=new_id(), **values)
                self.session.add(owned)
                await self.session.flush([owned])
                # Change the FK directly: legacy rows violate the ORM's singular reverse
                # relationship, whose back-population could disassociate another donor.
                setattr(donor, foreign_key, owned.id)
                await self.session.flush()
                await self.session.refresh(donor, [relation])

    async def update_last_login(self, donor_id: str) -> None:
        """Update donor's last login time."""
        stmt = (
            update(DonorDetail)
            .where(DonorDetail.id == donor_id)
            .values(last_login_date=utcnow())
        )
        await self.session.execute(stmt)

    async def update_last_donated(
        self, donor_id: str, donation_date: datetime
    ) -> None:
        """Record a donation and put the donor into the donation cooldown."""
        stmt = (
            update(DonorDetail)
            .where(DonorDetail.id == donor_id)
            .values(
                last_donated_date=case(
                    (DonorDetail.last_donated_date > donation_date, DonorDetail.last_donated_date),
                    else_=donation_date,
                ),
                number_of_times_donated=DonorDetail.number_of_times_donated + 1,
                is_available=False,  # Cooldown starts; the account itself stays enabled.
            )
        )
        await self.session.execute(stmt)

    async def set_active_status(self, donor_id: str, active: bool) -> None:
        """Enable or disable a donor account (admin action)."""
        stmt = (
            update(DonorDetail)
            .where(DonorDetail.id == donor_id, DonorDetail.active_status != active)
            .values(active_status=active, token_version=DonorDetail.token_version + 1)
        )
        await self.session.execute(stmt)

    async def set_available(self, donor_id: str, available: bool) -> None:
        """Set whether the donor is currently willing/able to donate."""
        stmt = (
            update(DonorDetail)
            .where(DonorDetail.id == donor_id)
            .values(is_available=available)
        )
        await self.session.execute(stmt)

    async def reactivate_eligible_donors(self, cutoff_date: date) -> int:
        """Lift the cooldown for donors whose last donation is old enough.

        Only ``is_available`` is changed. Donors an admin disabled stay disabled.
        """
        stmt = (
            update(DonorDetail)
            .where(
                and_(
                    DonorDetail.is_available == False,
                    DonorDetail.availability_paused == False,
                    DonorDetail.active_status == True,
                    DonorDetail.last_donated_date.isnot(None),
                    DonorDetail.last_donated_date <= cutoff_date,
                )
            )
            .values(is_available=True)
            .execution_options(synchronize_session=False)
        )
        result = await self.session.execute(stmt)
        return result.rowcount

    async def log_authentication(
        self, auth_id: str, name: str, login_date: date, login_time
    ) -> None:
        """Log donor authentication event."""
        auth_log = AuthenticationDetailsDonor(
            auth_id=auth_id,
            name=name,
            login_date=login_date,
            login_time=login_time,
        )
        self.session.add(auth_log)

    async def delete(self, donor_id: str) -> bool:
        """Delete a donor (soft delete recommended for production)."""
        stmt = delete(DonorDetail).where(DonorDetail.id == donor_id)
        result = await self.session.execute(stmt)
        return result.rowcount > 0
