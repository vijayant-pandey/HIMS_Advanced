"""Every message HIMS sends, with its standard wording (HIMS-NOTIF-003; spec 4.1 "templates and
notification settings", 4.23). A hospital can change the wording; the standard stays here.

Rules for the wording: placeholders are written ``{{name}}`` and only the variables listed for
that message exist, so nobody can pull other data into a message by typing a placeholder. The
values never hold patient or incident details (spec 13.3), except in the messages to patients
about their own appointments (category ``patient``, HIMS-OPD-004; P0 part 06: day, time, doctor
and hospital, never the reason for the visit, the department or a diagnosis). Their subject may
hold only the hospital's name (``subject_variables``): a subject is seen in inbox lists and on a
phone's locked screen. Text is plain: HIMS does not run templates as code. ``required`` variables
cannot be removed, because the message is useless without them (for example the activation link).

The test message on the Messages page is not listed: it checks that delivery works and promises
to contain no personal data, so it is not editable.
"""

from dataclasses import dataclass


@dataclass(frozen=True)
class Variable:
    name: str
    description: str
    sample: str


@dataclass(frozen=True)
class MessageSpec:
    code: str
    name: str
    when: str
    category: str
    subject: str
    body: str
    variables: tuple[Variable, ...]
    required: frozenset[str] = frozenset()
    # The placeholders the subject may use (None: any of ``variables``).
    subject_variables: frozenset[str] | None = None


# Messages to patients (HIMS-OPD-004): the log keeps no readable copy and hides the address.
PATIENT = "patient"

HOSPITAL = Variable("hospital", "The hospital's name", "Sunrise Hospitals")
LINK = Variable("link", "The link to open", "https://hims.example/link")
PERSON = Variable("name", "The person's name", "Asha Verma")
PERIOD = Variable("period", "The dates", "12 Nov 2026 to 14 Nov 2026 (3 days)")
LEAVE_TYPE = Variable("leave_type", "The kind of leave", "annual leave")
COVER_PERIOD = Variable("period", "From and to", "from 12 Nov 2026 09:00 to 14 Nov 2026 17:00 IST")
COVER_REASON = Variable("reason", "Why cover is needed", "Annual leave")
COVER_ROLES = Variable("roles", "The access lent", "- Head of department (Cardiology)")
_OPEN_HIMS = "Open HIMS to see it (sign-in needed): {{link}}\n"


PATIENT_NAME = Variable("name", "The patient's first name", "Asha")
VISIT_WHEN = Variable("when", "The day and time", "Tue 16 Nov 2026, 10:30 IST")
VISIT_DOCTOR = Variable("doctor", "The doctor", "Ravi Kumar")
VISIT_PLACE = Variable(
    "place", "The branch and its address", "Sunrise Hospitals Koramangala, 12 Main Road, Bengaluru"
)
FRONT_DESK = Variable(
    "call", "How to reach the front desk (starts with call or contact)", "call +91 80 4000 1000"
)


def _appointment(code, name, when, subject, body, *variables):
    """A message to a patient about their own appointment (HIMS-OPD-004)."""
    return MessageSpec(
        code=code,
        name=name,
        when=when,
        category=PATIENT,
        subject=subject,
        body=body,
        variables=(PATIENT_NAME, VISIT_WHEN, *variables, FRONT_DESK, HOSPITAL),
        required=frozenset({"when"}),
        subject_variables=frozenset({"hospital"}),
    )


def _leave(code, name, when, subject, body, *variables, required=()):
    return MessageSpec(
        code=code,
        name=name,
        when=when,
        category="staff",
        subject=subject,
        body=f"{body}\n\n{_OPEN_HIMS}",
        variables=(*variables, HOSPITAL, LINK),
        required=frozenset(required),
    )


