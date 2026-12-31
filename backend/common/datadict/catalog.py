"""Hand-maintained facts for the data dictionary (spec 28; HIMS-DATA-001).

Everything that cannot be read from the models lives here: which domain owns each app, the
lifecycle/correction rule of every table, and how columns are classified. A test fails when a
table has no lifecycle entry, so every new table is documented when it is added.
"""

# --- Domains (spec 28.3 "domain ownership and sources of truth") ---------------------------
# Order is the order of the generated documents.
DOMAINS: dict[str, dict] = {
    "organizations": {
        "name": "Hospital (organization)",
        "owner": "Organization/facility domain",
        "docs": ["../../decisions/ADR-009-single-organization-per-deployment.md"],
    },
    "facilities": {
        "name": "Facilities, departments and locations",
        "owner": "Organization/facility domain",
        "docs": ["facilities-and-departments.md", "locations-and-beds.md"],
    },
    "beds": {
        "name": "Beds",
        "owner": "Bed domain (occupancy will come from bed assignments, Phase 3)",
        "docs": ["locations-and-beds.md"],
    },
    "patients": {
        "name": "Patients (master patient record)",
        "owner": "Patient domain: front desk and medical records (HIMS-PAT-001)",
        "docs": ["../../p0/phase-2-patients/02-database-design.md", "patients.md"],
    },
    "equipment": {
        "name": "Equipment register",
        "owner": "Organization/facility domain (requests and job orders wait for the PO)",
        "docs": ["../../workflows/equipment-register.md"],
    },
    "numbering": {
        "name": "Numbering (MRN, visit, invoice, claim numbers)",
        "owner": "Organization/facility domain",
        "docs": ["numbering-schemes.md"],
    },
    "features": {
        "name": "Feature settings",
        "owner": "Organization/facility domain",
        "docs": ["../../decisions/ADR-019-feature-flags.md"],
    },
    "identity": {
        "name": "Identity: accounts, sign-in, two-factor",
        "owner": "Identity and access domain",
        "docs": [
            "../../decisions/ADR-011-browser-session-authentication.md",
            "../../decisions/ADR-018-two-factor-sign-in.md",
        ],
    },
    "access_control": {
        "name": "Access control: roles, access, reviews, cover",
        "owner": "Identity and access domain",
        "docs": [
            "access-reviews.md",
            "cover-arrangements.md",
            "../../decisions/ADR-015-scoped-rbac.md",
        ],
    },
    "staff": {
        "name": "Staff and credentials",
        "owner": "Staff/credential domain (verification and expiry are separate from sign-in)",
        "docs": ["../../decisions/ADR-020-document-storage.md"],
    },
    "rosters": {
        "name": "Rotas, on-call and leave",
        "owner": "Staff/credential domain (heads of department plan; approvers decide leave)",
        "docs": ["rotas-and-leave.md"],
    },
    "scheduling": {
        "name": "Doctor OPD schedules and appointments",
        "owner": "Outpatient domain (heads of department and OPD schedulers keep the sessions; "
        "the front desk and OPD schedulers book; HIMS-OPD-001, HIMS-OPD-002)",
        "docs": ["scheduling.md", "../../p0/phase-2-patients/02-database-design.md"],
    },
    "encounters": {
        "name": "Outpatient visits",
        "owner": "Clinical domain (the front desk opens visits at check-in; doctors start and "
        "finish them; medical records correct them; HIMS-CLIN-001)",
        "docs": ["encounters.md", "../../p0/phase-2-patients/02-database-design.md"],
    },
    "audit": {
        "name": "Audit log and tamper evidence",
        "owner": "Audit domain (separate security boundary)",
        "docs": ["audit-integrity.md", "../../decisions/ADR-013-audit-log-storage.md"],
    },
    "compliance": {
        "name": "Compliance: requirements, risks, security incidents, retention and legal holds",
        "owner": "Compliance / security officer",
        "docs": ["../../compliance/README.md"],
    },
    "notifications": {
        "name": "Notifications: emails and SMS",
        "owner": "Platform (each sending domain owns its wording)",
        "docs": ["../../workflows/notifications.md"],
    },
    "recovery": {
        "name": "Backups and restore drills",
        "owner": "Platform / operations (evidence for auditors)",
        "docs": ["../../workflows/backup-and-restore.md"],
    },
    "performance": {
        "name": "Performance checks: indexes and response times",
        "owner": "Platform / operations",
        "docs": ["../../workflows/performance-checks.md", "volume-check.md"],
    },
    "outbox": {
        "name": "Platform: transactional outbox",
        "owner": "Platform",
        "docs": [
            "../../decisions/ADR-005-transactional-outbox.md",
            "../../decisions/ADR-012-outbox-dispatcher.md",
        ],
    },
    "idempotency": {
        "name": "Platform: idempotency",
        "owner": "Platform",
        "docs": [],
    },
}

