import { expect, test } from "@playwright/test";
import path from "node:path";

test("dashboard creates a local task and exposes the medical review gate", async ({ page }) => {
  await page.goto("/");

  await expect(page.getByRole("heading", { name: "A calmer desktop, one quack at a time." })).toBeVisible();
  await page.getByLabel("Task title").fill("Prepare follow-up");
  await page.getByRole("button", { name: "Add task" }).click();
  await expect(page.getByText("Prepare follow-up")).toBeVisible();

  await page.getByRole("button", { name: "medications" }).click();
  await expect(page.getByRole("heading", { name: "Review before scheduling" })).toBeVisible();
  const fixture = path.resolve(process.cwd(), "tests/fixtures/hl7/medication_order.hl7");
  await page.locator('input[type="file"]').setInputFiles(fixture);
  await expect(page.getByText(/Enable.*Process documents locally.*Privacy/)).toBeVisible();

  await page.getByRole("button", { name: "privacy" }).click();
  await page.getByRole("checkbox", { name: /Process documents locally/ }).check();
  await page.getByRole("button", { name: "medications" }).click();
  await page.locator('input[type="file"]').setInputFiles(fixture);
  await expect(page.getByText("Review the extracted values and source locations before scheduling anything.")).toBeVisible();
  await expect(page.locator('input[placeholder="could not determine"]').first()).toHaveValue("AMOXICILLIN");
  await expect(page.getByRole("button", { name: "Confirm and schedule locally" })).toBeDisabled();
  await page.getByRole("checkbox", { name: /I reviewed and edited these values/ }).check();
  await page.getByRole("button", { name: "Confirm and schedule locally" }).click();
  await expect(page.getByText(/Schedule created locally after explicit confirmation/)).toBeVisible();
});
