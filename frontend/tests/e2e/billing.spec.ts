import { expect, test } from "@playwright/test";

test("fixed-price demo activates without collecting card data", async ({ page }) => {
  await page.goto("/billing");
  await expect(page.getByRole("heading", { name: "Plus, without the fine-print fog." })).toBeVisible();
  await expect(page.getByText("SIMULATION", { exact: true })).toBeVisible();
  const activate = page.getByRole("button", { name: "Activate S$5 demo" });
  const active = page.getByText("Plus is active", { exact: true });
  await expect(activate.or(active)).toBeVisible();
  if (!(await active.isVisible())) await activate.click();
  await expect(active).toBeVisible({ timeout: 15_000 });
  const replay = page.getByRole("button", { name: "Replay S$5 demo activation" });
  await expect(replay).toBeVisible();
  await replay.click();
  await expect(page.getByRole("status")).toContainText(/Plus (activated|is active) in demo mode/);
  await expect(page.locator('input[type="password"], input[name*="card"]')).toHaveCount(0);
  await page.evaluate(() => window.scrollTo(0, 0));
  await page.screenshot({ path: `test-results/billing-${test.info().project.name}.png` });
});
