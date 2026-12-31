import { expect, test } from "@playwright/test";

test("TFSA conversation leads to one simulated booking and contextual checklist", async ({ page }, testInfo) => {
  await page.goto("/");
  await page.getByRole("button", { name: /Explore a TFSA/ }).click();
  const panel = page.getByRole("region", { name: "Appointment booking" });
  await expect(panel).toBeVisible();
  await expect(page.getByLabel("What brings you in?")).toHaveValue("tfsa");
  await page.getByRole("button", { name: "What should I bring?" }).click();
  await expect(page.getByText("Your sample preparation checklist", { exact: true })).toBeVisible();
  // Step 1: branch
  await page.getByLabel("Choose a branch").selectOption("maple");
  await panel.getByRole("button", { name: "Next: choose a time" }).click();
  // Step 2: date and time — cannot continue without a time
  await expect(panel.getByRole("button", { name: "Next: review" })).toBeDisabled();
  await page.getByRole("radio", { name: "13:30" }).check();
  await panel.getByRole("button", { name: "Next: review" }).click();
  // Step 3: review and confirm (double-click must still book once)
  await expect(panel.getByText("Maple Square", { exact: true })).toBeVisible();
  await panel.getByRole("button", { name: "Confirm simulated booking" }).dblclick();
  await expect(panel.getByText("Your demo visit is planned.")).toBeVisible();
  await page.screenshot({ path: testInfo.outputPath("booking-desktop.png"), fullPage: true });
  await expect(page.getByRole("log").getByText(/Your simulated appointment at Maple Square/)).toHaveCount(1);
  await page.getByRole("button", { name: "Back to conversation" }).click();
  await page.getByRole("button", { name: "Where is my appointment?" }).click();
  await expect(page.getByRole("log").getByText(/Your simulated appointment is at Maple Square/)).toBeVisible();
  await expect(page.getByRole("log").getByText(/No real appointment has been made/).last()).toBeVisible();
});

test("back keeps choices, closing the panel preserves them, and weekends have no sample slots", async ({ page }) => {
  await page.goto("/");
  await page.getByRole("button", { name: "Explore an appointment" }).click();
  await page.getByLabel("Choose a branch").selectOption("cedar");
  await page.getByRole("button", { name: "Next: choose a time" }).click();
  await page.getByRole("radio", { name: "14:00" }).check();
  await page.getByRole("button", { name: "Back" }).click();
  await expect(page.getByLabel("Choose a branch")).toHaveValue("cedar");
  await page.getByRole("button", { name: "Close appointment panel" }).click();
  await page.getByRole("button", { name: "Explore an appointment" }).click();
  await expect(page.getByLabel("Choose a branch")).toHaveValue("cedar");
  await page.getByRole("button", { name: "Next: choose a time" }).click();
  await expect(page.getByRole("radio", { name: "14:00" })).toBeChecked();
  const currentDate = await page.getByLabel("Choose a date").inputValue();
  const weekend = new Date(`${currentDate}T12:00:00Z`);
  while (weekend.getUTCDay() !== 6) weekend.setUTCDate(weekend.getUTCDate() + 1);
  await page.getByLabel("Choose a date").fill(weekend.toISOString().slice(0, 10));
  await expect(page.getByText(/No sample times for this date/)).toBeVisible();
});

test("book two appointments, cancel one, and its time opens up again", async ({ page }) => {
  await page.goto("/");
  await page.getByRole("button", { name: "Explore an appointment" }).click();
  const panel = page.getByRole("region", { name: "Appointment booking" });
  const bookAt = async (time: string) => {
    await panel.getByRole("button", { name: "Next: choose a time" }).click();
    await page.getByRole("radio", { name: time }).check();
    await panel.getByRole("button", { name: "Next: review" }).click();
    await panel.getByRole("button", { name: "Confirm simulated booking" }).click();
    await expect(panel.getByText("Your demo visit is planned.")).toBeVisible();
  };
  await bookAt("10:00");
  await panel.getByRole("button", { name: "Book another appointment" }).click();
  await bookAt("11:00");
  const list = panel.getByRole("region", { name: "Your appointments" });
  await expect(list.getByRole("listitem")).toHaveCount(2);
  await list.getByRole("button", { name: /Cancel Harbour Centre at 10:00/ }).click();
  await expect(list.getByRole("listitem")).toHaveCount(1); // cancelled one is gone from view
  await expect(list.getByText(/Harbour Centre · 10:00/)).toHaveCount(0);
  await expect(page.getByRole("log").getByText(/at 10:00 is cancelled/)).toHaveCount(1);
  await expect(list.getByRole("button", { name: /Cancel Harbour Centre at 11:00/ })).toBeVisible();
  // The cancelled time can be booked again.
  await panel.getByRole("button", { name: "Book another appointment" }).click();
  await panel.getByRole("button", { name: "Next: choose a time" }).click();
  await expect(page.getByRole("radio", { name: "10:00" })).toBeVisible();
  await expect(page.getByRole("radio", { name: "11:00" })).toHaveCount(0);
});

