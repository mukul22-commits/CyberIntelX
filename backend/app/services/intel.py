import asyncio
import hashlib
import json
import logging
import urllib.error
import urllib.request
import uuid
from datetime import datetime, timezone
from typing import Awaitable, Callable, Optional
from xml.etree import ElementTree

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from backend.app.core.config import get_settings
from backend.app.db.models.intel import CollectorRun, IntelEvent
from backend.app.db.models.iocs import IOC
from backend.app.models.enums import CollectorStatus, IOCSeverity
from backend.app.services.evidence import DOMAIN_RE, IPV4_RE
from backend.app.services.iocs import IOCService
from backend.app.services.scoring import calculate_threat_score
from backend.app.services.sentiment import analyze_sentiment

logger = logging.getLogger(__name__)

RSS_FEEDS = [
    ("The Hacker News", "https://feeds.feedburner.com/TheHackersNews"),
    ("Bleeping Computer", "https://www.bleepingcomputer.com/feed/"),
]
NVD_URL = "https://services.nvd.nist.gov/rest/json/cves/2.0?resultsPerPage=20"
VT_URL = "https://www.virustotal.com/api/v3/search?query=url:"

RSS_LIMIT_PER_FEED = 20


class IntelError(Exception):
    pass


class IntelService:
    def __init__(self, db: AsyncSession):
        self.db = db

    async def ingest(
        self,
        source: str,
        title: str,
        link: Optional[str],
        severity: IOCSeverity = IOCSeverity.MEDIUM,
        confidence: float = 0.5,
        threat_score: Optional[int] = None,
        sentiment: Optional[str] = None,
        raw_data: Optional[dict] = None,
        related_iocs: Optional[list[str]] = None,
    ) -> IntelEvent | None:
        if isinstance(severity, str):
            severity = IOCSeverity(severity)

        if threat_score is None:
            threat_score = calculate_threat_score(title, link or "", source)
        if sentiment is None:
            sentiment = analyze_sentiment(title)

        fingerprint = self._fingerprint(source, link or title)
        existing = await self._find_by_fingerprint(fingerprint)
        if existing:
            return None

        ioc_values = related_iocs or []
        if ioc_values:
            ioc_service = IOCService(self.db)
            for value in ioc_values:
                ioc_type = infer_ioc_type(value)
                if ioc_type is None:
                    continue
                try:
                    await ioc_service.create_ioc(
                        ioc_type=ioc_type,
                        value=value,
                        confidence=confidence,
                        severity=severity,
                        source=source,
                    )
                except Exception:
                    logger.warning("Skipped invalid IOC value %r from %s", value, source)

        event = IntelEvent(
            source=source,
            title=title[:500],
            link=link,
            severity=severity,
            confidence=confidence,
            threat_score=threat_score,
            sentiment=sentiment,
            raw_data=raw_data,
            related_iocs=sort_unique(ioc_values),
            fingerprint=fingerprint,
        )
        self.db.add(event)
        await self.db.flush()

        from backend.app.services.alerts import AlertBus

        await AlertBus.publish(
            "intel_event",
            self.db,
            {
                "type": "intel_event",
                "source": source,
                "severity": severity.value,
                "threat_score": threat_score,
                "confidence": confidence,
                "value": (related_iocs[0] if related_iocs else None) or title[:120],
                "source_id": str(event.id),
                "title": f"Intel event from {source}",
                "message": title[:500],
            },
        )
        return event

    async def list_events(
        self,
        source: Optional[str] = None,
        severity: Optional[IOCSeverity] = None,
        limit: int = 100,
        offset: int = 0,
    ) -> list[IntelEvent]:
        stmt = select(IntelEvent)
        if source:
            stmt = stmt.where(IntelEvent.source == source)
        if severity:
            stmt = stmt.where(IntelEvent.severity == severity)
        stmt = stmt.order_by(IntelEvent.created_at.desc()).limit(limit).offset(offset)
        result = await self.db.execute(stmt)
        return list(result.scalars().all())

    async def get_event(self, event_id: uuid.UUID) -> IntelEvent:
        result = await self.db.execute(select(IntelEvent).where(IntelEvent.id == event_id))
        event = result.scalar_one_or_none()
        if not event:
            raise IntelError("Intel event not found")
        return event

    async def correlate(self, value: str) -> dict:
        normalized = value.strip().lower()
        result = await self.db.execute(select(IntelEvent))
        matching = []
        for event in result.scalars().all():
            if normalized in [i.lower() for i in (event.related_iocs or [])]:
                matching.append(event)
        ioc_result = await self.db.execute(select(IOC))
        iocs = [i for i in ioc_result.scalars().all() if i.value.lower() == normalized]
        return {
            "value": normalized,
            "events": [
                {
                    "id": str(e.id),
                    "source": e.source,
                    "title": e.title,
                    "severity": e.severity.value,
                    "confidence": e.confidence,
                    "link": e.link,
                    "created_at": e.created_at.isoformat(),
                }
                for e in matching
            ],
            "iocs": [
                {
                    "id": str(i.id),
                    "type": i.type.value,
                    "value": i.value,
                    "severity": i.severity.value,
                    "confidence": i.confidence,
                }
                for i in iocs
            ],
        }

    async def run_collector(
        self, name: str, fetch_fn: Optional[Callable[..., Awaitable[list[dict]]]] = None
    ) -> CollectorRun:
        collector = COLLECTORS.get(name)
        if collector is None:
            raise IntelError(f"Unknown collector: {name}")

        run = CollectorRun(collector_name=name, status=CollectorStatus.FAILED, items_added=0, items_skipped=0)
        self.db.add(run)
        await self.db.flush()
        started = datetime.now(timezone.utc)

        try:
            items = await collector["fn"](fetch_fn=fetch_fn)
        except Exception as exc:
            logger.exception("Collector %s failed", name)
            run.status = CollectorStatus.FAILED
            run.error = str(exc)[:500]
            run.finished_at = datetime.now(timezone.utc)
            return run

        added = 0
        skipped = 0
        for item in items:
            event = await self.ingest(
                source=item["source"],
                title=item["title"],
                link=item.get("link"),
                severity=item.get("severity", IOCSeverity.MEDIUM),
                confidence=item.get("confidence", 0.5),
                threat_score=item.get("threat_score"),
                sentiment=item.get("sentiment"),
                raw_data=item.get("raw_data"),
                related_iocs=item.get("related_iocs"),
            )
            if event:
                added += 1
            else:
                skipped += 1

        run.status = CollectorStatus.SUCCESS
        run.items_added = added
        run.items_skipped = skipped
        run.finished_at = datetime.now(timezone.utc)
        return run

    async def _find_by_fingerprint(self, fingerprint: str) -> Optional[IntelEvent]:
        result = await self.db.execute(select(IntelEvent).where(IntelEvent.fingerprint == fingerprint))
        return result.scalar_one_or_none()

    @staticmethod
    def _fingerprint(source: str, key: str) -> str:
        return hashlib.sha256(f"{source}|{key}".encode("utf-8")).hexdigest()


