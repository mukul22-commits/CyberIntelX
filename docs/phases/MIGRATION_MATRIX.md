# SQLite-to-API Migration Matrix

Generated from repository scan. Lists every `sqlite3.connect()` call in dashboard pages and processing modules that are reachable from production UI.

## Legend
- **Status**: `DIRECT` = raw sqlite3 in page; `PROCESSING` = via processing/ module; `MIGRATED` = uses API client with fallback; `BLOCKED` = no API endpoint exists
- **Priority**: P0 = blocker for PG-only operation; P1 = high-value migration; P2 = nice-to-have

---

## Dashboard Pages (Direct SQLite Access)

| # | File | Function | SQLite DB | Operation | Replacement API | Replacement Service | Status | Priority |
|---|------|----------|-----------|-----------|-----------------|---------------------|--------|----------|
| 1 | `chain_of_custody_dashboard.py` | `chain_of_custody_dashboard` | `chain_of_custody.db` | SELECT custody_log | `GET /evidence/{id}/custody` | `EvidenceService.list_custody` | MIGRATED | P0 |
| 2 | `alert_center.py` | `alert_center` | `complaints.db` | SELECT alerts | `GET /alerts/` | `AlertService.list` | MIGRATED | P0 |
| 3 | `report_generator.py` | `report_generator` | `complaints.db` | SELECT complaints+evidence | `GET /reports/` + evidence | `ReportService` | DIRECT | P0 |
| 4 | `case_timeline_dashboard.py` | `case_timeline_dashboard` | `timeline.db` | SELECT timeline | `GET /cases/{id}/timeline` | `CaseService.get_timeline` | DIRECT | P1 |
| 5 | `assigned_cases.py` | `assigned_cases` | `complaints.db` | SELECT complaints | `GET /cases/` | `CaseService.list` | DIRECT | P1 |
| 6 | `case_assignment_dashboard.py` | `case_assignment_dashboard` | `complaints.db` | SELECT + UPDATE | `GET/PUT /cases/{id}/assign` | `CaseService.assign` | DIRECT | P1 |
| 7 | `cyber_fusion_center.py` | `cyber_fusion_center` | `cybercrime.db`, `complaints.db` | SELECT intel+complaints | `GET /intel/events`, `/complaints/` | `IntelService`, `ComplaintService` | DIRECT | P1 |
| 8 | `executive_brief.py` | `executive_brief` | `complaints.db` | SELECT complaints | `GET /analytics/complaints` | `AnalyticsService.complaints_kpis` | DIRECT | P1 |
| 9 | `fraud_prediction.py` | `fraud_prediction` | `complaints.db` | SELECT + ML | `GET /analytics/fraud-prediction` | `AnalyticsService.fraud_prediction` | DIRECT | P2 |
| 10 | `export_complaints.py` | `export_complaints` | `complaints.db` | SELECT + CSV | `GET /complaints/` + export | `ComplaintService.export` | DIRECT | P2 |
| 11 | `heatmap_dashboard.py` | `heatmap_dashboard` | `complaints.db` | SELECT geo | `GET /analytics/heatmap` | `AnalyticsService.heatmap` | DIRECT | P2 |
| 12 | `intelligence_normalizer_dashboard.py` | `intelligence_normalizer_dashboard` | `cybercrime.db` | SELECT intel | `GET /intel/events` | `IntelService.list` | DIRECT | P2 |
| 13 | `fusion_center_home.py` | `fusion_center_home` | `cybercrime.db` | SELECT intel | `GET /intel/events` | `IntelService.list` | DIRECT | P1 |
| 14 | `intelligence_report.py` | `intelligence_report` | `cybercrime.db` | SELECT intel | `GET /reports/intel` | `ReportService.intel` | DIRECT | P2 |
| 15 | `incident_board.py` | `incident_board` | `complaints.db` | SELECT complaints | `GET /cases/` | `CaseService.list` | DIRECT | P1 |
| 16 | `intelligence_score_dashboard.py` | `intelligence_score_dashboard` | `cybercrime.db` | SELECT intel | `GET /analytics/intel-score` | `AnalyticsService.intel_score` | DIRECT | P2 |
| 17 | `investigator_workspace.py` | `investigator_workspace` | `complaints.db` | SELECT complaints | `GET /cases/{id}` | `CaseService.get` | DIRECT | P1 |
| 18 | `my_complaints.py` | `my_complaints` | `complaints.db` | SELECT complaints | `GET /public/complaints` | `ComplaintService.public_list` | DIRECT | P1 |
| 19 | `notification_center.py` | `notification_center` | `cybercrime.db` | SELECT notifications | `GET /notifications/` | `NotificationService.list` | DIRECT | P2 |
| 20 | `officer_analytics.py` | `officer_analytics` | `officers.db` | SELECT officers | `GET /analytics/officers` | `AnalyticsService.officer_kpis` | DIRECT | P1 |
| 21 | `officer_case_workspace.py` | `officer_case_workspace` | `complaints.db` | SELECT complaints | `GET /cases/` | `CaseService.list` | DIRECT | P1 |
| 22 | `officer_performance.py` | `officer_performance` | `complaints.db` | SELECT complaints | `GET /analytics/officer-performance` | `AnalyticsService.officer_performance` | DIRECT | P1 |
| 23 | `officer_workload_dashboard.py` | `officer_workload_dashboard` | `complaints.db` | SELECT complaints | `GET /analytics/workload` | `AnalyticsService.workload` | DIRECT | P1 |
| 24 | `sector_risk_dashboard.py` | `sector_risk_dashboard` | `cybercrime.db` | SELECT intel | `GET /analytics/sector-risk` | `AnalyticsService.sector_risk` | DIRECT | P2 |
| 25 | `threat_actor_dashboard.py` | `threat_actor_dashboard` | `complaints.db` | SELECT complaints | `GET /intel/threat-actors` | `ThreatActorService.list` | DIRECT | P2 |
| 26 | `threat_ticker.py` | `threat_ticker` | `complaints.db` | SELECT complaints | `GET /threat-monitoring/feed` | `ThreatMonitoringService.feed` | DIRECT | P1 |
| 27 | `threat_heatmap.py` | `threat_heatmap` | `complaints.db` | SELECT complaints | `GET /analytics/threat-heatmap` | `AnalyticsService.threat_heatmap` | DIRECT | P2 |
| 28 | `threat_monitoring_dashboard.py` | `threat_monitoring_dashboard` | `threat_monitoring.db` | SELECT feeds | `GET /threat-monitoring/feed` | `ThreatMonitoringService.feed` | MIGRATED | P1 |
| 29 | `track_complaint.py` | `track_complaint` | `complaints.db` | SELECT complaint | `GET /public/complaints/{ref}` | `ComplaintService.track` | DIRECT | P1 |
| 30 | `threat_matrix.py` | `threat_matrix` | `complaints.db` | SELECT complaints | `GET /analytics/threat-matrix` | `AnalyticsService.threat_matrix` | DIRECT | P2 |
| 31 | `victim_dashboard.py` | `victim_dashboard` | `complaints.db` | SELECT complaints | `GET /public/complaints` | `ComplaintService.public_list` | DIRECT | P1 |
| 32 | `victim_registration.py` | `victim_registration` | `complaints.db` | INSERT complaint | `POST /public/complaints` | `ComplaintService.create_public` | DIRECT | P1 |
| 33 | `whois_dashboard.py` | `whois_dashboard` | `cybercrime.db` | SELECT whois | `GET /intel/whois` | `IntelService.whois` | DIRECT | P2 |
| 34 | `virustotal_dashboard.py` | `virustotal_dashboard` | `cybercrime.db` | SELECT VT | `GET /intel/virustotal` | `IntelService.virustotal` | DIRECT | P2 |
| 35 | `vulnerability_dashboard.py` | `vulnerability_dashboard` | `cybercrime.db` | SELECT vulns | `GET /intel/vulnerabilities` | `IntelService.vulnerabilities` | DIRECT | P2 |
| 36 | `verification_dashboard.py` | `verification_dashboard` | `complaints.db` | SELECT complaints | `GET /analytics/verification` | `AnalyticsService.verification` | DIRECT | P2 |
| 37 | `daily_brief_dashboard.py` | `daily_brief_dashboard` | `cybercrime.db` | SELECT intel | `GET /intel/daily-brief` | `IntelService.daily_brief` | DIRECT | P2 |
| 38 | `domain_intelligence_dashboard.py` | `domain_intelligence_dashboard` | `cybercrime.db` | SELECT domains | `GET /intel/domains` | `IntelService.domains` | DIRECT | P2 |
| 39 | `email_intelligence_dashboard.py` | `email_intelligence_dashboard` | `cybercrime.db` | SELECT emails | `GET /intel/emails` | `IntelService.emails` | DIRECT | P2 |
| 40 | `active_incident_center.py` | `active_incident_center` | `complaints.db` | SELECT complaints | `GET /cases/?status=active` | `CaseService.list_active` | DIRECT | P1 |
| 41 | `advanced_correlation_dashboard.py` | `advanced_correlation_dashboard` | `cybercrime.db` | SELECT intel | `GET /intel/correlations` | `IntelService.correlations` | DIRECT | P2 |
| 42 | `ai_assistant_dashboard.py` | `ai_assistant_dashboard` | `complaints.db` | SELECT complaints | `GET /ml/assistant` | `MLService.assistant` | DIRECT | P2 |
| 43 | `ai_report_dashboard.py` | `ai_report_dashboard` | `complaints.db` | SELECT + ML | `GET /ml/report` | `MLService.report` | DIRECT | P2 |
| 44 | `alert_engine_dashboard.py` | `alert_engine_dashboard` | `complaints.db` | SELECT alerts | `GET /alerts/` | `AlertService.list` | MIGRATED | P0 |
| 45 | `analyst_operations_center.py` | `analyst_operations_center` | `complaints.db` | SELECT complaints | `GET /cases/` | `CaseService.list` | DIRECT | P1 |
| 46 | `case_intelligence_dashboard.py` | `case_intelligence_dashboard` | `complaints.db` | SELECT complaints | `GET /cases/{id}/intel` | `CaseService.intel` | DIRECT | P1 |
| 47 | `case_prioritization_dashboard.py` | `case_prioritization_dashboard` | `complaints.db` | SELECT + score | `GET /analytics/prioritization` | `AnalyticsService.prioritization` | DIRECT | P1 |
| 48 | `campaign_dashboard.py` | `campaign_dashboard` | `complaints.db` | SELECT campaigns | `GET /analytics/campaigns` | `AnalyticsService.campaigns` | DIRECT | P2 |
| 49 | `fraud_ring_dashboard.py` | `fraud_ring_dashboard` | `complaints.db` | SELECT + ML | `GET /analytics/fraud-rings` | `AnalyticsService.fraud_rings` | DIRECT | P2 |
| 50 | `ioc_correlation_dashboard.py` | `ioc_correlation_dashboard` | `cybercrime.db` | SELECT IOCs | `GET /iocs/correlations` | `IOCService.correlations` | DIRECT | P2 |
| 51 | `ioc_enrichment_dashboard.py` | `ioc_enrichment_dashboard` | `cybercrime.db` | SELECT IOCs | `GET /iocs/enrich` | `IOCService.enrich` | DIRECT | P2 |
| 52 | `ioc_fusion_dashboard.py` | `ioc_fusion_dashboard` | `cybercrime.db` | SELECT IOCs | `GET /iocs/fusion` | `IOCService.fusion` | DIRECT | P2 |
| 53 | `ioc_fusion_v2_dashboard.py` | `ioc_fusion_v2_dashboard` | `cybercrime.db` | SELECT IOCs | `GET /iocs/fusion-v2` | `IOCService.fusion_v2` | DIRECT | P2 |
| 54 | `ioc_reputation_dashboard.py` | `ioc_reputation_dashboard` | `cybercrime.db` | SELECT IOCs | `GET /iocs/reputation` | `IOCService.reputation` | DIRECT | P2 |
| 55 | `link_analysis_dashboard.py` | `link_analysis_dashboard` | `cybercrime.db` | SELECT graph | `GET /intel/link-analysis` | `GraphService.link_analysis` | DIRECT | P2 |
| 56 | `entity_resolution_dashboard.py` | `entity_resolution_dashboard` | `cybercrime.db` | SELECT entities | `GET /intel/entity-resolution` | `IntelService.entity_resolution` | DIRECT | P2 |
| 57 | `national_threat_center.py` | `national_threat_center` | `cybercrime.db` | SELECT threats | `GET /analytics/national-threat` | `AnalyticsService.national_threat` | DIRECT | P2 |
| 58 | `threat_cluster_dashboard.py` | `threat_cluster_dashboard` | `cybercrime.db` | SELECT clusters | `GET /analytics/threat-clusters` | `AnalyticsService.threat_clusters` | DIRECT | P2 |
| 59 | `threat_forecast_dashboard.py` | `threat_forecast_dashboard` | `cybercrime.db` | SELECT + forecast | `GET /intel/forecast` | `IntelService.forecast` | DIRECT | P2 |
| 60 | `threat_trend_dashboard.py` | `threat_trend_dashboard` | `cybercrime.db` | SELECT trends | `GET /analytics/threat-trends` | `AnalyticsService.threat_trends` | DIRECT | P2 |

