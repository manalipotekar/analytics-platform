import { expect, test, type Page } from "@playwright/test";

const password = process.env.E2E_PASSWORD ?? "";

async function signIn(page: Page, username: string) {
  await page.goto("/");
  await page.getByLabel("Username").fill(username);
  await page.getByLabel("Password").fill(password);
  await page.getByRole("button", { name: "Sign in" }).click();
}

test("analyst uploads a CSV and sees the error report button", async ({ page }) => {
  await signIn(page, "analyst");
  await expect(page.getByLabel("Region", { exact: true })).toHaveCount(0);
  await page.getByRole("button", { name: "Import data" }).click();
  await page.getByLabel("CSV file").setInputFiles("../scripts/sample_sales.csv");
  await page.getByRole("button", { name: "Upload", exact: true }).click();
  await expect(page.getByText("3 loaded, 3 failed")).toBeVisible({ timeout: 30_000 });
  await expect(page.getByRole("button", { name: "Error report" })).toBeVisible();
});

test("manager generates and downloads a report", async ({ page }) => {
  await signIn(page, "manager");
  const today = new Date().toISOString().slice(0, 10);
  await page.getByRole("button", { name: "Reports", exact: true }).click();
  await page.locator("#reports").getByLabel("From").fill(today);
  const created = page.waitForResponse((r) => r.url().endsWith("/api/reports/") && r.request().method() === "POST");
  await page.getByRole("button", { name: "Generate report" }).click();
  const { id } = await (await created).json();
  const button = page.getByRole("button", { name: `Download report ${id}`, exact: true });
  const downloading = page.waitForEvent("download");
  await button.click({ timeout: 60_000 });
  expect((await downloading).suggestedFilename()).toBe(`report-${id}.csv`);
});

test("dashboard charts render inside the app", async ({ page }) => {
  await signIn(page, "manager");
  await page.getByRole("button", { name: "Analytics" }).click();
  const charts = page.frameLocator('iframe[title="Sales dashboard"]');
  await expect(charts.getByText("Top 10 products")).toBeVisible({ timeout: 30_000 });
});