def sort_unique(values: list[str]) -> list[str]:
    return sorted(set(v.strip().lower() for v in values if v and v.strip()))


def infer_ioc_type(value: str) -> Optional[str]:
    from backend.app.models.enums import IOCType

    lowered = value.strip().lower()
    if IPV4_RE.match(lowered):
        return IOCType.IP
    if DOMAIN_RE.match(lowered) and "://" not in lowered:
        return IOCType.DOMAIN
    if lowered.startswith("http://") or lowered.startswith("https://"):
        return IOCType.URL
    if len(lowered) == 64 and all(c in "0123456789abcdef" for c in lowered):
        return IOCType.SHA256
    if len(lowered) == 32 and all(c in "0123456789abcdef" for c in lowered):
        return IOCType.MD5
    if "@" in lowered:
        return IOCType.EMAIL
    return None


async def collect_rss(fetch_fn: Optional[Callable[..., Awaitable[list[dict]]]] = None) -> list[dict]:
    if fetch_fn is not None:
        entries = await fetch_fn()
    else:
        entries = await _fetch_rss_live()
    return entries


async def collect_nvd(fetch_fn: Optional[Callable[..., Awaitable[dict]]] = None) -> list[dict]:
    if fetch_fn is not None:
        data = await fetch_fn()
    else:
        data = await _fetch_nvd_live()
    return _normalize_nvd(data)