MESSAGES: tuple[MessageSpec, ...] = (
    MessageSpec(
        code="identity.invitation",
        name="Account invitation",
        when="Someone is given an account and must choose a password.",
        category="account",
        subject="Activate your {{hospital}} HIMS account",
        body=(
            "Hello {{name}},\n\n"
            "You have been invited to use the {{hospital}} hospital system (HIMS).\n"
            "Open this link to choose your password and activate your account:\n\n"
            "{{link}}\n\n"
            "The link can be used once and expires on {{expires}}.\n"
            "If you were not expecting this email, you can ignore it.\n"
        ),
        variables=(
            PERSON,
            HOSPITAL,
            Variable("link", "The activation link", "https://hims.example/activate"),
            Variable("expires", "When the link stops working", "16 Nov 2026, 10:00 IST"),
        ),
        required=frozenset({"link"}),
    ),
    MessageSpec(
        code="identity.password_reset",
        name="Password reset link",
        when="Someone asks to reset a forgotten password, or an administrator sends a reset link.",
        category="security",
        subject="Reset your {{hospital}} HIMS password",
        body=(
            "Hello {{name}},\n\n"
            "We received a request to reset the password of your {{hospital}} HIMS account.\n"
            "Open this link to choose a new password:\n\n"
            "{{link}}\n\n"
            "The link can be used once and expires in {{minutes}} minutes.\n"
            "If you did not ask for this, you can ignore this email; your password stays the "
            "same.\n"
        ),
        variables=(
            PERSON,
            HOSPITAL,
            Variable("link", "The reset link", "https://hims.example/reset-password"),
            Variable("minutes", "Minutes until the link stops working", "30"),
        ),
        required=frozenset({"link"}),
    ),
    MessageSpec(
        code="identity.password_changed",
        name="Password changed notice",
        when="A password has just been changed.",
        category="security",
        subject="Your {{hospital}} HIMS password was changed",
        body=(
            "Hello {{name}},\n\n"
            "The password of your {{hospital}} HIMS account was just changed, and all devices "
            "that were signed in have been signed out.\n\n"
            "If you did not do this, contact your hospital administrator immediately.\n"
        ),
        variables=(PERSON, HOSPITAL),
    ),
    MessageSpec(
        code="access.cover_starting",
        name="Cover: you are covering",
        when="Someone is arranged to cover for a colleague (sent to the person covering).",
        category="access",
        subject="HIMS: you are covering for {{colleague}}",
        body=(
            "You will work with {{colleague}}'s access {{period}}.\n\n"
            "Reason: {{reason}}\n\nAccess lent to you:\n{{roles}}\n\n"
            "Everything you do is recorded under your own name. The access ends by itself.\n"
        ),
        variables=(
            Variable("colleague", "The person being covered", "Asha Verma"),
            COVER_PERIOD,
            COVER_REASON,
            COVER_ROLES,
            HOSPITAL,
        ),
        required=frozenset({"colleague", "period"}),
    ),
    MessageSpec(
        code="access.cover_for_you",
        name="Cover: someone covers for you",
        when="Someone is arranged to cover for a colleague (sent to the person being covered).",
        category="access",
        subject="HIMS: {{colleague}} is covering for you",
        body=(
            "{{colleague}} will work with your access {{period}}.\n\n"
            "Reason: {{reason}}\n\nAccess lent:\n{{roles}}\n\n"
            "If you did not expect this, tell your hospital administrator.\n"
        ),
        variables=(
            Variable("colleague", "The person covering", "Ravi Kumar"),
            COVER_PERIOD,
            COVER_REASON,
            COVER_ROLES,
            HOSPITAL,
        ),
        required=frozenset({"colleague", "period"}),
    ),
    MessageSpec(
        code="access.cover_ended",
        name="Cover ended early",
        when="A cover arrangement is ended before its end date.",
        category="access",
        subject="HIMS: cover arrangement ended",
        body=("The cover by {{covering}} for {{covered}} ended early.\n\nReason: {{reason}}\n"),
        variables=(
            Variable("covering", "The person who was covering", "Ravi Kumar"),
            Variable("covered", "The person who was covered", "Asha Verma"),
            Variable("reason", "Why it ended", "Back early"),
            HOSPITAL,
        ),
    ),
    MessageSpec(
        code="access.support_requested",
        name="Supplier support: access asked for",
        when="The software supplier asks for support access (sent to the hospital's "
        "administrators, who approve or refuse it).",
        category="access",
        subject="{{hospital}}: the software supplier asks for support access",
        body=(
            "{{supplier}} asks for {{role}} access for {{hours}} hour(s).\n\n"
            "Reason: {{reason}}\n\n"
            "Approve or refuse it on the Support access page. Nothing is opened until you do.\n\n"
            + _OPEN_HIMS
        ),
        variables=(
            Variable("supplier", "The supplier's support account", "HIMS Support"),
            Variable("role", "The access asked for", "Organization administrator"),
            Variable("hours", "How long it would last", "2"),
            Variable("reason", "Why the supplier needs it", "Check the rota error you reported"),
            HOSPITAL,
            LINK,
        ),
        required=frozenset({"supplier", "role", "link"}),
    ),
    MessageSpec(
        code="access.support_decided",
        name="Supplier support: decision",
        when="The hospital approves or refuses the supplier's request (sent to the supplier).",
        category="access",
        subject="{{hospital}}: your support access request was {{decision}}",
        body=(
            "Your request for {{role}} access was {{decision}} by {{decided_by}}.\n\n{{details}}\n"
        ),
        variables=(
            Variable("role", "The access asked for", "Organization administrator"),
            Variable("decision", "approved or refused", "approved"),
            Variable("decided_by", "Who decided", "Asha Verma"),
            Variable(
                "details", "Until when, or the reason", "It lasts until 12 Nov 2026 16:00 IST."
            ),
            HOSPITAL,
        ),
        required=frozenset({"decision"}),
    ),
    MessageSpec(
        code="access.support_emergency_opened",
        name="Supplier support: emergency access opened",
        when="The supplier opens emergency support access without asking first. Sent only when "
        "the deployment setting HIMS_SUPPORT_EMERGENCY_NOTICE is on (off by default).",
        category="access",
        subject="{{hospital}}: the software supplier opened emergency support access",
        body=(
            "{{supplier}} opened {{role}} access in an emergency, until {{until}}.\n\n"
            "Reason: {{reason}}\n\n"
            "Everything the supplier does is recorded in the audit log. You can end the access "
            "early on the Support access page.\n"
        ),
        variables=(
            Variable("supplier", "The supplier's support account", "HIMS Support"),
            Variable("role", "The access opened", "Organization administrator"),
            Variable("until", "When it ends by itself", "12 Nov 2026 16:00 IST"),
            Variable("reason", "Why", "Sign-in outage for all staff"),
            HOSPITAL,
        ),
        required=frozenset({"supplier", "role"}),
    ),
    MessageSpec(
        code="patients.emergency_access_opened",
        name="Emergency access to a patient record",
        when="Someone opens a restricted patient record with emergency access (sent to medical "
        "records, who review it; HIMS-PAT-006). No patient details and no reason are included.",
        category="access",
        subject="{{hospital}}: emergency access to a patient record",
        body=(
            "{{name}} opened a restricted patient record with emergency access at {{opened}}. "
            "It lasts until {{until}}.\n\n"
            "Review it in HIMS under Patients → Emergency access once it has ended.\n\n"
            + _OPEN_HIMS
        ),
        variables=(
            Variable("name", "Who opened it", "Asha Verma"),
            Variable("opened", "When", "12 Nov 2026 10:00 IST"),
            Variable("until", "When it ends by itself", "12 Nov 2026 14:00 IST"),
            HOSPITAL,
            LINK,
        ),
        required=frozenset({"name", "link"}),
    ),
    MessageSpec(
        code="access.review_overdue",
        name="Access review overdue",
        when="The access review in progress is past its finish date.",
        category="access",
        subject="{{hospital}}: the access review is overdue",
        body=(
            "The access review “{{title}}” was due to finish on {{due}}. "
            "{{pending}} item(s) still need a decision.\n\n"
            "Open HIMS → Access reviews to finish it.\n"
        ),
        variables=(
            Variable("title", "The review's title", "Quarterly review"),
            Variable("due", "The finish date", "12 Nov 2026"),
            Variable("pending", "How many items are left", "4"),
            HOSPITAL,
        ),
    ),
    MessageSpec(
        code="access.review_due",
        name="Access review due",
        when="It is time for the next periodic access review.",
        category="access",
        subject="{{hospital}}: a periodic access review is due",
        body=(
            "It is time to check who has access to HIMS and remove access people no longer "
            "need (due {{due}}; reviews are due every {{interval}} days).\n\n"
            "Open HIMS → Access reviews → Start a review.\n"
        ),
        variables=(
            Variable("due", "The date it is due", "12 Nov 2026"),
            Variable("interval", "Days between reviews", "90"),
            HOSPITAL,
        ),
    ),
    MessageSpec(
        code="audit.integrity_alert",
        name="Audit log integrity alert",
        when="The audit log check finds records changed or removed.",
        category="audit",
        subject="HIMS: audit log integrity check found problems",
        body=(
            "The audit log integrity check found {{count}} problem(s) on {{when}} UTC.\n\n"
            "This can mean that someone changed or removed audit records directly in the "
            "database.\nTreat it as a possible security incident: do not change anything, and "
            "follow the\nincident procedure.\n\n"
            "See the details (sign-in needed): {{link}}\n"
        ),
        variables=(
            Variable("count", "How many problems", "2"),
            Variable("when", "When the check finished", "2026-11-09 10:00"),
            Variable("link", "The check's page", "https://hims.example/audit/integrity/1"),
            HOSPITAL,
        ),
        required=frozenset({"link"}),
    ),
    MessageSpec(
        code="compliance.incident_reported",
        name="Security incident reported",
        when="A security incident is reported. The details stay behind the sign-in.",
        category="compliance",
        subject="HIMS: security incident reported",
        body=(
            "A security incident was reported ({{severity}} severity).\n\n"
            "{{deadlines}}\n\n"
            "See it here (sign-in needed): {{link}}\n"
        ),
        variables=(
            Variable("severity", "How serious it is", "High"),
            Variable("deadlines", "The legal deadlines, if any", "Deadlines:\n- 12 Nov 2026 10:00"),
            Variable("link", "The incident's page", "https://hims.example/compliance"),
            HOSPITAL,
        ),
        required=frozenset({"link"}),
    ),
    MessageSpec(
        code="compliance.incident_deadline",
        name="Incident deadline reminder",
        when="An incident's legal deadline is close or has passed.",
        category="compliance",
        subject="HIMS: {{what}} {{state}}",
        body=(
            "{{what}} {{state}} (deadline {{deadline}}).\n\n"
            "See the incident (sign-in needed): {{link}}\n"
        ),
        variables=(
            Variable("what", "What is due", "India: tell the Data Protection Board"),
            Variable("state", "How close it is", "is due within 24 hours"),
            Variable("deadline", "The deadline", "12 Nov 2026 10:00 IST"),
            Variable("link", "The incident's page", "https://hims.example/compliance"),
            HOSPITAL,
        ),
        required=frozenset({"link"}),
    ),
    _leave(
        "rosters.leave_requested",
        "Leave to decide",
        "Someone asks for leave (sent to whoever can approve it).",
        "Leave to decide: {{person}}, {{period}}",
        "{{person}} ({{department}}) has leave waiting for your decision:\n"
        "{{leave_type}}, {{period}}.\nGo to Leave in HIMS to approve or refuse it.",
        Variable("person", "Who asked", "Asha Verma"),
        Variable("department", "Their department", "Cardiology"),
        LEAVE_TYPE,
        PERIOD,
    ),
    _leave(
        "rosters.leave_approved",
        "Leave approved",
        "Leave is approved.",
        "Leave approved: {{period}}",
        "Your {{leave_type}} for {{period}} was approved.\n{{note}}",
        LEAVE_TYPE,
        PERIOD,
        Variable("note", "The approver's note, if any", "Note: Enjoy your break"),
    ),
    _leave(
        "rosters.leave_rejected",
        "Leave refused",
        "Leave is refused.",
        "Leave refused: {{period}}",
        "Your {{leave_type}} for {{period}} was refused.\nReason: {{reason}}",
        LEAVE_TYPE,
        PERIOD,
        Variable("reason", "Why it was refused", "Too few staff that week"),
        required=("reason",),
    ),
    _leave(
        "rosters.leave_withdrawn",
        "Leave withdrawn",
        "Someone withdraws their own leave (sent to whoever can approve it).",
        "Leave cancelled: {{person}}, {{period}}",
        "{{person}} withdrew their leave for {{period}}.",
        Variable("person", "Who withdrew it", "Asha Verma"),
        PERIOD,
    ),
    _leave(
        "rosters.leave_cancelled",
        "Leave cancelled",
        "Approved leave is cancelled by someone else (sent to the person).",
        "Leave cancelled: {{person}}, {{period}}",
        "Your {{leave_type}} for {{period}} was cancelled.\nReason: {{reason}}",
        Variable("person", "Whose leave it was", "Asha Verma"),
        LEAVE_TYPE,
        PERIOD,
        Variable("reason", "Why it was cancelled", "Emergency cover needed"),
        required=("reason",),
    ),
    MessageSpec(
        code="security.upload_blocked",
        name="Virus blocked",
        when="A file with a virus is refused at upload, or found by a later scan.",
        category="security",
        subject="HIMS: a file with a virus was blocked",
        body=(
            "A file {{where}} contained {{threat}}, on {{when}}. It cannot be opened from HIMS.\n\n"
            "Who uploaded it and when is in the audit log (sign-in needed): {{link}}\n\n"
            "Tell your IT team: the computer it came from may need checking.\n"
        ),
        variables=(
            Variable("where", "Where it was", "uploaded as a staff document"),
            Variable("threat", "What the scanner found", "Win.Test.EICAR_HDB-1"),
            Variable("when", "When", "10 Nov 2026 10:00 IST"),
            Variable("link", "The audit log", "https://hims.example/audit"),
            HOSPITAL,
        ),
        required=frozenset({"link"}),
    ),
    MessageSpec(
        code="rosters.staffing_gaps",
        name="Staffing gaps coming up",
        when="Shifts in the next 7 days have fewer people than the hospital's minimum.",
        category="staff",
        subject="{{department}}: {{count}} shift(s) below the minimum in the next 7 days",
        body=(
            "These shifts in {{department}} have fewer people than the hospital's minimum:\n\n"
            "{{gaps}}\n\n"
            "Open the Rota page to plan more people (sign-in needed): {{link}}\n"
        ),
        variables=(
            Variable("department", "The department", "Cardiology"),
            Variable("count", "How many gaps", "1"),
            Variable("gaps", "The list of gaps", "- Mon 16 Nov, Night: 1 of 2 nurse planned"),
            Variable("link", "The Rota page", "https://hims.example/rota"),
            HOSPITAL,
        ),
        required=frozenset({"gaps"}),
    ),
    MessageSpec(
        code="staff.licence_expiry_hr",
        name="Licences expiring (for HR)",
        when="Staff licences are expiring or have expired (daily summary to HR).",
        category="staff",
        subject="{{hospital}}: {{count}} licence(s) expiring or expired",
        body=(
            "These staff licences need attention (renewal or a new copy):\n\n"
            "{{licences}}\n\n"
            "See the Licence expiry page in HIMS for the full list.\n"
        ),
        variables=(
            Variable("count", "How many", "1"),
            Variable(
                "licences",
                "The list of licences",
                "- Asha Verma (E100): Medical licence MCI-1, MCI - expires on 12 Dec 2026",
            ),
            HOSPITAL,
        ),
        required=frozenset({"licences"}),
    ),
    MessageSpec(
        code="staff.licence_expiry_person",
        name="Your licence is expiring",
        when="A person's own licence is expiring or has expired.",
        category="staff",
        subject="{{hospital}}: your licence {{headline}}",
        body=(
            "Hello {{name}},\n\n"
            "Your {{licence}} ({{authority}}) {{state}} {{date}}.\n"
            "Please renew it and give a copy of the new licence to HR.\n"
        ),
        variables=(
            Variable("name", "The person's first name", "Asha"),
            Variable("licence", "The licence and its number", "Medical licence MCI-1"),
            Variable("authority", "Who issued it", "Medical Council"),
            Variable("state", '"expired on" or "expires on"', "expires on"),
            Variable("date", "The expiry date", "12 Dec 2026"),
            Variable("headline", '"has expired" or "expires soon"', "expires soon"),
            HOSPITAL,
        ),
        required=frozenset({"licence", "date"}),
    ),
    _appointment(
        "scheduling.appointment_booked",
        "Appointment booked",
        "An OPD appointment is booked, if the patient agreed to email (not for walk-ins).",
        "Your appointment at {{hospital}}",
        "Hello {{name}},\n\n"
        "Your appointment is booked:\n\n"
        "When: {{when}}\nDoctor: {{doctor}}\nWhere: {{place}}\n\n"
        "Please come 15 minutes early and give your name at the front desk. To change or cancel "
        "it, {{call}}.\n",
        VISIT_DOCTOR,
        VISIT_PLACE,
    ),
    _appointment(
        "scheduling.appointment_moved",
        "Appointment moved",
        "An OPD appointment is moved to another time, if the patient agreed to email.",
        "Your appointment at {{hospital}} has a new time",
        "Hello {{name}},\n\n"
        "Your appointment on {{old_when}} has moved. The new time is:\n\n"
        "When: {{when}}\nDoctor: {{doctor}}\nWhere: {{place}}\n\n"
        "If this time does not suit you, {{call}}.\n",
        Variable("old_when", "The earlier day and time", "Mon 15 Nov 2026, 09:00 IST"),
        VISIT_DOCTOR,
        VISIT_PLACE,
    ),
    _appointment(
        "scheduling.appointment_cancelled",
        "Appointment cancelled",
        "An OPD appointment is cancelled, if the patient agreed to email (not when it was moved, "
        "or when the patient left the queue).",
        "Your appointment at {{hospital}} is cancelled",
        "Hello {{name}},\n\n"
        "Your appointment on {{when}} with {{doctor}} is cancelled.\n\n"
        "To book another one, {{call}}.\n",
        VISIT_DOCTOR,
    ),
    _appointment(
        "scheduling.appointment_reminder",
        "Appointment reminder",
        "The day before an OPD appointment, from 10:00 on the hospital's clock, if the patient "
        "agreed to email (not when it was booked that day, nor when the doctor cannot come).",
        "Reminder: your appointment at {{hospital}} tomorrow",
        "Hello {{name}},\n\n"
        "This is a reminder of your appointment tomorrow:\n\n"
        "When: {{when}}\nDoctor: {{doctor}}\nWhere: {{place}}\n\n"
        "Please come 15 minutes early. If you cannot come, {{call}}, so that someone else can "
        "have the time.\n",
        VISIT_DOCTOR,
        VISIT_PLACE,
    ),
    _appointment(
        "scheduling.appointment_to_move",
        "Appointment needs a new time",
        "The front desk tells a patient on the To move list that the doctor cannot see them at "
        "the booked time, if the patient agreed to email.",
        "Your appointment at {{hospital}} needs a new time",
        "Hello {{name}},\n\n"
        "We are sorry: {{doctor}} cannot see patients at the time of your appointment on "
        "{{when}}.\n\n"
        "The hospital will contact you to choose a new time, or you can {{call}}.\n",
        VISIT_DOCTOR,
    ),
)

BY_KEY: dict[str, MessageSpec] = {spec.code: spec for spec in MESSAGES}
