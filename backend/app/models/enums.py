import enum


class ComplaintCategory(str, enum.Enum):
    FINANCIAL_FRAUD = "financial_fraud"
    UPI_PAYMENT_FRAUD = "upi_payment_fraud"
    PHISHING = "phishing"
    ACCOUNT_COMPROMISE = "account_compromise"
    IDENTITY_THEFT = "identity_theft"
    SOCIAL_MEDIA_ABUSE = "social_media_abuse"
    CYBER_STALKING = "cyber_stalking"
    EXTORTION = "extortion"
    MALWARE = "malware"
    RANSOMWARE = "ransomware"
    DATA_THEFT = "data_theft"
    ECOMMERCE_FRAUD = "ecommerce_fraud"
    INVESTMENT_SCAM = "investment_scam"
    IMPERSONATION = "impersonation"
    OTHER_CYBER_ENABLED = "other_cyber_enabled"


class ComplaintStatus(str, enum.Enum):
    SUBMITTED = "SUBMITTED"
    UNDER_REVIEW = "UNDER_REVIEW"
    VERIFIED = "VERIFIED"
    CASE_CREATED = "CASE_CREATED"
    CLOSED = "CLOSED"


VALID_STATUS_TRANSITIONS: dict[ComplaintStatus, list[ComplaintStatus]] = {
    ComplaintStatus.SUBMITTED: [ComplaintStatus.UNDER_REVIEW, ComplaintStatus.CLOSED],
    ComplaintStatus.UNDER_REVIEW: [ComplaintStatus.VERIFIED, ComplaintStatus.CLOSED],
    ComplaintStatus.VERIFIED: [ComplaintStatus.CASE_CREATED, ComplaintStatus.CLOSED],
    ComplaintStatus.CASE_CREATED: [ComplaintStatus.CLOSED],
    ComplaintStatus.CLOSED: [],
}


STATUS_PUBLIC_LABELS: dict[ComplaintStatus, str] = {
    ComplaintStatus.SUBMITTED: "Submitted",
    ComplaintStatus.UNDER_REVIEW: "Under Review",
    ComplaintStatus.VERIFIED: "Verified",
    ComplaintStatus.CASE_CREATED: "Case Created",
    ComplaintStatus.CLOSED: "Closed",
}


class UserRole(str, enum.Enum):
    OFFICER = "officer"
    INVESTIGATOR = "investigator"
    ANALYST = "analyst"
    SUPERVISOR = "supervisor"
    ADMIN = "admin"
    SYSTEM_AUDITOR = "system_auditor"


OFFICER_ROLES: set[UserRole] = {
    UserRole.OFFICER,
    UserRole.INVESTIGATOR,
    UserRole.ANALYST,
    UserRole.SUPERVISOR,
}

ADMIN_ROLES: set[UserRole] = {
    UserRole.ADMIN,
    UserRole.SYSTEM_AUDITOR,
}


class CaseStatus(str, enum.Enum):
    OPEN = "OPEN"
    IN_PROGRESS = "IN_PROGRESS"
    UNDER_INVESTIGATION = "UNDER_INVESTIGATION"
    PENDING_REVIEW = "PENDING_REVIEW"
    CLOSED = "CLOSED"


VALID_CASE_TRANSITIONS: dict[CaseStatus, list[CaseStatus]] = {
    CaseStatus.OPEN: [CaseStatus.IN_PROGRESS, CaseStatus.CLOSED],
    CaseStatus.IN_PROGRESS: [CaseStatus.UNDER_INVESTIGATION, CaseStatus.CLOSED],
    CaseStatus.UNDER_INVESTIGATION: [CaseStatus.PENDING_REVIEW, CaseStatus.CLOSED],
    CaseStatus.PENDING_REVIEW: [CaseStatus.CLOSED],
    CaseStatus.CLOSED: [],
}


class CasePriority(str, enum.Enum):
    LOW = "LOW"
    MEDIUM = "MEDIUM"
    HIGH = "HIGH"
    CRITICAL = "CRITICAL"


