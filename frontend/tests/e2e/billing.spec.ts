import { expect, test } from "@playwright/test";

test("fixed-price demo activates without collecting card data", async ({ page }) => {
  await page.goto("/billing");
  await expect(page.getByRole("heading", { name: "Plus, without the fine-print fog." })).toBeVisible();
  await expect(page.getByText("SIMULATION")).toBeVisible();
  const activate = page.getByRole("button", { name: "Activate S$5 demo" });
  const active = page.getByText("Plus is active");
  await expect(activate.or(active)).toBeVisible();
  if (!(await active.isVisible())) await activate.click();
  await expect(active).toBeVisible({ timeout: 15_000 });
  await expect(page.locator('input[type="password"], input[name*="card"]')).toHaveCount(0);
  await page.evaluate(() => window.scrollTo(0, 0));
  await page.screenshot({ path: `test-results/billing-${test.info().project.name}.png` });
});
