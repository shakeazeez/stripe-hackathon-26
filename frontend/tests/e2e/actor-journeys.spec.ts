import { expect, test } from "@playwright/test";

const API = "http://127.0.0.1:8000/api/v1";
const asDemo = (persona: string) => ({ "X-Demo-User": persona });
const asJsonDemo = (persona: string) => ({
  "Content-Type": "application/json",
  ...asDemo(persona),
});

test("demo identities keep parents, tutors, and children in their intended roles", async ({ page, request }, testInfo) => {
  test.skip(testInfo.project.name !== "desktop-1440", "The identity contract is viewport-independent");

  const parent = await request.get(`${API}/me`, { headers: asDemo("parent") });
  expect(parent.status()).toBe(200);
  expect(await parent.json()).toMatchObject({ role: "parent", display_name: "Mei's family" });

  const tutor = await request.get(`${API}/me`, { headers: asDemo("tutor") });
  expect(tutor.status()).toBe(200);
  expect(await tutor.json()).toMatchObject({ role: "tutor", display_name: "Aisha Rahman" });

  const unauthenticated = await request.get(`${API}/me`);
  expect(unauthenticated.status()).toBe(401);
  expect((await unauthenticated.json()).code).toBe("authentication_required");

  const childAccount = await request.get(`${API}/me`, { headers: asDemo("student") });
  expect(childAccount.status()).toBe(401);
  expect((await childAccount.json()).code).toBe("invalid_authentication");

  await page.goto("/tutors");
  await expect(page.getByLabel("Level")).toHaveValue(/.+/);
  await expect(page.getByLabel("Level").locator("option:checked")).toHaveText("Primary 5");
  await expect(page.locator('input[name*="child"], input[name*="student"], input[type="email"]')).toHaveCount(0);
});

test("tutor can complete public-profile and availability onboarding while a parent cannot", async ({ request }, testInfo) => {
  test.skip(testInfo.project.name !== "desktop-1440", "The onboarding API contract is viewport-independent");

  const tutors = await request.get(`${API}/tutors`);
  expect(tutors.status()).toBe(200);
  const original = (await tutors.json()).items.find((item: { public_alias: string }) => item.public_alias === "Nadia P.");
  expect(original).toBeTruthy();

  const update = {
    public_alias: "Nadia QA",
    bio: "Patient fictional tutor using structured weekly practice and clear feedback.",
    qualifications: "Former teaching assistant (self-reported).",
    experience_years: 6,
    rate_cents: 5900,
    teaching_mode: "in_person",
    broad_area: "Toa Payoh",
  };

  const parentDenied = await request.patch(`${API}/tutors/me`, {
    headers: asJsonDemo("parent"),
    data: update,
  });
  expect(parentDenied.status()).toBe(403);
  expect((await parentDenied.json()).code).toBe("forbidden");

  const updated = await request.patch(`${API}/tutors/me`, {
    headers: asJsonDemo("tutor-nadia"),
    data: update,
  });
  expect(updated.status()).toBe(200);
  expect(await updated.json()).toMatchObject(update);

  const publicProfile = await request.get(`${API}/tutors/${original.id}`);
  expect(publicProfile.status()).toBe(200);
  const projection = await publicProfile.json();
  expect(projection).toMatchObject({ public_alias: "Nadia QA", verification_state: "self_reported" });
  expect(projection).not.toHaveProperty("owner_id");
  expect(projection).not.toHaveProperty("email");
  expect(projection).not.toHaveProperty("phone");

  const overlapping = await request.put(`${API}/tutors/me/availability`, {
    headers: asJsonDemo("tutor-nadia"),
    data: {
      items: [
        { start_at: "2026-12-05T10:00:00Z", end_at: "2026-12-05T12:00:00Z", timezone: "Asia/Singapore" },
        { start_at: "2026-12-05T11:00:00Z", end_at: "2026-12-05T13:00:00Z", timezone: "Asia/Singapore" },
      ],
    },
  });
  expect(overlapping.status()).toBe(422);
  expect((await overlapping.json()).code).toBe("overlapping_availability");

  const availability = await request.put(`${API}/tutors/me/availability`, {
    headers: asJsonDemo("tutor-nadia"),
    data: {
      items: [
        { start_at: "2026-12-05T10:00:00Z", end_at: "2026-12-05T14:00:00Z", timezone: "Asia/Singapore" },
      ],
    },
  });
  expect(availability.status()).toBe(200);
  expect((await availability.json()).items).toHaveLength(1);

  const restored = await request.patch(`${API}/tutors/me`, {
    headers: asJsonDemo("tutor-nadia"),
    data: {
      public_alias: original.public_alias,
      bio: original.bio,
      qualifications: original.qualifications,
      experience_years: original.experience_years,
      rate_cents: original.rate_cents,
      teaching_mode: original.teaching_mode,
      broad_area: original.broad_area,
    },
  });
  expect(restored.status()).toBe(200);
});

