import {
  Alert,
  Button,
  LinearProgress,
  Paper,
  Table,
  TableBody,
  TableCell,
  TableContainer,
  TableHead,
  TableRow,
  TextField,
  Typography,
} from "@mui/material";
import { useState } from "react";

import type { Encounter } from "../../api/types";
import { ErrorAlert } from "../../components/ErrorAlert";
import { FormDialog } from "../../components/FormDialog";
import { useCurrentUser } from "../auth/api";
import { hasPermission } from "../auth/grants";
import { formatDay } from "../rosters/labels";
import { useVisitWithReason, useVisits } from "./api";

type ReasonStep = { visit: Encounter; step: "reopen" | "entered-in-error" };

/**
 * The chart's Visits tab (HIMS-CLIN-001; spec 4.7, P0 part 01 section 5, part 06 "Visits"): the patient's
 * outpatient visits, newest first, each with its visit number, when, the department, the doctor and its status.
 * Medical records mark a visit made for the wrong patient as entered in error (it stays, struck through); the
 * doctor reopens a finished visit the same day. Both need a reason. Notes and vitals come with the visit's
 * clinical record (HIMS-CLIN-002 to -005).
 */
export function PatientVisits({ patientId }: { patientId: string }) {
  const visits = useVisits(patientId);
  const { data: user } = useCurrentUser();
  // Hints only: the API checks every permission.
  const canCorrect = hasPermission(user, "patients.records_correct");
  const canReopen = hasPermission(user, "encounters.manage");
  const [asking, setAsking] = useState<ReasonStep | null>(null);
  const rows = visits.data ?? [];
  return (
    <>
      {visits.isFetching && <LinearProgress aria-label="Loading the visits" />}
      {visits.error && <ErrorAlert error={visits.error} />}
      {visits.data && rows.length === 0 && <Alert severity="info">No visits yet.</Alert>}
      {rows.length > 0 && (
        <TableContainer component={Paper} variant="outlined">
          <Table size="small" aria-label="Visits">
            <TableHead>
              <TableRow>
                <TableCell>Visit</TableCell>
                <TableCell>When</TableCell>
                <TableCell>Department</TableCell>
                <TableCell>Doctor</TableCell>
                <TableCell>Status</TableCell>
                <TableCell>Reason for the visit</TableCell>
                {(canCorrect || canReopen) && <TableCell />}
              </TableRow>
            </TableHead>
            <TableBody>
              {rows.map((visit) => {
                const struck = visit.status === "entered_in_error";
                return (
                  <TableRow key={visit.id} sx={struck ? { "& td": { textDecoration: "line-through" } } : undefined}>
                    <TableCell>{visit.number}</TableCell>
                    <TableCell>
                      {formatDay(visit.day)} {visit.time}
                    </TableCell>
                    <TableCell>{visit.department_name}</TableCell>
                    <TableCell>{visit.attending_name}</TableCell>
                    <TableCell sx={{ textDecoration: "none !important" }}>
                      {visit.status_label}
                      {struck && visit.error_reason ? ` (${visit.error_reason})` : ""}
                      {visit.status === "cancelled" && visit.cancel_reason ? ` (${visit.cancel_reason})` : ""}
                    </TableCell>
                    <TableCell>{visit.chief_complaint || "—"}</TableCell>
                    {(canCorrect || canReopen) && (
                      <TableCell sx={{ whiteSpace: "nowrap", textDecoration: "none !important" }}>
                        {canReopen && visit.status === "finished" && (
                          <Button size="small" onClick={() => setAsking({ visit, step: "reopen" })}>
                            Reopen {visit.number}
                          </Button>
                        )}
                        {canCorrect && !struck && (
                          <Button size="small" color="error" onClick={() => setAsking({ visit, step: "entered-in-error" })}>
                            Entered in error: {visit.number}
                          </Button>
                        )}
                      </TableCell>
                    )}
                  </TableRow>
                );
              })}
            </TableBody>
          </Table>
        </TableContainer>
      )}
      {asking && <ReasonDialog {...asking} onClose={() => setAsking(null)} />}
    </>
  );
}

function ReasonDialog({ visit, step, onClose }: ReasonStep & { onClose: () => void }) {
  const save = useVisitWithReason(visit.id, step);
  const [reason, setReason] = useState("");
  const reopen = step === "reopen";
  return (
    <FormDialog
      title={reopen ? `Reopen ${visit.number}` : `Mark ${visit.number} entered in error`}
      error={save.error}
      fields={["reason"]}
      pending={save.isPending}
      submitLabel={reopen ? "Reopen" : "Mark entered in error"}
      submitColor={reopen ? undefined : "error"}
      submitDisabled={!reason.trim()}
      onClose={onClose}
      onSubmit={() => save.mutate({ version: visit.version, reason: reason.trim() }, { onSuccess: onClose })}
    >
      <Typography variant="body2">
        {reopen
          ? "Only a finished visit, on its day: the patient is with the doctor again."
          : "For a visit made for the wrong patient, or by mistake. It stays on the chart, struck through; nothing is deleted."}
      </Typography>
      <TextField
        label="Why?"
        required
        value={reason}
        onChange={(e) => setReason(e.target.value)}
        slotProps={{ htmlInput: { maxLength: 255 } }}
      />
    </FormDialog>
  );
}
