import { expect, test } from "@playwright/test";

test("guest can reach both product paths with keyboard-visible controls", async ({ page }) => {
  await page.goto("/");
  await expect(page.getByRole("heading", { level: 1 })).toContainText("right");
  await expect(page.getByRole("link", { name: /Start matching/ })).toBeVisible();
  await expect(page.getByRole("link", { name: /Browse papers/ })).toBeVisible();
  await expect(page.locator(".connect-note")).toContainText("Built on Stripe Connect");
  await page.keyboard.press("Tab");
  await expect(page.getByRole("link", { name: "Skip to content" })).toBeFocused();
  const hasOverflow = await page.evaluate(() => document.documentElement.scrollWidth > document.documentElement.clientWidth);
  expect(hasOverflow).toBe(false);
});

test("manifest exposes standalone install metadata", async ({ request }) => {
  const response = await request.get("/manifest.webmanifest");
  expect(response.ok()).toBeTruthy();
  const body = await response.json();
  expect(body.display).toBe("standalone");
  expect(body.icons).toHaveLength(3);
});

test("landing page visual review capture", async ({ page }, testInfo) => {
  await page.goto("/");
  await page.screenshot({
    path: testInfo.outputPath(`landing-${testInfo.project.name}.png`),
    fullPage: true,
  });
  await expect(page.locator("main")).toBeVisible();
});
