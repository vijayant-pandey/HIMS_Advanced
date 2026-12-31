"""Versioned permission catalog (spec 26.4).

This is the single source of permission codenames; the database ``permissions`` table is
synchronised from it after every migration. Add permissions here as domains are built, with
separate permissions for viewing, editing, signing, approving and exporting (spec 13.2).
"""


class P:
    ORGANIZATION_VIEW = "organization.view"
    ORGANIZATION_MANAGE = "organization.manage"
    FACILITIES_VIEW = "facilities.view"
    FACILITIES_MANAGE = "facilities.manage"
    DEPARTMENTS_VIEW = "departments.view"
    DEPARTMENTS_MANAGE = "departments.manage"
    LOCATIONS_VIEW = "locations.view"
    LOCATIONS_MANAGE = "locations.manage"
    BEDS_STATUS_MANAGE = "beds.status.manage"
    EQUIPMENT_VIEW = "equipment.view"
    EQUIPMENT_MANAGE = "equipment.manage"
    NUMBERING_VIEW = "numbering.view"
    NUMBERING_MANAGE = "numbering.manage"
    FEATURES_VIEW = "features.view"
    FEATURES_MANAGE = "features.manage"
    STAFF_VIEW = "staff.view"
    STAFF_MANAGE = "staff.manage"
    STAFF_CREDENTIALS_VERIFY = "staff.credentials.verify"
    STAFF_DOCUMENTS_VIEW = "staff.documents.view"
    STAFF_PRIVILEGES_MANAGE = "staff.privileges.manage"
    ROLES_VIEW = "access.roles.view"
    ROLES_MANAGE = "access.roles.manage"
    ROLE_ASSIGNMENTS_MANAGE = "access.assignments.manage"
    ACCESS_REVIEWS_VIEW = "access.reviews.view"
    ACCESS_REVIEWS_MANAGE = "access.reviews.manage"
    AUDIT_VIEW = "audit.view"
    ACCOUNTS_MANAGE = "accounts.manage"
    NOTIFICATIONS_VIEW = "notifications.view"
    NOTIFICATIONS_MANAGE = "notifications.manage"
    MESSAGE_TEMPLATES_MANAGE = "notifications.templates.manage"
    COMPLIANCE_VIEW = "compliance.view"
    COMPLIANCE_MANAGE = "compliance.manage"
    CATALOGS_MANAGE = "catalogs.manage"
    ROTA_VIEW = "rota.view"
    ROTA_MANAGE = "rota.manage"
    LEAVE_APPROVE = "leave.approve"
    LEAVE_POLICY_MANAGE = "leave.policy.manage"
    RECOVERY_VIEW = "recovery.view"
    RECOVERY_MANAGE = "recovery.manage"
    JOBS_VIEW = "platform.jobs.view"
    JOBS_MANAGE = "platform.jobs.manage"
    PERFORMANCE_VIEW = "platform.performance.view"
    PERFORMANCE_MANAGE = "platform.performance.manage"
    ADMIN_CONSOLE = "platform.admin_console"
    SUPPORT_ACCESS_REQUEST = "support.access.request"
    SUPPORT_ACCESS_MANAGE = "support.access.manage"
    # Patients (HIMS-PAT-001; P0 part 04). Clinical permissions come with clinical tickets.
    PATIENTS_SEARCH = "patients.search"
    PATIENTS_VIEW = "patients.view"
    PATIENTS_REGISTER = "patients.register"
    PATIENTS_HISTORY = "patients.history"
    PATIENTS_RESTRICTED = "patients.restricted"
    PATIENTS_RECORDS_CORRECT = "patients.records_correct"
    EMERGENCY_ACCESS = "clinical.emergency_access"
    # Outpatient department (HIMS-OPD-001; P0 part 04). Booking comes with HIMS-OPD-002.
    APPOINTMENTS_VIEW = "appointments.view"
    APPOINTMENTS_MANAGE = "appointments.manage"
    SCHEDULES_MANAGE = "schedules.manage"
    # Outpatient visits (HIMS-CLIN-001; P0 part 04).
    ENCOUNTERS_VIEW = "encounters.view"
    ENCOUNTERS_MANAGE = "encounters.manage"


