export type Company = {
  id: number;
  name: string;
  tax_id: string;
  external_code: string;
};
export type Plan = { id: number; name: string; external_id?: string; synced_at?: string };
export type Book = { id: number; name: string; period: string; mode: string };
export type Account = {
  code: string;
  description: string;
  kind: string;
  active: boolean;
  verified: boolean;
};
export type Settings = {
  host: string;
  port: number;
  dbname: string;
  user: string;
  sslmode: string;
};
export type Part = {
  key: string;
  side: "debit" | "credit";
  code: string;
  amount: string;
  name: string;
  document: string;
};
export type Form = {
  payment_date: string;
  supplier_name: string;
  document: string;
  description: string;
  bank_name: string;
  amount: string;
  reviewed: boolean;
  internal_comment: string;
};
export type Payment = {
  id: number;
  revision: number;
  revisions: Record<string, number>;
  editable: boolean;
  form: Form;
  parts: Omit<Part, "key">[];
};
export type Entry = {
  installment?: {id:number;number:number;total:number;amount_cents:number;invoice_cents:number};
  period: string;
  id: number;
  payment_date: string;
  supplier_name: string;
  document: string;
  description: string;
  amount_cents: number;
  bank_name: string;
  reviewed: boolean;
  revision?: number;
  group_id: string;
};
export const cents = (s: string) => {
  const raw = s.replace(/\D/g, "");
  return Number(raw || 0);
};
export const money = (n: number) =>
  new Intl.NumberFormat("pt-BR", {
    minimumFractionDigits: 2,
    maximumFractionDigits: 2,
  }).format(n / 100);
export const currency = (n: number) => "R$ " + money(n);
export const maskMoney = (s: string) =>
  s.replace(/\D/g, "") ? money(cents(s)) : "";
export const maskDate = (s: string) =>
  s
    .replace(/\D/g, "")
    .slice(0, 8)
    .replace(/^(\d{2})(\d)/, "$1/$2")
    .replace(/^(\d{2}\/\d{2})(\d)/, "$1/$2");
export const isoToDate = (s: string) =>
  /^\d{4}-\d{2}-\d{2}$/.test(s) ? s.split("-").reverse().join("/") : s;
export function withinPaymentDates(value: string | null | undefined, from: string, to: string) {
  if (!from && !to) return true;
  if (from && to && from > to) return false;
  const day = (value || '').slice(0,10);
  if (!/^\d{4}-\d{2}-\d{2}$/.test(day)) return false;
  return (!from || day >= from) && (!to || day <= to);
}
export const history = (f: Form) =>
  [
    f.document.trim() ? "NF " + f.document.trim() : "",
    f.supplier_name.trim(),
    f.description.trim(),
  ]
    .filter(Boolean)
    .join(" - ");
export const blankForm = (): Form => ({
  payment_date: new Date().toLocaleDateString("pt-BR"),
  supplier_name: "",
  document: "",
  description: "",
  bank_name: "",
  amount: "",
  reviewed: false,
  internal_comment: "",
});
export const part = (side: "debit" | "credit" = "debit"): Part => ({
  key: crypto.randomUUID(),
  side,
  code: "",
  amount: "",
  name: "",
  document: "",
});
export function totals(parts: Part[], paid: number) {
  const debit = parts
      .filter((p) => p.side === "debit")
      .reduce((s, p) => s + cents(p.amount), 0),
    credit = parts
      .filter((p) => p.side === "credit")
      .reduce((s, p) => s + cents(p.amount), 0);
  return {
    debit,
    credit,
    difference: paid - debit,
    balanced: paid > 0 && debit === paid && credit === paid,
  };
}
