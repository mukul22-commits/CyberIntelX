# PHASE 14 SECURITY FINDINGS

## Post-Audit Database Remediation Update

**Verification date:** 28 November 2026
**Scope:** DB-001 / SEC-009 — campaign creator foreign-key remediation

This update records remediation and live-database verification performed after the original Phase 14 audit observations. It supersedes earlier statements in this report that describe the campaign foreign key as currently absent. The original findings and evidence are retained below as the historical audit record.

### Remediation and live PostgreSQL evidence

- **Applied Alembic revision:** `019_campaign_created_by_fk`
- **Verified migration state:** `019_campaign_created_by_fk` (head)
- **Verified constraint:** `campaigns_created_by_fkey`
- **Constraint definition:** `FOREIGN KEY (created_by) REFERENCES users(id)`
- **Constraint validation:** `convalidated = true`
- **Orphaned campaign creator references:** `0`
- **Verification result:** PASS for the existence and validation of this specific campaign foreign-key constraint.

The live PostgreSQL catalog verification confirmed the constraint and its validated state. The orphan-reference query returned zero rows. This establishes that the previously identified missing-constraint condition has been remediated in the inspected database.

### Finding status and remaining verification

- **DB-001:** Remediation applied; live database constraint verified. Final finding closure remains pending PostgreSQL integration testing.
- **SEC-009:** Remains the security cross-reference for DB-001. It is not a separate or duplicate database defect.
- **Pending evidence:** PostgreSQL integration tests must verify application behavior and confirm that an invalid `campaigns.created_by` reference is rejected by PostgreSQL.
- **Scope limitation:** This verification does not certify the entire database schema, all relationships, tenant isolation, database privileges, backup recovery, or production operational readiness.

The previous finding severity describes the risk identified during the original audit; it is not a statement that the missing foreign key remains absent after this remediation.

### Overall production decision

**PRODUCTION DECISION: REJECTED — unchanged.**

This database remediation does not resolve the other outstanding production blockers. In particular, PostgreSQL credential rotation remains unconfirmed, and production secrets/configuration, TLS, dependency security, authentication and authorization controls, PostgreSQL integration testing, backup recovery, and operational readiness still require appropriate verification.

No production approval is granted by this update.


## 1. Executive Summary

The Phase 14 security audit identified security weaknesses and unresolved verification gaps involving secret management, database integrity, production configuration, authorization, rate limiting, dependency security, and operational controls.

The findings below distinguish confirmed defects from risks that require further testing.

**Overall Security Decision: REJECTED FOR PRODUCTION**

Production deployment must remain blocked until the critical findings are remediated and independently verified.

### Finding Summary

| Finding ID | Finding | Severity | Status |
|---|---|---|---|
| SEC-001 | Development signing secret requires replacement | HIGH | Remediation required |
| SEC-002 | PostgreSQL credential disclosed during audit | CRITICAL | Rotation unconfirmed |
| SEC-003 | Production environment and database TLS configuration not established | HIGH | Verification required |
| SEC-004 | In-memory rate limiting unsuitable for distributed production deployment | HIGH | Remediation required |
| SEC-005 | CORS production restrictions require verification | MEDIUM | Verification required |
| SEC-006 | Dependency vulnerability audit not completed | HIGH | Pending |
| SEC-007 | Dependency version and supply-chain controls require review | MEDIUM | Pending |
| SEC-008 | Session revocation behavior requires independent verification | HIGH | Not independently verified |
| SEC-009 | Campaign database foreign-key integrity defect | CRITICAL | Confirmed |
| SEC-010 | Public endpoint authentication and authorization isolation requires verification | HIGH | Not independently verified |
| OBS-001 | Security logging and monitoring coverage requires further validation | MEDIUM | Pending |
| OBS-002 | Security control documentation and evidence completeness | LOW | Improvement required |

Severity labels describe audit risk and remediation priority. They do not imply that every finding has been independently exploited or reproduced.

---

## 2. Detailed Security Findings

### SEC-001: Development Signing Secret Requires Replacement

