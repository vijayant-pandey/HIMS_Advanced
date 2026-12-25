# Appointment emails: confirmations, reminders and "needs a new time" (HIMS-OPD-004)

Phase 2 → Spec §4.6, §4.23 → Slice 2B. Rules: [Phase 2 P0 part 01 §4](../p0/phase-2-patients/01-functional-requirements.md)
("Reminders: email reminder the day before, if the patient agreed to email (D9)") and §9 ("Book /
reschedule / cancel …: email confirmation/reminder if consented"), [part 03](../p0/phase-2-patients/03-state-machines.md)
("reminders/confirmations go through the outbox (sent once, retried on failure)") and
[part 06](../p0/phase-2-patients/06-screens-api-tests.md) ("email provider down → appointment still
booked, reminder retried"; "the patient's own reminder: date, time, doctor, hospital; no diagnosis").
How it works inside: [data design, part 4](../architecture/data-architecture/scheduling.md#part-4-appointment-emails-hims-opd-004),
[ADR-041](../decisions/ADR-041-appointment-emails-outbox-and-reminders.md). Booking comes first:
[appointments](appointments.md); the wording: [message wording](message-wording.md); delivery and the
message log: [notifications](notifications.md).

SMS and WhatsApp reminders come with an SMS provider (HIMS-NOTIF-002: DLT registration in India).

## Who is emailed

Only a patient whose **latest email consent is "Given"** and who has an **email address** on their
record (Demographics → Contact → Add → Email; Consent → Record → Messages by email). Everyone else
gets nothing, and the page says why, so you can phone them:

| The page says | Because |
|---|---|
| "The patient has not been asked about email (record it under Consents)." | No email decision on the record |
| "The patient said no to email." | Consent refused |
| "The patient withdrew their consent to email." | Consent withdrawn: this is how a patient stops the emails |
| "No email address is recorded for the patient." | Consent given, no address |
| "Appointment emails are switched off for this facility (Features page)." | The hospital switched them off for the branch |

**Walk-ins are never emailed** (they are at the desk), nor patients who leave the queue.

## What the patient receives

| When | Email | Subject |
|---|---|---|
| Booked | The day and time, the doctor, the branch and its address, and how to reach the front desk | "Your appointment at (hospital)" |
| Moved | The earlier and the new day and time (one email, not a second "booked") | "Your appointment at (hospital) has a new time" |
| Cancelled | The day and doctor, and how to book again (not when moved, nor "left before being seen") | "Your appointment at (hospital) is cancelled" |
| The day before, from 10:00 | The reminder (not when it was booked that day: the confirmation was just sent; not when the doctor cannot come) | "Reminder: your appointment at (hospital) tomorrow" |
| The front desk tells a patient on To move | The doctor cannot see them then; the hospital will contact them | "Your appointment at (hospital) needs a new time" |

**Never in an email:** the reason for the visit, the department (it names the specialty) or anything
clinical. **The subject names only the hospital:** subjects are seen in inbox lists and on locked
phones. The hospital can change the wording under **Message wording** (administrators), but a subject
with anything other than `{{hospital}}` is refused.

## On the Appointments page

1. **Book, move or cancel** as before. The green message says what happened to the email: "Booked:
   Asha Kumar (MRN-…), Tue 23 Dec 09:00. The patient is emailed (a•••@example.com)." or "No email to
   the patient: The patient said no to email."
2. The day's list has a column **Email to the patient** with the latest email: "Confirmation:
   sent", "Reminder: sent", "New time: waiting to be sent", "Confirmation: not sent (…)" or "—".
3. **To move:** each patient has a column **Patient told** and a button **Email (patient's name)**.
   It tells them the doctor cannot see them at that time and that the hospital will contact them. It
   goes once; the button goes away (it comes back only if the email could not be sent). Then move or
   cancel the appointment as usual: moving it emails the new time.

Addresses are always shown masked (a•••@example.com).

## Reminders

Every 15 minutes the hospital's job (**Email tomorrow's OPD patients a reminder**) looks at each
branch: from **10:00 on the branch's clock** it queues a reminder for every booked patient of
**tomorrow**, once each, and the message job (**Send waiting and failed messages**, every 5 minutes)
sends them. A hospital whose jobs run on a timer (Render with cron-job.org) needs nothing more.

## When email is down

The booking is always made. The email shows **Failed, will retry** and is sent again after 5, 15, 60
and 240 minutes; after that **Failed, no more retries**: an administrator can press **Send again** on
the **Messages** page. Nothing is ever sent for a booking that was refused (for example, the slot was
just taken).

## The message log (administrators)

**Messages** lists every email with its status, attempts and why not sent. For emails to patients it
shows the address masked, and instead of the text a sentence ("Appointment reminder, to the patient.
Its text is not kept in this log …"); searching does not look at patients' addresses. The real text
is kept encrypted only until it is delivered.

## Switching them off

**Features → Appointment emails to patients**: off for a branch (for example until the hospital's
email provider is set up, HIMS-OPS-011). Bookings then record "switched off" instead of emailing, and
no reminders are queued there.

## In the admin console

**Doctor schedules (OPD) → Appointments:**

- Each appointment's page shows **Emails to the patient** (each email, its status, masked address
  and time) and **Reminded at**.
- **Appointments to move**: the column **Patient told** and a button **Email the patient** per row;
  the list action **Email selected patients: the doctor cannot come (To move)** does the same.
- **Messages** (Notifications): filter by category **patient**; addresses masked.
- **Message templates**: the five appointment messages, with their placeholders.

The To move email is in the audit log (`appointment.patient_told`, area **Appointments (OPD)**).

## Demo hospitals

When the demo is built, each branch's booked patients get an invented address on the reserved
`patients.demo.test` domain (never delivered) and agree to email, except the first one, who says no.
The booking, moving and cancelling examples then email them; the reminders of the branch's first
booked day are sent at once (so you can see them without waiting a day), and the patient on **To
move** is told. Open **Appointments**, choose that day, and look at the **Email to the patient**
column; administrators see them under **Messages**. For a hospital filled earlier (the hosted
Development hospital): `add_demo_appointment_emails` (with `--hosted-development` there,
[hosting](render-neon-hosting.md)) adds the consents and a fresh set of booked appointments.
