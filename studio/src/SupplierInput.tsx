import { useEffect, useId, useMemo, useRef, useState } from "react";
import { Search, Loader2, Check, RefreshCw } from "lucide-react";
import { api } from "./api";
import type { Settings } from "./domain";
type Supplier = {
  code: string;
  name: string;
  tax_id: string;
  notes_count: number;
  source: string;
};
type Catalog = { suppliers: Supplier[]; truncated: boolean };
const catalogs = new Map<string, Catalog>();
export function normalizeSupplier(s: string) {
  return s
    .normalize("NFD")
    .replace(/[\u0300-\u036f]/g, "")
    .toLocaleLowerCase("pt-BR")
    .replace(/[^\p{L}\p{N}]+/gu, " ")
    .trim();
}
export function filterSuppliers(rows: Supplier[], value: string) {
  const terms = normalizeSupplier(value).split(" ").filter(Boolean);
  if (normalizeSupplier(value).length < 2) return [];
  return rows
    .filter((r) =>
      terms.every((t) =>
        normalizeSupplier(r.name + " " + r.tax_id).includes(t),
      ),
    )
    .sort(
      (a, b) =>
        Number(normalizeSupplier(b.name).startsWith(normalizeSupplier(value))) -
          Number(
            normalizeSupplier(a.name).startsWith(normalizeSupplier(value)),
          ) || a.name.localeCompare(b.name, "pt-BR"),
    )
    .slice(0, 8);
}
export function clearSupplierCatalogs() {
  catalogs.clear();
}
export default function SupplierInput({
  value,
  onChange,
  onSearch,
  company,
  plan,
  externalCode,
  settings,
  password,
  cacheKey,
}: {
  value: string;
  onChange: (s: string) => void;
  onSearch: () => void;
  company: number;
  plan: number;
  externalCode?: string;
  settings?: Settings;
  password: string;
  cacheKey: string;
}) {
  const id = useId(),
    [focused, setFocused] = useState(false),
    [local, setLocal] = useState<Supplier[]>([]),
    [catalog, setCatalog] = useState<Catalog | null>(null),
    [loading, setLoading] = useState(false),
    [error, setError] = useState(""),
    [retry, setRetry] = useState(0),
    [active, setActive] = useState(-1),
    [dismissed, setDismissed] = useState(false);
  const credentialRef = useRef(password);
  credentialRef.current = password;
  useEffect(() => {
    let alive = true;
    setLocal([]);
    setCatalog(null);
    setError("");
    setDismissed(false);
    setActive(-1);
    api<Supplier[]>("local_suppliers", { company, plan })
      .then((r) => {
        if (alive) setLocal(r);
      })
      .catch(() => {});
    return () => {
      alive = false;
    };
  }, [company, plan, cacheKey]);
  const load =
    focused &&
    normalizeSupplier(value).length >= 2 &&
    !!password &&
    !!externalCode;
  useEffect(() => {
    if (!load) return;
    const hit = catalogs.get(cacheKey);
    if (hit) {
      setCatalog(hit);
      return;
    }
    let alive = true;
    setError("");
    const timer = window.setTimeout(() => {
      setLoading(true);
      api<Catalog>("fiscal_suppliers", {
        company,
        plan,
        settings,
        password: credentialRef.current,
      })
        .then((result) => {
          if (alive) {
            catalogs.set(cacheKey, result);
            setCatalog(result);
          }
        })
        .catch((e) => {
          if (alive) setError(String(e));
        })
        .finally(() => {
          if (alive) setLoading(false);
        });
    }, 350);
    return () => {
      alive = false;
      clearTimeout(timer);
      setLoading(false);
    };
  }, [load, cacheKey, retry]);
  const rows = useMemo(() => {
    const fiscalRows = catalog?.suppliers || [];
    const fiscalNames = new Set(
      fiscalRows.map((row) => normalizeSupplier(row.name)),
    );
    const merged = new Map<string, Supplier>();
    for (const row of [
      ...local.filter((row) => !fiscalNames.has(normalizeSupplier(row.name))),
      ...fiscalRows,
    ])
      merged.set(
        normalizeSupplier(row.name) + "|" + row.tax_id.replace(/\D/g, ""),
        row,
      );
    return filterSuppliers([...merged.values()], value);
  }, [local, catalog, value]);
  useEffect(() => setActive(-1), [rows]);
  useEffect(() => {
    if (active >= 0)
      document
        .getElementById(id + "-" + active)
        ?.scrollIntoView({ block: "nearest" });
  }, [active, id]);
  const open = focused && !dismissed && normalizeSupplier(value).length >= 2;
  function choose(row: Supplier) {
    onChange(row.name);
    setDismissed(true);
    setActive(-1);
  }
  return (
    <div className="supplier-complete">
      <div className="input-action">
        <input
          aria-label="Fornecedor"
          role="combobox"
          aria-autocomplete="list"
          aria-expanded={open && rows.length > 0}
          aria-controls={id}
          aria-activedescendant={
            open && active >= 0 && rows[active] ? id + "-" + active : undefined
          }
          autoComplete="off"
          name="supplier"
          required
          placeholder="Comece a digitar o fornecedor"
          value={value}
          onFocus={() => setFocused(true)}
          onBlur={() => {
            setFocused(false);
            setActive(-1);
          }}
          onChange={(e) => {
            onChange(e.target.value);
            setActive(-1);
            setDismissed(false);
          }}
          onKeyDown={(e) => {
            if (open && rows.length && e.key === "ArrowDown") {
              e.preventDefault();
              e.stopPropagation();
              setActive((n) => (n + 1) % rows.length);
            } else if (
              open &&
              rows.length &&
              e.key === "ArrowUp" &&
              active >= 0
            ) {
              e.preventDefault();
              e.stopPropagation();
              setActive((n) => (n - 1 + rows.length) % rows.length);
            } else if (
              open &&
              e.key === "Enter" &&
              active >= 0 &&
              rows[active]
            ) {
              e.preventDefault();
              e.stopPropagation();
              choose(rows[active]);
            } else if (open && e.key === "Escape") {
              e.preventDefault();
              e.stopPropagation();
              setDismissed(true);
            }
          }}
        />
        <button
          type="button"
          aria-label="Pesquisar notas por fornecedor"
          title="Notas por nome"
          onClick={onSearch}
        >
          <Search size={17} />
        </button>
      </div>
      {open && (
        <div className="supplier-popover">
          <div className="supplier-popover-title">
            <span>
              {loading ? (
                <>
                  <Loader2 className="spin" size={12} />
                  Buscando fornecedores no Fiscal…
                </>
              ) : catalog ? (
                "Fornecedores nas notas desta empresa"
              ) : (
                "Fornecedores já usados nesta empresa"
              )}
            </span>
            {catalog && <span>Fiscal</span>}
          </div>
          {rows.length > 0 && (
            <div id={id} role="listbox" aria-label="Fornecedores sugeridos">
              {rows.map((row, index) => (
                <button
                  key={row.source + row.code + row.tax_id}
                  type="button"
                  role="option"
                  id={id + "-" + index}
                  aria-selected={active === index}
                  tabIndex={-1}
                  onMouseDown={(e) => e.preventDefault()}
                  onMouseEnter={() => setActive(index)}
                  onClick={() => choose(row)}
                >
                  <span>
                    <strong>{row.name}</strong>
                    <small>
                      {row.tax_id || "Sem CNPJ no cadastro"} <span>·</span>{" "}
                      {row.source}
                      {row.notes_count
                        ? " · " + row.notes_count + " registro(s)"
                        : ""}
                    </small>
                  </span>
                  {active === index && <Check size={14} />}
                </button>
              ))}
            </div>
          )}
          {!loading && !rows.length && !error && (
            <p>
              {catalog
                ? "Nenhum fornecedor correspondente nas notas. Você pode informar um novo nome."
                : !password
                  ? "Conecte o banco Fiscal em Configurações para sugerir os fornecedores das notas."
                  : !externalCode
                    ? "Vincule esta empresa ao Alterdata em Configurações."
                    : "Continue digitando ou informe um novo fornecedor."}
            </p>
          )}
          {error && (
            <div className="supplier-error">
              <span>
                Não foi possível consultar o Fiscal. Os nomes locais continuam
                disponíveis.
              </span>
              <button
                type="button"
                title={error}
                onMouseDown={(e) => e.preventDefault()}
                onClick={() => setRetry((n) => n + 1)}
              >
                <RefreshCw size={12} />
                Tentar novamente
              </button>
            </div>
          )}
          {catalog?.truncated && (
            <p>
              Catálogo parcial. Use a lupa para uma pesquisa fiscal completa.
            </p>
          )}
          <div className="supplier-popover-help">
            ↓ ↑ para navegar <span>·</span> Enter para escolher <span>·</span>{" "}
            Você pode digitar outro nome
          </div>
        </div>
      )}
    </div>
  );
}
