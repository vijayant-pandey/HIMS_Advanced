# Outpatient visits and visit numbers (HIMS-CLIN-001)

Phase 2 → Spec §4.7, §4.8 → Slice 2C. Rules: [Phase 2 P0 part 01 §5](../p0/phase-2-patients/01-functional-requirements.md)
("created at check-in (booked or walk-in) with a visit number from the encounter numbering scheme.
One visit per check-in"), [part 02](../p0/phase-2-patients/02-database-design.md) ("encounters"),
[part 03](../p0/phase-2-patients/03-state-machines.md) ("Encounter (outpatient)") and
[part 04](../p0/phase-2-patients/04-roles-and-permissions.md) (the Doctor role). How it works inside:
[data design](../architecture/data-architecture/encounters.md),
[ADR-042](../decisions/ADR-042-outpatient-visits-and-visit-numbers.md). The day of the visit comes
first: [OPD queue](opd-queue.md) (HIMS-OPD-003).

A visit is one episode of care, not the patient record. Vitals, diagnoses and the doctor's notes are
recorded in the visit with the next tickets (HIMS-CLIN-002 to -005); the consultation screen and
"My patients today" with HIMS-CLIN-007.

## Who does what

| Person | Can | Permission |
|---|---|---|
| Front desk (Receptionist role) | Check-in and walk-in open the visit; Call next, Seen and Left move it; see visits on the chart | `appointments.manage`, `encounters.view` |
| Doctor (new **Doctor** role, department scope) | Start a waiting patient's visit, finish it, reopen a finished one the same day with a reason; see the queue and visits; register a new walk-in; emergency access | `encounters.manage`, `encounters.view`, `appointments.view` |
| Medical records | Mark a visit made for the wrong patient **entered in error**, with a reason; see visits | `patients.records_correct`, `encounters.view` |
| Head of department, administrators | See visits | `encounters.view` |

The Doctor role holds emergency access (★), so doctors set up two-factor sign-in. Give it on the
**Access** page to each doctor's account, for each department they see patients in.

## The visit's life

1. **Arrived:** the front desk checks a booked patient in, or checks in a walk-in, on the **OPD
   queue**. The visit opens with the next **visit number** from the hospital's encounter numbering
   scheme (for example `ENC-2026-0000042`; set the format on the **Numbering** page). The queue shows
   it in the **Visit** column.
2. **With the doctor:** the doctor presses **Start visit: (patient)** on their row (any waiting
   patient, not only the next token), or the front desk presses **Call next**. A doctor sees one
   patient at a time: while one visit is in progress, starting another is refused ("Token 3 is still
   with the doctor: finish that visit first").
3. **Finished:** the doctor presses **Finish visit: (patient)**, or the front desk presses **Seen**
   (or **Call next** for the next patient). Until consultation notes exist (HIMS-CLIN-005) no signed
   note is asked for.
4. **Reopened** (if needed): on the chart's **Visits** tab, the doctor presses **Reopen**, the same
   day, with the reason. The patient is with the doctor again.
5. **Cancelled:** a waiting patient who leaves (**Left** on the queue) cancels the visit ("The patient
   left before being seen"); it stays on record.
6. **Entered in error:** medical records press **Entered in error** on the Visits tab, with the reason
   (a visit opened for the wrong patient, or by mistake). It stays on the chart, struck through; the
   appointment is left as it was. Nothing is ever deleted.

## On the patient's chart

The **Visits** tab (for people with `encounters.view`) lists the visits newest first: visit number,
when, department, doctor, status and the short reason for the visit. The **Patients** list and search
results show each patient's **Last visit** (day and department).

## What is refused, and why

| You see | Because |
|---|---|
| "Only a waiting patient's visit can be started." | Already started, finished or cancelled |
| "Token 3 is still with the doctor: finish that visit first." | One patient at a time per doctor |
| "Visits are started on their day." / "A visit is reopened only on its day." | Another day |
| "Only a visit with the doctor can be finished." | Not started yet |
| "Give the reason." | Reopen and entered in error need a reason |
| "This visit is already marked entered in error." | Pressed twice |
| "No active numbering scheme for 'Encounter / visit number'." | The hospital's encounter scheme was switched off: switch it back on (Numbering) |

## In the admin console

**Outpatient visits → Encounters:** every visit (newest first; filter by status, facility,
department, day; search by the exact visit number or the patient's exact MRN). Actions **Start
selected visits** and **Finish selected visits**; on a visit's page, **Reopen** (finished visits) and
**Mark entered in error**, each asking for the reason. The appointment's page shows its visit with a
link. Every step is in the audit log (area **Outpatient visits**).

## Demo hospitals

Today's checked-in patients each have a visit with its number (the OPD queue example). Each branch
also has three earlier visits with the cardiologist (one, two and three weeks ago); in the first
branch one of them is marked entered in error by `records@`. The head of cardiology
(`hod.<branch>@`) also holds the **Doctor** role: on the OPD queue (Cardiology, on a day they have a
session) they see **Start visit** and **Finish visit**. A hospital filled earlier (the hosted
Development hospital) gets them with `add_demo_visits` (with `--hosted-development` there,
[hosting](render-neon-hosting.md)).