PERMISSIONS: dict[str, str] = {
    P.ADMIN_CONSOLE: "Use the Django admin operations console (all changes are audited)",
    P.ORGANIZATION_VIEW: "View organization configuration",
    P.ORGANIZATION_MANAGE: "Change organization configuration",
    P.FACILITIES_VIEW: "View facilities",
    P.FACILITIES_MANAGE: "Create facilities (organization-wide) and change them",
    P.DEPARTMENTS_VIEW: "View departments",
    P.DEPARTMENTS_MANAGE: "Create and change departments",
    P.LOCATIONS_VIEW: "View buildings, floors, wards, rooms and beds",
    P.LOCATIONS_MANAGE: "Create, change and deactivate buildings, floors, wards, rooms and beds",
    P.BEDS_STATUS_MANAGE: "Put beds into or out of maintenance, blocked or out of service",
    P.NUMBERING_VIEW: "View numbering schemes (MRN, encounter, invoice, claim) and issued numbers",
    P.NUMBERING_MANAGE: "Change numbering schemes and continue numbering from a previous system",
    P.FEATURES_VIEW: "See which features are on for the hospital and each facility",
    P.FEATURES_MANAGE: "Turn features on or off for the hospital or a facility",
    P.STAFF_VIEW: (
        "View the staff directory, qualifications and credentials (a facility or department grant "
        "shows only the staff posted there)"
    ),
    P.STAFF_DOCUMENTS_VIEW: "Open staff licence and qualification documents (the uploaded files)",
    P.STAFF_MANAGE: "Onboard staff and maintain their qualifications and credentials",
    P.STAFF_CREDENTIALS_VERIFY: "Verify staff qualifications and professional credentials",
    P.ROLES_VIEW: "View roles and role assignments",
    P.ROLES_MANAGE: "Create roles and change role permissions",
    P.ROLE_ASSIGNMENTS_MANAGE: "Grant and revoke role assignments",
    P.ACCESS_REVIEWS_VIEW: "See periodic access reviews and their decisions (evidence)",
    P.ACCESS_REVIEWS_MANAGE: (
        "Run periodic access reviews: start one, keep or remove each person's access, complete it"
    ),
    P.AUDIT_VIEW: "Search the audit log",
    P.CATALOGS_MANAGE: "Add and change job titles, specialties and qualification types",
    P.ROTA_VIEW: "See rotas: who works or is on call when, and who is away (not why)",
    P.ROTA_MANAGE: (
        "Plan and cancel shifts and on-call (keeping the shift types needs a hospital-wide grant)"
    ),
    P.LEAVE_APPROVE: "Approve or refuse leave, and record leave for staff",
    P.COMPLIANCE_VIEW: "See the compliance registers: requirements, risks and security incidents",
    P.COMPLIANCE_MANAGE: "Update compliance requirements and risks; manage security incidents",
    P.NOTIFICATIONS_VIEW: "See the emails and SMS HIMS has sent and whether they arrived",
    P.NOTIFICATIONS_MANAGE: "Send failed emails and SMS again; send a test message",
    P.MESSAGE_TEMPLATES_MANAGE: "Change the wording of the messages HIMS sends",
    P.STAFF_PRIVILEGES_MANAGE: "Give and end clinical privileges (what a person may perform)",
    P.LEAVE_POLICY_MANAGE: "Set leave entitlements and adjust a person's leave balance",
    P.EQUIPMENT_VIEW: "See the equipment register: what, where, status and service dates",
    P.EQUIPMENT_MANAGE: "Add and change equipment, its status and its service records",
    P.RECOVERY_VIEW: "See backups and the results of restore drills (evidence)",
    P.RECOVERY_MANAGE: (
        "Make a backup (a full copy of all records and documents) and run restore drills"
    ),
    P.JOBS_VIEW: "See background jobs: waiting, retried and failed events",
    P.JOBS_MANAGE: "Send a failed background event again, or dismiss it, with a reason",
    P.PERFORMANCE_VIEW: (
        "See the index checks and response-time measurements against their targets (evidence)"
    ),
    P.PERFORMANCE_MANAGE: "Run the index check now (reads only; changes no records)",
    P.ACCOUNTS_MANAGE: (
        "Add sign-in accounts for people who are not staff, switch accounts off or on, "
        "reset their two-factor and sign them out"
    ),
    P.SUPPORT_ACCESS_REQUEST: (
        "Ask the hospital for time-limited support access (the software supplier's support "
        "account only)"
    ),
    P.SUPPORT_ACCESS_MANAGE: (
        "See the software supplier's support access, approve or refuse its requests, end it early"
    ),
    P.PATIENTS_SEARCH: (
        "Look up patients: the short list (name, MRN, age and sex, the phone's last digits)"
    ),
    P.PATIENTS_VIEW: (
        "Open a patient's record: details, contacts, guardians and next of kin, ID numbers "
        "(masked) and consents. Every opening is in the audit log"
    ),
    P.PATIENTS_REGISTER: (
        "Register patients (MRN issued) and correct their details, contacts, guardians, ID "
        "numbers and consents"
    ),
    P.PATIENTS_HISTORY: (
        "See a patient record's history: who opened it and who changed what, and when (the "
        "values stay in the audit log)"
    ),
    P.PATIENTS_RESTRICTED: (
        "Find and open restricted (VIP and staff) patient records, and restrict a record or lift "
        "the restriction. Every opening is in the audit log"
    ),
    P.PATIENTS_RECORDS_CORRECT: (
        "Review emergency access to patient records (who opened which record, why) and see who "
        "opened restricted records"
    ),
    P.EMERGENCY_ACCESS: (
        "Emergency access: open a restricted patient record for 4 hours, with a reason. Medical "
        "records are told at once and review it"
    ),
    P.APPOINTMENTS_VIEW: (
        "See doctors' OPD sessions, free slots, the patients booked into them and the OPD queue"
    ),
    P.APPOINTMENTS_MANAGE: (
        "Book patients into doctors' free slots, move appointments to another time and cancel "
        "them, with a reason; on the day, check patients in (token numbers), check in walk-ins, "
        "move the OPD queue and mark patients who did not come"
    ),
    P.SCHEDULES_MANAGE: (
        "Keep doctors' OPD sessions: add and end weekly sessions, record a doctor away, a holiday "
        "or an extra session (a facility-wide holiday needs a facility or hospital grant)"
    ),
    P.ENCOUNTERS_VIEW: (
        "See patients' outpatient visits: visit number, when, department, doctor, status and the "
        "short reason (no clinical notes)"
    ),
    P.ENCOUNTERS_MANAGE: (
        "Run a visit as the doctor: start it (the patient is with the doctor), finish it, and "
        "reopen a finished one the same day with a reason"
    ),
}

