import { test, expect } from "vitest";
import { filterSuppliers, normalizeSupplier } from "./SupplierInput";
const row = (name: string, code = "1", tax_id = "") => ({
  code,
  name,
  tax_id,
  source: "Fiscal",
  notes_count: 1,
});
test("normalizes accents and searches word fragments without a forced choice", () => {
  const rows = [row("DISTRIBUIDORA SÃO JOÃO"), row("FORNECEDOR DEMONSTRACAO")];
  expect(filterSuppliers(rows, "sao jo")).toEqual([rows[0]]);
  expect(filterSuppliers(rows, "n")).toEqual([]);
  expect(filterSuppliers(rows, "fornecedor demo")).toEqual([rows[1]]);
  expect(normalizeSupplier("SÃO-JOÃO")).toBe("sao joao");
});
test("limits the visible suggestions and permits tax ID search", () => {
  expect(
    filterSuppliers(
      Array.from({ length: 15 }, (_, i) => row("FORNECEDOR EXEMPLO " + i, "" + i)),
      "fornecedor_exemplo",
    ),
  ).toHaveLength(8);
  expect(
    filterSuppliers([row("Empresa", "1", "12345678000190")], "123456"),
  ).toHaveLength(1);
});
