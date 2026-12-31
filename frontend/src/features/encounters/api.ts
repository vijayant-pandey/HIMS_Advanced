import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";

import { ApiError, api } from "../../api/client";
import type { Encounter, VisitReasonRequest, VisitStepRequest } from "../../api/types";
import { appointmentsKey } from "../scheduling/api";

/** Outpatient visits (HIMS-CLIN-001). */
export const visitsKey = ["encounters"] as const;

/** A patient's visits, newest first (the chart's Visits tab). */
export function useVisits(patient: string, enabled = true) {
  return useQuery<Encounter[], ApiError>({
    queryKey: [...visitsKey, "patient", patient],
    queryFn: ({ signal }) => api.get<Encounter[]>("/encounters/", { query: { patient_id: patient }, signal }),
    enabled: enabled && !!patient,
    refetchOnWindowFocus: false,
  });
}

function useVisitMutation<TBody>(send: (body: TBody) => Promise<Encounter>) {
  const queryClient = useQueryClient();
  return useMutation<Encounter, ApiError, TBody>({
    mutationFn: send,
    onSettled: () => {
      // A visit's step moves the OPD queue too.
      void queryClient.invalidateQueries({ queryKey: visitsKey });
      void queryClient.invalidateQueries({ queryKey: appointmentsKey });
    },
  });
}

/** The doctor starts or finishes a visit. */
export const useVisitStep = (id: string, step: "start" | "finish") =>
  useVisitMutation((body: VisitStepRequest) => api.post<Encounter>(`/encounters/${id}/${step}/`, body));

/** Reopen a finished visit (the doctor) or mark one entered in error (medical records), with a reason. */
export const useVisitWithReason = (id: string, step: "reopen" | "entered-in-error") =>
  useVisitMutation((body: VisitReasonRequest) => api.post<Encounter>(`/encounters/${id}/${step}/`, body));