# Never part of the hospital administrator role: only the software supplier's support account
# asks for support access (HIMS-IAM-021), and auditors stay separate (ADR-013). Administrators
# run the hospital; the front desk and medical records register patients (P0 part 04, approved
# for now 2026-11-08: administrators may look patients up and open them, not register them).
# Who opened a patient's record is for medical records and auditors only (HIMS-PAT-005).
# Restricted records, reviewing emergency access and emergency access itself belong to medical
# records and to clinicians (HIMS-PAT-006; P0 part 04 matrix: administrators have none of them).
NOT_FOR_ADMINISTRATORS: frozenset[str] = frozenset(
    {
        P.AUDIT_VIEW,
        P.SUPPORT_ACCESS_REQUEST,
        P.PATIENTS_REGISTER,
        P.PATIENTS_HISTORY,
        P.PATIENTS_RESTRICTED,
        P.PATIENTS_RECORDS_CORRECT,
        P.EMERGENCY_ACCESS,
        # Booking is the front desk's and the OPD scheduler's (P0 part 04 matrix, "Book / check
        # in"; HIMS-OPD-002): administrators see appointments, as they see patients.
        P.APPOINTMENTS_MANAGE,
        # Visits are run by doctors (P0 part 04: "encounters.manage"; HIMS-CLIN-001).
        P.ENCOUNTERS_MANAGE,
    }
)

