import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import { MemoryRouter, Route, Routes } from "react-router-dom";

import type { CurrentUser, PatientDetail, PatientListItem } from "../../api/types";
import { currentUserKey } from "../auth/api";
import { PatientDetailPage } from "./PatientDetailPage";
import { PatientsPage } from "./PatientsPage";
import { RegisterPatientPage } from "./RegisterPatientPage";

// Invented people and numbers only.
const ROW: PatientListItem = {
  id: "p1",
  mrn: "MRN-00000001",
  name: "Asha Verma",
  sex: "female",
  age: "34 y",
  birth_date_estimated: true,
  phone_last4: "…3210",
  is_unknown: false,
  is_restricted: false,
  hidden: false,
  status: "active",
  registered_facility: "f1",
  registered_facility_name: "Facility A",
  created_at: "2026-11-12T05:00:00Z",
  matched_on: null,
  last_visit: { day: "2026-11-20", department_name: "Cardiology" }, // HIMS-CLIN-001
};

const DETAIL: PatientDetail = {
  id: "p1",
  mrn: "MRN-00000001",
  status: "active",
  merged_into: null,
  merged_into_mrn: null,
  name: "Asha Verma",
  title: "",
  given_name: "Asha",
  middle_name: "",
  family_name: "Verma",
  preferred_name: "",
  date_of_birth: "2015-07-01",
  birth_date_estimated: true,
  age: "11 y",
  sex: "female",
  gender_identity: "",
  pronouns: "",
  preferred_language: "hi",
  marital_status: "" as PatientDetail["marital_status"], // not given (blank)
  occupation: "",
  blood_group_reported: "B+",
  has_no_phone: false,
  is_unknown: false,
  identification_note: "",
  is_restricted: false,
  restriction: "" as PatientDetail["restriction"], // not restricted (blank)
  restriction_label: "",
  emergency_access: null,
  registered_facility: "f1",
  registered_facility_name: "Facility A",
  registered_by_name: "Front Desk",
  needs_guardian: true,
  allergy_status: "not_asked",
  alerts: [
    { code: "needs_guardian", severity: "warning", message: "Under 18 with no parent or guardian recorded. Add one under People." },
    { code: "no_privacy_notice", severity: "info", message: "The privacy notice is not recorded as given. Record it under Consent." },
  ],
  contacts: [
    {
      id: "c1",
      kind: "mobile",
      kind_label: "Mobile",
      phone: "+919876543210",
      email: "",
      address_line1: "",
      address_line2: "",
      city: "",
      district: "",
      state: "",
      postal_code: "",
      country: "",
      is_primary: true,
      is_active: true,
      version: 1,
      created_at: "2026-11-12T05:00:00Z",
    },
  ],
  relationships: [],
  identifiers: [
    {
      id: "i1",
      kind: "aadhaar",
      kind_label: "Aadhaar number",
      value_display: "XXXX XXXX 1234",
      issuer: "",
      verification: "unverified",
      verification_label: "Not verified",
      valid_until: null,
      is_active: true,
      ended_at: null,
      ended_by_name: null,
      end_reason: "",
      version: 1,
      created_at: "2026-11-12T05:00:00Z",
    },
  ],
  consents: [
    {
      id: "k2",
      kind: "sms",
      kind_label: "Messages by SMS",
      status: "withdrawn",
      status_label: "Withdrawn",
      method: "verbal",
      method_label: "Told the front desk",
      note: "",
      recorded_by_name: "Front Desk",
      created_at: "2026-11-12T06:00:00Z",
    },
    {
      id: "k1",
      kind: "sms",
      kind_label: "Messages by SMS",
      status: "given",
      status_label: "Given",
      method: "verbal",
      method_label: "Told the front desk",
      note: "",
      recorded_by_name: "Front Desk",
      created_at: "2026-11-12T05:00:00Z",
    },
  ],
  aliases: [],
  version: 1,
  created_at: "2026-11-12T05:00:00Z",
  updated_at: "2026-11-12T05:00:00Z",
};

