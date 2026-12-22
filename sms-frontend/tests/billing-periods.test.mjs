import { test } from "node:test";
import assert from "node:assert/strict";
import { sessionBillingPeriods, billingPeriodLabel, billingPeriods } from "../app/lib/feeCollection.ts";

test("session periods include partial months and cross calendar years", () => {
  const options = sessionBillingPeriods("2026-04-15", "2027-03-10");
  assert.equal(options.length, 12);
  assert.deepEqual(options[0], { value: "2026-04", label: "April 2026" });
  assert.deepEqual(options.at(-1), { value: "2027-03", label: "March 2027" });
});
test("repeated month names retain separate year identities", () => {
  const options = sessionBillingPeriods("2026-04-01", "2027-04-30");
  assert.equal(options.length, 13);
  assert.equal(options.filter(option => option.label.startsWith("April")).length, 2);
  assert.equal(billingPeriodLabel("2027-04"), "April 2027");
  assert.equal(billingPeriodLabel("April"), "April");
});
test("invalid or unavailable session dates cannot offer billing months", () => {
  assert.deepEqual(sessionBillingPeriods(), []);
  assert.deepEqual(sessionBillingPeriods("2026-02-30", "2027-03-31"), []);
  assert.deepEqual(sessionBillingPeriods("2027-04-01", "2026-04-01"), []);
});
test("advance collection keeps exact future periods across December", () => {
  assert.deepEqual(billingPeriods("quarterly", "2026-12", []), ["2026-12", "2027-01", "2027-02"]);
});