# --- Lifecycle, retention and correction per table (spec 28.1 #5, 28.2) --------------------
LIFECYCLE: dict[str, str] = {
    "organizations": "One row per deployment. Never deleted; details edited with a version check.",
    "facilities": "Never deleted. Switched to inactive only after its departments and wards "
    '("close in order").',
    "departments": "Never deleted. Switched to inactive only after postings and wards end.",
    "department_services": "Never deleted; switched off (`is_active`).",
    "department_hours": "Weekly timetable rows, replaced as a set when the hours change (the "
    "only deleted rows in HIMS; every change is audited with before/after).",
    "buildings": "Never deleted; switched off (`is_active`).",
    "floors": "Never deleted; switched off (`is_active`).",
    "wards": "Never deleted; switched off (`is_active`).",
    "rooms": "Never deleted; switched off (`is_active`).",
    "beds": "Never deleted; switched off. Status changes with reason; history in the audit log.",
    "equipment": "Never deleted; retired with a reason. Status and date changes in the audit log.",
    "equipment_service_records": "Append-only (database trigger); a mistake is corrected by adding "
    "another record. Kept with the equipment.",
    "patients": "Never deleted (D24; retention set by legal before go-live). Corrections are "
    "versioned and audited before/after; an old name is kept as an alias. A merged record stays, "
    "read-only (HIMS-PAT-004).",
    "patient_aliases": "Append-only history (database trigger); only a merge may move a row to "
    "the kept patient.",
    "patient_contacts": "Never deleted; ended (`is_active`) and kept. Changes audited.",
    "patient_relationships": "Never deleted; ended (`is_active`) and kept. Changes audited.",
    "patient_identifiers": "Never deleted; a wrong or replaced number is ended with a reason. The "
    "number is encrypted; screens, the console and the audit log only see it masked.",
    "patient_consents": "Append-only history (database trigger): every decision is a new row; "
    "the latest per kind is current. Only a merge may move a row.",
    "patient_emergency_access": "Never deleted. Opened with a reason for 4 hours (or ended "
    "early); reviewed once by someone else from medical records (outcome and note). Every step "
    "is in the audit log (HIMS-PAT-006).",
    "patient_identifier_keys": "One row: the hospital's random key for ID-number fingerprints, "
    "encrypted with the field keys (re-encrypted on key rotation). Never changes or deleted.",
    "message_templates": "One row per message in the catalog; blank wording means the standard. "
    "Every change is in the audit log, before and after.",
    "bed_status_changes": "Append-only (database trigger); one row per bed status change, from, "
    "to, why, who and when (HIMS-FAC-008). Earlier changes copied from the audit log once.",
    "numbering_schemes": "Never deleted; switched off. Edits versioned and audited.",
    "numbering_counters": "One per scheme and period; the value only increases.",
    "issued_numbers": "Append-only register; a number is never reused.",
    "feature_flags": "One per feature and scope; every change audited with a reason.",
    "users": "Never deleted; switched off (`is_active`), which ends every session.",
    "user_invitations": "Single use, valid 72 hours (`HIMS_INVITATION_TTL_HOURS`); kept as "
    "history (accepted, revoked or expired). Closed ones purged after the period the hospital "
    "sets, unless on legal hold (HIMS-COMP-006).",
    "user_password_resets": "Single use, valid 60 minutes (`HIMS_PASSWORD_RESET_TTL_MINUTES`); "
    "kept as history. Closed ones purged after the period the hospital sets, unless on legal "
    "hold (HIMS-COMP-006).",
    "user_sessions": "Register of sign-ins; closed (`ended_at`, reason) on sign-out, expiry or "
    "switch-off; kept as history. Ended ones purged after the period the hospital sets (at "
    "least 365 days), unless on legal hold (HIMS-COMP-006).",
    "user_mfa_devices": "One per person; deleted when two-factor is switched off or reset "
    "(audited).",
    "user_mfa_recovery_codes": "Single use; replaced as a set when regenerated or reset.",
    "user_passkeys": "Deleted when the person or an administrator removes it, or when two-factor "
    "is switched off or reset. Public keys only (HIMS-IAM-014).",
    "permissions": "Synced from the code catalog on migrate; removed codes are deactivated, "
    "never deleted.",
    "roles": "Never deleted. System roles follow the code catalog; custom roles are versioned.",
    "role_permissions": "Changed with a custom-role edit (audited); system roles synced.",
    "role_assignments": "Never deleted; revoked (`revoked_at`, reason) or expire (`valid_until`).",
    "access_reviews": "Never deleted; open → completed or cancelled, then locked.",
    "access_review_items": "Snapshot taken when the review starts; each decided once; never "
    "deleted.",
    "access_review_reminders": "One per kind and due date (sent once); kept as history.",
    "access_delegations": "Never deleted; ends by date, or early with a reason.",
    "support_access": "Never deleted; waiting -> given, refused or cancelled; given access ends by "
    "itself (`ends_at`) or early with a reason (HIMS-IAM-021).",
    "specialties": "Catalog: never deleted; switched off (`is_active`).",
    "qualification_types": "Catalog: never deleted; switched off (`is_active`).",
    "designations": "Catalog: never deleted; switched off (`is_active`).",
    "staff_members": "Never deleted; leaving is recorded (`employment_status`, `left_on`).",
    "staff_department_assignments": "Never deleted; postings end (`valid_until`).",
    "staff_qualifications": "Never deleted; verification recorded (who, when).",
    "staff_credentials": "Never deleted; verification recorded; renewal is a new credential.",
    "staff_documents": "Never deleted; archived with a reason; the file is kept (ADR-020).",
    "staff_credential_expiry_alerts": "One per credential, stage and expiry date (sent once).",
    "shift_types": "Catalog: never deleted; switched off (`is_active`). New times apply to shifts "
    "planned afterwards.",
    "clinical_privileges": "Catalog the hospital writes: never deleted; switched off "
    "(`is_active`).",
    "staff_privileges": "Never edited or deleted; ended with who, when and why, so the record "
    "shows who could perform what on any past day.",
    "staffing_requirements": "Never deleted; switched off (`is_active`). Changes in the audit log.",
    "staffing_gap_alerts": "One row per gap emailed, so each is told once. Holds no names.",
    "leave_entitlements": "Never deleted; rows started in an earlier year cannot change, so past "
    "balances stay as they were.",
    "leave_balance_adjustments": "Append-only (database trigger); a wrong one is corrected by "
    "another.",
    "shifts": "Never deleted; cancelled with a reason. Past shifts cannot be changed.",
    "doctor_schedules": "Never deleted; ended on a last day (`valid_until`) or withdrawn before "
    "its first day (`is_active` off), with who, when and why. Days and hours never change: a new "
    "session is added instead, so any past week's sessions can be shown (HIMS-OPD-001).",
    "schedule_exceptions": "Never deleted; cancelled with who, when and why. Past ones cannot be "
    "cancelled (HIMS-OPD-001).",
    "appointments": "Never deleted; booked -> cancelled (with who, when and why), or on the "
    "day checked in with a token -> with the doctor -> seen (completed), or left before being "
    "seen, or did not come (marked by a job when the session ends; undone the same day). A "
    "walk-in starts checked in. A moved appointment is cancelled as moved and links to the new "
    "one. Kept with the patient's record (retention decision pending with the clinical records, "
    "🔒 LEGAL) (HIMS-OPD-002, HIMS-OPD-003).",
    "encounters": "Never deleted; opened at check-in (arrived) with its visit number -> with the "
    "doctor -> finished, reopened the same day with a reason; cancelled when the patient left "
    "before being seen; entered in error by medical records with a reason (kept, struck through). "
    "Kept with the patient's clinical record (retention decision pending, 🔒 LEGAL) "
    "(HIMS-CLIN-001).",
    "leave_requests": "Never deleted; requested -> approved, refused or cancelled, each with who "
    "and when. Retention period: decision pending with the other HR records (🔒 LEGAL).",
    "audit_events": "Append-only: a database trigger refuses changes and deletes. Retention and "
    "legal hold: decision pending (🔒 LEGAL).",
    "audit_chain_entries": "Append-only (database trigger); one link per sealed audit event.",
    "audit_integrity_checks": "Append-only (database trigger); one row per check.",
    "outbox_events": "Published and dismissed rows deleted by the daily clean-up after "
    "`HIMS_OUTBOX_RETENTION_DAYS` (30); waiting and failed rows never automatically (a person "
    "sends them again or dismisses them, with a reason; HIMS-PLAT-014).",
    "outbox_processed_events": "Kept for duplicate detection; deleted by the daily clean-up "
    "after the retention period, unless the event can still run again (HIMS-PLAT-014).",
    "scheduled_jobs": "One row per scheduled job (config/schedule.py), updated on every run "
    "started by run_scheduled_jobs; a status board, not a history (HIMS-OPS-023).",
    "compliance_requirements": "Wording synced from code; removed items switched off, never "
    "deleted. Status changes audited.",
    "compliance_risks": "Never deleted; closed with a status. Changes audited.",
    "browser_security_reports": "One row per day and kind of block, at most 500 a day. Purged "
    "after the period the hospital sets, unless on legal hold (HIMS-COMP-006).",
    "console_access_blocks": "One row per day and refused address, at most 500 a day; reviewed, "
    "never edited otherwise. Reviewed ones purged after the period the hospital sets (at least "
    "365 days), unless on legal hold (HIMS-COMP-006).",
    "security_incidents": "Never deleted; closed with a summary. Keep at least 6 years (US "
    "HIPAA documentation rule); counsel sets the rest.",
    "security_incident_notifications": "Never deleted; the evidence that each legal notice was "
    "made, with its reference.",
    "notifications": "Kept as the delivery log; the real (secret-bearing) text is erased once "
    "delivered. Sent, given-up and not-sent ones purged after the period the hospital sets, "
    "unless on legal hold (HIMS-COMP-006); waiting ones never.",
    "retention_rules": "One per kind of purgeable record, created on migrate; never deleted. "
    "Empty period = kept for ever. Every change audited (HIMS-COMP-006).",
    "legal_holds": "Never deleted; released with who, when and why. Audited (HIMS-COMP-006).",
    "retention_purge_runs": "Append-only (database trigger); one row per purge run with counts "
    "only, the evidence that deletion followed the rules (HIMS-COMP-006).",
    "recovery_backups": "Append-only (database trigger); one row per backup made on a developer "
    "PC. The backup files live outside the database (`HIMS_BACKUP_DIR`).",
    "recovery_restore_drills": "Append-only (database trigger); one row per restore drill, the "
    "evidence that backups can be restored (spec 27.1).",
    "performance_checks": "Append-only (database trigger); one row per index check or "
    "response-time measurement, kept as evidence; counts and timings only (HIMS-DATA-002, "
    "HIMS-OPS-017).",
    "idempotency_records": "Purged hourly once expired (48 hours, "
    "`HIMS_IDEMPOTENCY_RETENTION_HOURS`).",
}