test("change a booking to a new time; the old time opens up", async ({ page }) => {
  await page.goto("/");
  await page.getByRole("button", { name: "Explore an appointment" }).click();
  const panel = page.getByRole("region", { name: "Appointment booking" });
  await panel.getByRole("button", { name: "Next: choose a time" }).click();
  await page.getByRole("radio", { name: "12:00" }).check();
  await panel.getByRole("button", { name: "Next: review" }).click();
  await panel.getByRole("button", { name: "Confirm simulated booking" }).click();
  await expect(panel.getByText("Your demo visit is planned.")).toBeVisible();
  const list = panel.getByRole("region", { name: "Your appointments" });
  await list.getByRole("button", { name: /Change Harbour Centre at 12:00/ }).click();
  await expect(panel.getByText(/Changing your appointment at/)).toBeVisible();
  await panel.getByRole("button", { name: "Next: choose a time" }).click();
  await page.getByRole("radio", { name: "12:30" }).check();
  await panel.getByRole("button", { name: "Next: review" }).click();
  await expect(panel.getByText("Was", { exact: true })).toBeVisible();
  await panel.getByRole("button", { name: "Confirm new time" }).dblclick();
  await expect(panel.getByText("Your demo visit is updated.")).toBeVisible();
  await expect(page.getByRole("log").getByText(/is changed to Harbour Centre/)).toHaveCount(1);
  await expect(list.getByRole("listitem")).toHaveCount(1);
  await expect(list.getByText(/Harbour Centre · 12:30/)).toBeVisible();
  await panel.getByRole("button", { name: "Book another appointment" }).click();
  await panel.getByRole("button", { name: "Next: choose a time" }).click();
  await expect(page.getByRole("radio", { name: "12:00" })).toBeVisible();
  await expect(page.getByRole("radio", { name: "12:30" })).toHaveCount(0);
});

test("at most 3 bookings in 15 days, and bookings are still there after a refresh", async ({ page }) => {
  await page.goto("/");
  await page.getByRole("button", { name: "Explore an appointment" }).click();
  const panel = page.getByRole("region", { name: "Appointment booking" });
  for (const [index, time] of ["15:00", "15:30", "09:30"].entries()) {
    if (index > 0) await panel.getByRole("button", { name: "Book another appointment" }).click();
    await panel.getByRole("button", { name: "Next: choose a time" }).click();
    await page.getByRole("radio", { name: time }).check();
    await panel.getByRole("button", { name: "Next: review" }).click();
    await panel.getByRole("button", { name: "Confirm simulated booking" }).click();
    await expect(panel.getByText("Your demo visit is planned.")).toBeVisible();
  }
  await expect(panel.getByRole("button", { name: "Book another appointment" })).toBeDisabled();
  await page.reload();
  await page.getByRole("button", { name: /Explore an appointment|View simulated bookings/ }).first().click();
  const list = page.getByRole("region", { name: "Your appointments" });
  await expect(list.getByRole("listitem")).toHaveCount(3);
  await expect(page.getByText(/You already have 3 appointments/)).toBeVisible();
  await expect(page.getByRole("button", { name: "Next: choose a time" })).toBeDisabled();
  await list.getByRole("button", { name: /Cancel Harbour Centre at 09:30/ }).click();
  await expect(page.getByRole("button", { name: "Next: choose a time" })).toBeEnabled();
});


