"""RBAC seed data — default roles and permissions.

RESOURCE:ACTION permission matrix (Phase 5 §4.6.4 + fixed system_auditor scope):

  resource      | actions
  --------------|-------------------------------------------
  users         | create, read, update, delete, manage
  cases         | create, read, update, delete, assign
  complaints    | create, read, update, delete
  evidence      | upload, read, download, analyze, transfer, seal
  iocs          | create, read, update, delete, enrich
  intel         | read, ingest
  alerts        | read, create, update, acknowledge, resolve
  audit_logs    | read, verify
  analytics     | read
  reports       | create, read, download
  system        | manage

Role → permissions:

  admin:              ALL
  supervisor:         ALL except system:manage, users:delete
  investigator:       cases:*, complaints:*, evidence:upload/read/download/analyze, iocs:*, intel:read, alerts:read/acknowledge/resolve
  analyst:            cases:read, complaints:read, evidence:read, iocs:read, intel:read, alerts:read, analytics:read, reports:read
  officer:            cases:create/read/update, complaints:read/update, evidence:upload/read/download, iocs:read, alerts:read
  system_auditor:     audit_logs:*, analytics:read, cases:read, complaints:read, evidence:read, reports:read
"""

# ---------------------------------------------------------------------------
# Permissions — (resource, action, description)
# ---------------------------------------------------------------------------
DEFAULT_PERMISSIONS: list[tuple[str, str, str]] = [
    # Users
    ("users", "create", "Create user accounts"),
    ("users", "read", "View user profiles"),
    ("users", "update", "Edit user profiles"),
    ("users", "delete", "Delete user accounts"),
    ("users", "manage", "Full user management (includes role changes)"),
    # Cases
    ("cases", "create", "Open new investigation cases"),
    ("cases", "read", "View case details"),
    ("cases", "update", "Update case details"),
    ("cases", "delete", "Close/delete cases"),
    ("cases", "assign", "Assign officers to cases"),
    # Complaints
    ("complaints", "create", "Submit complaints"),
    ("complaints", "read", "View complaint details"),
    ("complaints", "update", "Update complaint status"),
    ("complaints", "delete", "Delete complaints"),
    # Evidence
    ("evidence", "upload", "Upload evidence files"),
    ("evidence", "read", "View evidence metadata"),
    ("evidence", "download", "Download evidence files"),
    ("evidence", "analyze", "Run IOC extraction on evidence"),
    ("evidence", "transfer", "Initiate custody transfers"),
    ("evidence", "seal", "Seal evidence (immutable)"),
    # IOCs
    ("iocs", "create", "Add indicators of compromise"),
    ("iocs", "read", "View IOCs"),
    ("iocs", "update", "Update IOC details"),
    ("iocs", "delete", "Delete IOCs"),
    ("iocs", "enrich", "Run enrichment on IOCs"),
    # Intel
    ("intel", "read", "View intelligence events"),
    ("intel", "ingest", "Run collectors / ingest feeds"),
    # Alerts
    ("alerts", "read", "View alerts"),
    ("alerts", "create", "Create alert rules"),
    ("alerts", "update", "Update alert rules"),
    ("alerts", "acknowledge", "Acknowledge alerts"),
    ("alerts", "resolve", "Resolve alerts"),
    # Audit
    ("audit_logs", "read", "View audit logs"),
    ("audit_logs", "verify", "Verify audit chain integrity"),
    # Analytics
    ("analytics", "read", "View analytics dashboards"),
    # Reports
    ("reports", "create", "Generate reports"),
    ("reports", "read", "View report history"),
    ("reports", "download", "Download report files"),
    # System
    ("system", "manage", "System administration (DB, config, collectors)"),
]

# ---------------------------------------------------------------------------
# Roles → permission resource:action pairs
# ---------------------------------------------------------------------------
DEFAULT_ROLES: dict[str, list[tuple[str, str]]] = {
    "admin": [
        # ALL permissions — wildcard
    ],
    "supervisor": [
        ("users", "create"), ("users", "read"), ("users", "update"),
        ("cases", "create"), ("cases", "read"), ("cases", "update"), ("cases", "assign"),
        ("complaints", "create"), ("complaints", "read"), ("complaints", "update"),
        ("evidence", "upload"), ("evidence", "read"), ("evidence", "download"),
        ("evidence", "analyze"), ("evidence", "transfer"), ("evidence", "seal"),
        ("iocs", "create"), ("iocs", "read"), ("iocs", "update"), ("iocs", "enrich"),
        ("intel", "read"),
        ("alerts", "read"), ("alerts", "create"), ("alerts", "update"),
        ("alerts", "acknowledge"), ("alerts", "resolve"),
        ("audit_logs", "read"),
        ("analytics", "read"),
        ("reports", "create"), ("reports", "read"), ("reports", "download"),
    ],
    "investigator": [
        ("cases", "create"), ("cases", "read"), ("cases", "update"),
        ("complaints", "read"), ("complaints", "update"),
        ("evidence", "upload"), ("evidence", "read"), ("evidence", "download"),
        ("evidence", "analyze"),
        ("iocs", "create"), ("iocs", "read"), ("iocs", "enrich"),
        ("intel", "read"),
        ("alerts", "read"), ("alerts", "acknowledge"), ("alerts", "resolve"),
    ],
    "analyst": [
        ("cases", "read"),
        ("complaints", "read"),
        ("evidence", "read"),
        ("iocs", "read"),
        ("intel", "read"),
        ("alerts", "read"),
        ("analytics", "read"),
        ("reports", "read"),
    ],
    "officer": [
        ("cases", "create"), ("cases", "read"), ("cases", "update"),
        ("complaints", "read"), ("complaints", "update"),
        ("evidence", "upload"), ("evidence", "read"), ("evidence", "download"),
        ("iocs", "read"),
        ("alerts", "read"),
    ],
    "system_auditor": [
        ("audit_logs", "read"), ("audit_logs", "verify"),
        ("analytics", "read"),
        ("cases", "read"),
        ("complaints", "read"),
        ("evidence", "read"),
        ("reports", "read"),
    ],
}

# Role descriptions
ROLE_DESCRIPTIONS: dict[str, str] = {
    "admin": "Full system administrator",
    "supervisor": "Supervisory officer with user management (no delete)",
    "investigator": "Full case/evidence/IOC investigator",
    "analyst": "Read-only analyst with analytics access",
    "officer": "Basic case officer",
    "system_auditor": "Read-only audit and compliance",
}

# Roles whose permission set is a wildcard rather than an explicit list.
WILDCARD_ROLES = {"admin"}


def role_has_permission(role: str, resource: str, action: str) -> bool:
    """Check a role against the static permission matrix.

    Used by ``core.deps.require_permission`` for deterministic, DB-free
    enforcement. Unknown roles are denied (fail-closed).
    """
    if role in WILDCARD_ROLES:
        return True
    permissions = DEFAULT_ROLES.get(role)
    if permissions is None:
        return False
    return (resource, action) in permissions
