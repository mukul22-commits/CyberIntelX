import uuid
from datetime import datetime, timezone
from typing import Optional

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from backend.app.db.models.cases import Case, CaseAssignment, CaseNote, CaseStatusHistory
from backend.app.db.models.users import User
from backend.app.models.enums import (
    CATEGORY_SPECIALIZATION,
    DEFAULT_SPECIALIZATION,
    ADMIN_ROLES,
    OFFICER_ROLES,
    VALID_CASE_TRANSITIONS,
    CasePriority,
    CaseStatus,
    ComplaintCategory,
)


class CaseError(Exception):
    pass


class CaseService:
    def __init__(self, db: AsyncSession):
        self.db = db

    async def create_case(
        self,
        title: str,
        description: str,
        category: ComplaintCategory,
        created_by: uuid.UUID,
        priority: CasePriority = CasePriority.MEDIUM,
        source_complaint_id: Optional[uuid.UUID] = None,
        auto_assign: bool = True,
    ) -> Case:
        case = Case(
            case_number=await self._generate_case_number(),
            title=title,
            description=description,
            category=category,
            priority=priority,
            status=CaseStatus.OPEN,
            created_by=created_by,
            source_complaint_id=source_complaint_id,
        )
        self.db.add(case)
        await self.db.flush()

        await self._record_status_change(case, None, CaseStatus.OPEN, created_by, "Case opened")

        if auto_assign:
            officer = await self.recommend_officer(category)
            if officer:
                await self.assign_officer(case.id, officer.id, created_by, reason="auto")

        if case.assigned_officer_id is None:
            case.assigned_officer_id = created_by

        return case

    async def assign_officer(
        self,
        case_id: uuid.UUID,
        officer_id: uuid.UUID,
        assigned_by: uuid.UUID,
        reason: Optional[str] = None,
    ) -> Case:
        case = await self._get_case(case_id)
        officer = await self._get_user(officer_id)
        if officer.role not in OFFICER_ROLES:
            raise CaseError("Target user is not an officer")

        case.assigned_officer_id = officer.id
        case.updated_at = datetime.now(timezone.utc)

        self.db.add(
            CaseAssignment(
                case_id=case.id,
                officer_id=officer.id,
                assigned_by=assigned_by,
                reason=reason or "assigned",
            )
        )
        return case

    async def recommend_officer(self, category: ComplaintCategory) -> Optional[User]:
        keyword = CATEGORY_SPECIALIZATION.get(category, DEFAULT_SPECIALIZATION).lower()

        result = await self.db.execute(
            select(User).where(
                User.role.in_([r.value for r in OFFICER_ROLES]),
                User.is_active == True,
            )
        )
        officers = list(result.scalars().all())
        if not officers:
            return None

        matched = [o for o in officers if o.designation and keyword in o.designation.lower()]
        pool = matched or officers

        counts: dict[uuid.UUID, int] = {}
        for officer in pool:
            count_result = await self.db.execute(
                select(Case).where(
                    Case.assigned_officer_id == officer.id,
                    Case.status != CaseStatus.CLOSED,
                )
            )
            counts[officer.id] = len(list(count_result.scalars().all()))

        pool.sort(key=lambda o: (counts[officer.id], o.email))
        return pool[0]

    async def get_case_for_user(self, case_id: uuid.UUID, user: dict) -> Case:
        case = await self._get_case(case_id)
        self._assert_can_view(case, user)
        return case

    async def list_cases(
        self,
        user: dict,
        status: Optional[CaseStatus] = None,
        priority: Optional[CasePriority] = None,
        category: Optional[ComplaintCategory] = None,
        assigned_to_me: bool = False,
    ) -> list[Case]:
        query = select(Case)
        if status is not None:
            query = query.where(Case.status == status)
        if priority is not None:
            query = query.where(Case.priority == priority)
        if category is not None:
            query = query.where(Case.category == category)

        if not self._is_admin(user):
            query = query.where(Case.assigned_officer_id == uuid.UUID(user["sub"]))
        elif assigned_to_me:
            query = query.where(Case.assigned_officer_id == uuid.UUID(user["sub"]))

        query = query.order_by(Case.created_at.desc())
        result = await self.db.execute(query)
        return list(result.scalars().all())

    async def add_note(
        self,
        case_id: uuid.UUID,
        author: dict,
        content: str,
        is_internal: bool = True,
    ) -> CaseNote:
        case = await self.get_case_for_user(case_id, author)
        note = CaseNote(
            case_id=case.id,
            author_id=uuid.UUID(author["sub"]),
            content=content,
            is_internal=is_internal,
        )
        self.db.add(note)
        await self.db.flush()
        return note

    async def list_notes(self, case_id: uuid.UUID, user: dict) -> list[CaseNote]:
        case = await self.get_case_for_user(case_id, user)
        result = await self.db.execute(
            select(CaseNote)
            .where(CaseNote.case_id == case.id)
            .order_by(CaseNote.created_at.desc())
        )
        return list(result.scalars().all())

    async def transition_status(
        self,
        case_id: uuid.UUID,
        new_status: CaseStatus,
        actor: dict,
        note: Optional[str] = None,
    ) -> Case:
        case = await self.get_case_for_user(case_id, actor)
        allowed = VALID_CASE_TRANSITIONS.get(case.status, [])
        if new_status not in allowed:
            raise CaseError(
                f"Invalid status transition: {case.status.value} -> {new_status.value}"
            )

        old_status = case.status
        case.status = new_status
        case.status_changed_at = datetime.now(timezone.utc)
        case.updated_at = datetime.now(timezone.utc)

        await self._record_status_change(
            case, old_status, new_status, uuid.UUID(actor["sub"]), note
        )
        return case

    async def timeline(self, case_id: uuid.UUID, user: dict) -> list[dict]:
        case = await self.get_case_for_user(case_id, user)
        result = await self.db.execute(
            select(CaseStatusHistory)
            .where(CaseStatusHistory.case_id == case.id)
            .order_by(CaseStatusHistory.created_at)
        )
        events = [
            {
                "kind": "status",
                "created_at": h.created_at,
                "actor": str(h.actor),
                "old_status": h.old_status.value if h.old_status else None,
                "new_status": h.new_status.value,
                "note": h.note,
            }
            for h in result.scalars().all()
        ]

        note_result = await self.db.execute(
            select(CaseNote)
            .where(CaseNote.case_id == case.id)
            .order_by(CaseNote.created_at)
        )
        events.extend(
            {
                "kind": "note",
                "created_at": n.created_at,
                "actor": str(n.author_id),
                "note": n.content,
                "is_internal": n.is_internal,
            }
            for n in note_result.scalars().all()
        )

        events.sort(key=lambda e: e["created_at"])
        return events

    async def _record_status_change(
        self,
        case: Case,
        old_status: Optional[CaseStatus],
        new_status: CaseStatus,
        actor: uuid.UUID,
        note: Optional[str],
    ) -> None:
        self.db.add(
            CaseStatusHistory(
                case_id=case.id,
                old_status=old_status,
                new_status=new_status,
                actor=actor,
                note=note,
            )
        )

    async def _get_case(self, case_id: uuid.UUID) -> Case:
        result = await self.db.execute(select(Case).where(Case.id == case_id))
        case = result.scalar_one_or_none()
        if not case:
            raise CaseError("Case not found")
        return case

    async def _get_user(self, user_id: uuid.UUID) -> User:
        result = await self.db.execute(select(User).where(User.id == user_id))
        user = result.scalar_one_or_none()
        if not user:
            raise CaseError("User not found")
        return user

    def _assert_can_view(self, case: Case, user: dict) -> None:
        if self._is_admin(user):
            return
        if case.assigned_officer_id is None:
            raise CaseError("Case not found")
        if str(case.assigned_officer_id) != user.get("sub"):
            raise CaseError("Case not found")

    @staticmethod
    def _is_admin(user: dict) -> bool:
        return user.get("role") in {r.value for r in ADMIN_ROLES}

    async def _generate_case_number(self) -> str:
        year = datetime.now(timezone.utc).year
        while True:
            seq = uuid.uuid4().int % 999999
            number = f"CIX-C-{year}-{seq:06d}"
            result = await self.db.execute(
                select(Case).where(Case.case_number == number)
            )
            if result.scalar_one_or_none() is None:
                return number