test("'Other' needs a short description, and My appointments stays visible at the top right", async ({ page }) => {
  await page.goto("/");
  const badge = page.getByRole("button", { name: /^My appointments:/ });
  await expect(badge).toHaveAccessibleName(/0 booked/);
  await page.getByRole("button", { name: "Explore an appointment" }).click();
  const panel = page.getByRole("region", { name: "Appointment booking" });
  await page.getByLabel("What brings you in?").selectOption("other");
  await expect(panel.getByRole("button", { name: "Next: choose a time" })).toBeDisabled();
  await page.getByLabel("What would you like to discuss?").fill("Adding my partner to my account");
  await page.getByLabel("Choose a branch").selectOption("cedar");
  await panel.getByRole("button", { name: "Next: choose a time" }).click();
  await page.getByRole("radio", { name: "10:00" }).check();
  await panel.getByRole("button", { name: "Next: review" }).click();
  await expect(panel.getByText("Other: Adding my partner to my account")).toBeVisible();
  await panel.getByRole("button", { name: "Confirm simulated booking" }).click();
  await expect(page.getByRole("log").getByText(/Topic: Adding my partner to my account/)).toBeVisible();
  const list = panel.getByRole("region", { name: "Your appointments" });
  await expect(list.getByText(/Other: Adding my partner/)).toBeVisible();
  // The header badge updates and stays on screen while scrolling.
  await expect(badge).toHaveAccessibleName(/1 booked, next on/);
  await page.mouse.wheel(0, 4000);
  await expect(badge).toBeInViewport();
  await badge.click();
  const dropdown = page.getByRole("region", { name: "My appointments list" });
  await expect(dropdown.getByText("Cedar Park")).toBeVisible();
  await expect(dropdown.getByText(/Other: Adding my partner/)).toBeVisible();
  await page.keyboard.press("Escape");
  await expect(dropdown).toHaveCount(0);
});

test("a booking the backend no longer has is cleaned up instead of getting stuck", async ({ page }) => {
  await page.goto("/");
  await page.getByRole("button", { name: "Explore an appointment" }).click();
  const panel = page.getByRole("region", { name: "Appointment booking" });
  await page.getByLabel("Choose a branch").selectOption("maple");
  await panel.getByRole("button", { name: "Next: choose a time" }).click();
  await page.getByRole("radio", { name: "09:00" }).check();
  await panel.getByRole("button", { name: "Next: review" }).click();
  await panel.getByRole("button", { name: "Confirm simulated booking" }).click();
  await expect(panel.getByText("Your demo visit is planned.")).toBeVisible();
  // Pretend the demo data was reset on the server.
  await page.route("**/appointments/*/cancel", (route) =>
    route.fulfill({
      status: 404,
      contentType: "application/json",
      body: JSON.stringify({ error: { code: "booking_not_found", message: "We couldn't find that appointment.", field_errors: null } }),
    }),
  );
  const list = panel.getByRole("region", { name: "Your appointments" });
  await list.getByRole("button", { name: /Cancel Maple Square at 09:00/ }).click();
  await expect(list).toHaveCount(0);
  await expect(page.getByRole("button", { name: /^My appointments:/ })).toHaveAccessibleName(/0 booked/);
});

test("My appointments dropdown: Go to, Change and Cancel take you straight there", async ({ page }) => {
  await page.goto("/");
  await page.getByRole("button", { name: "Explore an appointment" }).click();
  const panel = page.getByRole("region", { name: "Appointment booking" });
  await page.getByLabel("Choose a branch").selectOption("maple");
  for (const [index, time] of ["10:30", "11:30"].entries()) {
    if (index > 0) await panel.getByRole("button", { name: "Book another appointment" }).click();
    await panel.getByRole("button", { name: "Next: choose a time" }).click();
    await page.getByRole("radio", { name: time }).check();
    await panel.getByRole("button", { name: "Next: review" }).click();
    await panel.getByRole("button", { name: "Confirm simulated booking" }).click();
    await expect(panel.getByText("Your demo visit is planned.")).toBeVisible();
  }
  const badge = page.getByRole("button", { name: /^My appointments:/ });
  const dropdown = page.getByRole("region", { name: "My appointments list" });

  // "Go to my appointments" scrolls to the list and focuses it.
  await page.mouse.wheel(0, -4000);
  await badge.click();
  await dropdown.getByRole("button", { name: "Go to my appointments" }).click();
  const list = page.getByRole("region", { name: "Your appointments" });
  await expect(list).toBeInViewport();
  await expect(list).toBeFocused();

  // "Change" opens the form in change mode.
  await badge.click();
  await dropdown.getByRole("button", { name: /Change Maple Square at 10:30/ }).click();
  await expect(panel.getByText(/Changing your appointment at/)).toBeInViewport();

  // "Cancel" cancels right from the header.
  await badge.click();
  await dropdown.getByRole("button", { name: /Cancel Maple Square at 11:30/ }).click();
  await expect(badge).toHaveAccessibleName(/1 booked/);
  await expect(page.getByRole("log").getByText(/at 11:30 is cancelled/)).toHaveCount(1);
});