- **Severity:** HIGH
- **Category:** Cryptographic Security / Secret Management
- **Status:** Remediation required

**Description**

The audit material identified a development or placeholder signing secret in the local configuration.

Development secrets must not be used for production authentication or token signing.

**Risk**

If a predictable or publicly known signing secret is used in production, an attacker may be able to forge or manipulate authentication tokens, depending on the implementation.

**Evidence**

- The supplied audit material identified a development placeholder signing key.
- Production-grade secret generation and deployment configuration have not been independently verified.
- The actual secret value is intentionally excluded from this report.

**Required remediation**

1. Generate a cryptographically secure production signing secret.
2. Store it in an approved secret-management mechanism.
3. Ensure development secrets cannot be used in production.
4. Review token signing algorithm and verification configuration.
5. Rotate any affected credentials or tokens where necessary.
6. Verify the configuration without printing secret values.

**Acceptance criteria**

- No development placeholder secret is used in production.
- Production signing material is securely managed.
- Authentication and token verification tests pass using the production configuration.

---

### SEC-002: PostgreSQL Credential Disclosed During Audit

- **Severity:** CRITICAL
- **Category:** Credential Exposure / Database Security
- **Status:** OPEN — ROTATION UNCONFIRMED

**Description**

A PostgreSQL database credential was disclosed in audit material during the Phase 14 review.

The credential value is deliberately omitted from this report.

**Risk**

A disclosed database credential may allow unauthorized database access if it remains valid and reachable.

Potential consequences include:

- Unauthorized access to application data.
- Modification or deletion of database records.
- Exposure of sensitive user information.
- Privilege escalation depending on the database account.
- Compromise of application integrity.

**Evidence**

- A PostgreSQL connection string containing a credential was supplied during the audit.
- The credential was visible in the submitted material.
- Credential rotation has not been confirmed.

**Credential rotation status: UNCONFIRMED.**

A PostgreSQL database credential was disclosed during the audit. Rotation has not been confirmed. The credential must be rotated, and the updated credential must be stored securely. No credential value is reproduced in this report.

**Required remediation**

1. Rotate the disclosed PostgreSQL credential immediately.
2. Update the local environment configuration securely.
3. Review whether the exposed credential was reused elsewhere.
4. Use a dedicated least-privilege application database account.
5. Restrict database network access.
6. Review database authentication logs for suspicious access where available.
7. Avoid including credentials in terminal output, logs, screenshots, or audit reports.

**Acceptance criteria**

- The exposed credential has been rotated.
- The replacement credential is stored securely.
- The application works with the replacement credential.
- The application database account has only the privileges it requires.
- Rotation completion is supported by evidence that does not expose the credential.

**Important:** This finding must not be marked CLOSED until rotation is completed and verified.

---

### SEC-003: Production Environment and Database TLS Configuration Not Established

- **Severity:** HIGH
- **Category:** Deployment Security / Transport Security
- **Status:** OPEN — VERIFICATION REQUIRED

**Description**

The supplied audit material identified development-oriented environment settings and disabled database SSL configuration.

The available evidence does not establish a hardened production environment with verified encrypted database transport.

**Risk**

Insufficient environment separation or unencrypted database connections can expose application data, credentials, or authentication material.

**Evidence**

- The supplied configuration was identified as development-oriented.
- Database SSL was reported as disabled.
- Production deployment settings have not been independently verified.

**Required remediation**

1. Separate development, testing, staging, and production configurations.
2. Enable and enforce database TLS where supported and required by the deployment architecture.
3. Validate database certificates.
4. Remove development-only settings from production configuration.
5. Ensure production secrets are supplied securely.
6. Validate production environment configuration before deployment.

**Acceptance criteria**

- Production environment configuration is explicitly identified.
- Database transport security is enabled and verified.
- Development credentials and settings cannot be used in production.

---

### SEC-004: In-Memory Rate Limiting

- **Severity:** HIGH
- **Category:** Availability / Abuse Prevention
- **Status:** OPEN — REMEDIATION REQUIRED FOR MULTI-WORKER PRODUCTION