---

## Processing Modules (Called by Pages or Used Directly)

| # | File | Function | SQLite DB | Operation | Replacement API | Replacement Service | Status | Priority |
|---|------|----------|-----------|-----------|-----------------|---------------------|--------|----------|
| 61 | `chain_of_custody.py` | `log_custody` | `chain_of_custody.db` | INSERT custody_log | `POST /evidence/{id}/transfer` | `EvidenceService.initiate_transfer` | PROCESSING | P0 |
| 62 | `audit_logger.py` | `log_audit` | `audit.db` | INSERT audit_logs | `POST /audit/` | `AuditService.record` | PROCESSING | P0 |
| 63 | `evidence_manager.py` | multiple | `evidence.db` | CRUD evidence | `POST/GET /evidence/` | `EvidenceService` | PROCESSING | P0 |
| 64 | `evidence_hash.py` | `verify_hash` | `evidence.db` | SELECT+hash verify | `GET /evidence/{id}/verify` | `EvidenceService.verify_integrity` | PROCESSING | P0 |
| 65 | `evidence_verifier.py` | `verify_evidence` | `evidence.db` | SELECT+verify | `GET /evidence/{id}/verify` | `EvidenceService.verify_integrity` | PROCESSING | P0 |
| 66 | `case_timeline.py` | multiple | `timeline.db` | CRUD timeline | `GET/POST /cases/{id}/timeline` | `CaseService.timeline` | PROCESSING | P1 |
| 67 | `case_status_manager.py` | multiple | `complaints.db` | UPDATE status | `PUT /complaints/{id}/status` | `ComplaintService.update_status` | PROCESSING | P1 |
| 68 | `case_notes.py` | multiple | `complaints.db` | CRUD notes | `PUT /complaints/{id}/notes` | `ComplaintService.update_notes` | PROCESSING | P1 |
| 69 | `case_summary.py` | `get_case_summary` | `complaints.db` | SELECT summary | `GET /complaints/summary` | `ComplaintService.summary` | PROCESSING | P1 |
| 70 | `complaint_risk_score.py` | `calculate_risk_score` | `complaints.db` | SELECT+score | `GET /analytics/risk-score` | `ScoringService.calculate` | PROCESSING | P1 |
| 71 | `officer_recommender.py` | `recommend_officer` | `officers.db` | SELECT officers | `GET /cases/officers` | `CaseService.list_officers` | PROCESSING | P1 |
| 72 | `auto_assign_officer.py` | `auto_assign` | `complaints.db` | SELECT+UPDATE | `POST /cases/{id}/auto-assign` | `CaseService.auto_assign` | PROCESSING | P1 |
| 73 | `assign_case.py` | `assign_case` | `complaints.db` | UPDATE assignment | `PUT /cases/{id}/assign` | `CaseService.assign` | PROCESSING | P1 |
| 74 | `officer_registration.py` | `register_officer` | `officers.db` | INSERT officer | `POST /admin/users` | `AdminService.create_user` | PROCESSING | P1 |
| 75 | `officer_account_generator.py` | `generate_account` | `officers.db` | INSERT officer | `POST /admin/users` | `AdminService.create_user` | PROCESSING | P1 |
| 76 | `auth_manager.py` | `authenticate` | `users.db` | SELECT+verify | `POST /auth/login` | `AuthService.login` | PROCESSING | P0 |
| 77 | `login_manager.py` | `login` | `users.db` | SELECT+verify | `POST /auth/login` | `AuthService.login` | PROCESSING | P0 |
| 78 | `session_manager.py` | `create_session` | `session.db` | INSERT session | `POST /auth/login` (handled) | `AuthService` | PROCESSING | P0 |
| 79 | `logout_manager.py` | `logout` | `session.db` | UPDATE session | `POST /auth/logout` | `AuthService.logout` | PROCESSING | P0 |
| 80 | `ioc_extractor.py` | `extract_iocs` | `cybercrime.db` | SELECT+extract | `POST /iocs/extract` | `IOCService.extract` | PROCESSING | P1 |
| 81 | `ioc_enrichment.py` | `enrich_ioc` | `cybercrime.db` | SELECT+enrich | `POST /iocs/{id}/enrich` | `IOCService.enrich` | PROCESSING | P1 |
| 82 | `ioc_correlation.py` | `correlate_iocs` | `cybercrime.db` | SELECT+correlate | `GET /iocs/correlations` | `IOCService.correlate` | PROCESSING | P2 |
| 83 | `ioc_fusion_engine.py` | `fuse_iocs` | `cybercrime.db` | SELECT+fuse | `GET /iocs/fusion` | `IOCService.fuse` | PROCESSING | P2 |
| 84 | `ioc_fusion_v2.py` | `fuse_iocs_v2` | `cybercrime.db` | SELECT+fuse | `GET /iocs/fusion-v2` | `IOCService.fuse_v2` | PROCESSING | P2 |
| 85 | `ioc_reputation.py` | `get_reputation` | `cybercrime.db` | SELECT reputation | `GET /iocs/{id}/reputation` | `IOCService.reputation` | PROCESSING | P2 |
| 86 | `intelligence_correlator.py` | `correlate` | `cybercrime.db` | SELECT+correlate | `GET /intel/correlations` | `IntelService.correlate` | PROCESSING | P2 |
| 87 | `intelligence_correlator_v2.py` | `correlate_v2` | `cybercrime.db` | SELECT+correlate | `GET /intel/correlations-v2` | `IntelService.correlate_v2` | PROCESSING | P2 |
| 88 | `intelligence_normalizer.py` | `normalize` | `cybercrime.db` | SELECT+normalize | `POST /intel/normalize` | `IntelService.normalize` | PROCESSING | P2 |
| 89 | `entity_resolution.py` | `resolve_entities` | `cybercrime.db` | SELECT+resolve | `POST /intel/entity-resolution` | `IntelService.entity_resolution` | PROCESSING | P2 |
| 90 | `entity_extractor.py` | `extract_entities` | `cybercrime.db` | SELECT+extract | `POST /intel/extract-entities` | `IntelService.extract_entities` | PROCESSING | P2 |
| 91 | `campaign_detector.py` | `detect_campaigns` | `complaints.db` | SELECT+detect | `GET /analytics/campaigns` | `AnalyticsService.campaigns` | PROCESSING | P2 |
| 92 | `fraud_ring_detector.py` | `detect_fraud_rings` | `complaints.db` | SELECT+detect | `GET /analytics/fraud-rings` | `AnalyticsService.fraud_rings` | PROCESSING | P2 |
| 93 | `attack_surface_engine.py` | `analyze_attack_surface` | `complaints.db` | SELECT+analyze | `GET /analytics/attack-surface` | `AnalyticsService.attack_surface` | PROCESSING | P2 |
| 94 | `alert_engine.py` | `evaluate_alerts` | `complaints.db`, `cybercrime.db` | SELECT+evaluate | `GET /alerts/evaluate` | `AlertService.evaluate` | LEGACY_FALLBACK | P0 |
| 95 | `sentiment_analysis.py` | `analyze_sentiment` | `cybercrime.db` | SELECT+analyze | `POST /intel/sentiment` | `SentimentService.analyze` | PROCESSING | P2 |
| 96 | `graph_builder.py` | `build_graph` | `cybercrime.db` | SELECT+build | `GET /intel/graph` | `GraphService.build` | PROCESSING | P2 |
| 97 | `geoip_lookup.py` | `lookup_geoip` | `cybercrime.db` | SELECT+lookup | `GET /intel/geoip/{ip}` | `IntelService.geoip` | PROCESSING | P2 |
| 98 | `domain_intelligence.py` | `get_domain_intel` | `cybercrime.db` | SELECT domain | `GET /intel/domains/{domain}` | `IntelService.domain_intel` | PROCESSING | P2 |
| 99 | `email_intelligence.py` | `get_email_intel` | `cybercrime.db` | SELECT email | `GET /intel/emails/{email}` | `IntelService.email_intel` | PROCESSING | P2 |
| 100 | `reputation_lookup.py` | `lookup_reputation` | `cybercrime.db` | SELECT reputation | `GET /intel/reputation/{indicator}` | `IntelService.reputation` | PROCESSING | P2 |
| 101 | `hash_intelligence.py` | `get_hash_intel` | `cybercrime.db` | SELECT hash | `GET /intel/hash/{hash}` | `IntelService.hash_intel` | PROCESSING | P2 |
| 102 | `daily_brief_generator.py` | `generate_brief` | `cybercrime.db` | SELECT+generate | `GET /intel/daily-brief` | `IntelService.daily_brief` | PROCESSING | P2 |
| 103 | `executive_report_engine.py` | `generate_report` | `complaints.db` | SELECT+report | `POST /reports/executive` | `ReportService.executive` | PROCESSING | P0 |
| 104 | `intelligence_report_generator.py` | `generate_intel_report` | `cybercrime.db` | SELECT+report | `POST /reports/intel` | `ReportService.intel` | PROCESSING | P0 |
| 105 | `report_generator.py` | `generate_report` | `complaints.db` | SELECT+report | `POST /reports/` | `ReportService.generate` | PROCESSING | P0 |
| 106 | `ai_assistant.py` | `assist` | `complaints.db` | SELECT+ML | `POST /ml/assistant` | `MLService.assistant` | PROCESSING | P2 |
| 107 | `ai_report_generator.py` | `generate_ai_report` | `complaints.db` | SELECT+ML | `POST /ml/report` | `MLService.report` | PROCESSING | P2 |
| 108 | `investigation_confidence.py` | `calculate_confidence` | `complaints.db` | SELECT+score | `GET /analytics/confidence` | `AnalyticsService.confidence` | PROCESSING | P2 |
| 109 | `incident_intelligence.py` | `get_incident_intel` | `complaints.db` | SELECT intel | `GET /cases/{id}/intel` | `CaseService.intel` | PROCESSING | P1 |
| 110 | `incident_engine.py` | `process_incident` | `complaints.db` | SELECT+process | `POST /cases/{id}/process` | `CaseService.process` | PROCESSING | P1 |
| 111 | `sector_risk_engine.py` | `calculate_sector_risk` | `cybercrime.db` | SELECT+risk | `GET /analytics/sector-risk` | `AnalyticsService.sector_risk` | PROCESSING | P2 |
| 112 | `national_threat_score.py` | `calculate_national_score` | `cybercrime.db` | SELECT+score | `GET /analytics/national-threat` | `AnalyticsService.national_threat` | PROCESSING | P2 |
| 113 | `mitre_mapper.py` | `map_to_mitre` | `cybercrime.db` | SELECT+map | `POST /intel/mitre-map` | `IntelService.mitre_map` | PROCESSING | P2 |
| 114 | `feed_health.py` | `check_feed_health` | `cybercrime.db` | SELECT feeds | `GET /threat-monitoring/health` | `ThreatMonitoringService.health` | PROCESSING | P1 |
| 115 | `normalize_sources.py` | `normalize_sources` | `cybercrime.db` | SELECT+normalize | `POST /intel/normalize-sources` | `IntelService.normalize_sources` | PROCESSING | P2 |
| 116 | `vulnerability_intelligence.py` | `get_vuln_intel` | `cybercrime.db` | SELECT vulns | `GET /intel/vulnerabilities` | `IntelService.vulnerabilities` | PROCESSING | P2 |
| 117 | `vulnerability_engine.py` | `process_vulns` | `cybercrime.db` | SELECT+process | `POST /intel/vulnerabilities/process` | `IntelService.process_vulns` | PROCESSING | P2 |

