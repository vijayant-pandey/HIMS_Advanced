# Phase 2 P0 design: patients and outpatient care (DRAFT for sign-off)

**Status:** DRAFT 1, 2026-10-30. **Not approved.** Nothing in this pack is built until it is
signed off (spec 26: "do not build critical data models or clinical workflows on unreviewed
assumptions").

**Spec:** 4.5 (patient registration and MPI), 4.6 (appointments and OPD), 4.7 (encounters,
outpatient part), 9 (data model), 13 (privacy), 15.3 (patient chart), 20 Phase 2, 21 steps 5–7,
26 (P0-A to P0-I), 28 (data architecture).

**Phase 2 exit criterion (spec 20):** the hospital can manage patients and outpatient visits end
to end.

## How to review (for you and the doctor)

1. Read the **decisions** table below. Each row is a choice only you, a doctor or legal can make.
   Every row has a **proposal**. Write "OK" or your change in the last column.
2. Skim the parts that concern you:

| Part | For | What it holds |
|---|---|---|
| [01 Functional requirements](01-functional-requirements.md) | You + doctor | What each screen does, rules, error cases (P0-A) |
| [02 Database design](02-database-design.md) | Engineering (doctor: skim the clinical tables) | Every table and column (P0-B) |
| [03 State machines](03-state-machines.md) | Doctor + engineering | Allowed status changes for visits, notes, merges… (P0-C) |
| [04 Roles and permissions](04-roles-and-permissions.md) | You + doctor | Who may see and do what (P0-D) |
| [05 Country, privacy and terminology](05-country-privacy-terminology.md) | You + legal + doctor | India/US rules, consent, ID numbers, code systems (P0-G, P0-H) |
| [06 Screens, API and tests](06-screens-api-tests.md) | You + engineering | Screen sketches, endpoints, acceptance tests, build plan (P0-I) |

3. Sign the table at the end. Then I build Phase 2 in four slices (2A–2D, part 06).

## What Phase 2 includes, and what it does not

| Included | Not in Phase 2 (later phase) |
|---|---|
| Patient registration with MRN, contacts, guardian/next of kin, ID numbers | Admissions, beds for patients, transfers, discharge (Phase 3) |
| Patient search; duplicate warning; controlled merge (and undo) | Prescriptions / medication orders, pharmacy (Phase 4) |
| Doctor schedules, appointments, walk-ins, tokens/queue, check-in, no-show | Lab and radiology orders and results (Phase 4) |
| Outpatient visit (encounter) with visit number | Insurance eligibility, billing, consultation fees (Phase 5) |
| Vitals, allergies, diagnoses (coded), consultation notes (sign, amend) | Patient portal, ABDM/ABHA linking, FHIR exchange (Phase 6) |
| Patient chart (header with allergies, visit timeline) | SMS/WhatsApp reminders (needs a vendor; email reminders are in) |
| Basic reports: visit summary print, daily OPD list | Telemedicine video visits |

## Decisions needed

**Owner:** PO = you · DR = reviewing doctor · LEGAL = legal/compliance.

| # | Question | Proposal | Owner | Your answer |
|---|---|---|---|---|
| D1 | Who registers patients? | Front-desk **Receptionist** role; nurses and doctors may also register walk-ins | PO | |
| D2 | Required fields to register | Name (one name is enough), sex, date of birth **or** age, mobile phone **or** "no phone" tick; everything else optional | PO, DR | |
| D3 | Unknown/unconscious patients | Allowed: "Unknown male/female, approx. age", flagged; details completed later | DR | |
| D4 | Duplicate check | Warn on likely duplicates (same ID number; or similar name + same birth year; or same phone + similar name). Receptionist must pick the existing patient or confirm "different person" with a reason | PO | |
| D5 | Who merges duplicate records? | **Medical records officer** requests; a **second** officer or admin approves (two-person rule); undo possible within 30 days | PO, DR | |
| D6 | Aadhaar (India) | **Do not store** the full Aadhaar number; store only the last 4 digits as a reference (Aadhaar Act rules) | LEGAL | **PO 2026-10-30:** allow entering the number now (no UIDAI API yet), marked *not verified*; stored **encrypted**, shown masked; verification when the API is available. **Go-live item for LEGAL:** UIDAI rules on storing full Aadhaar numbers (Aadhaar Data Vault) |
| D7 | SSN (US) | **Do not collect** SSN; optional last 4 digits only if a payer requires it later | LEGAL | **PO 2026-10-30:** allow entering it now, *not verified*, stored **encrypted**, shown masked (last 4). **Go-live item for LEGAL** |
| D8 | ABHA (India) | Phase 2: record ABHA number/address typed in (marked "not verified"). Verified ABHA creation/linking via ABDM is a separate project (needs ABDM registration) | PO | **PO 2026-10-30: agreed** (enter any number now; ABDM API later) |
| D9 | Consent at registration (DPDP / HIPAA notice) | Record that the privacy notice was given and the patient agreed to data processing for care; record SMS/email consent separately | LEGAL | |
| D10 | Appointment model | Slots per doctor session (e.g. 10 minutes) **plus** token numbers per doctor per day; walk-ins get the next token | PO, DR | |
| D11 | Overbooking | Not allowed by default; a doctor's schedule can allow "up to N extra" per session | PO | |
| D12 | No-show | Marked automatically at the end of the session if not checked in; front desk can undo the same day | PO | |
| D13 | Who sees a patient's clinical record? | Doctors and nurses of the **department** where the patient has a visit (any time), plus anyone the patient is booked with today; others need **emergency access** with a reason, reviewed later | DR, PO | |
| D14 | Emergency ("break-glass") access | Allowed for doctors and nurses; reason required; 4 hours; every use emailed to the medical records officer and reviewed weekly | DR | |
| D15 | Consultation note format | Structured: Complaint, History, Examination, Assessment, Plan (free text in each); templates per department later | DR | |
| D16 | Who signs notes? | The author signs. After signing a note cannot be edited: changes are **amendments** with a reason; wrong-patient notes are marked "entered in error" (never deleted) | DR | |
| D17 | Unsigned notes | Drafts older than 24 hours appear on the doctor's worklist and the HOD's report | DR | |
| D18 | Diagnosis codes | India: **ICD-10 (WHO)**; US: **ICD-10-CM**. Free-text diagnosis allowed only with a reason, to be coded later | DR, LEGAL (licence) | |
| D19 | Allergies | Coded categories (drug/food/environment/other), free-text substance in Phase 2 (drug codes come with pharmacy); "No known allergies" must be recorded explicitly | DR | |
| D20 | Vitals | BP, pulse, temperature, respiratory rate, SpO₂, height, weight (BMI calculated), pain score. Impossible values refused; abnormal values flagged using ranges **you approve** (part 01 §6) | DR | |
| D21 | Medications in Phase 2 | Only a **patient-reported current medicines list** (no prescriptions until Phase 4)? Or bring simple OPD prescriptions forward? | DR, PO | |
| D22 | Consultation fee / billing in Phase 2 | Not in Phase 2 (Phase 5). If needed earlier, a simple "fee collected yes/no" note on the visit | PO | |
| D23 | Confidential (VIP/staff) patients | A "restricted record" flag: hidden from general search, every opening recorded and reported | PO, DR | |
| D24 | Retention of patient records | Never deleted by users; legal retention period per country to be set by LEGAL before go-live | LEGAL | |
| D25 | Patient photo | Not in Phase 2 (privacy + storage); add later if wanted | PO | |
| D26 | Languages / local scripts | Names stored as typed (Unicode, any script); screens in English for Phase 2 | PO | |

## Decisions recorded so far

- 2026-10-30, PO: D6, D7, D8 as above. Email printed to the console now, Gmail SMTP later (by settings); SMS printed to the console until a gateway is chosen (built: notification service, HIMS-NOTIF-001).
- 2026-10-30, reviewing doctor (via PO): "production grade, not a toy": compliance documentation (HIPAA; India DPDP, ABDM, IT Act) is part of the work (backlog HIMS-COMP).
- Still open: the remaining decisions and the formal sign-off below.
- **2026-11-08, PO, reviewing doctor and legal (relayed by the PO): approved for now, as proposed**, to be changed later if required. D6, D7, D8 as decided on 2026-10-30; D21 as its first option (patient-reported current medicines only; prescriptions in Phase 4). Slice 2A may start. [Decisions log](../../status/decisions-log.md).
- **2026-11-12: slice 2A started.** HIMS-PAT-001 built as designed (registration with MRN, contacts, people, ID numbers encrypted and masked, consents; D1 roles Receptionist and Medical records; D2 required fields; D3 unknown patients; D6/D7/D8 numbers "not verified"; D9 consents; D26 any script). Restricted records (D23), duplicates (D4) and merge (D5) follow in HIMS-PAT-006, -003, -004. [How-to](../../workflows/patient-registration.md).
- **2026-11-13:** HIMS-PAT-002 built as part 01 §2 describes: one search box (MRN, phone, ID number, or a name by similar spelling in any order, with age or sex), at most 50 results, a too-broad search asks for more detail, every search audited. Not yet: "last visit date and department" in the results (needs visits, HIMS-CLIN-001) and restricted records hidden from search (HIMS-PAT-006). Name matching: [ADR-037](../../decisions/ADR-037-patient-search.md); [how-to](../../workflows/patient-search.md).
- **2026-12-31: slice 2C started.** HIMS-CLIN-001 built as part 01 §5 ("created at check-in with a visit number from the encounter numbering scheme; one visit per check-in"), part 02 (`encounters`) and part 03 ("Encounter (outpatient)": arrive, start, finish, cancel, reopen the same day with a reason, entered in error by medical records), with the **Doctor** role of part 04 (department scope; emergency access). The front desk's Call next and Seen also move the visit until the consultation screen (HIMS-CLIN-007); finishing needs a signed note from HIMS-CLIN-005 (D17); the D13 clinical scope comes with HIMS-IAM-010. The last visit is shown in the search results (part 01 §2). [How-to](../../workflows/outpatient-visits.md), [ADR-042](../../decisions/ADR-042-outpatient-visits-and-visit-numbers.md).
- **2026-12-22: slice 2B complete.** HIMS-OPD-004 built as part 01 §4 ("email reminder the day before, if the patient agreed to email (D9)") and §9, part 03 ("through the outbox, sent once, retried on failure") and part 06 (email provider down: the appointment is still booked and the email retried; the patient's own email: date, time, doctor, hospital, no diagnosis): confirmations of booking, moving and cancelling, the day-before reminder from 10:00 on the facility's clock, and a "needs a new time" email from the To move list, only with email consent and an address (otherwise recorded as not sent, with why); walk-ins never; no reason or department in an email and only the hospital in its subject; the message log keeps no readable copy of a patient's email and masks the address. Not yet: SMS and WhatsApp (an SMS vendor, HIMS-NOTIF-002); a rebooking offer after a missed visit (HIMS-OPD-009, PO to decide). [How-to](../../workflows/appointment-emails.md), [ADR-041](../../decisions/ADR-041-appointment-emails-outbox-and-reminders.md).
- **2026-11-15, latest:** HIMS-OPD-003 built as part 01 §4 (D10, D12), part 02 (`token_number`, one per doctor and day), part 03 ("Appointment": check in, walk in, no-show and its undo) and part 06 ("OPD queue (today)"): check-in gives the doctor's next token in arrival order; walk-ins are checked in at once and take no slot; **Call next** and **Seen**, by the front desk until visits exist (part 03 gives start and finish to the doctor with `encounters.manage`: HIMS-CLIN-001, which also creates the visit with its number at check-in); a job every 15 minutes marks booked patients of ended sessions as did not come, undone before the session ends. Not built from part 02: the (facility, local date, status) index (the queue is per department and reads the doctors' own index; HIMS-RPT-002 measures it again). Decisions log rows 45–48; [ADR-040](../../decisions/ADR-040-opd-queue-tokens-and-no-shows.md); [how-to](../../workflows/opd-queue.md).
- **2026-11-15, later:** HIMS-OPD-002 built as part 01 §4 and §10, part 02 and part 03 describe: booking into a doctor's free slot (department → doctor → day → slot → patient → new / follow-up → short reason), moving (linked to the old appointment), cancelling with the reason; a slot already taken is refused even when two people book at the same moment (exclusion constraint); extra bookings over the slots as the session allows (D11); a doctor away, a holiday or approved leave lists the booked patients to move. Booking: front desk and OPD scheduler (part 04). Not yet: check-in, walk-ins, tokens and no-shows (HIMS-OPD-003), reminders (HIMS-OPD-004); waitlists (HIMS-OPD-006, PO to confirm) and referrals (HIMS-OPD-007) recorded as tickets. Decisions log rows 41–44; [ADR-039](../../decisions/ADR-039-appointments-no-double-booking.md); [how-to](../../workflows/appointments.md).
- **2026-11-15: slice 2B started.** HIMS-OPD-001 built as part 01 §4 describes: weekly sessions per doctor, facility and department with slot length (default 10 minutes, D10) and extra bookings (none unless set, D11), valid from/until; exceptions for a doctor away (all day or part), holidays (a department or the whole facility) and extra sessions; managed by heads of department and the new OPD scheduler role (part 04), seen by the front desk. Leave approved on the Leave page takes sessions off without being entered again. Slots are worked out, not stored ([ADR-038](../../decisions/ADR-038-opd-sessions-and-free-slots.md)); booking into them is HIMS-OPD-002. Decisions log rows 37–40. [How-to](../../workflows/doctor-schedules.md).
- **2026-11-14, later:** HIMS-PAT-006 built as D23 and D14 describe: restricted records hidden from search (an exact MRN shows only "Restricted record"), opened by medical records (`patients.restricted`) or with emergency access (`clinical.emergency_access`, 4 hours, reason, emailed to medical records, reviewed by someone else once ended; `patients.records_correct`); every opening of a restricted record listed. Emergency access is held by heads of department until the Doctor and OPD nurse roles exist (2C), which also extend it to the clinical record (D13). Weekly reminder email: HIMS-PAT-008. Decisions log rows 29–32. [How-to](../../workflows/restricted-records.md).
- **2026-11-14:** HIMS-PAT-005 built as part 01 §7 describes, as far as the record goes today: the header (name, MRN, age/sex, allergy status, unknown / merged flags) stays in view on every tab; tabs Overview, Demographics and, for medical records (part 04: "see who opened a chart"), History. "Allergies not yet asked" (D19) shows until allergies are recorded (HIMS-CLIN-003); Visits, Notes and Vitals tabs, the restricted and deceased flags come with their tickets. New permission `patients.history` (Medical records officer only); decisions log rows 26–28.

## Sign-off (spec 26.10)

| Role | Name | Decision | Date |
|---|---|---|---|
| Product owner | (name to be given) | ☑ Approved for now, as proposed (may be changed later) | 2026-11-08 |
| Reviewing doctor (clinical governance) | (name to be given; relayed by the PO) | ☑ Approved for now, as proposed (may be changed later) | 2026-11-08 |
| Legal/compliance (D6, D7, D9, D18, D24) | (name to be given; relayed by the PO) | ☑ Approved for now (revisit if required before real patient data) | 2026-11-08 |

Engineering can start slice 2A (registration and search) once PO and doctor sign; legal items
must be closed before any real patient data is entered (spec 26.7).