**Description**

The supplied audit material identifies an in-memory rate-limiting implementation.

In-memory counters are local to an application process and are not inherently shared across multiple workers or application instances.

**Risk**

An attacker may bypass intended rate limits by distributing requests across workers or instances.

Application restarts may also reset counters.

**Evidence**

- In-memory rate limiting was identified in the supplied project material.
- Shared production rate-limit storage has not been demonstrated.

**Required remediation**

1. Evaluate a shared rate-limit backend.
2. Use centralized counters for multi-worker or multi-instance deployments.
3. Apply appropriate limits to authentication, public complaint submission, and expensive enrichment endpoints.
4. Ensure rate-limit behavior remains consistent across application instances.
5. Test rate-limit behavior under concurrent requests.

**Acceptance criteria**

- Rate limits are consistently enforced across deployed workers.
- Sensitive endpoints have documented limits.
- Rate-limit behavior is tested under concurrent access.

---

### SEC-005: CORS Production Restrictions Require Verification

- **Severity:** MEDIUM
- **Category:** API Security
- **Status:** OPEN — VERIFICATION REQUIRED

**Description**

The supplied audit material identified CORS configuration requiring production review.

The available evidence does not establish that production origins are restricted to the approved frontend domains.

**Risk**

Overly permissive cross-origin configuration can increase exposure to browser-based attacks, particularly when combined with credentialed requests or other application weaknesses.

**Required remediation**

1. Explicitly define approved production origins.
2. Avoid wildcard origins when credentials are enabled.
3. Review permitted methods and headers.
4. Verify credential handling.
5. Test preflight requests and unauthorized origins.

**Acceptance criteria**

- Only approved origins are allowed.
- Unapproved origins are rejected.
- Credentialed CORS behavior is correctly restricted.

---

### SEC-006: Dependency Vulnerability Audit Not Completed

- **Severity:** HIGH
- **Category:** Supply Chain Security
- **Status:** OPEN — PENDING AUDIT

**Description**

A complete backend and frontend dependency vulnerability assessment has not been demonstrated in the available audit evidence.

**Risk**

Unidentified vulnerable dependencies may introduce exploitable weaknesses into the application.

**Evidence**

- The supplied audit material states that `pip-audit` and `npm audit` were not executed.
- No complete dependency vulnerability report was provided.

**Required remediation**

1. Run an appropriate Python dependency vulnerability audit.
2. Run an appropriate npm dependency vulnerability audit.
3. Review direct and transitive dependencies.
4. Assess severity and exploitability.
5. Update vulnerable packages through controlled changes.
6. Repeat tests after dependency updates.

**Acceptance criteria**

- Backend and frontend dependency audit results are documented.
- Critical and high-risk vulnerabilities are remediated or formally risk-accepted.
- Dependency audit evidence is retained.

---

### SEC-007: Dependency Version and Supply-Chain Controls Require Review

- **Severity:** MEDIUM
- **Category:** Software Supply Chain
- **Status:** OPEN — REVIEW REQUIRED

**Description**

Dependency pinning, lockfile integrity, and reproducible dependency installation require further verification.

**Risk**

Uncontrolled dependency changes may introduce unexpected behavior, incompatible versions, or vulnerable packages.

**Required remediation**

1. Review Python dependency declarations.
2. Review npm lockfile consistency.
3. Ensure production installations use controlled dependency versions.
4. Document dependency update procedures.
5. Review package sources and integrity verification.

**Acceptance criteria**

- Dependency versions are controlled.
- Lockfiles are maintained.
- Production installation procedures are reproducible.

---

### SEC-008: Session Revocation Behavior Requires Independent Verification

- **Severity:** HIGH
- **Category:** Authentication / Session Management
- **Status:** OPEN — NOT INDEPENDENTLY VERIFIED

**Description**

The supplied material describes token-version-based invalidation following user role changes or account deactivation.

However, the complete revocation behavior has not been independently demonstrated for all relevant authentication and refresh-token flows.

**Risk**

