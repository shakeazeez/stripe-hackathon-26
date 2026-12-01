import { expect, test } from "@playwright/test";

test("the worksheet builder does not wait for the slower paper index", async ({ page }, testInfo) => {
  test.skip(testInfo.project.name !== "desktop-1440", "The loading contract is viewport-independent");
  await page.route("**/api/v1/papers*", async (route) => {
    await new Promise((resolve) => setTimeout(resolve, 3000));
    await route.continue();
  });

  await page.goto("/resources");
  await expect(page.getByLabel("Level")).toBeVisible({ timeout: 1500 });
  await expect(page.getByText("Loading the reviewed paper index…")).toBeVisible();
});

test("subscribed demo parent generates and downloads a valid PDF", async ({ page, request }, testInfo) => {
  await page.goto("/resources");
  await expect(page.getByRole("heading", { name: /Practise the topic/ })).toBeVisible();
  await expect(page.getByText("10", { exact: true })).toBeVisible();
  await page.getByRole("button", { name: "Build practice paper" }).click();
  const downloadLink = page.getByRole("link", { name: "Download PDF" });
  await expect(downloadLink).toBeVisible();
  const href = await downloadLink.getAttribute("href");
  expect(href).toBeTruthy();
  const response = await request.get(href ?? "");
  expect(response.ok()).toBeTruthy();
  expect(response.headers()["content-type"]).toContain("application/pdf");
  expect((await response.body()).subarray(0, 4).toString()).toBe("%PDF");
  await page.evaluate(() => window.scrollTo(0, 0));
  await page.screenshot({ path: testInfo.outputPath(`resources-${testInfo.project.name}.png`), fullPage: true });
});