const HISTORY = [
  {
    id: "e2",
    occurred_at: "2026-11-13T06:00:00Z",
    action: "patient.updated",
    action_label: "Patient details corrected",
    actor_name: "Records Officer",
    facility_name: "Facility A",
    outcome: "success",
    changed: ["family name"],
    reason: "",
  },
  {
    id: "e1",
    occurred_at: "2026-11-12T05:00:00Z",
    action: "patient.registered",
    action_label: "Patient registered (MRN issued)",
    actor_name: "Front Desk",
    facility_name: "Facility A",
    outcome: "success",
    changed: [],
    reason: "",
  },
];

const openTab = async (name: string) => fireEvent.click(await screen.findByRole("tab", { name }));

function json(body: unknown, status = 200) {
  return new Response(JSON.stringify(body), { status, headers: { "Content-Type": "application/json" } });
}

type Grant = CurrentUser["grants"][number];
const grant = (permission: string, facility_id: string | null = null): Grant => ({ permission, facility_id, department_id: null });
const DESK = [grant("patients.search"), grant("patients.view"), grant("patients.register", "f1"), grant("facilities.view")];
const ADMIN = [grant("patients.search"), grant("patients.view"), grant("facilities.view")];
const RECORDS = [...DESK, grant("patients.history")];
const DOCTOR = [grant("patients.search"), grant("patients.view"), grant("clinical.emergency_access")];
const RESTRICTED_RECORD = {
  title: "Restricted record",
  status: 403,
  code: "RESTRICTED_RECORD",
  detail: "This is a restricted record.",
};

function user(grants: Grant[]): CurrentUser {
  return {
    id: "u1",
    email: "desk@synthetic.test",
    display_name: "Synthetic Desk",
    staff_member_id: null,
    grants,
    organization: { display_name: "Synthetic Health", country: "IN" },
    mfa: { enabled: false, required: false, verified: true, recovery_codes_remaining: 0, passkeys: 0 },
  };
}

function renderAt(path: string, grants: Grant[], answer?: (url: string, init?: RequestInit) => Response | undefined) {
  const fetchMock = vi.spyOn(globalThis, "fetch").mockImplementation(async (input, init) => {
    const url = String(input);
    const custom = answer?.(url, init);
    if (custom) return custom;
    if (url.includes("/registration-options/")) {
      return json({
        country: "IN",
        identifier_kinds: [
          { kind: "aadhaar", label: "Aadhaar number", example: "1234 5678 9012", needs_issuer: false, one_per_person: true },
          { kind: "previous_mrn", label: "Previous hospital's MRN", example: "OLD-000123", needs_issuer: true, one_per_person: false },
        ],
      });
    }
    if (url.includes("/facilities/")) {
      return json({ count: 1, next: null, previous: null, results: [{ id: "f1", name: "Facility A" }] });
    }
    if (url.match(/\/patients\/p1\/$/)) return json(DETAIL);
    if (url.includes("/patients/p1/history/")) return json({ count: 2, next: null, previous: null, results: HISTORY });
    if (init?.method === "POST" && url.endsWith("/patients/")) return json(DETAIL, 201);
    if (init?.method === "POST") return json({}, 201);
    return json({ count: 1, next: null, previous: null, results: [ROW] });
  });
  const queryClient = new QueryClient({ defaultOptions: { queries: { retry: false } } });
  queryClient.setQueryData(currentUserKey, user(grants));
  render(
    <QueryClientProvider client={queryClient}>
      <MemoryRouter initialEntries={[path]}>
        <Routes>
          <Route path="/patients" element={<PatientsPage />} />
          <Route path="/patients/register" element={<RegisterPatientPage />} />
          <Route path="/patients/:id" element={<PatientDetailPage />} />
        </Routes>
      </MemoryRouter>
    </QueryClientProvider>,
  );
  return fetchMock;
}

