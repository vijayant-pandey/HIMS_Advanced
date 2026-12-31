# Outpatient visits (HIMS-CLIN-001): data design and Artifact A review

Phase 2 → Spec §4.7, §4.8 → Slice 2C. Design: [P0 part 02 "encounters"](../../p0/phase-2-patients/02-database-design.md),
[part 03 "Encounter (outpatient)"](../../p0/phase-2-patients/03-state-machines.md); decision:
[ADR-042](../../decisions/ADR-042-outpatient-visits-and-visit-numbers.md); how-to:
[outpatient visits](../../workflows/outpatient-visits.md). The **Artifact A review** (spec 28.8) of the
first slice 2C table, done with the ticket (HIMS-DATA-004).

## V1. Table `encounters`

| Column | Meaning | Database rule |
|---|---|---|
| `id`, `organization_id`, `created_at`, `updated_at`, `version` | As every hospital record | |
| `patient_id`, `facility_id`, `department_id` | Who, where | Foreign keys, protected (never deleted) |
| `attending_id` | The responsible doctor (the appointment's doctor) | Foreign key to staff |
| `appointment_id` | The appointment (booked or walk-in) | One visit per appointment (unique); empty for a visit made without one (the demo's earlier visits) |
| `number` | The visit number from the `encounter` numbering scheme | Unique per hospital (`encounter_number_unique`); never empty (`encounter_has_number`) |
| `kind` | `outpatient` (Phase 3 adds inpatient, emergency…) | Choice |
| `status` | arrived, in_progress, finished, cancelled, entered_in_error | Each status's times (`encounter_status_times`) |
| `chief_complaint` | Why the patient came, short (the appointment's reason) | 300 characters |
| `arrived_at`, `started_at`, `finished_at` | When | Waiting: neither start nor end; with the doctor: a start; finished: both; times run forwards (`encounter_times_in_order`) |
| `cancelled_at`, `cancel_reason` | Left before being seen | Both, when cancelled |
| `error_at`, `error_reason`, `error_by_id` | Entered in error | When and why, when in error |
| `created_by_id` | Who opened it (the front desk at check-in) | |

## V2. Ownership

`apps/encounters/services.py` writes it: `arrive` (inside check-in and walk-in), `started`,
`finished`, `cancelled` (inside Call next, Seen and Left), and the doctor's `start`, `finish`,
`reopen` and medical records' `mark_entered_in_error`. The API, the admin console and the demo use
the same functions. The visit number is issued by `apps/numbering` in the same transaction.

## V3. Classification and access

Clinical (**C**): a visit says who saw which doctor, when and why in short. `encounters.view` (front
desk, doctors, medical records, heads of department, administrators) for the departments the grant
covers; `encounters.manage` (doctors) to run visits; `patients.records_correct` for entered in error.
Restricted records' names and reasons are hidden as on the appointments. Both permissions are patient
data (never the supplier's support account); `encounters.manage` is not for administrators. The D13
clinical scope comes with HIMS-IAM-010.

## V4. Queries and indexes (checked at volume)

| Query | Index | Volume check |
|---|---|---|
| One patient's visits, newest first (the chart's Visits tab) | `encounter_patient_idx` (patient, arrived newest first) | `patient_visits` |
| A page of patients' last visit (patient list, search results; one query per page) | `encounter_patient_idx` | `last_visits` |
| One visit by its number (console search, naming the hospital) | `encounter_number_unique` (organization, number) | `visit_by_number` |
| Every visit, newest first (console list) | `encounter_arrived_idx` | `visits_newest` |
| The appointment's visit (queue, Appointments page: joined) | the unique appointment index | (with `opd_queue`, `opd_day`) |

Screens measured: **A patient's visits (chart Visits tab)**, **Console: outpatient visits**; the
patient list and searches again (one more query each).

## V5. Lifecycle

arrived → in_progress (doctor's start, or Call next) → finished (doctor's finish, Seen or the next
Call next) → in_progress again (reopen, same day, reason); arrived → cancelled (left before being
seen); any → entered_in_error (medical records, reason). Never deleted, never edited otherwise.

## V6. Transactions and concurrency

- The visit and its number are made in the check-in's (walk-in's) transaction; the numbering
  counter row stays locked until it ends: numbers in order, never twice, none used by a refused
  check-in.
- The doctor's steps lock the doctor's staff row, then the appointment, then the visit, in the OPD
  queue's order, so a doctor's start and the front desk's Call next never deadlock; one visit in
  progress per doctor is checked under that lock.
- Each step carries `version`.

## V7. History

Every step is an audit event (`encounter.arrived`, `.started`, `.finished`, `.reopened`,
`.cancelled`, `.entered_in_error`) with the status before and after, the number and the reason; the
row keeps its times.

## V8. Migrations

| Migration | What | Notes |
|---|---|---|
| `encounters.0001_encounters` | The table, its rules and two indexes | A new, empty table (no `CONCURRENTLY` needed). Rollback: `migrate encounters zero` |

## V9. Invariant tests

`apps/encounters/tests/test_encounter_invariants.py` breaks every rule on purpose (a number twice, an
empty number, each status without its times, times backwards, a second visit for one appointment);
`test_every_rule_has_a_test` fails when a rule is added without a test.

## V10. Data flows

None outside HIMS.

## V11. Review findings (2026-12-31)

| # | Finding | Done |
|---|---|---|
| 1 | The console's search by exact visit number or MRN did not name the hospital: both unique indexes start with it, so PostgreSQL 17 (CI, hosting) could not use them (HIMS-DATA-003's lesson) | The search names the hospital |
| 2 | The patient list and search would read each patient's last visit one by one | One query per page (the first row per patient through the chart's index), always one even for an empty page |
| 3 | The console list sorted the whole table newest first (appointments measured 2.4 s without an index) | `encounter_arrived_idx` with the table |
| 4 | P0's "active visits board" (facility, department, status) and attending (doctor, arrived) indexes have no screen yet | Not added (ADR-040's rule); the consultation screen adds what it measures |
| 5 | The index check carried "full reads off" from one query to the next inside one transaction (tests, the demo seed), and HIMS-DATA-005 added "bitmap scans off": the trigram name search then failed | Each check starts with clean settings, as in production; the small-table ties this showed are listed as alternatives |
| 6 | Volume check at hospital size (810,534 visits): a patient's visits 0.6 ms, a page's last visits 0.5 ms, a visit by number 8.0 ms, the console list 0.7 ms, each through its own index; the Visits tab p95 15 ms, the console list 121 ms ([results](volume-check.md#outpatient-visits-hims-clin-001)) | Nothing to fix; 57 of 57 queries and 52 of 52 screens in time |

## V12. Re-review when

Vitals, diagnoses and notes are recorded in the visit (HIMS-CLIN-002 to -005), the consultation
screen is built (HIMS-CLIN-007), clinical scope is added (HIMS-IAM-010), or inpatient visits come
(Phase 3).