# Complaint category -> officer specialization keyword (ported from
# processing/officer_recommender.py, now with a server-side fallback).
CATEGORY_SPECIALIZATION: dict[ComplaintCategory, str] = {
    ComplaintCategory.UPI_PAYMENT_FRAUD: "financial fraud",
    ComplaintCategory.FINANCIAL_FRAUD: "financial fraud",
    ComplaintCategory.INVESTMENT_SCAM: "financial fraud",
    ComplaintCategory.PHISHING: "phishing",
    ComplaintCategory.IDENTITY_THEFT: "digital forensics",
    ComplaintCategory.ACCOUNT_COMPROMISE: "digital forensics",
    ComplaintCategory.MALWARE: "malware",
    ComplaintCategory.RANSOMWARE: "malware",
    ComplaintCategory.DATA_THEFT: "malware",
}

DEFAULT_SPECIALIZATION = "cyber crime"


class EvidenceStatus(str, enum.Enum):
    UPLOADED = "UPLOADED"
    PROCESSING = "PROCESSING"
    ANALYZED = "ANALYZED"
    FAILED = "FAILED"


class CustodyStatus(str, enum.Enum):
    IN_CUSTODY = "IN_CUSTODY"
    CHECKED_OUT = "CHECKED_OUT"
    RELEASED = "RELEASED"
    SEALED = "SEALED"


class EvidenceCategory(str, enum.Enum):
    DEVICE_IMAGE = "DEVICE_IMAGE"
    DOCUMENT = "DOCUMENT"
    LOG = "LOG"
    MEDIA = "MEDIA"
    OTHER = "OTHER"


class EvidenceAccessAction(str, enum.Enum):
    VIEW = "view"
    DOWNLOAD = "download"
    ANALYZE = "analyze"
    EXPORT = "export"
    DENIED = "denied"


EVIDENCE_ALLOWED_TYPES: set[str] = {
    "image/jpeg", "image/png", "image/gif", "image/webp",
    "application/pdf", "video/mp4", "video/quicktime",
    "text/plain", "application/zip",
}


class IOCType(str, enum.Enum):
    IP = "ip"
    DOMAIN = "domain"
    URL = "url"
    SHA256 = "sha256"
    MD5 = "md5"
    EMAIL = "email"
    PHONE = "phone"
    BITCOIN_ADDRESS = "bitcoin_address"


class IOCSeverity(str, enum.Enum):
    LOW = "LOW"
    MEDIUM = "MEDIUM"
    HIGH = "HIGH"
    CRITICAL = "CRITICAL"


class IOCVerdict(str, enum.Enum):
    MALICIOUS = "MALICIOUS"
    SUSPICIOUS = "SUSPICIOUS"
    CLEAN = "CLEAN"
    UNKNOWN = "UNKNOWN"


class EnrichmentStatus(str, enum.Enum):
    PENDING = "PENDING"
    RUNNING = "RUNNING"
    COMPLETED = "COMPLETED"
    FAILED = "FAILED"


class CollectorStatus(str, enum.Enum):
    SUCCESS = "SUCCESS"
    FAILED = "FAILED"


class AlertStatus(str, enum.Enum):
    NEW = "NEW"
    SEEN = "SEEN"
    ACKNOWLEDGED = "ACKNOWLEDGED"
    RESOLVED = "RESOLVED"
    DISMISSED = "DISMISSED"


class AlertChannel(str, enum.Enum):
    EMAIL = "email"
    IN_APP = "in_app"
    PUSH = "push"
    WEBHOOK = "webhook"


class ReportStatus(str, enum.Enum):
    PENDING = "PENDING"
    DONE = "DONE"
    FAILED = "FAILED"


REPORT_TYPES: list[str] = [
    "complaints_csv",
    "complaints_pdf",
    "cases_csv",
    "cases_pdf",
    "iocs_csv",
    "iocs_pdf",
]


class ReportFormat(str, enum.Enum):
    CSV = "csv"
    PDF = "pdf"


ENRICHMENT_PROVIDERS: list[str] = ["virustotal", "nvd", "geoip"]
