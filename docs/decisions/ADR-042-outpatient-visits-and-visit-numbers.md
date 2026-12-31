# ADR-042: Outpatient visits: opened at check-in with their number, run by the doctor and the queue

**Status:** Proposed (2026-12-31) · **Items:** HIMS-CLIN-001 · **Spec:** 4.7, 28.8 · Builds on [ADR-040](ADR-040-opd-queue-tokens-and-no-shows.md)

## Context

P0 part 01 §5: a visit is "created at check-in (booked or walk-in) with a visit number from the
encounter numbering scheme (already built). One visit per check-in", holding the patient, facility,
department, doctor, appointment, reason, arrival, start and end. Part 02 gives the `encounters`
table; part 03 its life: arrive (check-in, `appointments.manage`), start and finish (the doctor,
`encounters.manage`), cancel (left before being seen), reopen (same day, reason), entered in error
(medical records). ADR-040 let the front desk move the OPD queue (Call next, Seen) "until visits
exist". Part 01 §2 shows the last visit in the search results.

## Decision

1. **A new app and table, `encounters`,** with the P0 columns. The visit number comes from the
   numbering service in the check-in's (walk-in's) transaction: in order, never twice, and a refused
   check-in uses no number. The number is unique per hospital (database rule); each status has its
   own times (one CHECK), and times run forwards.
2. **One visit per appointment** (a walk-in is an appointment too, ADR-040), linked one-to-one.
   Appointments checked in before this release have no visit, and the queue keeps working for them.
3. **The doctor runs the visit; the front desk's queue buttons stay.** `encounters.manage` (new
   **Doctor** role) starts a waiting patient's visit, finishes it and reopens a finished one the same
   day with a reason; the appointment follows (with the doctor, seen). The front desk's **Call next**
   and **Seen** do the same to the visit, so a hospital whose doctors do not yet use HIMS keeps
   working (P0 part 03's "replace" is left to the consultation screen, HIMS-CLIN-007). A doctor sees
   one patient at a time: starting another while one is in progress is refused (`DOCTOR_BUSY`), so
   the queue never shows two patients with one doctor.
4. **Finishing needs no signed note yet:** consultation notes come with HIMS-CLIN-005, which adds
   the D17 rule (finish only with a signed note).
5. **Leaving before being seen cancels the visit** (kept, with the reason); **entered in error** by
   medical records (`patients.records_correct`) with a reason; nothing is deleted, and the chart
   shows it struck through. The appointment is left as it was.
6. **Who sees visits:** a new `encounters.view` (visit number, when, department, doctor, status, the
   short reason; no clinical notes) for the front desk, doctors, medical records, heads of department
   and administrators. Restricted records stay hidden as on the appointments. The clinical scope of
   D13 (who may open whose clinical record) is HIMS-IAM-010, with the clinical tables.
7. **The Doctor role** (P0 part 04 "Doctor (consultant)"): search and open patients, register a new
   walk-in, see appointments and the queue, see and run visits, emergency access (★: two-factor).
   Clinical recording permissions are added with HIMS-CLIN-002 to -005 after clinical governance.
8. **Indexes:** the chart's (patient, arrived newest first), also used for the last visit of a page
   of patients (one query per page); the console list's (arrived newest first). P0's "active visits
   board" and attending-doctor indexes are not added: no screen reads them yet (as ADR-040 did for the
   facility day index); the consultation screen (HIMS-CLIN-007) adds what it needs.

## Consequences

- Every outpatient consultation from now on has a visit number, ready for vitals, diagnoses, notes,
  the visit summary (HIMS-RPT-001) and billing.
- A hospital needs an active `encounter` numbering scheme (created at provisioning; check-in is
  refused without one, with a clear message).
- The OPD queue shows each patient's visit number; doctors see Start visit and Finish visit buttons.

## Revisit when

- The consultation screen exists (HIMS-CLIN-007): the doctor's "My patients today" may take over
  Call next and Seen from the front desk.
- Consultation notes exist (HIMS-CLIN-005): finishing needs a signed note (D17).
- Clinical scope (HIMS-IAM-010): who may see which visits beyond their grant.
- Inpatient and emergency visits (Phase 3) add their kinds.
