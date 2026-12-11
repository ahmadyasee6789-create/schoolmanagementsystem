import assert from "node:assert/strict";
import { test } from "node:test";
import { collectionMoney, moneyPaisa, formatPaisa } from "../app/lib/feeCollection.ts";

test("money is parsed and summed in exact paisa", () => {
  assert.equal(collectionMoney("0.1"), "0.10");
  assert.equal(formatPaisa(moneyPaisa("0.10") + moneyPaisa("0.20")), "Rs 0.30");
  assert.equal(formatPaisa(moneyPaisa("999999999999.99")), "Rs 999,999,999,999.99");
});