test("parent request, tutor acceptance, two-party completion, and ownership checks work together", async ({ request }, testInfo) => {
  test.skip(testInfo.project.name !== "desktop-1440", "One isolated actor workflow is sufficient");

  const catalogue = await request.get(`${API}/curriculum`);
  expect(catalogue.status()).toBe(200);
  const catalogueBody = await catalogue.json();
  const level = catalogueBody.levels.find((item: { label: string }) => item.label === "Primary 5");
  const subject = catalogueBody.subjects.find((item: { code: string }) => item.code === "MATH");
  expect(level).toBeTruthy();
  expect(subject).toBeTruthy();

  const criteria = {
    curriculum_level_id: level.id,
    subject_id: subject.id,
    budget_cents: 5000,
    area: "Bishan",
    teaching_mode: "in_person",
    slot_start: "2026-12-05T10:30:00Z",
    slot_end: "2026-12-05T11:30:00Z",
  };

  const tutorCannotMatch = await request.post(`${API}/matches`, {
    headers: asJsonDemo("tutor"),
    data: criteria,
  });
  expect(tutorCannotMatch.status()).toBe(403);

  const matched = await request.post(`${API}/matches`, {
    headers: asJsonDemo("parent"),
    data: criteria,
  });
  expect(matched.status()).toBe(201);
  const matchBody = await matched.json();
  const aisha = matchBody.results.find((item: { public_alias: string }) => item.public_alias === "Aisha R.");
  expect(aisha).toBeTruthy();

  const otherParentCannotRead = await request.get(`${API}/matches/${matchBody.id}`, {
    headers: asDemo("parent-b"),
  });
  expect(otherParentCannotRead.status()).toBe(404);

  const placement = await request.post(`${API}/placements`, {
    headers: asJsonDemo("parent"),
    data: { tutor_profile_id: aisha.tutor_id, subject_id: subject.id },
  });
  expect(placement.status()).toBe(201);
  const placementBody = await placement.json();

  const parentCannotAccept = await request.post(`${API}/placements/${placementBody.id}/accept`, {
    headers: asDemo("parent"),
  });
  expect(parentCannotAccept.status()).toBe(403);

  const wrongTutorCannotAccept = await request.post(`${API}/placements/${placementBody.id}/accept`, {
    headers: asDemo("tutor-jun"),
  });
  expect(wrongTutorCannotAccept.status()).toBe(404);

  const accepted = await request.post(`${API}/placements/${placementBody.id}/accept`, {
    headers: asDemo("tutor"),
  });
  expect(accepted.status()).toBe(200);
  expect((await accepted.json()).status).toBe("accepted");

  const lesson = await request.post(`${API}/placements/${placementBody.id}/lessons`, {
    headers: asJsonDemo("parent"),
    data: { scheduled_at: "2027-02-01T10:00:00Z", scheduled_end_at: "2027-02-01T11:00:00Z" },
  });
  expect(lesson.status()).toBe(201);
  const lessonBody = await lesson.json();

  const parentConfirmed = await request.post(`${API}/lessons/${lessonBody.id}/complete`, {
    headers: asDemo("parent"),
  });
  expect(await parentConfirmed.json()).toMatchObject({ status: "scheduled", parent_confirmed: true, tutor_confirmed: false });

  const outsiderCannotConfirm = await request.post(`${API}/lessons/${lessonBody.id}/complete`, {
    headers: asDemo("parent-b"),
  });
  expect(outsiderCannotConfirm.status()).toBe(404);

  const tutorConfirmed = await request.post(`${API}/lessons/${lessonBody.id}/complete`, {
    headers: asDemo("tutor"),
  });
  expect(await tutorConfirmed.json()).toMatchObject({ status: "completed", parent_confirmed: true, tutor_confirmed: true });

  for (const persona of ["parent", "tutor"]) {
    const placements = await request.get(`${API}/placements/me`, { headers: asDemo(persona) });
    expect((await placements.json()).items.map((item: { id: string }) => item.id)).toContain(placementBody.id);
  }
  const outsiderPlacements = await request.get(`${API}/placements/me`, { headers: asDemo("parent-b") });
  expect((await outsiderPlacements.json()).items.map((item: { id: string }) => item.id)).not.toContain(placementBody.id);
});

test("requested tutor may decline and cannot later accept the same request", async ({ request }, testInfo) => {
  test.skip(testInfo.project.name !== "desktop-1440", "One isolated transition workflow is sufficient");

  const catalogue = await request.get(`${API}/curriculum`);
  const catalogueBody = await catalogue.json();
  const level = catalogueBody.levels.find((item: { label: string }) => item.label === "Primary 5");
  const subject = catalogueBody.subjects.find((item: { code: string }) => item.code === "MATH");
  const matched = await request.post(`${API}/matches`, {
    headers: asJsonDemo("parent"),
    data: {
      curriculum_level_id: level.id,
      subject_id: subject.id,
      budget_cents: 5000,
      teaching_mode: "online",
    },
  });
  const jun = (await matched.json()).results.find((item: { public_alias: string }) => item.public_alias === "Jun Liang");
  expect(jun).toBeTruthy();

  const placement = await request.post(`${API}/placements`, {
    headers: asJsonDemo("parent"),
    data: { tutor_profile_id: jun.tutor_id, subject_id: subject.id },
  });
  const placementBody = await placement.json();

  const declined = await request.post(`${API}/placements/${placementBody.id}/decline`, {
    headers: asDemo("tutor-jun"),
  });
  expect(declined.status()).toBe(200);
  expect((await declined.json()).status).toBe("declined");

  const acceptAfterDecline = await request.post(`${API}/placements/${placementBody.id}/accept`, {
    headers: asDemo("tutor-jun"),
  });
  expect(acceptAfterDecline.status()).toBe(409);
  expect((await acceptAfterDecline.json()).code).toBe("invalid_transition");
});