async def collect_virustotal(fetch_fn: Optional[Callable[..., Awaitable[dict]]] = None) -> list[dict]:
    if fetch_fn is not None:
        data = await fetch_fn()
    else:
        data = await _fetch_vt_live()
    return _normalize_vt(data)


COLLECTORS: dict[str, dict] = {
    "rss": {"label": "RSS Threat Feeds", "fn": collect_rss},
    "nvd": {"label": "NVD CVE Feed", "fn": collect_nvd},
    "virustotal": {"label": "VirusTotal Search", "fn": collect_virustotal},
}


async def _fetch_rss_live() -> list[dict]:
    try:
        import feedparser  # optional dependency
    except ImportError:
        logger.warning("feedparser not installed; RSS collector is unavailable")
        return []

    def _parse_all() -> list[dict]:
        parsed: list[dict] = []
        for source_name, url in RSS_FEEDS:
            feed = feedparser.parse(url)
            for entry in feed.entries[:RSS_LIMIT_PER_FEED]:
                title = getattr(entry, "title", "") or "Untitled"
                link = getattr(entry, "link", "") or None
                summary = getattr(entry, "summary", "") or ""
                parsed.append(
                    {
                        "source": source_name,
                        "title": title,
                        "link": link,
                        "severity": IOCSeverity.LOW,
                        "confidence": 0.4,
                        "sentiment": "Neutral",
                        "related_iocs": extract_iocs(summary),
                        "raw_data": {"summary_excerpt": summary[:500]},
                    }
                )
        return parsed

    # feedparser is synchronous/blocking: keep it off the event loop.
    return await asyncio.to_thread(_parse_all)


async def _fetch_nvd_live() -> dict:
    """Download the raw NVD payload.

    Returns the *raw* JSON object; ``collect_nvd()`` applies
    ``_normalize_nvd()`` exactly once. Previously this function returned an
    already-normalized list, so ``collect_nvd()`` called ``_normalize_nvd()``
    on a list and raised ``AttributeError: 'list' object has no attribute
    'get'`` on every live run.
    """

    def _download() -> dict:
        with urllib.request.urlopen(
            urllib.request.Request(NVD_URL, headers={"User-Agent": "CyberIntelX/1.0"}),
            timeout=60,
        ) as resp:
            return json.loads(resp.read().decode("utf-8"))

    return await asyncio.to_thread(_download)


async def _fetch_vt_live() -> dict:
    settings = get_settings()
    if not settings.VT_API_KEY:
        return {"data": []}
    req = urllib.request.Request(
        VT_URL + "suspicious",
        headers={"x-apikey": settings.VT_API_KEY},
    )
    with urllib.request.urlopen(req, timeout=60) as resp:
        return json.loads(resp.read().decode("utf-8"))


def _normalize_vt(data: dict) -> list[dict]:
    items: list[dict] = []
    for item in data.get("data", []):
        attrs = item.get("attributes", {})
        value = attrs.get("url") or attrs.get("id") or ""
        items.append(
            {
                "source": "VirusTotal",
                "title": f"Suspicious URL: {value}",
                "link": attrs.get("url"),
                "severity": IOCSeverity.HIGH,
                "confidence": 0.9,
                "sentiment": "Negative",
                "related_iocs": [value],
                "raw_data": {"reputation": attrs.get("reputation")},
            }
        )
    return items


def _normalize_nvd(data: dict) -> list[dict]:
    items: list[dict] = []
    for item in data.get("vulnerabilities", []):
        cve = item.get("cve", {})
        cve_id = cve.get("id", "")
        descriptions = cve.get("descriptions", [])
        description = descriptions[0]["value"] if descriptions else ""
        items.append(
            {
                "source": "NVD-CVE",
                "title": f"{cve_id} - {description}",
                "link": f"https://nvd.nist.gov/vuln/detail/{cve_id}",
                "severity": IOCSeverity.HIGH,
                "confidence": 0.8,
                "threat_score": 90,
                "sentiment": "Negative",
                "related_iocs": [cve_id],
                "raw_data": {"cve_id": cve_id},
            }
        )
    return items


def extract_iocs(text: str) -> list[str]:
    found: set[str] = set()
    found.update(m.group(0) for m in IPV4_RE.finditer(text))
    found.update(m.group(0).lower() for m in DOMAIN_RE.finditer(text))
    return sorted(found)