If revocation is incomplete, previously issued credentials may remain usable after account deactivation, privilege changes, or suspected compromise.

**Required remediation**

1. Verify access-token invalidation after role changes.
2. Verify access-token invalidation after account deactivation.
3. Verify refresh-token rotation and revocation.
4. Test reuse of revoked refresh tokens.
5. Test concurrent refresh requests.
6. Verify behavior after application restarts.

**Acceptance criteria**

- Revoked tokens cannot be reused.
- Deactivated accounts cannot continue authenticated operations.
- Role changes invalidate credentials according to the documented security policy.

---

### SEC-009: Campaign Database Foreign-Key Integrity Defect

- **Severity:** CRITICAL
- **Priority:** P0 — RELEASE BLOCKER
- **Category:** Database Integrity / Authorization
- **Status:** CONFIRMED

**Description**

Direct inspection of the live PostgreSQL database confirmed that the `campaigns` table has no foreign-key constraints.

The expected relationship:

`campaigns.created_by → users.id`

is absent.

The `created_by` column exists and is marked NOT NULL, but NOT NULL does not enforce referential integrity.

**Evidence**

A read-only PostgreSQL catalog query against `pg_constraint` returned:

`RESULT: NO FOREIGN KEYS FOUND ON CAMPAIGNS`

The campaign table column inspection also confirmed that `created_by` is a non-null UUID column.

The reported Alembic revision is `018_campaigns`, but the revision number alone does not establish that the expected database constraints exist.

**Database finding reference:** DB-001 — Confirmed absence of foreign-key constraints on the live `campaigns` table.

The expected relationship `campaigns.created_by → users.id` is missing. Refer to `PHASE_14_DATABASE_VERIFICATION.md`, finding DB-001, for the database evidence.

**Risk**

The database may permit campaign records to reference nonexistent users.

Potential consequences include:

- Orphaned campaign creator references.
- Broken ownership relationships.
- Inconsistent audit attribution.
- Data integrity failures.
- Unexpected application behavior when related user records are accessed or deleted.

**Required remediation**

1. Review the campaign ORM model and migration history.
2. Determine why the live database lacks the expected constraint.
3. Check existing campaign records for orphaned creator references.
4. Prepare a reviewed and reversible database remediation plan.
5. Add the correct foreign-key constraint through an approved migration.
6. Verify the constraint in PostgreSQL after remediation.
7. Test valid and invalid creator references.
8. Record the migration and verification evidence.

**Important:** Do not blindly reapply migration `018_campaigns`. Investigate migration state and actual database schema before preparing any corrective migration.

**Acceptance criteria**

- The expected foreign-key constraint exists in PostgreSQL.
- Existing campaign records satisfy referential integrity.
- Invalid creator references are rejected by the database.
- Database integration tests pass against PostgreSQL.
- Remediation is independently verified.

**Production impact: RELEASE BLOCKER.**

---

### SEC-010: Public Endpoint Authentication and Authorization Isolation Requires Verification

- **Severity:** HIGH
- **Category:** Authentication / Authorization
- **Status:** OPEN — NOT INDEPENDENTLY VERIFIED

**Description**

The application includes public-facing endpoints and authenticated internal operations.

The available evidence does not establish that every public endpoint is correctly isolated from internal administrative and investigative functionality.

**Risk**

Incorrect authorization boundaries could expose sensitive internal records or administrative functionality to unauthenticated users.

**Required remediation**

1. Inventory all public API endpoints.
2. Verify authentication requirements for internal endpoints.
3. Verify that public endpoints expose only intended data.
4. Test access using unauthenticated requests.
5. Test access using low-privilege accounts.
6. Review object-level authorization and tenant isolation.
7. Verify that error responses do not disclose sensitive internal information.

**Acceptance criteria**

- Public endpoints expose only approved functionality.
- Internal operations require the appropriate authentication and permissions.
- Unauthorized access attempts are rejected.
- Object-level and tenant-level authorization are tested.

---

## 3. Additional Observations

### OBS-001: Security Logging and Monitoring Coverage