# Patient data. The software supplier's support account never holds these, whatever role
# the hospital lends it (spec 7.2: support "should not silently gain access to patient
# records"; HIMS-PAT-001). Clinical permissions are added here with their tickets.
PATIENT_DATA_PERMISSIONS: frozenset[str] = frozenset(
    {
        P.PATIENTS_SEARCH,
        P.PATIENTS_VIEW,
        P.PATIENTS_REGISTER,
        P.PATIENTS_HISTORY,
        P.PATIENTS_RESTRICTED,
        P.PATIENTS_RECORDS_CORRECT,
        P.EMERGENCY_ACCESS,
        # Calendars show booked patients (HIMS-OPD-002), so support never holds these either.
        P.APPOINTMENTS_VIEW,
        P.APPOINTMENTS_MANAGE,
        # A visit says who saw which doctor (HIMS-CLIN-001).
        P.ENCOUNTERS_VIEW,
        P.ENCOUNTERS_MANAGE,
    }
)
SUPPLIER_SUPPORT_ROLE = "supplier-support"

# Holding any of these makes two-factor sign-in mandatory (spec 13.1: "MFA for privileged
# users"; HIMS-IAM-005). Add clinical permissions here when clinical governance decides which
# clinical actions also require it (docs/status/Hospital_Departments_and_Doctors_RBAC.MD).
MFA_REQUIRED_PERMISSIONS: frozenset[str] = frozenset(
    {
        P.ADMIN_CONSOLE,
        P.ORGANIZATION_MANAGE,
        P.FACILITIES_MANAGE,
        P.LOCATIONS_MANAGE,
        P.NUMBERING_MANAGE,
        P.FEATURES_MANAGE,
        P.STAFF_MANAGE,
        P.STAFF_CREDENTIALS_VERIFY,
        P.STAFF_PRIVILEGES_MANAGE,
        P.LEAVE_POLICY_MANAGE,
        P.ROLES_MANAGE,
        P.ROLE_ASSIGNMENTS_MANAGE,
        P.ACCESS_REVIEWS_MANAGE,
        P.ACCOUNTS_MANAGE,
        P.AUDIT_VIEW,
        P.NOTIFICATIONS_VIEW,
        P.NOTIFICATIONS_MANAGE,
        P.MESSAGE_TEMPLATES_MANAGE,
        P.COMPLIANCE_VIEW,
        P.COMPLIANCE_MANAGE,
        P.RECOVERY_MANAGE,
        P.JOBS_MANAGE,
        P.SUPPORT_ACCESS_REQUEST,
        P.SUPPORT_ACCESS_MANAGE,
        # P0 part 04 (★): restricted records, reviewing and using emergency access (HIMS-PAT-006).
        P.PATIENTS_RESTRICTED,
        P.PATIENTS_RECORDS_CORRECT,
        P.EMERGENCY_ACCESS,
    }
)