# --- Sensitivity classification (spec 13.3, 28.1 #3 and #7) --------------------------------
SECRET = "Secret"  # noqa: S105 - a sensitivity level name, not a password
RESTRICTED = "Restricted"
INTERNAL = "Internal"
CLINICAL = "Clinical"
LEVELS = {
    SECRET: "Credentials and keys. Stored only hashed or encrypted; never shown, exported or "
    "logged.",
    RESTRICTED: "Personal data or security records: names, contact details, registration "
    "numbers, documents, IP addresses, audit content. Need-to-know access by permission; kept "
    "out of logs, traces and URLs.",
    INTERNAL: "Hospital configuration and system data. Visible to staff with the right permission.",
    CLINICAL: "Patient health information (PHI), from Phase 2: minimum necessary, every read "
    "audited, never in logs, traces, URLs or emails (P0 part 02).",
}
# Patient data (PHI) will add a "Clinical" level with stricter rules (Phase 2, spec 26 P0).
# Added 2026-11-12 with HIMS-PAT-001; other patient columns are Restricted (personal).

# Exact columns, checked first: "table.column" -> (level, category).
COLUMN_OVERRIDES: dict[str, tuple[str, str]] = {
    "users.password": (SECRET, "Credential (hashed)"),
    "user_mfa_devices.secret_encrypted": (SECRET, "Credential (encrypted)"),
    "user_mfa_recovery_codes.code_hash": (SECRET, "Credential (hashed)"),
    "user_passkeys.public_key": (RESTRICTED, "Credential (public key, not secret)"),
    "user_passkeys.credential_id": (RESTRICTED, "Credential identifier"),
    "user_passkeys.name": (RESTRICTED, "Device label chosen by the person"),
    "user_sessions.session_key": (SECRET, "Credential (session identifier)"),
    "idempotency_records.response_body": (RESTRICTED, "Stored response (may hold personal data)"),
    "idempotency_records.request_fingerprint": (INTERNAL, "Checksum"),
    "outbox_events.payload": (RESTRICTED, "Event content (may hold personal data)"),
    "outbox_events.last_error": (INTERNAL, "System diagnostics"),
    "scheduled_jobs.last_error": (INTERNAL, "System diagnostics, filtered like the logs"),
    "outbox_events.resolution_note": (RESTRICTED, "Decision note (no patient details)"),
    "audit_events.changes": (RESTRICTED, "Audit content (before/after values)"),
    "audit_events.metadata": (RESTRICTED, "Audit content"),
    "audit_events.reason": (RESTRICTED, "Audit content"),
    "audit_integrity_checks.problems": (RESTRICTED, "Audit content"),
    "facilities.phone": (INTERNAL, "Facility contact"),
    "facilities.address_line1": (INTERNAL, "Facility address"),
    "facilities.address_line2": (INTERNAL, "Facility address"),
    "facilities.postal_code": (INTERNAL, "Facility address"),
    "staff_documents.sha256": (INTERNAL, "Checksum"),
    "browser_security_reports.review_note": (RESTRICTED, "Reviewer note (no patient details)"),
    "console_access_blocks.review_note": (RESTRICTED, "Reviewer note (no patient details)"),
    "legal_holds.reference": (RESTRICTED, "Legal matter"),
    "legal_holds.reason": (RESTRICTED, "Legal matter (no patient details)"),
    "legal_holds.release_reason": (RESTRICTED, "Legal matter"),
    "retention_purge_runs.details": (INTERNAL, "Counts per kind of record"),
    "console_access_blocks.last_path": (INTERNAL, "Console page (ids removed)"),
    "security_incidents.title": (RESTRICTED, "Incident record"),
    "security_incidents.description": (RESTRICTED, "Incident record (no patient details)"),
    "security_incidents.actions_taken": (RESTRICTED, "Incident record"),
    "security_incidents.closure_summary": (RESTRICTED, "Incident record"),
    "security_incident_notifications.reference": (RESTRICTED, "Incident record"),
    "security_incident_notifications.note": (RESTRICTED, "Incident record"),
    "notifications.recipients": (RESTRICTED, "Contact"),
    "notifications.subject": (RESTRICTED, "Message (secrets hidden)"),
    "notifications.body": (RESTRICTED, "Message (secrets hidden)"),
    "notifications.body_encrypted": (SECRET, "Message until delivered (encrypted)"),
    "notifications.last_error": (INTERNAL, "System diagnostics"),
    "recovery_backups.manifest": (INTERNAL, "Inventory: counts and fingerprints, no contents"),
    "recovery_backups.dump_sha256": (INTERNAL, "Checksum"),
    "recovery_restore_drills.checks": (INTERNAL, "Check results (table names, no contents)"),
    "performance_checks.results": (INTERNAL, "Timings and index names, no record contents"),
    "performance_checks.dataset": (INTERNAL, "Row counts per table"),
    "staff_documents.original_name": (RESTRICTED, "Document (file name)"),
    "access_review_items.account_active": (RESTRICTED, "Access evidence"),
    "access_review_items.last_signed_in_at": (RESTRICTED, "Access evidence"),
    "leave_requests.leave_type": (RESTRICTED, "Personal (e.g. sick leave)"),
    "leave_requests.reason": (RESTRICTED, "Personal note (no medical details)"),
    "leave_requests.decision_note": (RESTRICTED, "Personal note"),
    "leave_requests.cancel_reason": (RESTRICTED, "Personal note"),
    "leave_requests.start_date": (RESTRICTED, "Personal (time away)"),
    "leave_requests.end_date": (RESTRICTED, "Personal (time away)"),
    "shifts.note": (RESTRICTED, "Work note (no patient details)"),
    "schedule_exceptions.reason": (RESTRICTED, "Why a doctor is away, or the holiday's name"),
    "schedule_exceptions.cancel_reason": (RESTRICTED, "Work note"),
    "doctor_schedules.note": (INTERNAL, "Where the session is held (no patient details)"),
    "doctor_schedules.end_reason": (INTERNAL, "Work note"),
    "bed_status_changes.reason": (INTERNAL, "Bed status reason (no patient details)"),
    "organizations.letterhead_email": (RESTRICTED, "Contact"),
    "organizations.logo": (INTERNAL, "Hospital logo"),
    "staff_privileges.note": (RESTRICTED, "Staff record note (no patient details)"),
    "staff_privileges.end_reason": (RESTRICTED, "Staff record note (no patient details)"),
    "leave_balance_adjustments.reason": (RESTRICTED, "HR note (no medical details)"),
    "equipment.status_reason": (INTERNAL, "Equipment status reason (no patient details)"),
    "equipment.notes": (INTERNAL, "Equipment notes (no patient details)"),
    "equipment_service_records.notes": (INTERNAL, "Visit notes (no patient details)"),
    "equipment_service_records.performed_by": (INTERNAL, "Technician or company"),
    "message_templates.body": (INTERNAL, "Message wording (no values, no patient details)"),
    "shifts.cancel_reason": (RESTRICTED, "Work note"),
    "support_access.reason": (RESTRICTED, "Support note (no patient details)"),
    "support_access.decision_note": (RESTRICTED, "Support note"),
    "support_access.end_reason": (RESTRICTED, "Support note"),
    # Patients (HIMS-PAT-001; P0 part 02 sensitivity column).
    "patients.mrn": (RESTRICTED, "Patient identifier (MRN)"),
    "patients.sex": (CLINICAL, "Patient health-related data"),
    "patients.gender_identity": (CLINICAL, "Patient health-related data"),
    "patients.pronouns": (CLINICAL, "Patient health-related data"),
    "patients.blood_group_reported": (CLINICAL, "Patient health-related data (as reported)"),
    "patients.date_of_birth": (RESTRICTED, "Patient personal data"),
    "patients.search_name": (RESTRICTED, "Patient names, for search"),
    "patients.search_sounds": (RESTRICTED, "How the patient's names sound, for search"),
    "patients.identification_note": (RESTRICTED, "Patient personal data (how they arrived)"),
    "patient_aliases.mrn": (RESTRICTED, "Patient identifier (earlier MRN)"),
    "patient_identifiers.value_encrypted": (RESTRICTED, "Patient ID number (encrypted)"),
    "patient_identifiers.value_hash": (INTERNAL, "Keyed fingerprint (no number recoverable)"),
    "patient_identifiers.value_display": (RESTRICTED, "Patient ID number (masked)"),
    "patient_identifier_keys.key_encrypted": (SECRET, "Key (encrypted)"),
    "patient_emergency_access.reason": (CLINICAL, "Why the record was opened (may be clinical)"),
}
# Column names, checked next: name -> (level, category).
NAME_RULES: dict[str, tuple[str, str]] = {
    "email": (RESTRICTED, "Contact"),
    "person_email": (RESTRICTED, "Contact"),
    "display_name": (RESTRICTED, "Personal identifier"),
    "person_name": (RESTRICTED, "Personal identifier"),
    "given_name": (RESTRICTED, "Personal identifier"),
    "family_name": (RESTRICTED, "Personal identifier"),
    "employee_number": (RESTRICTED, "Personal identifier"),
    "registration_number": (RESTRICTED, "Professional registration"),
    "ip_address": (RESTRICTED, "Online identifier"),
    "user_agent": (RESTRICTED, "Online identifier"),
    "file": (RESTRICTED, "Document"),
    "last_login": (RESTRICTED, "Account activity"),
}
# Whole tables whose remaining business columns are patient personal data (HIMS-PAT-001).
PATIENT_TABLES = {
    "patients",
    "patient_aliases",
    "patient_contacts",
    "patient_relationships",
    "patient_identifiers",
    "patient_consents",
    "patient_emergency_access",
}
# Whole tables whose remaining business columns are patient health-related data: an appointment
# shows which specialty a person sees (P0 part 02, sensitivity C; HIMS-OPD-002).
CLINICAL_TABLES = {"appointments"}
# Whole tables whose remaining columns are security records.
RESTRICTED_TABLES = {
    "audit_events",
    "audit_chain_entries",
    "audit_integrity_checks",
    "user_sessions",
}
