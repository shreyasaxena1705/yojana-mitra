// Appendix A steps 1–6: register -> profile -> dashboard -> scheme -> save -> ask.
// Needs: `python -m seed.demo` loaded, so fictional demo schemes exist.
import { expect, test } from "@playwright/test";

test("citizen journey", async ({ page }) => {
  const email = `e2e-${Date.now()}@example.com`;
  await page.goto("/register");
  await page.getByLabel("Full name").fill("E2E Citizen");
  await page.getByLabel("Email").fill(email);
  await page.getByLabel("Password", { exact: true }).fill("Passw0rd!x");
  await page.getByLabel("Confirm password").fill("Passw0rd!x");
  await page.getByRole("button", { name: "Create account" }).click();

  await expect(page).toHaveURL(/profile\/setup/);
  await page.getByLabel("Full name").fill("E2E Citizen");
  await page.getByLabel("Date of birth").fill("2004-06-01");
  await page.getByRole("button", { name: "Continue" }).click();
  await page.getByLabel("State or union territory").selectOption("MP");
  await page.getByRole("button", { name: "Continue" }).click();
  await page.getByLabel("Main occupation").selectOption("STUDENT");
  await page.getByLabel("Annual family income").selectOption("100000_200000");
  await page.getByRole("button", { name: "Continue" }).click();
  await page.getByRole("button", { name: "Continue" }).click();
  await page.getByLabel(/I agree/).check();
  await page.getByRole("button", { name: "Save profile" }).click();

  await expect(page).toHaveURL(/dashboard/);
  const card = page.getByRole("article").filter({ hasText: "[DEMO] Student Study Support" });
  await expect(card.getByText("Potentially eligible")).toBeVisible();
  await card.getByRole("link", { name: "View details" }).click();

  await expect(page.getByRole("heading", { name: "Your eligibility" })).toBeVisible();
  await page.getByRole("button", { name: "Save", exact: true }).click();
  await expect(page.getByRole("button", { name: "Saved" })).toBeVisible();

  await page.getByRole("button", { name: "Ask the assistant about this scheme" }).click();
  await page.getByLabel("Your question").fill("What documents are needed?");
  await page.getByRole("button", { name: "Send" }).click();
  await expect(page.getByText("What documents are needed?")).toBeVisible();
});