---

## Migration Priority Order

### Phase A (P0 - PG-only operation blockers)
1. Report Generator + `report_generator.py`, `executive_report_engine.py`, `intelligence_report_generator.py`
2. Evidence management (upload, list, download, verify) - already has API
3. Auth (login/logout) - already migrated in login.py/logout.py

### Phase B (P1 - Core investigation workflow)
6. Case timeline dashboard + `case_timeline.py`
7. Assigned cases + case assignment
8. Officer management (officers.db)
9. Complaint tracking (my_complaints, track_complaint, victim_dashboard)
10. Threat monitoring (threat_ticker, threat_monitoring_dashboard - partially done)

### Phase C (P2 - Analytics/Intelligence)
11. All intelligence dashboards (fusion_center, threat_wall, live_threat_feed, etc.)
12. All analytics dashboards (heatmap, threat_heatmap, threat_matrix, etc.)
13. IOC dashboards
14. ML/AI dashboards

---

## Notes
- Pages marked **MIGRATED** in PHASE_05_DASHBOARD_MIGRATION.md use the `_use_api()` pattern with legacy fallback
- The `MIGRATION_MODE` env var controls the toggle (default: false)
- When `MIGRATION_MODE=true`, pages attempt API first, fall back to SQLite on error
- Target: All pages migrated → set `MIGRATION_MODE=true` by default → remove SQLite reads