- **Severity:** MEDIUM
- **Status:** OPEN — IMPROVEMENT REQUIRED

Security logging and monitoring coverage require further validation.

The audit material describes audit logging for several important application events, but complete coverage, alerting, retention, and production monitoring have not been independently established.

Recommended improvements:

- Verify authentication failure logging.
- Verify administrative action logging.
- Verify security-sensitive configuration changes are recorded.
- Protect logs against unauthorized modification.
- Establish appropriate retention policies.
- Configure alerts for suspicious activity.

### OBS-002: Security Documentation and Evidence Completeness

- **Severity:** LOW
- **Status:** OPEN — DOCUMENTATION IMPROVEMENT

Security documentation should distinguish:

- Implemented controls.
- Automated test coverage.
- Manually verified behavior.
- Production configuration evidence.
- Unverified assumptions.
- Outstanding remediation items.

Claims of production security must be supported by reproducible evidence.

---

## 4. Security Verification Limitations

The following limitations apply to this audit:

1. Backend automated tests were previously reported as 237 passed and zero failed. This result has not been freshly rerun for this report.
2. The backend test configuration uses SQLite in-memory. It does not establish production PostgreSQL integrity.
3. Frontend TypeScript checking and production build were previously reported as successful.
4. PostgreSQL connectivity and Alembic revision inspection were performed.
5. Direct database inspection confirmed the absence of campaign foreign-key constraints.
6. A complete dependency vulnerability audit has not been demonstrated.
7. Full browser-driven end-to-end testing has not been demonstrated.
8. Credential rotation has not been confirmed.
9. Production deployment hardening and backup recovery have not been independently verified.

Passing automated tests does not establish that all security controls are effective in production.

---

## 5. Remediation Priority

| Priority | Finding | Required Action |
|---|---|---|
| P0 | SEC-002 | Rotate disclosed PostgreSQL credential |
| P0 | SEC-009 / DB-001 | Investigate and remediate missing campaign foreign key |
| P1 | SEC-001 | Replace development signing secret |
| P1 | SEC-003 | Establish production environment and database TLS |
| P1 | SEC-004 | Implement shared rate limiting where required |
| P1 | SEC-006 | Complete dependency vulnerability audits |
| P1 | SEC-008 | Independently verify session revocation |
| P1 | SEC-010 | Verify public/internal endpoint isolation |
| P2 | SEC-005 | Verify production CORS restrictions |
| P2 | SEC-007 | Review dependency and supply-chain controls |
| P2 | OBS-001 | Improve security monitoring |
| P3 | OBS-002 | Improve security documentation |

---

## 6. Overall Security Assessment

The Phase 14 audit identified significant unresolved risks.

The most serious confirmed issues are:

1. A PostgreSQL credential was disclosed, and rotation remains unconfirmed.
2. The live campaign table has no foreign-key constraints.
3. Production security configuration has not been sufficiently established.
4. Dependency vulnerability scanning remains incomplete.
5. Several authentication and authorization controls require independent verification.

These findings prevent a defensible production security approval.

### Final Security Decision

**REJECTED — NOT APPROVED FOR PRODUCTION**

Production approval may be reconsidered only after critical findings are remediated and independently verified.

No application source-code changes, database migrations, Git commits, or Git pushes are authorized by this audit report.

---

## 7. Related Phase 14 Reports

| Report | Purpose |
|---|---|
| `PHASE_14_INDEPENDENT_AUDIT_REPORT.md` | Overall independent audit decision |
| `PHASE_14_DATABASE_VERIFICATION.md` | Database evidence for DB-001 |
| `PHASE_14_FUNCTIONAL_VERIFICATION.md` | Functional verification scope and limitations |
| `PHASE_14_PRODUCTION_READINESS.md` | Production deployment assessment |
| `PHASE_14_REMEDIATION_BACKLOG.md` | Remediation tasks and acceptance criteria |

**Cross-report identifier rule:** SEC-009 is the security finding associated with database finding DB-001. Both identifiers refer to the same confirmed campaign foreign-key defect.