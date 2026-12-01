import { expect, test } from "@playwright/test";

test("parent matches without assessment and sees disclosed ranking", async ({ page }, testInfo) => {
  await page.goto("/tutors");
  await expect(page.getByText("No assessment needed")).toBeVisible();
  await page.getByRole("button", { name: "Show eligible tutors" }).click();
  await expect(page.getByText("Aisha R.", { exact: true })).toBeVisible();
  await expect(page.getByText("Jun Liang", { exact: true })).toBeVisible();
  await expect(page.getByText(/Tutor Plus priority/)).toBeVisible();
  await expect(page.getByText("Nadia P.", { exact: true })).toHaveCount(0);
  await page.evaluate(() => window.scrollTo(0, 0));
  await page.screenshot({ path: testInfo.outputPath(`matching-${testInfo.project.name}.png`), fullPage: true });
});

test("parent and tutor complete the fictional placement flow", async ({ page }, testInfo) => {
  test.skip(testInfo.project.name !== "desktop-1440", "One shared demo placement flow is sufficient");
  await page.goto("/tutors");
  await page.getByRole("button", { name: "Show eligible tutors" }).click();
  await page.getByRole("button", { name: "Request Aisha R." }).click();
  await expect(page.getByText("Placement requested")).toBeVisible();
  await page.getByRole("button", { name: "Tutor accepts demo" }).click();
  await expect(page.getByText("Tutor accepted")).toBeVisible();
  await page.getByRole("button", { name: "Complete demo lesson" }).click();
  await expect(page.getByText(/Placement active/)).toBeVisible();
  await expect(page.getByText(/Later lessons have 0%/)).toBeVisible();
  await expect(page.getByRole("heading", { name: "One lesson. One transparent split." })).toBeVisible();
  await expect(page.getByText("S$33.75", { exact: true })).toBeVisible();
  await expect(page.getByText("S$11.25", { exact: true })).toBeVisible();
  await expect(page.getByText("Stripe Connect", { exact: true })).toBeVisible();
  await page.screenshot({ path: testInfo.outputPath("payment-split.png"), fullPage: true });
  await page.getByRole("button", { name: "Pay lesson · test/demo mode" }).click();
  await expect(page.getByText(/no card charged/i)).toBeVisible();
});

test("the public placement demo is repeatable in one shared environment", async ({ page }, testInfo) => {
  test.skip(testInfo.project.name !== "desktop-1440", "The repeatability contract is viewport-independent");

  for (let run = 0; run < 2; run += 1) {
    await page.goto("/tutors");
    await page.getByRole("button", { name: "Show eligible tutors" }).click();
    await page.getByRole("button", { name: "Request Aisha R." }).click();
    await page.getByRole("button", { name: "Tutor accepts demo" }).click();
    await page.getByRole("button", { name: "Complete demo lesson" }).click();
    await expect(page.getByText(/Placement active/)).toBeVisible();
  }
});