const sentTo = (fetchMock: ReturnType<typeof renderAt>, ending: string) => {
  const call = fetchMock.mock.calls.find(([url, init]) => init?.method === "POST" && String(url).endsWith(ending));
  return call ? (JSON.parse(String(call[1]?.body)) as Record<string, unknown>) : undefined;
};

// The registration form is long (many fields to fill): over 5 s when the whole suite runs at once.
describe("Patients (HIMS-PAT-001)", { timeout: 20_000 }, () => {
  afterEach(() => vi.restoreAllMocks());

  it("lists the minimum, then searches by a name spelt another way with sex and age (HIMS-PAT-002)", async () => {
    const fetchMock = renderAt("/patients", DESK, (url) =>
      url.includes("search=") ? json({ count: 1, next: null, previous: null, results: [{ ...ROW, matched_on: "name" }] }) : undefined,
    );
    const table = await screen.findByRole("table", { name: "Patients" });
    const row = (await within(table).findByRole("link", { name: "MRN-00000001" })).closest("tr")!;
    expect(row).toHaveTextContent("Asha Verma");
    expect(row).toHaveTextContent("~34 y F");
    expect(row).toHaveTextContent("…3210");
    expect(row).toHaveTextContent("Cardiology"); // the last visit (HIMS-CLIN-001)
    expect(screen.getByRole("heading", { name: "Newest registrations" })).toBeInTheDocument();
    fireEvent.change(screen.getByRole("textbox", { name: "Search" }), { target: { value: " aasha  " } });
    fireEvent.mouseDown(screen.getByRole("combobox", { name: "Sex" }));
    fireEvent.click(await screen.findByRole("option", { name: "Female" }));
    fireEvent.change(screen.getByRole("spinbutton", { name: "Age (years)" }), { target: { value: "34" } });
    fireEvent.click(screen.getByRole("button", { name: "Search" }));
    await screen.findByRole("heading", { name: "Search results" });
    const url = String(fetchMock.mock.calls.map(([called]) => called).find((called) => String(called).includes("search=")));
    expect(url).toContain("search=aasha");
    expect(url).toContain("sex=female");
    expect(url).toContain("age=34");
    expect(url).not.toContain("page="); // at most 50, best first: no pages
    const found = (await within(table).findByRole("link", { name: "MRN-00000001" })).closest("tr")!;
    expect(found).toHaveTextContent("Name"); // found by
    expect(screen.getByRole("link", { name: "Register new patient" })).toBeInTheDocument();
  });

  it("asks for more detail when more than 50 match, and offers registration when nobody does", async () => {
    let answer = { count: 75, next: null, previous: null, results: [ROW] };
    renderAt("/patients", DESK, (url) => (url.includes("search=") ? json(answer) : undefined));
    await screen.findByRole("link", { name: "MRN-00000001" });
    fireEvent.change(screen.getByRole("textbox", { name: "Search" }), { target: { value: "verma" } });
    fireEvent.click(screen.getByRole("button", { name: "Search" }));
    expect(await screen.findByText(/75 patients match; the best 1 are shown/)).toBeInTheDocument();
    // Counted up to 1,000 only (HIMS-DATA-003): 1,001 means more.
    answer = { count: 1001, next: null, previous: null, results: [ROW] };
    fireEvent.change(screen.getByRole("textbox", { name: "Search" }), { target: { value: "kumar" } });
    fireEvent.click(screen.getByRole("button", { name: "Search" }));
    expect(await screen.findByText(/More than 1,000 patients match; the best 1 are shown/)).toBeInTheDocument();
    answer = { count: 0, next: null, previous: null, results: [] };
    fireEvent.change(screen.getByRole("textbox", { name: "Search" }), { target: { value: "zebedee" } });
    fireEvent.click(screen.getByRole("button", { name: "Search" }));
    expect(await screen.findByText(/No patient found/)).toBeInTheDocument();
    expect(screen.getAllByRole("link", { name: "Register new patient" })).toHaveLength(2);
    fireEvent.click(screen.getByRole("button", { name: "Clear" }));
    expect(await screen.findByRole("heading", { name: "Newest registrations" })).toBeInTheDocument();
  });

  it("does not offer registration without the permission", async () => {
    renderAt("/patients", ADMIN);
    await screen.findByRole("link", { name: "MRN-00000001" });
    expect(screen.queryByRole("link", { name: "Register new patient" })).not.toBeInTheDocument();
  });

  it("registers with an age, a mobile and an ID number, then opens the record", async () => {
    const fetchMock = renderAt("/patients/register", DESK);
    await screen.findByRole("heading", { name: "Register new patient" });
    fireEvent.change(screen.getByLabelText(/Given name/), { target: { value: "Asha" } });
    fireEvent.change(screen.getByLabelText("Family name"), { target: { value: "Verma" } });
    fireEvent.click(screen.getByLabelText("Age in years"));
    fireEvent.change(screen.getByLabelText(/Age \(years\)/), { target: { value: "34" } });
    fireEvent.mouseDown(screen.getByLabelText(/^Sex/));
    fireEvent.click(await screen.findByRole("option", { name: "Female" }));
    fireEvent.change(screen.getByLabelText(/^Mobile/), { target: { value: "98765 43210" } });
    fireEvent.click(screen.getByRole("button", { name: "Add an ID number" }));
    fireEvent.change(screen.getByLabelText("Number"), { target: { value: "2999 9000 0119" } });
    fireEvent.click(screen.getByRole("button", { name: "Register" }));
    await screen.findByRole("heading", { name: "Asha Verma" }); // the record opens
    const body = sentTo(fetchMock, "/patients/")!;
    expect(body).toMatchObject({
      facility: "f1",
      given_name: "Asha",
      family_name: "Verma",
      age_years: 34,
      date_of_birth: null,
      sex: "female",
      mobile: "98765 43210",
      privacy_notice: "given",
      identifiers: [{ kind: "aadhaar", value: "2999 9000 0119", issuer: "" }],
    });
  });

  it("shows the server's message next to the field and asks why a child has no guardian", async () => {
    renderAt("/patients/register", DESK, (url, init) =>
      init?.method === "POST" && url.endsWith("/patients/")
        ? json(
            {
              title: "Validation failed",
              status: 400,
              code: "VALIDATION_ERROR",
              errors: [{ field: "mobile", message: "An Indian mobile number starts with 6, 7, 8 or 9.", code: "invalid" }],
            },
            400,
          )
        : undefined,
    );
    await screen.findByRole("heading", { name: "Register new patient" });
    fireEvent.click(screen.getByLabelText("Age in years"));
    fireEvent.change(screen.getByLabelText(/Age \(years\)/), { target: { value: "9" } });
    expect(screen.getByLabelText(/why/)).toBeInTheDocument(); // under 18 without a guardian
    fireEvent.click(screen.getByRole("button", { name: "Add a person" }));
    expect(screen.queryByLabelText(/why/)).not.toBeInTheDocument(); // a mother is added
    fireEvent.click(screen.getByRole("button", { name: "Register" }));
    expect(await screen.findByText("An Indian mobile number starts with 6, 7, 8 or 9.")).toBeInTheDocument();
  });

  it("shows the record: masked number, consent history, guardian warning", async () => {
    renderAt("/patients/p1", DESK);
    await screen.findByRole("heading", { name: "Asha Verma" });
    await openTab("Demographics");
    expect(screen.getByText("XXXX XXXX 1234")).toBeInTheDocument();
    expect(screen.getByText(/no parent or guardian recorded/)).toBeInTheDocument();
    const consent = screen.getByRole("table", { name: "Consent" });
    const rows = within(consent).getAllByRole("row").slice(1);
    expect(rows[0]).toHaveTextContent("Withdrawn");
    expect(rows[1]).toHaveTextContent("Given (earlier)");
    expect(screen.getByText(/privacy notice is not recorded/)).toBeInTheDocument();
  });

  // HIMS-PAT-005: the chart header on every tab, the overview, and the history for medical records.
  it("opens on the overview under the chart header, with the alerts", async () => {
    renderAt("/patients/p1", DESK);
    const header = await screen.findByRole("region", { name: "Patient header" });
    expect(within(header).getByRole("heading", { name: "Asha Verma" })).toBeInTheDocument();
    expect(header).toHaveTextContent("MRN-00000001");
    expect(header).toHaveTextContent("~11 y · Female");
    expect(header).toHaveTextContent("Allergies not asked yet");
    expect(screen.getByRole("tab", { name: "Overview" })).toHaveAttribute("aria-selected", "true");
    expect(screen.getByText(/no parent or guardian recorded/)).toBeInTheDocument();
    const summary = screen.getByRole("region", { name: "Clinical summary" });
    expect(summary).toHaveTextContent("Allergies not asked yet");
    expect(summary).toHaveTextContent("Last vitals");
    expect(screen.getByRole("region", { name: "Contact" })).toHaveTextContent("+919876543210");
    expect(screen.getByRole("region", { name: "ID numbers" })).toHaveTextContent("XXXX XXXX 1234");
    expect(screen.getByRole("region", { name: "Consent in force" })).toHaveTextContent("Withdrawn");
    expect(screen.getByRole("region", { name: "Record" })).toHaveTextContent("by Front Desk");
    await openTab("Demographics");
    expect(screen.getByRole("region", { name: "Patient header" })).toBeInTheDocument(); // on every tab
    // Without patients.history: no History tab, and the history is never asked for.
    expect(screen.queryByRole("tab", { name: "History" })).not.toBeInTheDocument();
  });

  it("shows medical records who opened and changed the record, field names only", async () => {
    const fetchMock = renderAt("/patients/p1?tab=history", RECORDS);
    const table = await screen.findByRole("table", { name: "Record history" });
    await within(table).findByText("Records Officer");
    const rows = within(table).getAllByRole("row");
    expect(rows[1]).toHaveTextContent("Records Officer");
    expect(rows[1]).toHaveTextContent("Patient details corrected");
    expect(rows[1]).toHaveTextContent("family name");
    expect(rows[2]).toHaveTextContent("Patient registered (MRN issued)");
    expect(fetchMock.mock.calls.some(([url]) => String(url).includes("/patients/p1/history/"))).toBe(true);
  });

  it("falls back to the overview when history is asked for without the permission", async () => {
    const fetchMock = renderAt("/patients/p1?tab=history", DESK);
    expect(await screen.findByRole("region", { name: "Clinical summary" })).toBeInTheDocument();
    expect(fetchMock.mock.calls.some(([url]) => String(url).includes("/history/"))).toBe(false);
  });

  it("ends an ID number with a reason", async () => {
    const fetchMock = renderAt("/patients/p1", DESK);
    await screen.findByRole("heading", { name: "Asha Verma" });
    await openTab("Demographics");
    const ids = screen.getByRole("table", { name: "ID numbers" });
    fireEvent.click(within(ids).getByRole("button", { name: "End" }));
    const dialog = await screen.findByRole("dialog");
    expect(within(dialog).getByRole("button", { name: "End" })).toBeDisabled();
    fireEvent.change(within(dialog).getByLabelText(/Reason/), { target: { value: "Typing mistake" } });
    fireEvent.click(within(dialog).getByRole("button", { name: "End" }));
    await waitFor(() => expect(sentTo(fetchMock, "/identifiers/i1/end/")).toEqual({ version: 1, reason: "Typing mistake" }));
  });

  it("looks, without change buttons, for people who may not register", async () => {
    renderAt("/patients/p1", ADMIN);
    await screen.findByRole("heading", { name: "Asha Verma" });
    await openTab("Demographics");
    expect(screen.queryByRole("button", { name: "Correct details" })).not.toBeInTheDocument();
    expect(screen.queryByRole("button", { name: "End" })).not.toBeInTheDocument();
  });
});

