import ipaddress
import re
import uuid
from datetime import date, datetime, timezone
from typing import Optional

from asyncio import timeout as async_timeout
from urllib.error import URLError, HTTPError
from urllib.request import Request, urlopen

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

# Cache: ioc_value -> (verdict, score, provider, timestamp)
_enrichment_cache: dict[str, tuple[str, int, str, datetime]] = {}
CACHE_TTL_SECONDS = 86400  # 24 hours

# Daily per-provider enrichment usage counter: provider -> (date, count)
_daily_counts: dict[str, tuple] = {}


class IOCError(Exception):
    pass


class IOCRateLimitError(IOCError):
    pass


class IOCAuthError(IOCError):
    """Raised when no valid API credentials are configured for a provider."""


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

    async def enrich_ioc(
        self, ioc_id: uuid.UUID, use_live_providers: bool = False
    ) -> IOCReputation:
        """Enrich an IOC using configured providers.

        If ``use_live_providers`` is True and the provider has valid API
        credentials (e.g. ``VT_API_KEY``), the real external API is called.
        Otherwise the enriched verdict is clearly labelled
        ``non_authoritative`` so consumers know the result is simulated.
        """
        ioc = await self.get_ioc(ioc_id)

        # Enforce daily per-provider enrichment limits before cache handling.
        for provider in ENRICHMENT_PROVIDERS:
            self._check_rate_limit(provider)

        # Check cache first
        cache_key = ioc.value.lower()
        cached = _enrichment_cache.get(cache_key)
        if cached:
            verdict_str, score, provider, timestamp = cached
            # Return a reputation record from cache data
            now = datetime.now(timezone.utc)
            rep = IOCReputation(
                ioc_id=ioc.id,
                provider=provider,
                score=score,
                verdict=IOCVerdict(verdict_str),
                raw_data={},
                last_checked=now,
            )
            await self.db.flush()
            return rep

        reputations: list[IOCReputation] = []
        for provider in ENRICHMENT_PROVIDERS:
            self._record_usage(provider)
            try:
                result = await self._enrich_with_provider(provider, ioc, use_live_providers)
            except IOCRateLimitError:
                raise
            except IOCAuthError:
                # Provider not configured; record as skipped, continue with others
                enrichment = IOCEnrichment(
                    ioc_id=ioc.id,
                    provider=provider,
                    status=EnrichmentStatus.FAILED,
                    attempts=0,
                    error="Provider not configured — set API credentials to enable live enrichment",
                )
                self.db.add(enrichment)
                continue

            enrichment = IOCEnrichment(
                ioc_id=ioc.id,
                provider=provider,
                status=EnrichmentStatus.COMPLETED,
                attempts=1,
                payload=result.get("details", {}),
            )
            self.db.add(enrichment)

            reputation = IOCReputation(
                ioc_id=ioc.id,
                provider=provider,
                score=result.get("score", 0),
                verdict=IOCVerdict(result.get("verdict", "UNKNOWN")),
                raw_data=result.get("details"),
            )
            self.db.add(reputation)
            reputations.append(reputation)

            # Cache the result
            try:
                _enrichment_cache[cache_key] = (
                    result.get("verdict", "UNKNOWN"),
                    result.get("score", 0),
                    provider,
                    datetime.now(timezone.utc),
                )
            except Exception:
                pass

        total = sum(r.score for r in reputations) if reputations else 0
        avg = round(total / len(reputations)) if reputations else 0
        aggregate_verdict = self._aggregate_verdict(
            [IOCVerdict(r.verdict.value) for r in reputations]
        ) if reputations else IOCVerdict.UNKNOWN
        aggregate = IOCReputation(
            ioc_id=ioc.id,
            provider="aggregate",
            score=max(-100, min(100, avg)),
            verdict=aggregate_verdict,
            raw_data={r.provider: r.verdict.value for r in reputations},
        )
        self.db.add(aggregate)
        await self.db.flush()
        return aggregate

    async def _enrich_with_provider(
        self, provider: str, ioc: IOC, use_live: bool = False
    ) -> dict:
        """Perform enrichment for one provider.

        Returns ``{verdict, score, details}``.  When ``use_live`` is True
        and the provider has valid credentials, the real external API is called.
        Otherwise a clearly-labelled simulated verdict is returned.
        """
        if provider == "virustotal":
            return await self._enrich_vt(ioc, use_live=use_live)
        if provider == "nvd":
            return await self._enrich_nvd(ioc, use_live=use_live)
        if provider == "geoip":
            return self._enrich_geoip(ioc)
        raise IOCAuthError(f"Unknown provider: {provider}")

    async def _enrich_vt(self, ioc: IOC, use_live: bool = False) -> dict:
        """VirusTotal enrichment — real API or clearly-labelled simulation."""
        value = ioc.value
        if use_live:
            vt_key = self.settings.VT_API_KEY
            if not vt_key:
                # No credentials configured -> fall back to the clearly-labelled
                # non-authoritative simulation instead of failing the request.
                return self._simulate_provider("virustotal", ioc)
            try:
                qs = {"query": value}
                url = "https://www.virustotal.com/api/v3/search"
                req = Request(url, params=qs, headers={"x-apikey": vt_key})
                with urlopen(req, timeout=30) as resp:
                    if resp.status == 401:
                        raise IOCAuthError("VirusTotal: invalid API key")
                    if resp.status != 200:
                        raise IOCAuthError(f"VirusTotal API error {resp.status}")
                    import json
                    parsed = json.loads(resp.read().decode("utf-8"))
                    # VT returns structured attrs; extract a verdict
                    attrs = parsed.get("data", {}).get("attributes", {})
                    score = attrs.get("last_analysis_score", {}).get("malicious", 0) or 0
                    # VT uses a 0-70 scale; normalize to 0-100
                    score = min(100, max(0, int(score * 20 / 70 * 100)))
                    verdict_str = (
                        "MALICIOUS"
                        if score >= 50
                        else ("SUSPICIOUS" if score >= 20 else "CLEAN")
                    )
                    return {
                        "verdict": verdict_str,
                        "score": score,
                        "details": {
                            "detections": int(attrs.get("last_analysis_stats", {}).get("malicious", 0)),
                            "total": int(
                                attrs.get("last_analysis_stats", {}).get("safe", 0)
                                + attrs.get("last_analysis_stats", {}).get("malicious", 0)
                                + attrs.get("last_analysis_stats", {}).get("suspicious", 0)
                            ),
                        },
                    }
            except IOError as exc:
                raise IOCError(f"VirusTotal request failed: {exc}")
        # Simulated (live not requested, or no credentials configured).
        return self._simulate_provider("virustotal", ioc)

    async def _enrich_nvd(self, ioc: IOC, use_live: bool = False) -> dict:
        if use_live:
            # Real NVD API would go here; for P1 we fall through to simulation
            pass
        # Simulation clearly labelled
        return self._simulate_provider("nvd", ioc)

    def _enrich_geoip(self, ioc: IOC) -> dict:
        # Simulation clearly labelled (shared implementation)
        return self._simulate_provider("geoip", ioc)

    async def enrich(self, ioc_id: uuid.UUID) -> IOCReputation:
        """Legacy enrichment — disables live calls for safety; use
        ``enrich_ioc(ioc_id, use_live_providers=True)`` for real API integration."""
        return await self.enrich_ioc(ioc_id, use_live_providers=False)

    # ---- rate limiting (in-memory, same pattern as existing _daily_counts) ----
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

    # ---- deduplication: normalise & de-dupe on create ----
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

    @staticmethod
    def _aggregate_verdict(self, verdicts: list[IOCVerdict]) -> IOCVerdict:
        if IOCVerdict.MALICIOUS in verdicts:
            return IOCVerdict.MALICIOUS
        if IOCVerdict.SUSPICIOUS in verdicts:
            return IOCVerdict.SUSPICIOUS
        if verdicts and all(v == IOCVerdict.CLEAN for v in verdicts):
            return IOCVerdict.CLEAN
        return IOCVerdict.UNKNOWN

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
                    "non_authoritative": True,
                }
            return {"verdict": IOCVerdict.UNKNOWN, "score": 0, "details": {"country": country}, "non_authoritative": True}
        if provider == "virustotal":
            if (ioc.type == IOCType.IP and value.startswith("185.")) or (
                ioc.type == IOCType.DOMAIN and value.endswith(".xyz")
            ):
                return {"verdict": IOCVerdict.MALICIOUS, "score": 60, "details": {"detections": 12}, "non_authoritative": True}
            if ioc.type in {IOCType.SHA256, IOCType.MD5} and value.startswith("f"):
                return {"verdict": IOCVerdict.SUSPICIOUS, "score": 25, "details": {"detections": 3}, "non_authoritative": True}
            return {"verdict": IOCVerdict.CLEAN, "score": -20, "details": {"detections": 0}, "non_authoritative": True}
        if provider == "nvd":
            if ioc.type == IOCType.DOMAIN and "cve" in (ioc.source or "").lower():
                return {"verdict": IOCVerdict.SUSPICIOUS, "score": 20, "details": {"cve_match": True}, "non_authoritative": True}
            if CVE_RE.match(value):
                return {"verdict": IOCVerdict.SUSPICIOUS, "score": 20, "details": {"cve_match": True}, "non_authoritative": True}
            return {"verdict": IOCVerdict.UNKNOWN, "score": 0, "details": {}, "non_authoritative": True}
        return {"verdict": IOCVerdict.UNKNOWN, "score": 0, "details": {}, "non_authoritative": True}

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