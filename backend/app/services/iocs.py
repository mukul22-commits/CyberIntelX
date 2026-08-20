import ipaddress
import re
import uuid
from datetime import date, datetime, timezone
from typing import Optional

from sqlalchemy import or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from backend.app.core.config import get_settings
from backend.app.db.models.iocs import IOC, IOCEnrichment, IOCReputation
from backend.app.models.enums import (
    ENRICHMENT_PROVIDERS,
    EnrichmentStatus,
    IOCSeverity,
    IOCType,
    IOCVerdict,
)

IPV4_RE = re.compile(r"^(?:\d{1,3}\.){3}\d{1,3}$")
SHA256_RE = re.compile(r"^[a-f0-9]{64}$")
MD5_RE = re.compile(r"^[a-f0-9]{32}$")
CVE_RE = re.compile(r"^CVE-\d{4}-\d{4,7}$", re.IGNORECASE)

_daily_counts: dict[str, tuple[date, int]] = {}


class IOCError(Exception):
    pass


class IOCRateLimitError(IOCError):
    pass


class IOCService:
    def __init__(self, db: AsyncSession):
        self.db = db
        self.settings = get_settings()

    async def create_ioc(
        self,
        ioc_type: IOCType,
        value: str,
        confidence: float = 0.5,
        severity: IOCSeverity = IOCSeverity.MEDIUM,
        source: Optional[str] = None,
        tags: Optional[list[str]] = None,
        user: Optional[dict] = None,
    ) -> IOC:
        normalized = self.normalize_value(ioc_type, value)
        existing = await self._find_by_value(ioc_type, normalized)
        now = datetime.now(timezone.utc)
        if existing:
            existing.last_seen = now
            existing.confidence = max(existing.confidence, confidence)
            if severity.value > existing.severity.value:
                existing.severity = severity
            if source:
                existing.source = source
            return existing

        ioc = IOC(
            type=ioc_type,
            value=normalized,
            confidence=confidence,
            severity=severity,
            source=source,
            tags=tags or [],
            first_seen=now,
            last_seen=now,
            created_by=uuid.UUID(user["sub"]) if user else None,
        )
        self.db.add(ioc)
        await self.db.flush()
        return ioc

    async def list_iocs(
        self,
        ioc_type: Optional[IOCType] = None,
        severity: Optional[IOCSeverity] = None,
        min_confidence: Optional[float] = None,
        limit: int = 100,
        offset: int = 0,
    ) -> list[IOC]:
        stmt = select(IOC)
        if ioc_type:
            stmt = stmt.where(IOC.type == ioc_type)
        if severity:
            stmt = stmt.where(IOC.severity == severity)
        if min_confidence is not None:
            stmt = stmt.where(IOC.confidence >= min_confidence)
        stmt = stmt.order_by(IOC.last_seen.desc()).limit(limit).offset(offset)
        result = await self.db.execute(stmt)
        return list(result.scalars().all())

    async def search_iocs(self, q: str, limit: int = 50) -> list[IOC]:
        pattern = f"%{q.strip()}%"
        stmt = (
            select(IOC)
            .where(or_(IOC.value.ilike(pattern), IOC.source.ilike(pattern)))
            .order_by(IOC.last_seen.desc())
            .limit(limit)
        )
        result = await self.db.execute(stmt)
        return list(result.scalars().all())

    async def get_ioc(self, ioc_id: uuid.UUID) -> IOC:
        result = await self.db.execute(select(IOC).where(IOC.id == ioc_id))
        ioc = result.scalar_one_or_none()
        if not ioc:
            raise IOCError("IOC not found")
        return ioc

    async def update_ioc(
        self,
        ioc_id: uuid.UUID,
        value: Optional[str] = None,
        confidence: Optional[float] = None,
        severity: Optional[IOCSeverity] = None,
        source: Optional[str] = None,
        tags: Optional[list[str]] = None,
    ) -> IOC:
        ioc = await self.get_ioc(ioc_id)
        if value is not None:
            ioc.value = self.normalize_value(ioc.type, value)
        if confidence is not None:
            ioc.confidence = confidence
        if severity is not None:
            ioc.severity = severity
        if source is not None:
            ioc.source = source
        if tags is not None:
            ioc.tags = tags
        return ioc

    async def delete_ioc(self, ioc_id: uuid.UUID) -> None:
        ioc = await self.get_ioc(ioc_id)
        await self.db.delete(ioc)

    async def enrich(self, ioc_id: uuid.UUID) -> IOCReputation:
        ioc = await self.get_ioc(ioc_id)

        for provider in ENRICHMENT_PROVIDERS:
            self._check_rate_limit(provider)

        reputations: list[IOCReputation] = []
        for provider in ENRICHMENT_PROVIDERS:
            self._record_usage(provider)
            result = self._simulate_provider(provider, ioc)

            enrichment = IOCEnrichment(
                ioc_id=ioc.id,
                provider=provider,
                status=EnrichmentStatus.COMPLETED,
                attempts=1,
                payload={"verdict": result["verdict"].value, "score": result["score"]},
            )
            self.db.add(enrichment)

            reputation = IOCReputation(
                ioc_id=ioc.id,
                provider=provider,
                score=result["score"],
                verdict=result["verdict"],
                raw_data=result.get("details"),
            )
            self.db.add(reputation)
            reputations.append(reputation)

        total = sum(r.score for r in reputations)
        avg = round(total / len(reputations)) if reputations else 0
        aggregate = IOCReputation(
            ioc_id=ioc.id,
            provider="aggregate",
            score=max(-100, min(100, avg)),
            verdict=self._aggregate_verdict([r.verdict for r in reputations]),
            raw_data={r.provider: r.verdict.value for r in reputations},
        )
        self.db.add(aggregate)
        await self.db.flush()
        return aggregate

    def _check_rate_limit(self, provider: str) -> None:
        today = date.today()
        entry = _daily_counts.get(provider)
        if entry and entry[0] == today and entry[1] >= self.settings.MAX_ENRICHMENTS_PER_DAY:
            raise IOCRateLimitError(
                f"Daily enrichment limit ({self.settings.MAX_ENRICHMENTS_PER_DAY}) "
                f"reached for provider '{provider}'"
            )

    def _record_usage(self, provider: str) -> None:
        today = date.today()
        entry = _daily_counts.get(provider)
        if entry and entry[0] == today:
            _daily_counts[provider] = (today, entry[1] + 1)
        else:
            _daily_counts[provider] = (today, 1)

    def _simulate_provider(self, provider: str, ioc: IOC) -> dict:
        value = ioc.value
        if provider == "geoip":
            country = self._geoip_country(value) if ioc.type == IOCType.IP else "UNKNOWN"
            if country in {"DE", "RU", "CN"}:
                return {
                    "verdict": IOCVerdict.SUSPICIOUS,
                    "score": 15,
                    "details": {"country": country},
                }
            return {"verdict": IOCVerdict.UNKNOWN, "score": 0, "details": {"country": country}}
        if provider == "virustotal":
            if (ioc.type == IOCType.IP and value.startswith("185.")) or (
                ioc.type == IOCType.DOMAIN and value.endswith(".xyz")
            ):
                return {"verdict": IOCVerdict.MALICIOUS, "score": 60, "details": {"detections": 12}}
            if ioc.type in {IOCType.SHA256, IOCType.MD5} and value.startswith("f"):
                return {"verdict": IOCVerdict.SUSPICIOUS, "score": 25, "details": {"detections": 3}}
            return {"verdict": IOCVerdict.CLEAN, "score": -20, "details": {"detections": 0}}
        if provider == "nvd":
            if ioc.type == IOCType.DOMAIN and "cve" in (ioc.source or "").lower():
                return {"verdict": IOCVerdict.SUSPICIOUS, "score": 20, "details": {"cve_match": True}}
            if CVE_RE.match(value):
                return {"verdict": IOCVerdict.SUSPICIOUS, "score": 20, "details": {"cve_match": True}}
            return {"verdict": IOCVerdict.UNKNOWN, "score": 0, "details": {}}
        return {"verdict": IOCVerdict.UNKNOWN, "score": 0, "details": {}}

    def _aggregate_verdict(self, verdicts: list[IOCVerdict]) -> IOCVerdict:
        if IOCVerdict.MALICIOUS in verdicts:
            return IOCVerdict.MALICIOUS
        if IOCVerdict.SUSPICIOUS in verdicts:
            return IOCVerdict.SUSPICIOUS
        if verdicts and all(v == IOCVerdict.CLEAN for v in verdicts):
            return IOCVerdict.CLEAN
        return IOCVerdict.UNKNOWN

    def _geoip_country(self, ip: str) -> str:
        try:
            first = int(ip.split(".")[0])
        except (ValueError, IndexError):
            return "UNKNOWN"
        if first == 8:
            return "US"
        if first == 185:
            return "DE"
        if first == 91:
            return "IN"
        return "UNKNOWN"

    async def _find_by_value(self, ioc_type: IOCType, value: str) -> Optional[IOC]:
        result = await self.db.execute(
            select(IOC).where(IOC.type == ioc_type, IOC.value == value)
        )
        return result.scalar_one_or_none()

    @staticmethod
    def normalize_value(ioc_type: IOCType, value: str) -> str:
        raw = value.strip()
        if ioc_type == IOCType.IP:
            if not IPV4_RE.match(raw):
                raise IOCError(f"Invalid IPv4 address: {raw}")
            normalized = ".".join(str(int(part)) for part in raw.split("."))
            try:
                return str(ipaddress.IPv4Address(normalized))
            except ValueError:
                raise IOCError(f"Invalid IPv4 address: {raw}")
        if ioc_type == IOCType.DOMAIN:
            normalized = raw.rstrip(".").lower()
            if not re.match(r"^(?:[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?\.)+[a-z]{2,}$", normalized):
                raise IOCError(f"Invalid domain: {raw}")
            return normalized
        if ioc_type == IOCType.URL:
            return raw.lower().rstrip("/")
        if ioc_type == IOCType.SHA256:
            normalized = raw.lower()
            if not SHA256_RE.match(normalized):
                raise IOCError(f"Invalid SHA256 hash: {raw}")
            return normalized
        if ioc_type == IOCType.MD5:
            normalized = raw.lower()
            if not MD5_RE.match(normalized):
                raise IOCError(f"Invalid MD5 hash: {raw}")
            return normalized
        if ioc_type == IOCType.EMAIL:
            return raw.lower()
        if ioc_type == IOCType.PHONE:
            return re.sub(r"[^0-9]", "", raw)
        return raw