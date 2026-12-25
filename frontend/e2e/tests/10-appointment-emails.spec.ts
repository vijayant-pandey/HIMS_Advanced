// Emails to patients (HIMS-OPD-004; spec 4.6, 4.23): the front desk (the nurse from tests 03 and 06)
// records Leela Kumari's email address and her consent to email on her record. She is under To
// move (test 08: her doctor is away next week), so the front desk emails her that the doctor cannot
// see her then; then moves her to the day after, which emails her the new time. The day shows the
// emails, and the administrator's message log shows her address masked and no text. Next week's
// slots are in the future at any hour the test runs. Every person and address is invented.
import { type Browser, type Page, expect, test } from "@playwright/test";

import { localDate } from "../../src/components/dates";
import { NEW_STAFF_PASSWORD } from "../config.mjs";
import { expectAccessible, recall, signIn, storageFor } from "../helpers";

const NURSE_EMAIL = "asha.nurse@synthetic.test";
const LEELA_EMAIL = "leela.kumari@synthetic.test";
const AFTER_NEXT_WEEK = localDate(new Date(Date.now() + 8 * 86_400_000));

test.describe.configure({ mode: "serial" });

async function asDesk(browser: Browser): Promise<Page> {
  const page = await (await browser.newContext()).newPage();
  await signIn(page, NURSE_EMAIL, NEW_STAFF_PASSWORD, recall("nurse-secret"));
  await expect(page.getByRole("navigation")).toBeVisible();
  return page;
}

test("the front desk records her email and consent, then tells her the doctor cannot come", async ({ browser }) => {
  const page = await asDesk(browser);
  await page.goto("/patients");
  await page.getByRole("textbox", { name: "Search" }).fill("Leela Kumari");
  await page.getByRole("button", { name: "Search", exact: true }).click();
  await page.getByRole("table", { name: "Patients" }).getByRole("link", { name: /^MRN-/ }).click();
  await page.getByRole("tab", { name: "Demographics" }).click();

  await page.getByRole("button", { name: "Add", exact: true }).first().click(); // the Contact section's
  const contact = page.getByRole("dialog");
  await contact.getByRole("combobox", { name: "Kind" }).click();
  await page.getByRole("option", { name: "Email", exact: true }).click();
  await expect(page.locator(".MuiMenu-root")).toHaveCount(0);
  await contact.getByRole("textbox", { name: "Email" }).fill(LEELA_EMAIL);
  await contact.getByRole("button", { name: "Save" }).click();
  await expect(contact).toBeHidden();
  await expect(page.getByRole("table", { name: "Contact" })).toContainText(LEELA_EMAIL);

  await page.getByRole("button", { name: "Record", exact: true }).click();
  const consent = page.getByRole("dialog");
  await consent.getByRole("combobox", { name: "What" }).click();
  await page.getByRole("option", { name: "Messages by email" }).click();
  await expect(page.locator(".MuiMenu-root")).toHaveCount(0);
  await consent.getByRole("button", { name: "Save" }).click();
  await expect(consent).toBeHidden();
  await expect(page.getByRole("table", { name: "Consent" })).toContainText("Messages by email");

  await page.goto("/appointments");
  const toMove = page.getByRole("table", { name: "Appointments to move" });
  await expect(toMove).toContainText("Leela Kumari");
  await toMove.getByRole("button", { name: "Email Leela Kumari" }).click();
  await expect(page.getByText(/^Told: Leela Kumari/)).toContainText("Needs a new time: sent");
  await expect(toMove.getByRole("row").filter({ hasText: "Leela Kumari" })).toContainText("Needs a new time: sent");
  await expect(toMove.getByRole("button", { name: "Email Leela Kumari" })).toHaveCount(0); // once
  await expectAccessible(page, "Appointments after emailing a patient to move");
});

test("moved to another day, she is emailed the new time", async ({ browser }) => {
  const page = await asDesk(browser);
  await page.goto("/appointments");
  const toMove = page.getByRole("table", { name: "Appointments to move" });
  await toMove.getByRole("button", { name: /^Move Leela Kumari/ }).click();
  const move = page.getByRole("dialog");
  await move.getByLabel("New day").fill(AFTER_NEXT_WEEK);
  await move.getByRole("combobox", { name: "Free slot" }).click();
  await page.getByRole("option", { name: "10:00 (09:00-13:00)" }).click();
  await expect(page.locator(".MuiMenu-root")).toHaveCount(0);
  await move.getByRole("button", { name: "Move", exact: true }).click();
  await expect(move).toBeHidden();
  await expect(page.getByText(/^Moved: Leela Kumari/)).toContainText("The patient is emailed (l•••@synthetic.test).");

  await page.getByLabel("Day", { exact: true }).fill(AFTER_NEXT_WEEK);
  const day = page.getByRole("table", { name: "Appointments in Cardiology" });
  await expect(day.getByRole("row").filter({ hasText: "Leela Kumari" })).toContainText(/New time: (sent|waiting to be sent)/);
});

test("the message log shows her email masked, without its text", async ({ browser }) => {
  const admin = await (await browser.newContext({ storageState: storageFor("admin") })).newPage();
  await admin.goto("/notifications");
  const log = admin.getByRole("table", { name: "Messages" });
  await expect(log).toContainText("l•••@synthetic.test");
  await expect(log).not.toContainText(LEELA_EMAIL);
});
