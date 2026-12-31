// Outpatient visits (HIMS-CLIN-001; spec 4.7): the walk-in of test 09 opened a visit with a visit
// number when Leela Kumari was checked in, and the queue's Call next and Seen started and finished
// it. The front desk (the nurse from tests 03 and 06, also medical records) sees it on her chart's
// Visits tab, with the number, Cardiology and Ravi Doctor, and may mark it entered in error; the
// patient list shows her last visit. Every person is invented.
import { expect, test } from "@playwright/test";

import { NEW_STAFF_PASSWORD } from "../config.mjs";
import { expectAccessible, recall, signIn } from "../helpers";

const NURSE_EMAIL = "asha.nurse@synthetic.test";

test("the chart's Visits tab shows the walk-in's visit with its number; the list shows the last visit", async ({
  browser,
}) => {
  const page = await (await browser.newContext()).newPage();
  await signIn(page, NURSE_EMAIL, NEW_STAFF_PASSWORD, recall("nurse-secret"));
  await expect(page.getByRole("navigation")).toBeVisible();
  await page.goto("/patients");
  await page.getByRole("textbox", { name: "Search" }).fill("Leela Kumari");
  await page.getByRole("button", { name: "Search", exact: true }).click();
  const list = page.getByRole("table", { name: "Patients" });
  await expect(list.getByRole("row").filter({ hasText: "Leela Kumari" })).toContainText("Cardiology");
  await list.getByRole("link", { name: /^MRN-/ }).click();

  await page.getByRole("tab", { name: "Visits" }).click();
  const visits = page.getByRole("table", { name: "Visits" });
  const walkIn = visits.getByRole("row").filter({ hasText: "Fever since yesterday" });
  await expect(walkIn).toContainText(/ENC-\d{4}-\d{7}/);
  await expect(walkIn).toContainText("Cardiology");
  await expect(walkIn).toContainText("Ravi Doctor");
  await expect(walkIn).toContainText("Finished");
  // She is also medical records (test 06), so she may mark a visit entered in error.
  await expect(walkIn.getByRole("button", { name: /^Entered in error: ENC-/ })).toBeVisible();
  await expectAccessible(page, "Patient chart: Visits");
});