// HIMS-PAT-006: restricted (VIP, staff) records and emergency access.
describe("Visits (HIMS-CLIN-001)", { timeout: 20_000 }, () => {
  afterEach(() => vi.restoreAllMocks());
  const visit = (id: string, number: string, extra: Record<string, unknown> = {}) => ({
    id,
    number,
    kind: "outpatient",
    kind_label: "Outpatient",
    status: "finished",
    status_label: "Finished",
    patient_id: "p1",
    patient_name: "Asha Verma",
    patient_mrn: "MRN-00000001",
    facility_id: "f1",
    facility_name: "Facility A",
    department_id: "d1",
    department_name: "Cardiology",
    attending_id: "s1",
    attending_name: "Ravi Kumar",
    appointment_id: null,
    token_number: 3,
    chief_complaint: "Chest pain on walking",
    day: "2026-11-20",
    time: "09:10",
    arrived_at: "2026-11-20T03:40:00Z",
    started_at: "2026-11-20T03:50:00Z",
    finished_at: "2026-11-20T04:00:00Z",
    cancelled_at: null,
    cancel_reason: "",
    error_reason: "",
    error_at: null,
    error_by_name: null,
    version: 3,
    ...extra,
  });
  const VISITS = [
    visit("v2", "ENC-2026-0000002"),
    visit("v1", "ENC-2026-0000001", { status: "entered_in_error", status_label: "Entered in error", error_reason: "Wrong patient" }),
  ];
  const answer = (url: string, init?: RequestInit) =>
    url.includes("/encounters/") && (init?.method ?? "GET") === "GET" ? json(VISITS) : undefined;

  it("lists the visits newest first; one entered in error is struck through with its reason", async () => {
    renderAt("/patients/p1?tab=visits", [...DESK, grant("encounters.view")], answer);
    const table = await screen.findByRole("table", { name: "Visits" });
    const rows = within(table).getAllByRole("row").slice(1);
    expect(rows[0]).toHaveTextContent("ENC-2026-0000002");
    expect(rows[0]).toHaveTextContent("Cardiology");
    expect(rows[0]).toHaveTextContent("Ravi Kumar");
    expect(rows[1]).toHaveTextContent("Entered in error (Wrong patient)");
    expect(screen.queryByRole("button", { name: /^Entered in error/ })).not.toBeInTheDocument();
  });

  it("medical records mark a visit entered in error with a reason", async () => {
    const fetchMock = renderAt("/patients/p1?tab=visits", [...RECORDS, grant("encounters.view"), grant("patients.records_correct")], answer);
    fireEvent.click(await screen.findByRole("button", { name: "Entered in error: ENC-2026-0000002" }));
    const dialog = await screen.findByRole("dialog");
    fireEvent.change(within(dialog).getByLabelText(/Why/), { target: { value: "Wrong patient" } });
    fireEvent.click(within(dialog).getByRole("button", { name: "Mark entered in error" }));
    await vi.waitFor(() =>
      expect(sentTo(fetchMock, "/encounters/v2/entered-in-error/")).toEqual({ version: 3, reason: "Wrong patient" }),
    );
  });

  it("has no Visits tab without the permission", async () => {
    renderAt("/patients/p1?tab=visits", DESK);
    expect(await screen.findByRole("tab", { name: "Overview", selected: true })).toBeInTheDocument();
    expect(screen.queryByRole("tab", { name: "Visits" })).not.toBeInTheDocument();
  });
});

