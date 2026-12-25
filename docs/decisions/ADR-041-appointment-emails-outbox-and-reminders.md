# ADR-041: Appointment emails: consent first, through the outbox, reminders the day before

**Status:** Proposed (2026-12-22) · **Items:** HIMS-OPD-004, HIMS-DATA-005 · **Spec:** 4.6, 4.23, 13.3, 28.6 · Builds on [ADR-039](ADR-039-appointments-no-double-booking.md), [ADR-040](ADR-040-opd-queue-tokens-and-no-shows.md)

## Context

P0 part 01 §4: "email reminder the day before, if the patient agreed to email (D9)"; §9: booking,
moving, cancelling, check-in and no-show send "email confirmation/reminder if consented". Part 03:
"reminders/confirmations go through the outbox (sent once, retried on failure)". Part 06: "email
provider down → appointment still booked, reminder retried"; no names or clinical text in emails
"except the patient's own reminder: date, time, doctor, hospital; no diagnosis". SMS and WhatsApp wait
for an SMS vendor (DLT registration in India, HIMS-NOTIF-002). The notification service (HIMS-NOTIF-001)
sends at once, logs every message with its outcome and retries failures; its log keeps a readable
copy for administrators; hospitals edit the wording (HIMS-NOTIF-003).

## Decision

1. **Only with consent and an address.** A patient is emailed when their latest email consent is
   "given" and they have an active email address. Otherwise the email is **recorded as not sent, with
   why** ("The patient said no to email."), and the front desk sees it at once, so they can phone. The
   consent is the opt-out: refusing or withdrawing it stops the emails (HIMS-NOTIF-004 adds opt-outs by
   kind of message).
2. **What is sent:** booked; moved (once, the new time; no second "booked"); cancelled (not when it was
   moved, nor when the patient left the queue); the reminder the day before; "needs a new time" for a
   patient on the To move list, sent by the front desk. **Walk-ins are never emailed**, nor check-in,
   seen or did not come (an offer to rebook after a missed visit: HIMS-OPD-009, PO to decide).
3. **Minimum necessary.** An email names the patient's first name, the day, time, doctor and branch;
   never the reason, the department (it names the specialty) or a diagnosis. **A subject names only
   the hospital**: subjects are seen in inbox lists and on locked phones; a hospital's own wording
   cannot add more (the wording check refuses it).
4. **The outbox.** `queue_message` records the email in the change's transaction and sends it once
   that commits; a refused or rolled-back change sends nothing. If the send after the commit never
   happens (the process stopped), the message job (`notification-retries`, every 5 minutes) sends it
   two minutes later. Sending and the job lock the row with `SKIP LOCKED`, so nothing goes twice.
5. **Reminders by a job**, `opd-reminders`, every 15 minutes: from **10:00 on the facility's clock**
   (not at midnight), tomorrow's booked appointments not reminded yet, booked before today (a patient
   booked today just had the confirmation), and whose doctor can still see them (otherwise they are on
   To move). Each is marked `reminded_at` once, under a row lock, in the transaction that queues it;
   the message job sends them, so the reminder job stays short.
6. **The message log keeps no readable copy of a patient's email** (a sentence instead) and shows
   patients' addresses masked (a•••@example.com); it does not search them. The front desk sees each
   appointment's emails where they work: the Appointments page and the To move list.
7. **A switch per facility**, feature **Appointment emails to patients** (on by default), for
   hospitals whose email provider is not ready.
8. **The index check (HIMS-DATA-005):** when the plan with full reads ruled out uses another index, it
   is asked once more without bitmap scans; on small tables two partial indexes can cover the same
   rows, and the index that also gives the order then wins, as it does at volume.

## Consequences

- No new table: an email is a message-log row linked to its appointment (`notification_related_idx`);
  one column and one small index on `appointments`.
- Patients who did not agree to email are never emailed, and the record says why for each one.
- Delivery problems never block the front desk; they are visible on the page and in the log.
- Reminders go out once a day per appointment, from 10:00, even if the job runs every 15 minutes.
- A hospital needs an email provider (HIMS-OPS-011) before patients receive anything; until then, on
  a developer PC, emails are printed.

## Revisit when

- An SMS or WhatsApp provider is chosen (HIMS-NOTIF-002): the same rules with SMS consent.
- Patients opt out per kind of message, or from a link in the email (HIMS-NOTIF-004).
- A hospital wants reminders at another hour or two days before (a hospital setting).
- Patients who did not come are offered a new booking (HIMS-OPD-009).
