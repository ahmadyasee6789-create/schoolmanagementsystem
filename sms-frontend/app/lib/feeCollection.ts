export type PeriodType = "monthly" | "quarterly" | "half_yearly" | "yearly" | "custom" | "advance_only";
const counts = { monthly: 1, quarterly: 3, half_yearly: 6, yearly: 12 };
const monthPattern = /^(?!0000)\d{4}-(0[1-9]|1[0-2])$/;

export function billingPeriods(type: PeriodType, start: string, custom: string[]): string[] | null {
  if (type === "advance_only") return [];
  if (type === "custom") {
    if (!custom.length || custom.length > 120 || custom.some((month) => !monthPattern.test(month))
      || new Set(custom).size !== custom.length) return null;
    return [...custom].sort();
  }
  if (!monthPattern.test(start)) return null;
  const [year, month] = start.split("-").map(Number);
  const periods = Array.from({ length: counts[type] }, (_, index) => {
    const ordinal = month - 1 + index;
    return `${String(year + Math.floor(ordinal / 12)).padStart(4, "0")}-${String(ordinal % 12 + 1).padStart(2, "0")}`;
  });
  return periods.every((period) => monthPattern.test(period)) ? periods : null;
}

export function collectionMoney(input: string): string | null {
  if (input === "") return "0.00";
  if (!/^\d{1,12}(\.\d{1,2})?$/.test(input)) return null;
  const [whole, fraction = ""] = input.split(".");
  return `${whole}.${fraction.padEnd(2, "0")}`;
}

export function moneyPaisa(value: string): bigint {
  const normalized = collectionMoney(value);
  if (normalized === null) throw new Error("Invalid monetary amount");
  const [whole, fraction] = normalized.split(".");
  return BigInt(whole) * BigInt(100) + BigInt(fraction);
}

export function formatPaisa(value: bigint): string {
  const whole = (value / BigInt(100)).toString().replace(/\B(?=(\d{3})+(?!\d))/g, ",");
  return `Rs ${whole}.${(value % BigInt(100)).toString().padStart(2, "0")}`;
}

export function staleCollectionPreview(status: number | undefined, detail: unknown): boolean {
  return status === 409 && (
    detail === "Preview is stale; request a fresh preview before confirming"
    || detail === "Preview is no longer valid; request a fresh preview before confirming"
  );
}


/** Calendar-month overlap is inclusive, matching backend billing validation. */
export function sessionBillingPeriods(start?: string, end?: string): { value: string; label: string }[] {
  if (!start || !end || !/^\d{4}-\d{2}-\d{2}$/.test(start) || !/^\d{4}-\d{2}-\d{2}$/.test(end) || start >= end) return [];
  const first = new Date(`${start}T00:00:00Z`);
  const last = new Date(`${end}T00:00:00Z`);
  if (!Number.isFinite(first.getTime()) || !Number.isFinite(last.getTime()) || first.toISOString().slice(0, 10) !== start || last.toISOString().slice(0, 10) !== end) return [];
  const options: { value: string; label: string }[] = [];
  first.setUTCDate(1);
  while (first <= last) {
    options.push({ value: first.toISOString().slice(0, 7), label: first.toLocaleDateString("en-GB", { month: "long", year: "numeric", timeZone: "UTC" }) });
    first.setUTCMonth(first.getUTCMonth() + 1);
  }
  return options;
}

export function billingPeriodLabel(period: string): string {
  if (!monthPattern.test(period)) return period;
  return new Date(`${period}-01T00:00:00Z`).toLocaleDateString("en-GB", { month: "long", year: "numeric", timeZone: "UTC" });
}