# Roles created for every new organization at provisioning. Clinical roles (doctor, nurse,
# pharmacist...) are added with their domains, after clinical governance approves the
# permission matrix (spec 26.4).
SYSTEM_ROLES: dict[str, dict] = {
    "organization-administrator": {
        "name": "Organization administrator",
        "description": "Full administrative access to organization configuration.",
        "permissions": [code for code in PERMISSIONS if code not in NOT_FOR_ADMINISTRATORS],
    },
    "auditor": {
        "name": "Auditor / compliance officer",
        "description": "Read access to the audit log and to access review evidence.",
        "permissions": [P.AUDIT_VIEW, P.ACCESS_REVIEWS_VIEW, P.COMPLIANCE_VIEW, P.RECOVERY_VIEW],
    },
    "compliance-officer": {
        "name": "Compliance / security officer",
        "description": "Keeps the compliance registers and manages security incidents "
        "(HIPAA security official; DPDP contact person). Reads the audit log.",
        "permissions": [
            P.COMPLIANCE_VIEW,
            P.COMPLIANCE_MANAGE,
            P.AUDIT_VIEW,
            P.ACCESS_REVIEWS_VIEW,
        ],
    },
    # Administrative roles usable today (see docs/status/Hospital_Departments_and_Doctors_RBAC.MD).
    "facility-administrator": {
        "name": "Facility (branch) administrator",
        "description": "Runs one branch: its details, departments, locations, its own "
        "numbering series and its feature settings; sees the branch's staff. Assign at facility "
        "scope.",
        "permissions": [
            P.FACILITIES_VIEW,
            P.FACILITIES_MANAGE,
            P.STAFF_VIEW,
            P.DEPARTMENTS_VIEW,
            P.DEPARTMENTS_MANAGE,
            P.LOCATIONS_VIEW,
            P.LOCATIONS_MANAGE,
            P.BEDS_STATUS_MANAGE,
            P.EQUIPMENT_VIEW,
            P.EQUIPMENT_MANAGE,
            P.NUMBERING_VIEW,
            P.NUMBERING_MANAGE,
            P.FEATURES_VIEW,
            P.FEATURES_MANAGE,
            # The branch's OPD: holidays and doctors' sessions (HIMS-OPD-001; P0 part 04 matrix).
            P.APPOINTMENTS_VIEW,
            P.SCHEDULES_MANAGE,
        ],
    },
    "hr-credentialing-officer": {
        "name": "HR / credentialing officer",
        "description": "Onboards staff and verifies qualifications and licences.",
        "permissions": [
            P.STAFF_VIEW,
            P.STAFF_MANAGE,
            P.STAFF_CREDENTIALS_VERIFY,
            P.STAFF_DOCUMENTS_VIEW,
            P.STAFF_PRIVILEGES_MANAGE,
            P.FACILITIES_VIEW,
            P.DEPARTMENTS_VIEW,
            P.CATALOGS_MANAGE,
            P.ROTA_VIEW,
            P.LEAVE_APPROVE,
            P.LEAVE_POLICY_MANAGE,
        ],
    },
    "department-head": {
        "name": "Head of department (HOD)",
        "description": "Sees their department and its staff, plans its rota, decides its leave "
        "and keeps its doctors' OPD sessions. In an emergency, may open a restricted patient "
        "record (emergency access, reviewed by medical records). Clinical approvals are added "
        "with clinical domains. Assign at department scope.",
        "permissions": [
            P.FACILITIES_VIEW,
            P.DEPARTMENTS_VIEW,
            P.LOCATIONS_VIEW,
            P.EQUIPMENT_VIEW,
            P.STAFF_VIEW,
            P.ROTA_VIEW,
            P.ROTA_MANAGE,
            P.LEAVE_APPROVE,
            P.PATIENTS_SEARCH,
            P.PATIENTS_VIEW,
            # Doctors and nurses (D14). The Doctor and OPD nurse roles get it with HIMS-CLIN-*.
            P.EMERGENCY_ACCESS,
            # P0 part 04: the head of department "gains appointments.view, schedules.manage".
            P.APPOINTMENTS_VIEW,
            P.SCHEDULES_MANAGE,
            # The department's visits (HIMS-CLIN-001).
            P.ENCOUNTERS_VIEW,
        ],
    },
    "basic-staff": {
        "name": "Basic staff access",
        "description": "Minimum access for any employee: see their hospital and departments, "
        "and their department's rota.",
        "permissions": [P.FACILITIES_VIEW, P.DEPARTMENTS_VIEW, P.LOCATIONS_VIEW, P.ROTA_VIEW],
    },
    "bed-manager": {
        "name": "Bed manager / ward clerk",
        "description": "Keeps beds usable: marks beds for maintenance, blocked or out of "
        "service. Bed allocation to patients is added in Phase 3. Assign at facility scope.",
        "permissions": [P.FACILITIES_VIEW, P.LOCATIONS_VIEW, P.BEDS_STATUS_MANAGE],
    },
    # The software supplier's support account (HIMS-IAM-021): no hospital access of its own, only
    # the right to ask for time-limited support access, which the hospital approves.
    "supplier-support": {
        "name": "Software supplier support",
        "description": "The software supplier's support account. Holds no hospital access: it "
        "asks for time-limited support access (Support access page), which the hospital "
        "approves, or opens it at once in an emergency. Every request it makes while the access "
        "lasts is recorded in the audit log.",
        "permissions": [P.SUPPORT_ACCESS_REQUEST],
    },
    # Patient administration (HIMS-PAT-001; P0 part 04). Booking appointments (HIMS-OPD-002) is
    # theirs; merging and clinical permissions are added with their tickets (HIMS-PAT-004,
    # HIMS-CLIN-*).
    "receptionist": {
        "name": "Receptionist / front desk",
        "description": "Registers patients (the MRN is issued at once), corrects their details, "
        "contacts, guardians, ID numbers and consents, and looks patients up; books, moves and "
        "cancels appointments in doctors' free slots. Assign at facility scope: patients are "
        "registered at that branch and found in every branch.",
        "permissions": [
            P.FACILITIES_VIEW,
            P.DEPARTMENTS_VIEW,
            P.PATIENTS_SEARCH,
            P.PATIENTS_VIEW,
            P.PATIENTS_REGISTER,
            P.APPOINTMENTS_VIEW,
            P.APPOINTMENTS_MANAGE,
            # Check-in opens the visit (its number); the chart lists the visits (HIMS-CLIN-001).
            P.ENCOUNTERS_VIEW,
        ],
    },
    # Outpatient scheduling (HIMS-OPD-001; P0 part 04 "Scheduler (optional)"). Booking
    # (appointments.manage) added with HIMS-OPD-002, with the short patient list to find whom to
    # book (patients.search; decisions log): the record itself stays with the front desk.
    "scheduler": {
        "name": "OPD scheduler",
        "description": "Keeps doctors' OPD sessions: weekly sessions, doctors away, holidays and "
        "extra sessions; books, moves and cancels appointments in their free slots, finding "
        "patients by the short list. Assign at department or facility scope.",
        "permissions": [
            P.FACILITIES_VIEW,
            P.DEPARTMENTS_VIEW,
            P.PATIENTS_SEARCH,
            P.APPOINTMENTS_VIEW,
            P.APPOINTMENTS_MANAGE,
            P.SCHEDULES_MANAGE,
        ],
    },
    "medical-records-officer": {
        "name": "Medical records officer",
        "description": "Keeps patient records right: registers and corrects patients in any "
        "branch, sees each record's history (who opened it, who changed what), keeps restricted "
        "(VIP and staff) records and reviews emergency access. Merging duplicates is added in a "
        "later Phase 2 ticket. Assign hospital-wide or at facility scope.",
        "permissions": [
            P.FACILITIES_VIEW,
            P.DEPARTMENTS_VIEW,
            P.PATIENTS_SEARCH,
            P.PATIENTS_VIEW,
            P.PATIENTS_REGISTER,
            P.PATIENTS_HISTORY,
            P.PATIENTS_RESTRICTED,
            P.PATIENTS_RECORDS_CORRECT,
            # Visits, and marking one entered in error (HIMS-CLIN-001; P0 part 03).
            P.ENCOUNTERS_VIEW,
        ],
    },
    # Doctors (HIMS-CLIN-001; P0 part 04 "Doctor (consultant)"): their department's patients and
    # queue, and their visits. Clinical recording (vitals, diagnoses, notes) is added with
    # HIMS-CLIN-002 to -005, after clinical governance confirms the matrix ([DR]).
    "doctor": {
        "name": "Doctor (consultant)",
        "description": "Sees their department's OPD queue and patients, starts and finishes "
        "visits (and reopens one the same day), registers a walk-in who is new, and in an "
        "emergency opens a restricted record (emergency access, reviewed by medical records). "
        "Assign at department scope (several departments allowed).",
        "permissions": [
            P.FACILITIES_VIEW,
            P.DEPARTMENTS_VIEW,
            P.ROTA_VIEW,
            P.PATIENTS_SEARCH,
            P.PATIENTS_VIEW,
            P.PATIENTS_REGISTER,
            P.APPOINTMENTS_VIEW,
            P.ENCOUNTERS_VIEW,
            P.ENCOUNTERS_MANAGE,
            P.EMERGENCY_ACCESS,
        ],
    },
    "equipment-officer": {
        "name": "Equipment / biomedical officer",
        "description": "Keeps the equipment register: what the hospital owns, where it is, its "
        "status and its service and calibration dates. Assign at facility or department scope.",
        "permissions": [
            P.FACILITIES_VIEW,
            P.DEPARTMENTS_VIEW,
            P.LOCATIONS_VIEW,
            P.EQUIPMENT_VIEW,
            P.EQUIPMENT_MANAGE,
        ],
    },
}
