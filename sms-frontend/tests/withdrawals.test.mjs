// Uses the real local withdrawal API with a disposable database.
// WITHDRAWAL_TEST_API must identify the synthetic fixture server.
import assert from "node:assert/strict";
import { createRequire } from "node:module";
import { test } from "node:test";

const api = process.env.WITHDRAWAL_TEST_API;
const frontend = process.env.EXAM_TEST_FRONTEND || "http://127.0.0.1:3107";

test("class selection, withdrawal, details, clearance and reversal use real APIs", { skip: !api }, async () => {
  assert.equal(new URL(api).hostname, "127.0.0.1");
  assert.equal(new URL(frontend).hostname, "127.0.0.1");
  assert.deepEqual(await (await fetch(api + "/__withdrawal_test_fixture__")).json(),
    { disposable: true, module: "student-withdrawals" });
  const previous = await (await fetch(api + "/students/withdrawals")).json();
  for (const record of previous.items) {
    if (record.status === "withdrawn") {
      await fetch(api + "/students/withdrawals/" + record.id + "/reverse", {
        method: "POST", headers: { "content-type": "application/json" },
        body: JSON.stringify({ reversal_reason: "Reset disposable browser fixture" }),
      });
    }
  }
  const { chromium } = createRequire(import.meta.url)(process.env.EXAM_TEST_PLAYWRIGHT || "playwright");
  const browser = await chromium.launch({ executablePath: process.env.EXAM_TEST_CHROMIUM });
  try {
    const context = await browser.newContext();
    const user = { id: 1, org_id: 1, org_role: "admin", full_name: "Test Admin" };
    await context.addInitScript(user => {
      localStorage.setItem("auth-storage", JSON.stringify({
        state: { user, token: "disposable-test", refreshToken: "disposable-test", expiresAt: Date.now() + 3600000 }, version: 0,
      }));
    }, user);
    const failures = [];
    await context.route("**/*", async route => {
      const url = new URL(route.request().url());
      if (url.origin === frontend) return route.continue();
      try {
        const response = await route.fetch({ url: api + url.pathname + url.search });
        if (response.status() >= 400) failures.push(url.pathname + " " + response.status());
        await route.fulfill({ response, headers: { ...response.headers(), "access-control-allow-origin": frontend } });
      } catch { await route.abort(); }
    });
    const page = await context.newPage();
    page.setDefaultTimeout(15000);
    const errors = [];
    page.on("pageerror", error => errors.push(error.message));
    await page.goto(frontend + "/students/withdrawals");
    await page.getByRole("button", { name: "Record withdrawal", exact: true }).click();
    const form = page.getByRole("dialog", { name: "Record student withdrawal", exact: true });
    await form.getByLabel("Class and section", { exact: true }).selectOption("1");
    await form.getByLabel("Student", { exact: true }).selectOption("1");
    await form.locator('input[type="date"]').nth(1).fill(new Date().toISOString().slice(0, 10));
    await form.locator("select").nth(2).selectOption("Relocation");
    await form.getByRole("button", { name: "Review withdrawal" }).click();
    await page.getByRole("button", { name: "Confirm withdrawal", exact: true }).click();
    await form.waitFor({ state: "hidden" });
    await page.getByRole("button", { name: "View Amina Khan", exact: true }).first().click();
    const details = page.getByRole("dialog", { name: "Withdrawal details", exact: true });
    await Promise.all([
      page.waitForResponse(response => response.url().endsWith("/clearance") && response.request().method() === "PATCH"),
      details.getByLabel("Fees", { exact: true }).check(),
    ]);
    await details.getByRole("button", { name: "Reverse withdrawal" }).click();
    await page.getByRole("dialog", { name: "Reverse withdrawal", exact: true }).getByRole("textbox").fill("Family cancelled transfer");
    await page.getByRole("button", { name: "Confirm reversal", exact: true }).click();
    await details.waitFor({ state: "hidden" });
    await page.getByText("Reversed", { exact: true }).last().waitFor();
    await page.setViewportSize({ width: 390, height: 844 });
    await page.getByRole("button", { name: "View details", exact: true }).first().waitFor();
    // The dashboard shell animates its sidebar margin at this breakpoint.
    // Measure the settled responsive layout.
    await page.evaluate(async () => {
      await new Promise(requestAnimationFrame);
      await Promise.all(document.getAnimations()
        .filter(animation => animation.effect?.getComputedTiming().iterations !== Infinity)
        .map(animation => animation.finished.catch(() => {})));
    });
    const overflow = await page.evaluate(() => [...document.querySelectorAll("body *")]
      .filter(element => { const rect = element.getBoundingClientRect(); return rect.width > 0 && rect.right > innerWidth + 1; })
      .map(element => element.tagName + "." + element.className));
    assert.deepEqual(overflow, []);
    assert.deepEqual(errors, []);
    assert.deepEqual(failures, []);
  } finally { await browser.close(); }
});