describe("Restricted records (HIMS-PAT-006)", { timeout: 20_000 }, () => {
  afterEach(() => vi.restoreAllMocks());

  it("shows an exact-MRN restricted row with nothing about the patient", async () => {
    const hiddenRow = { ...ROW, name: "", age: "", phone_last4: "", sex: "unknown" as const, is_restricted: true, hidden: true };
    renderAt("/patients", DESK, (url) =>
      url.includes("search=") ? json({ count: 1, next: null, previous: null, results: [{ ...hiddenRow, matched_on: "mrn" }] }) : undefined,
    );
    await screen.findByRole("link", { name: "MRN-00000001" });
    fireEvent.change(screen.getByRole("textbox", { name: "Search" }), { target: { value: "MRN-00000001" } });
    fireEvent.click(screen.getByRole("button", { name: "Search" }));
    await screen.findByRole("heading", { name: "Search results" });
    const row = (await screen.findByText("Restricted record")).closest("tr")!;
    expect(row).toHaveTextContent("MRN-00000001");
    expect(row).not.toHaveTextContent("Asha");
  });

  it("offers emergency access with a reason, then shows the record with a banner", async () => {
    let opened = false;
    const fetchMock = renderAt("/patients/p1", DOCTOR, (url, init) => {
      if (init?.method === "POST" && url.endsWith("/patients/p1/emergency-access/")) {
        opened = true;
        return json({ id: "a1", reason: "Unconscious in the emergency room", created_at: "2026-11-14T05:00:00Z", expires_at: "2026-11-14T09:00:00Z" }, 201);
      }
      if (url.match(/\/patients\/p1\/$/)) {
        return opened
          ? json({ ...DETAIL, is_restricted: true, restriction: "vip", emergency_access: { id: "a1", reason: "x", created_at: "2026-11-14T05:00:00Z", expires_at: "2026-11-14T09:00:00Z" } })
          : json(RESTRICTED_RECORD, 403);
      }
      return undefined;
    });
    const gate = await screen.findByRole("region", { name: "Restricted record" });
    const submit = within(gate).getByRole("button", { name: "Open with emergency access" });
    fireEvent.change(within(gate).getByLabelText(/Reason for emergency access/), { target: { value: "too short" } });
    expect(submit).toBeDisabled(); // at least 10 characters
    fireEvent.change(within(gate).getByLabelText(/Reason for emergency access/), {
      target: { value: "Unconscious in the emergency room" },
    });
    fireEvent.click(submit);
    expect(await screen.findByText(/with emergency access until/)).toBeInTheDocument();
    expect(screen.getByRole("region", { name: "Patient header" })).toHaveTextContent("Restricted record");
    expect(sentTo(fetchMock, "/emergency-access/")).toEqual({ reason: "Unconscious in the emergency room" });
    expect(screen.getByRole("button", { name: "End emergency access" })).toBeInTheDocument();
  });

  it("tells the front desk to ask medical records (no emergency access for them)", async () => {
    renderAt("/patients/p1", DESK, (url) => (url.match(/\/patients\/p1\/$/) ? json(RESTRICTED_RECORD, 403) : undefined));
    const gate = await screen.findByRole("region", { name: "Restricted record" });
    expect(gate).toHaveTextContent(/ask medical records/);
    expect(within(gate).queryByRole("button")).not.toBeInTheDocument();
  });

  it("lets medical records restrict a record with a reason", async () => {
    const fetchMock = renderAt("/patients/p1", [...RECORDS, grant("patients.restricted")]);
    await screen.findByRole("heading", { name: "Asha Verma" });
    fireEvent.click(screen.getByRole("button", { name: "Restrict record" }));
    const dialog = await screen.findByRole("dialog");
    expect(within(dialog).getByRole("button", { name: "Restrict record" })).toBeDisabled();
    fireEvent.change(within(dialog).getByLabelText(/^Reason/), { target: { value: "A nurse of this hospital" } });
    fireEvent.click(within(dialog).getByRole("button", { name: "Restrict record" }));
    await waitFor(() =>
      expect(sentTo(fetchMock, "/restriction/")).toEqual({
        restricted: true,
        restriction: "staff",
        reason: "A nurse of this hospital",
        version: 1,
      }),
    );
  });

  it("does not offer restricting without the permission", async () => {
    renderAt("/patients/p1", RECORDS);
    await screen.findByRole("heading", { name: "Asha Verma" });
    expect(screen.queryByRole("button", { name: "Restrict record" })).not.toBeInTheDocument();
  });
});
