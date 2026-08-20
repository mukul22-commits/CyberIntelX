import hashlib
import logging
import re
import uuid
from datetime import datetime, timezone
from pathlib import Path

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from backend.app.core.config import get_settings
from backend.app.db.models.evidence import Evidence
from backend.app.db.models.evidence_security import EvidenceAccess, EvidenceCustody, EvidenceExamination
from backend.app.models.enums import (
    ADMIN_ROLES,
    CustodyStatus,
    EvidenceAccessAction,
    EvidenceCategory,
    EvidenceStatus,
)

ACCESS_SUCCEEDED = "SUCCESS"
ACCESS_DENIED = "DENIED"


class EvidenceError(Exception):
    pass


class EvidenceRejectedError(EvidenceError):
    """Upload rejected by the allowlist/AV pipeline (415 or 400)."""

    def __init__(self, detail: str, status_code: int = 415):
        super().__init__(detail)
        self.status_code = status_code


logger = logging.getLogger(__name__)


IPV4_RE = re.compile(r"\b(?:\d{1,3}\.){3}\d{1,3}\b")
DOMAIN_RE = re.compile(r"\b(?:[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?\.)+[a-z]{2,}\b", re.IGNORECASE)
SHA256_RE = re.compile(r"\b[a-f0-9]{64}\b", re.IGNORECASE)


