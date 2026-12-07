import { test, expect } from "vitest";
import {
  cents,
  maskMoney,
  maskDate,
  history,
  blankForm,
  totals,
  withinPaymentDates,
  part,
} from "./domain";
test('payment dates include both endpoints and support open ranges without timezone shifts',()=>{
  expect(withinPaymentDates('2026-11-01','2026-11-01','2026-11-30')).toBe(true);
  expect(withinPaymentDates('2026-11-30','2026-11-01','2026-11-30')).toBe(true);
  expect(withinPaymentDates('2026-10-31','2026-11-01','2026-11-30')).toBe(false);
  expect(withinPaymentDates('2026-12-01','2026-11-01','2026-11-30')).toBe(false);
  expect(withinPaymentDates('2026-11-15','2026-11-15','2026-11-15')).toBe(true);
  expect(withinPaymentDates('2026-11-15','','2026-11-15')).toBe(true);
  expect(withinPaymentDates('2026-11-15','2026-11-15','')).toBe(true);
  expect(withinPaymentDates(null,'2026-11-01','')).toBe(false);
  expect(withinPaymentDates(null,'','')).toBe(true);
  expect(withinPaymentDates('2026-11-15','2026-11-30','2026-11-01')).toBe(false);
});
test("money preserves cents while typing and avoids floating point totals", () => {
  expect(maskMoney("10150")).toBe("101,50");
  expect(cents("10.150,00")).toBe(1015000);
  expect(maskMoney("")).toBe("");
  expect(maskMoney("100")).toBe("1,00");
});
test("date separates progressively", () => {
  expect(maskDate("02102026")).toBe("02/10/2026");
  expect(maskDate("021")).toBe("02/1");
  expect(maskDate("02102026123")).toBe("02/10/2026");
});
test("history has no blank separators", () => {
  expect(
    history({
      ...blankForm(),
      supplier_name: "FORNECEDOR EXEMPLO",
      document: "158247",
      description: "PARCELA 1/3",
    }),
  ).toBe("NF 158247 - FORNECEDOR EXEMPLO - PARCELA 1/3");
  expect(history({ ...blankForm(), supplier_name: "FORNECEDOR EXEMPLO" })).toBe("FORNECEDOR EXEMPLO");
});
test("payment closes both sides against paid total", () => {
  const rows = [
    { ...part(), amount: "100,00" },
    { ...part(), amount: "1,50" },
    { ...part("credit"), amount: "101,50" },
  ];
  expect(totals(rows, 10150).balanced).toBe(true);
  rows[2].amount = "100,00";
  expect(totals(rows, 10150).balanced).toBe(false);
  expect(totals([], 0).balanced).toBe(false);
});