class EvidenceService:
    def __init__(self, db: AsyncSession):
        self.db = db
        self.settings = get_settings()

    async def upload(
        self,
        case_id: uuid.UUID,
        user: dict,
        original_filename: str,
        content_type: str,
        content: bytes,
        category: EvidenceCategory = EvidenceCategory.OTHER,
        source_device: str | None = None,
        collected_at: datetime | None = None,
    ) -> Evidence:
        if not await self._can_access_case(case_id, user):
            raise EvidenceError("Case not found")

        size = len(content)
        if size > self.settings.MAX_UPLOAD_SIZE_MB * 1024 * 1024:
            raise EvidenceError(
                f"File exceeds {self.settings.MAX_UPLOAD_SIZE_MB}MB limit"
            )

        # Sanitize the basename first so traversal paths cannot influence
        # extension checks or stored names (ST-FILE-03).
        safe_name = Path(original_filename).name[:300]

        # Always-on magic-byte + extension allowlist (fail-closed).
        from backend.app.services.scanner import FileRejectedError, clamav_scan, validate_upload

        try:
            validate_upload(safe_name, content_type, content)
        except FileRejectedError as exc:
            raise EvidenceRejectedError(exc.detail, status_code=exc.status_code)

        av_status = "NOT_SCANNED"
        av_scanned_at = None
        if self.settings.AV_ENABLED:
            result = await clamav_scan(content)
            if result.status == "INFECTED":
                raise EvidenceRejectedError(
                    f"Blocked by antivirus scan: {result.signature}",
                    status_code=400,
                )
            if result.status == "CLEAN":
                av_status = "CLEAN"
                av_scanned_at = datetime.now(timezone.utc)
            else:
                # Fail-open: AV unreachable, accept with pending-scan status.
                av_status = "PENDING_SCAN"
                logger.warning(
                    "AV scan failed for upload; accepted with status PENDING_SCAN: %s",
                    result.error,
                )

        suffix = Path(safe_name).suffix.lower()[:20]
        stored_filename = f"{uuid.uuid4().hex}{suffix}"
        sha256 = hashlib.sha256(content).hexdigest()

        upload_dir = Path(self.settings.EVIDENCE_DIR)
        upload_dir.mkdir(parents=True, exist_ok=True)
        (upload_dir / stored_filename).write_bytes(content)

        evidence = Evidence(
            case_id=case_id,
            uploaded_by=uuid.UUID(user["sub"]),
            evidence_number=await self._next_evidence_number(),
            original_filename=safe_name,
            stored_filename=stored_filename,
            content_type=content_type,
            size_bytes=size,
            sha256=sha256,
            status=EvidenceStatus.UPLOADED,
            custody_status=CustodyStatus.IN_CUSTODY,
            category=category,
            source_device=source_device,
            collector_id=uuid.UUID(user["sub"]),
            collected_at=collected_at or datetime.now(timezone.utc),
            av_status=av_status,
            av_scanned_at=av_scanned_at,
        )
        self.db.add(evidence)
        await self.db.flush()
        return evidence

    async def get_evidence(self, evidence_id: uuid.UUID, user: dict) -> Evidence:
        result = await self.db.execute(
            select(Evidence).where(Evidence.id == evidence_id)
        )
        evidence = result.scalar_one_or_none()
        if not evidence or not await self._can_access_case(evidence.case_id, user):
            raise EvidenceError("Evidence not found")
        return evidence

    async def list_evidence(self, case_id: uuid.UUID, user: dict) -> list[Evidence]:
        if not await self._can_access_case(case_id, user):
            raise EvidenceError("Case not found")
        result = await self.db.execute(
            select(Evidence)
            .where(Evidence.case_id == case_id)
            .order_by(Evidence.created_at.desc())
        )
        return list(result.scalars().all())

    async def analyze(self, evidence_id: uuid.UUID, user: dict) -> Evidence:
        evidence = await self.get_evidence(evidence_id, user)

        extracted = {"ips": [], "domains": [], "sha256s": []}
        try:
            text = self._read_file(evidence)
        except EvidenceError:
            text = ""

        if text:
            extracted["ips"] = sorted(set(m.group(0) for m in IPV4_RE.finditer(text)))
            extracted["domains"] = sorted(
                set(m.group(0).lower() for m in DOMAIN_RE.finditer(text))
            )
            extracted["sha256s"] = sorted(
                set(m.group(0).lower() for m in SHA256_RE.finditer(text))
            )

        evidence.status = EvidenceStatus.ANALYZED
        evidence.analysis = {
            "extracted_iocs": extracted,
            "analyzed_at": datetime.now(timezone.utc).isoformat(),
        }

        examination = EvidenceExamination(
            evidence_id=evidence.id,
            examiner_id=uuid.UUID(user["sub"]),
            tool="ioc_extractor",
            completed_at=datetime.now(timezone.utc),
            findings_summary=extracted,
        )
        self.db.add(examination)
        await self.db.flush()
        return evidence

    async def file_path(self, evidence: Evidence) -> Path:
        path = Path(self.settings.EVIDENCE_DIR) / evidence.stored_filename
        if not path.is_file():
            raise EvidenceError("Evidence file missing from storage")
        return path

    async def verify_integrity(self, evidence: Evidence) -> bool:
        """Re-hash the stored file and compare to the DB sha256."""
        path = await self.file_path(evidence)
        digest = hashlib.sha256()
        with open(path, "rb") as fh:
            for chunk in iter(lambda: fh.read(1024 * 1024), b""):
                digest.update(chunk)
        return digest.hexdigest() == evidence.sha256

    async def record_access(
        self,
        evidence: Evidence,
        user: dict,
        action: EvidenceAccessAction,
        result: str = ACCESS_SUCCEEDED,
        reason: str | None = None,
        ip_address: str | None = None,
        request_id: str | None = None,
    ) -> EvidenceAccess:
        row = EvidenceAccess(
            evidence_id=evidence.id,
            user_id=uuid.UUID(user["sub"]),
            action=action,
            result=result,
            reason=reason,
            ip_address=ip_address,
            request_id=request_id,
        )
        self.db.add(row)
        await self.db.flush()
        return row

    async def list_access(self, evidence_id: uuid.UUID, user: dict) -> list[EvidenceAccess]:
        evidence = await self.get_evidence(evidence_id, user)
        result = await self.db.execute(
            select(EvidenceAccess)
            .where(EvidenceAccess.evidence_id == evidence.id)
            .order_by(EvidenceAccess.accessed_at.desc())
        )
        return list(result.scalars().all())

    async def list_custody(self, evidence_id: uuid.UUID, user: dict) -> list[EvidenceCustody]:
        evidence = await self.get_evidence(evidence_id, user)
        result = await self.db.execute(
            select(EvidenceCustody)
            .where(EvidenceCustody.evidence_id == evidence.id)
            .order_by(EvidenceCustody.custody_number.asc())
        )
        return list(result.scalars().all())

    async def initiate_transfer(
        self,
        evidence_id: uuid.UUID,
        user: dict,
        to_user_id: uuid.UUID,
        reason: str | None,
    ) -> EvidenceCustody:
        evidence = await self.get_evidence(evidence_id, user)
        if evidence.custody_status == CustodyStatus.SEALED:
            raise EvidenceError("Sealed evidence cannot be transferred")
        if evidence.custody_status == CustodyStatus.CHECKED_OUT:
            raise EvidenceError("Evidence is already checked out")

        from backend.app.db.models.users import User

        result = await self.db.execute(select(User).where(User.id == to_user_id))
        target = result.scalar_one_or_none()
        if not target or not target.is_active:
            raise EvidenceError("Target user not found")

        result = await self.db.execute(
            select(func.max(EvidenceCustody.custody_number)).where(
                EvidenceCustody.evidence_id == evidence.id
            )
        )
        next_number = (result.scalar() or 0) + 1

        record = EvidenceCustody(
            evidence_id=evidence.id,
            custody_number=next_number,
            from_user_id=uuid.UUID(user["sub"]),
            to_user_id=to_user_id,
            reason=reason,
        )
        self.db.add(record)
        evidence.custody_status = CustodyStatus.CHECKED_OUT
        await self.db.flush()
        return record

    async def confirm_transfer(
        self,
        evidence_id: uuid.UUID,
        user: dict,
        custody_id: uuid.UUID,
    ) -> EvidenceCustody:
        result = await self.db.execute(
            select(EvidenceCustody).where(
                EvidenceCustody.id == custody_id,
                EvidenceCustody.evidence_id == evidence_id,
            )
        )
        record = result.scalar_one_or_none()
        if not record:
            raise EvidenceError("Custody record not found")

        if str(record.to_user_id) == user["sub"]:
            result = await self.db.execute(
                select(Evidence).where(Evidence.id == evidence_id)
            )
            evidence = result.scalar_one_or_none()
            if not evidence:
                raise EvidenceError("Custody record not found")
        else:
            await self.get_evidence(evidence_id, user)
            raise EvidenceError("Only the recipient can confirm custody")

        if record.received_at is not None:
            raise EvidenceError("Custody already confirmed")

        record.received_at = datetime.now(timezone.utc)
        evidence.custody_status = CustodyStatus.IN_CUSTODY
        await self.db.flush()
        return record

        record.received_at = datetime.now(timezone.utc)
        evidence.custody_status = CustodyStatus.IN_CUSTODY
        await self.db.flush()
        return record

    async def seal(
        self,
        evidence_id: uuid.UUID,
        user: dict,
        reason: str | None,
    ) -> Evidence:
        evidence = await self.get_evidence(evidence_id, user)
        if evidence.custody_status == CustodyStatus.SEALED:
            raise EvidenceError("Evidence is already sealed")
        if evidence.custody_status == CustodyStatus.CHECKED_OUT:
            raise EvidenceError("Checked-out evidence must be received before sealing")

        evidence.custody_status = CustodyStatus.SEALED
        evidence.sealed_at = datetime.now(timezone.utc)
        await self.db.flush()
        return evidence

    async def _next_evidence_number(self) -> str:
        year = datetime.now(timezone.utc).year
        result = await self.db.execute(
            select(func.count()).where(
                Evidence.evidence_number.like(f"EV-{year}-%")
            )
        )
        count = result.scalar() or 0
        return f"EV-{year}-{count + 1:06d}"

    async def _can_access_case(self, case_id: uuid.UUID, user: dict) -> bool:
        from backend.app.db.models.cases import Case

        if user.get("role") in {r.value for r in ADMIN_ROLES}:
            result = await self.db.execute(select(Case).where(Case.id == case_id))
            return result.scalar_one_or_none() is not None

        result = await self.db.execute(
            select(Case).where(
                Case.id == case_id,
                Case.assigned_officer_id == uuid.UUID(user["sub"]),
            )
        )
        return result.scalar_one_or_none() is not None

    def _read_file(self, evidence: Evidence) -> str:
        path = Path(self.settings.EVIDENCE_DIR) / evidence.stored_filename
        if not path.is_file():
            raise EvidenceError("Evidence file missing from storage")
        try:
            return path.read_text(encoding="utf-8", errors="ignore")
        except OSError:
            raise EvidenceError("Evidence file unreadable")