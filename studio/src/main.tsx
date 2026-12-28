import PaymentReports from './PaymentReports';
import LinksWorkspace from './LinksWorkspace';
import { AppUpdater } from './AppUpdater';
import React, { useEffect, useRef, useState, useMemo, useId } from "react";
import { createRoot } from "react-dom/client";
import {
  Plus,
  Search,
  ArrowLeft,
  ArrowUpRight,
  ChevronRight,
  Check,
  CheckCircle2,
  X,
  Trash2,
  Settings2,
  ShieldCheck,
  Layers3,
  Loader2,
  Download,
  FileText,
  Link2,
  ArrowRight,
  Unplug,
  Building2,
  RefreshCw,
  MoreHorizontal,
  Info,
  Eye,
  Bot,
  GripVertical,
} from "lucide-react";
import {
  save as saveFile,
  open as openFile,
  confirm as confirmNative,
} from "@tauri-apps/plugin-dialog";
import { api } from "./api";
import DocumentInput from "./DocumentInput";
import PaymentInlinePreview,{PaymentPreviewToggle} from "./PaymentInlinePreview";
import PaymentReviewButton from "./PaymentReviewButton";
import ExportPaymentsDialog,{type ExportSelection} from "./ExportPaymentsDialog";
import "./payment-review.css";
import FiscalSelectedNotes from "./FiscalSelectedNotes";
import FiscalSortHeader,{type FiscalSort} from "./FiscalSortHeader";
import {usePartReorder} from "./usePartReorder";
import {replacePaymentCredit} from "./payment-bank-parts";
import InstallmentHistory from "./InstallmentHistory";
import InstallmentDialog,{type InstallmentConfig} from "./InstallmentDialog";
import PaymentWindow from "./PaymentWindow";
import {WorksWheel} from "./components/ui/works-wheel";
import OverviewCards from "./OverviewCards";
import Contia from "./Guia";
import ContiaWelcome from "./components/ContiaWelcome";
import RulesWorkspace from "./RulesWorkspace";
import CompanySwitcher from "./CompanySwitcher";
import DateRangeField from "./DateRangeField";
import Intercompany, { PayerPreview, type Relation } from "./Intercompany";
import LumenSettings,{emptyLumen,type LumenStatus} from "./LumenSettings";
import { invoke } from "@tauri-apps/api/core";
import {
  type Company,
  type Plan,
  type Book,
  type Account,
  type Part,
  type Form,
  type Payment,
  type Entry,
  type Settings,
  cents,
  money,
  currency,
  maskMoney,
  maskDate,
  isoToDate,
  withinPaymentDates,
  history,
  blankForm,
  part,
  totals,
} from "./domain";
import SupplierInput, { clearSupplierCatalogs } from "./SupplierInput";
import "./style.css";
import "./payment-workspace.css";
import "./aden-theme.css";
import "./neon-theme.css";
import "./payment-card-layout.css";
import "./payment-experience.css";
import "./database-login.css";
import "./fiscal-selection.css";
import "./part-reorder.css";

function Modal({
  title,
  subtitle,
  children,
  onClose,
  wide = false,
}: {
  title: string;
  subtitle?: string;
  children: React.ReactNode;
  onClose: () => void;
  wide?: boolean;
}) {
  const ref = useRef<HTMLDialogElement>(null);
  const titleId = useId();
  useEffect(() => {
    ref.current?.showModal();
    return () => ref.current?.close();
  }, []);
  return (
    <dialog
      ref={ref}
      aria-labelledby={titleId}
      className={wide ? "wide" : ""}
      onCancel={(e) => {
        e.preventDefault();
        onClose();
      }}
      onClick={(e) => {
        if (e.target === ref.current) onClose();
      }}
    >
      <div className="modal-head">
        <div>
          <h2 id={titleId}>{title}</h2>
          {subtitle && <p>{subtitle}</p>}
        </div>
        <button className="icon" aria-label="Fechar" onClick={onClose}>
          <X size={20} />
        </button>
      </div>
      {children}
    </dialog>
  );
}
function Field({
  label,
  children,
  className = "",
}: {
  label: string;
  children: React.ReactNode;
  className?: string;
}) {
  return (
    <label className={"field " + className}>
      <span>{label}</span>
      {children}
    </label>
  );
}
function App() {
  useEffect(()=>{
    if((window as any).__TAURI_INTERNALS__)void import('@tauri-apps/api/window').then(({getCurrentWindow})=>getCurrentWindow().setTheme('dark')).catch(()=>{});
  },[]);
  const [companies, setCompanies] = useState<Company[]>([]),
    [company, setCompany] = useState(0),
    [plans, setPlans] = useState<Plan[]>([]),
    [plan, setPlan] = useState(0),
    [books, setBooks] = useState<Book[]>([]),
    [book, setBook] = useState(0),
    [allMonths, setAllMonths] = useState(true),
    [accounts, setAccounts] = useState<Account[]>([]),
    [banks, setBanks] = useState<any[]>([]);
  const [page, setPage] = useState<"list" | "form" | "settings" | "guia" | "rules" | "installments" | "links" | "reports">("guia"),
    [entries, setEntries] = useState<Entry[]>([]),
    [filter, setFilter] = useState(""),
    [dateFrom,setDateFrom]=useState(''),
    [dateTo,setDateTo]=useState(''),
    [form, setForm] = useState<Form>(blankForm),
    [parts, setParts] = useState<Part[]>([part(), part("credit")]),
    [editing, setEditing] = useState<Payment | null>(null),
    [dirty, setDirty] = useState(false),
    [retained, setRetained] = useState(true),
    [requestId, setRequestId] = useState(crypto.randomUUID());
  const [partDetails, setPartDetails] = useState<string[]>([]);
  const partReorder=usePartReorder(parts,setParts,()=>setDirty(true));
  const [selectedFiscalNote,setSelectedFiscalNote]=useState<any>(null);
  const [selectedFiscalNotes,setSelectedFiscalNotes]=useState<any[]>([]);
  const [fiscalSelection,setFiscalSelection]=useState<any[]>([]);
  const [installment,setInstallment]=useState<InstallmentConfig|null>(null);
  useEffect(()=>{setSelectedFiscalNote(null);setSelectedFiscalNotes([]);setFiscalSelection([]);setInstallment(null);},[company,plan]);
  const dateToInput=useRef<HTMLInputElement>(null);
  const [highlightedPayment,setHighlightedPayment]=useState<number|null>(null);
  useEffect(()=>{
    if(page!=='list'||!highlightedPayment)return;
    const row=document.querySelector(`[data-payment-id="${highlightedPayment}"]`);
    if(!row)return;
    const frame=requestAnimationFrame(()=>row.scrollIntoView({behavior:'smooth',block:'center'}));
    const timer=window.setTimeout(()=>setHighlightedPayment(current=>current===highlightedPayment?null:current),4200);
    return()=>{cancelAnimationFrame(frame);window.clearTimeout(timer);};
  },[page,highlightedPayment,entries,filter,dateFrom,dateTo]);
  const [lumen,setLumen]=useState<LumenStatus>(emptyLumen);
  const [lumenStarting,setLumenStarting]=useState(true);
  const [portfolio,setPortfolio]=useState('all');
  const selectableCompanies=companies.filter(c=>portfolio!=='lumen'||lumen.wallet_company_ids.includes(c.id));
  function applyLumen(result:LumenStatus){
    setLumen(result);
    if(portfolio==='lumen'&&!result.wallet_company_ids.includes(company)){
      reset();setCompany(result.wallet_company_ids[0]||0);setPage('settings');
    }
  }
  const [planLoading,setPlanLoading]=useState(false);
  const [expandedPayments,setExpandedPayments]=useState<Set<number>>(new Set());
  const [deleteMonth,setDeleteMonth]=useState("");
  const [exportDialog,setExportDialog]=useState(false);
  useEffect(()=>{setExpandedPayments(new Set());},[company,plan,entries]);
  const [welcomeRevealed,setWelcomeRevealed]=useState(false);
  const [paymentStep,setPaymentStep]=useState(0);
  const [relation, setRelation] = useState<Relation | null>(null);
  const bankResolution=useRef({bank:'',credit:''}),ruleResolution=useRef({bank:''});
  const [bankChecking,setBankChecking]=useState(false),[bankCheckError,setBankCheckError]=useState('');
  function updateBankStatus(checking:boolean,error:string){setBankChecking(checking);setBankCheckError(error);}
  function updateRelation(value: Relation | null, credit?:string) {
    setRelation(value);
    const code=value?.current_credit || credit;
    const bankChanged=bankResolution.current.bank!==form.bank_name;
    const previousCredit=bankResolution.current.credit;
    if(code&&bankChanged)setParts(rows=>replacePaymentCredit(rows,code,previousCredit));
    else if (code) setParts(rows => rows.filter(p => p.side === "credit").length === 1
      ? rows.map(p => p.side === "credit" && (value?.company || !p.code.trim()) ? {...p, code} : p) : rows);
    bankResolution.current={bank:form.bank_name,credit:code||''};
    setDirty(true);
  }
  const [loading, setLoading] = useState(true),
    [busy, setBusy] = useState(""),
    [error, setError] = useState(""),
    [toast, setToast] = useState(""),
    [modal, setModal] = useState(""),
    [query, setQuery] = useState(""),
    [accountTarget, setAccountTarget] = useState(""),
    [fiscal, setFiscal] = useState<any>(null),
    [fiscalQuery, setFiscalQuery] = useState(""),
    [fiscalMode, setFiscalMode] = useState<"number" | "name">("number"),
    [fiscalOffset, setFiscalOffset] = useState(0),
    [suggestions, setSuggestions] = useState<any>(null);
  const [fiscalLoading,setFiscalLoading]=useState(false),[fiscalError,setFiscalError]=useState('');
  const fiscalGeneration=useRef(0),fiscalTimer=useRef<number|undefined>(undefined);
  const [profiles, setProfiles] = useState<Record<string, Settings>>({}),
    [passwords, setPasswords] = useState<Record<string, string>>({}),
    [connected, setConnected] = useState<Record<string, boolean>>({}),
    [externalCode, setExternalCode] = useState(""),
    [syncStart, setSyncStart] = useState(new Date().getFullYear() + "-01-01"),
    [syncEnd, setSyncEnd] = useState(new Date().toISOString().slice(0, 10)),
    [newName, setNewName] = useState(""),
    [newPeriod, setNewPeriod] = useState(new Date().toISOString().slice(0, 7));
  const [autoLogin,setAutoLogin]=useState<Record<string,boolean>>({});
  const [autoConnecting,setAutoConnecting]=useState<Record<string,boolean>>({});
  const [autoLoginErrors,setAutoLoginErrors]=useState<Record<string,string>>({});
  const credentialEpoch=useRef<Record<string,number>>({});
  const supplierSession = useMemo(
    () => crypto.randomUUID(),
    [company, plan, passwords.fiscal, passwords.contabil, profiles.fiscal],
  );
  useEffect(() => {
    clearSupplierCatalogs();
  }, [supplierSession]);
  const epoch = useRef(0),
    planCompany = useRef(0),
    formRef = useRef<HTMLFormElement>(null),
    snapshot = useRef("");
  const pendingOrigin=useRef<{id:number;company:number;plan:number;workbook:number;company_name:string;list_only?:boolean}|null>(null);
  const activeCompany = companies.find((c) => c.id === company),
    activeBook = books.find((b) => b.id === book);
  const scope = { company, plan };
  const total = totals(parts, cents(form.amount));
  const settingsPage = page === "settings" ? 'settings' : page === 'guia' ? 'guia' : page === 'reports' ? 'reports' : page === 'links' ? 'links' : page === 'rules' ? 'rules' : page === 'installments' ? 'installments' : 'payments';
  useEffect(() => {
    window.scrollTo({ top: 0, left: 0, behavior: "instant" });
  }, [settingsPage]);
  const guiaScope=useRef({company,plan});guiaScope.current={company,plan};
  async function afterGuia(result:any){
    if(result.company!==guiaScope.current.company||result.plan!==guiaScope.current.plan)return;
    const current={company:result.company,plan:result.plan};
    const context=await api('context',current);
    if(current.company!==guiaScope.current.company||current.plan!==guiaScope.current.plan)return;
    setBooks(context.workbooks);setAccounts(context.accounts);setBanks(context.banks);
    const selected=result.workbook||book||context.workbooks[0]?.id;
    if(selected){
      const rows=await api('list',{...current,workbook:selected,all_months:true});
      if(current.company!==guiaScope.current.company||current.plan!==guiaScope.current.plan)return;
      setBook(selected);setAllMonths(true);setEntries(rows.rows);
    }
    if(result.kind==='payment'||result.kind==='payment_update'){setHighlightedPayment(result.id);setFilter('');setDateFrom('');setDateTo('');setEditing(null);}
  }
  useEffect(()=>{
    if(page!=='form'||!company||!plan||relation)return;
    let active=true;
    const bankChanged=ruleResolution.current.bank!==form.bank_name;
    const timer=setTimeout(()=>void api('guia_rule_values',{company,plan,bank_name:form.bank_name,supplier_name:form.supplier_name})
      .then(result=>{if(!active)return;setParts(rows=>{
        let changed=false;
        const base=bankChanged&&result.values?.credit?replacePaymentCredit(rows,result.values.credit,bankResolution.current.credit):rows;
        if(base.some((row,index)=>row!==rows[index]))changed=true;
        const next=base.map(row=>{const code=result.values?.[row.side];if(code&&!row.code.trim()&&base.filter(p=>p.side===row.side).length===1){changed=true;return {...row,code};}return row;});
        return changed?next:rows;
      });ruleResolution.current={bank:form.bank_name};}).catch(error=>{if(active)setError(String(error));}),400);
    return()=>{active=false;clearTimeout(timer);};
  },[company,plan,page,form.bank_name,form.supplier_name,!!relation]);
  const notify = (message: string) => {
    setToast(message);
    window.setTimeout(() => setToast(""), 4500);
  };
  async function work(label: string, task: () => Promise<void>) {
    if (busy) return;
    setBusy(label);
    setError("");
    try {
      await task();
    } catch (e) {
      setError(String(e));
    } finally {
      setBusy("");
    }
  }
  async function boot() {
    const data = await api("bootstrap");
    setCompanies(data.companies);
    setProfiles(data.profiles);
    setAutoLogin(data.auto_login||{});
    for(const kind of ["contabil","fiscal"]){
      if(!data.auto_login?.[kind])continue;
      const generation=(credentialEpoch.current[kind]||0)+1;
      credentialEpoch.current[kind]=generation;
      setAutoConnecting(current=>({...current,[kind]:true}));
      void api("connection_restore",{kind}).then(result=>{
        if(credentialEpoch.current[kind]!==generation)return;
        setAutoLogin(current=>({...current,[kind]:!!result.enabled}));
        if(result.password)setPasswords(current=>({...current,[kind]:result.password}));
        setConnected(current=>({...current,[kind]:!!result.connected}));
        setAutoLoginErrors(current=>({...current,[kind]:result.error||""}));
      }).catch(()=>{
        if(credentialEpoch.current[kind]===generation)setAutoLoginErrors(current=>({...current,[kind]:"Não foi possível recuperar o login automático. Informe a senha novamente."}));
      }).finally(()=>{
        if(credentialEpoch.current[kind]===generation)setAutoConnecting(current=>({...current,[kind]:false}));
      });
    }
    return data;
  }
  async function rememberConnection(kind:string,enabled:boolean){
    credentialEpoch.current[kind]=(credentialEpoch.current[kind]||0)+1;
    setAutoConnecting(current=>({...current,[kind]:false}));
    const result=await api("connection_remember",{kind,enabled,...(enabled?{settings:profiles[kind],password:passwords[kind]}:{})});
    setAutoLogin(current=>({...current,[kind]:!!result.enabled}));
    setAutoLoginErrors(current=>({...current,[kind]:""}));
    if(result.connected)setConnected(current=>({...current,[kind]:true}));
    notify(enabled?"Login automático ativado neste computador.":"Login automático desativado. A senha salva foi removida.");
  }
  async function linkAccountingCompanies() {
    const result=await api("link_accounting_companies",{settings:profiles.contabil,password:passwords.contabil});
    setCompanies(result.companies);
    if(!company)setCompany(result.companies[0]?.id || 0);
    else {
      const available=await api<Plan[]>("plans",{company});
      planCompany.current=company;
      setPlans(available);
      setPlan(current=>available.find(p=>p.id===current&&p.external_id)?.id || available.find(p=>p.external_id)?.id || available[0]?.id || 0);
    }
    setConnected(c=>({...c,contabil:true}));
    applyLumen(await api<LumenStatus>('lumen_status'));
    if(result.warnings?.length)setError(result.warnings.join("\n"));
    notify(`${result.total} empresas vinculadas. Os planos são carregados ao acessar cada empresa.`);
  }
  useEffect(() => {
    boot()
      .then((d) => setCompany(d.companies.find((c:Company)=>c.id===Number(localStorage.getItem('aden.activeCompany')))?.id || d.companies.find((c:Company)=>c.external_code==='219')?.id || d.companies[0]?.id || 0))
      .catch((e) => setError(String(e)))
      .finally(() => setLoading(false));
  }, []);
  useEffect(()=>{
    let active=true;
    api<LumenStatus>('lumen_status').then(async result=>{
      if(!active)return;
      setLumen(result);
      if(result.configured&&!result.last_sync)result=await api<LumenStatus>('lumen_sync');
      if(active)setLumen(result);
    }).catch(e=>{if(active)setError(String(e));}).finally(()=>{if(active)setLumenStarting(false);});
    return()=>{active=false;};
  },[]);
  useEffect(()=>{if(portfolio==='lumen'&&!company&&lumen.wallet_company_ids.length)setCompany(lumen.wallet_company_ids[0]);},[portfolio,company,lumen.wallet_company_ids]);
  useEffect(() => {
    const token = ++epoch.current;
    if(pendingOrigin.current&&pendingOrigin.current.company!==company)pendingOrigin.current=null;
    setHighlightedPayment(null);
    planCompany.current=0;
    setPlan(0);
    setBook(0);
    setPlans([]);
    setBooks([]);
    setEntries([]);
    setAccounts([]);
    setEditing(null);
    setSuggestions(null);
    setFiscal(null);
    if (!company) return;
    api<Plan[]>("plans", { company })
      .then((rows) => {
        if (token !== epoch.current) return;
        planCompany.current=company;
        setPlans(rows);
        const requested=pendingOrigin.current;
        if(requested&&!rows.some(row=>row.id===requested.plan)){pendingOrigin.current=null;setError('O plano do pagamento de origem não está disponível.');}
        setPlan(requested&&rows.some(row=>row.id===requested.plan)?requested.plan:rows.find(p=>p.external_id)?.id || rows[0]?.id || 0);
      })
      .catch((e) => setError(String(e)));
  }, [company]);
  useEffect(() => {
    let active = true;
    setBooks([]);
    setAccounts([]);
    setBook(0);
    setPlanLoading(false);
    if (!plan || planCompany.current!==company) return;
    api("context", scope)
      .then(async (initial) => {
        let d=initial;
        if(active&&!d.accounts.length&&connected.contabil&&passwords.contabil&&activeCompany?.external_code){
          setPlanLoading(true);
          await api("ensure_company_plan",{...scope,settings:profiles.contabil,password:passwords.contabil});
          if(!active)return;
          d=await api("context",scope);
        }
        if (!active) return;
        setBooks(d.workbooks);
        setAccounts(d.accounts);
        setBanks(d.banks);
        const requested=pendingOrigin.current;
        if(requested&&!d.workbooks.some((row:Book)=>row.id===requested.workbook)){pendingOrigin.current=null;setError('A planilha do pagamento de origem não está disponível.');}
        setBook(requested&&d.workbooks.some((row:Book)=>row.id===requested.workbook)?requested.workbook:
          [...d.workbooks].filter((b: Book) => b.mode === "manual").sort((a:Book,b:Book)=>b.period.localeCompare(a.period)||b.id-a.id)[0]?.id ||
            d.workbooks[0]?.id ||
            0,
        );
      })
      .catch((e) => {if(active)setError(String(e));})
      .finally(()=>{if(active)setPlanLoading(false);});
    return () => {
      active = false;
    };
  }, [company, plan, connected.contabil, passwords.contabil, profiles.contabil, activeCompany?.external_code]);
  useEffect(() => {
    let active = true;
    setEntries([]);
    if (!book || planCompany.current!==company) return;
    api("list", { ...scope, workbook: book, all_months: allMonths })
      .then((d) => {
        if (active) setEntries(d.rows);
      })
      .catch((e) => setError(String(e)));
    return () => {
      active = false;
    };
  }, [book, company, plan, allMonths]);
  useEffect(() => {
    if (!dirty) return;
    const prevent = (e: BeforeUnloadEvent) => {
      e.preventDefault();
      e.returnValue = "";
    };
    window.addEventListener("beforeunload", prevent);
    return () => window.removeEventListener("beforeunload", prevent);
  }, [dirty]);
  useEffect(() => {
    let cancelled = false;
    let off: (() => void) | undefined;
    if (!(window as any).__TAURI_INTERNALS__) return;
    import("@tauri-apps/api/window").then(async ({ getCurrentWindow }) => {
      const stop = await getCurrentWindow().onCloseRequested(async (e) => {
        if (dirty) {
          e.preventDefault();
          if (
            await confirmNative(
              "Há alterações não salvas. Fechar mesmo assim?",
              { title: "Pagamento em edição", kind: "warning" },
            )
          )
            await getCurrentWindow().destroy();
        }
      });
      if (cancelled) stop();
      else off = stop;
    });
    return () => {
      cancelled = true;
      off?.();
    };
  }, [dirty]);
  function change(key: keyof Form, value: string | boolean) {
    if(key==="document"&&(selectedFiscalNotes.length>1?String(value).replace(/\s/g,'')!==selectedFiscalNotes.map(note=>String(note.number)).join('/'):String(value).replace(/\D/g,'').replace(/^0+/,'')!==String(selectedFiscalNote?.number||installment?.document||'').replace(/\D/g,'').replace(/^0+/,''))){
      setSelectedFiscalNote(null);setSelectedFiscalNotes([]);setInstallment(null);
    }
    setForm((f) => ({ ...f, [key]: value }));
    setDirty(true);
  }
  function changePaymentAmount(amount: string) {
    change("amount", amount);
    setParts((rows) => rows.map((row) => ({
      ...row,
      amount: rows.filter((item) => item.side === row.side).length === 1
        ? amount
        : row.amount,
    })));
  }
  function selectFiscalNote(note: any, replaceSupplier = false) {
    setInstallment(null);
    change("document", note.number);
    if (replaceSupplier || !form.supplier_name) change("supplier_name", note.supplier);
    const amount = Number(note.amount_cents);
    const hasAmount = note.amount_cents != null && note.amount_cents !== ""
      && Number.isSafeInteger(amount) && amount >= 0;
    if (hasAmount) changePaymentAmount(money(amount));
    setSelectedFiscalNote(note);
    setSelectedFiscalNotes([note]);
    notify(hasAmount ? "Nota e valor aplicados ao lançamento." : "Número da nota aplicado.");
  }
  function fiscalNoteKey(note:any){return String(note.record_key||`${note.source_table||note.source||''}:${note.id||note.number}:${note.series||''}`);}
  function canSelectFiscalNote(note:any){return !['S','TRUE','1'].includes(String(note.cancelled||'').toUpperCase())&&note.amount_cents!=null&&Number.isSafeInteger(Number(note.amount_cents))&&Number(note.amount_cents)>=0;}
  const fiscalSelectionTotal=fiscalSelection.reduce((sum,note)=>sum+Number(note.amount_cents),0);
  function toggleFiscalNote(note:any){
    if(!canSelectFiscalNote(note))return;
    setFiscalSelection(current=>current.some(item=>fiscalNoteKey(item)===fiscalNoteKey(note))?current.filter(item=>fiscalNoteKey(item)!==fiscalNoteKey(note)):[...current,note]);
  }
  function applyFiscalSelection(){
    if(!fiscalSelection.length||!Number.isSafeInteger(fiscalSelectionTotal))return;
    const document=fiscalSelection.map(note=>String(note.number)).join(' / ');
    if(fiscalSelection.length===1)selectFiscalNote(fiscalSelection[0],true);
    else{
      change('document',document);setInstallment(null);setSelectedFiscalNote(null);
      const suppliers=[...new Set(fiscalSelection.map(note=>String(note.supplier||'').trim()).filter(Boolean))];
      change('supplier_name',suppliers.join(' / '));changePaymentAmount(money(fiscalSelectionTotal));
      setSelectedFiscalNotes([...fiscalSelection]);
      notify(`${fiscalSelection.length} notas aplicadas. Valor total: ${currency(fiscalSelectionTotal)}.`);
    }
    setFiscalQuery(document);setFiscalMode('number');if(paymentStep<=3)setPaymentStep(3);setModal('');
  }
  function applyInstallment(config:InstallmentConfig){
    changePaymentAmount(money(config.boleto_cents));
    const label=`Parcelamento ${config.current}/${config.total}`;
    setForm(current=>({...current,description:[current.description.replace(/Parcelamento \d+\/\d+/gi,'').replace(/^\s*[-·]\s*|\s*[-·]\s*$/g,'').trim(),label].filter(Boolean).join(' · ')}));
    setInstallment({...config,document:form.document,invoice_cents:config.invoice_cents||config.note?.amount_cents});
    setDirty(true);setModal("");notify("Parcelamento preparado. Confira a classificação antes de salvar.");
  }
  function installmentOffer(){
    if(!selectedFiscalNote&&!installment)return null;
    const invoice=Number(selectedFiscalNote?.amount_cents||installment?.invoice_cents||0);
    const valid=invoice>0&&!selectedFiscalNote?.number_range&&!['S','TRUE','1'].includes(String(selectedFiscalNote?.cancelled||'').toUpperCase());
    return <div className="installment-offer"><div><Layers3 size={15}/><span>{installment?`Parcelamento ${installment.current||installment.number}/${installment.total}`:cents(form.amount)>0&&cents(form.amount)<invoice?'Valor menor que a nota · possível parcela':`Nota selecionada · ${currency(invoice)}`}</span></div><button type="button" disabled={!valid} onClick={()=>setModal("installment")}>{installment?'Revisar parcelas':'Criar parcelamento'}<ArrowUpRight size={12}/></button></div>;
  }
  function updatePart(key: string, change: Partial<Part>) {
    setParts((rows) =>
      rows.map((p) => (p.key === key ? { ...p, ...change } : p)),
    );
    setDirty(true);
  }
  function reset(keep = false) {
    bankResolution.current={bank:keep?form.bank_name:'',credit:''};ruleResolution.current={bank:keep?form.bank_name:''};
    setSelectedFiscalNote(null);setSelectedFiscalNotes([]);setFiscalSelection([]);setInstallment(null);
    setPaymentStep(0);
    setRelation(null);
    setBankChecking(false);setBankCheckError('');
    setPartDetails([]);
    setForm((f) => ({
      ...blankForm(),
      payment_date: keep ? f.payment_date : blankForm().payment_date,
      bank_name: keep ? f.bank_name : "",
    }));
    setParts([part(), part("credit")]);
    setEditing(null);
    setRequestId(crypto.randomUUID());
    setDirty(false);
    setSuggestions(null);
  }
  const [pending, setPending] = useState<(() => void) | null>(null);
  function guard(task: () => void) {
    if (dirty) {
      setPending(() => task);
      setModal("discard");
    } else task();
  }
  function newPayment() {
    guard(() => {
      if (!book) {
        setModal("book");
        return;
      }
      reset();
      setPage("form");
      window.setTimeout(() => {
        if (!(document.activeElement instanceof HTMLInputElement))
          formRef.current?.querySelector<HTMLInputElement>("input")?.focus();
      }, 50);
    });
  }
  async function refreshList() {
    if (book) {
      const d = await api("list", { ...scope, workbook: book, all_months: allMonths });
      setEntries(d.rows);
    }
  }
  async function reviewPayment(entry:Entry) {
    const token=epoch.current;
    try {
      const result=await api("payment_review",{...scope,id:entry.id,revision:entry.revision,reviewed:!entry.reviewed});
      if(token!==epoch.current)return;
      setEntries(current=>current.map(row=>result.ids.includes(row.id)?{...row,reviewed:result.reviewed,revision:result.revisions[String(row.id)]}:row));
      notify(result.reviewed?'Pagamento conferido.':'Pagamento marcado para revisão.');
    } catch(error) {if(token===epoch.current)setError(String(error));}
  }
  function loadEntry(id: number) {
    if(editing?.id===id){setPage('form');return;}
    guard(()=>void openEntry(id));
  }
  useEffect(()=>{
    const requested=pendingOrigin.current;
    if(!requested||busy||company!==requested.company||plan!==requested.plan||book!==requested.workbook||!books.some(row=>row.id===requested.workbook))return;
    pendingOrigin.current=null;
    if(requested.list_only){
      setPage('list');setAllMonths(true);
      const token=epoch.current;
      void api('list',{...scope,workbook:requested.workbook,all_months:true}).then(result=>{if(token===epoch.current)setEntries(result.rows);}).catch(error=>{if(token===epoch.current)setError(String(error));});
      notify('Pagamentos importados. Todos os meses estão disponíveis na lista.');return;
    }
    notify(`Abrindo lançamento em ${requested.company_name}.`);
    void openEntry(requested.id);
  },[company,plan,book,books,busy]);
  async function openEntry(id: number) {
    await work("Abrindo pagamento", async () => {
      let timeout:ReturnType<typeof setTimeout>|undefined;
      const d = await Promise.race([
        api<Payment & {redirect?:{id:number;company:number;plan:number;workbook:number;company_name:string};intercompany?: Relation;workbook:number;installment?:InstallmentConfig;fiscal_notes?:any[]}>("payment", { ...scope, id, _open_origin:true }),
        new Promise<never>((_,reject)=>{timeout=setTimeout(()=>reject(new Error("O lançamento demorou para responder. Tente abrir novamente; nenhuma alteração foi feita.")),20000);}),
      ]).finally(()=>clearTimeout(timeout));
      if(d.redirect){
        if(d.redirect.company===company&&d.redirect.plan===plan)throw new Error('O vínculo do pagamento de origem é inválido.');
        pendingOrigin.current=d.redirect;
        setDirty(false);setPage('list');
        localStorage.setItem('aden.activeCompany',String(d.redirect.company));
        if(d.redirect.company===company)setPlan(d.redirect.plan);else setCompany(d.redirect.company);
        return;
      }
      if (!d.editable) {
        setError(
          "Este grupo foi criado no editor anterior. Consulte-o na listagem; a edição completa ainda está disponível na versão anterior.",
        );
        return;
      }
      setPaymentStep(7);
      setEditing(d);
      setBook(d.workbook);
      setRelation(d.intercompany || null);
      bankResolution.current={bank:d.form.bank_name,credit:d.parts.find(row=>row.side==='credit')?.code||''};ruleResolution.current={bank:d.form.bank_name};
      setSelectedFiscalNotes(d.fiscal_notes||[]);setSelectedFiscalNote(d.fiscal_notes?.length===1?d.fiscal_notes[0]:null);setInstallment(d.installment?{...d.installment,current:d.installment.number||d.installment.current,boleto_cents:d.installment.amount_cents||d.installment.boleto_cents}:null);
      setForm({ ...d.form, payment_date: isoToDate(d.form.payment_date) });
      setParts(d.parts.map((p) => ({ ...p, key: crypto.randomUUID() })));
      setRequestId(crypto.randomUUID());
      setDirty(false);
      setPage("form");
    });
  }
  function stepError(step:number):string {
    if(step===0){const m=/^(\d{2})\/(\d{2})\/(\d{4})$/.exec(form.payment_date);if(!m)return 'Informe uma data válida (DD/MM/AAAA).';const day=Number(m[1]),month=Number(m[2]),year=Number(m[3]),date=new Date(year,month-1,day);if(date.getFullYear()!==year||date.getMonth()!==month-1||date.getDate()!==day)return 'Informe uma data válida.';}
    if(step===1&&!activeCompany)return 'Selecione a empresa titular antes de continuar.';
    if(step===2&&!form.supplier_name.trim())return 'Informe o fornecedor para continuar.';
    if(step===6&&cents(form.amount)<=0)return 'Informe um valor pago maior que zero.';
    return '';
  }
  function advancePayment(){
    if(paymentStep>=7||busy)return;
    const message=stepError(paymentStep);
    if(message){setError(message);return;}
    setError('');setPaymentStep(current=>Math.min(7,current+1));
  }
  function navigatePayment(next:number){
    if(busy||next<0||next>7)return;
    if(next>paymentStep){for(let i=paymentStep;i<next;i++){const message=stepError(i);if(message){setError(message);return;}}}
    setError('');setPaymentStep(next);
  }
  async function submit(andNew = false) {
    if(paymentStep<7){advancePayment();return;}
    for(let i=0;i<7;i++){const message=stepError(i);if(message){setPaymentStep(i);setError(message);return;}}
    if (busy) return;
    await work("Salvando pagamento", async () => {
      if (!activeBook) throw new Error("Selecione uma planilha.");
      if(bankChecking)throw new Error("Aguarde a identificação da conta pagadora.");
      if(bankCheckError)throw new Error("Confira a identificação da conta pagadora: "+bankCheckError);
      if(installment&&cents(form.amount)!==installment.boleto_cents)throw new Error("O valor pago difere da parcela. Use Revisar parcelas para conferir o parcelamento.");
      if (!total.balanced)
        throw new Error(
          "A classificação e a contrapartida precisam fechar com o valor pago.",
        );
      const payload = {
        ...scope,
        workbook: book,
        period: activeBook.period,
        request_id: requestId,
        form,
        parts,
        id: editing?.id,
        revisions: editing?.revisions,
        intercompany: relation,
        installment,
        fiscal_notes:selectedFiscalNotes,
      };
      const saved=await api<{id:number}>("save_payment", payload);
      setFilter('');setHighlightedPayment(saved.id);
      const savedDay=form.payment_date.includes('/')?form.payment_date.split('/').reverse().join('-'):form.payment_date;
      if(!withinPaymentDates(savedDay,dateFrom,dateTo)){setDateFrom('');setDateTo('');}
      setDirty(false);
      await refreshList();
      notify("Pagamento salvo com todas as partidas.");
      if (andNew) {
        reset(retained);
        setPage("form");
        window.setTimeout(
          () =>
            formRef.current
              ?.querySelector<HTMLInputElement>("[name=supplier]")
              ?.focus(),
          30,
        );
      } else {
        reset();
        setPage("list");
      }
    });
  }
  useEffect(() => {
    const onKey = (e: KeyboardEvent) => {
      if (modal || page !== "form") return;
      if (e.key === "F2") {
        if(paymentStep<7){e.preventDefault();return;}
        e.preventDefault();
        setParts((p) => [...p, part()]);
        setDirty(true);
      }
      if (e.key === "F9") {
        e.preventDefault();
        void submit(true);
      }
      if (e.key === "Escape") {
        e.preventDefault();
        guard(() => {
          reset();
          setPage("list");
        });
      }
    };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [modal, page, form, parts, busy, book, editing, dirty, retained, relation, bankChecking, bankCheckError, allMonths, dateFrom, dateTo, paymentStep]);
  function formKeys(e: React.KeyboardEvent<HTMLFormElement>) {
    if(e.defaultPrevented||e.nativeEvent.isComposing)return;
    if(paymentStep<7&&(e.key==="Enter"||e.key==="ArrowUp")){
      const target=e.target as HTMLElement;
      if(target.tagName!=="INPUT")return;
      e.preventDefault();
      if(e.key==="ArrowUp"){setError('');setPaymentStep(current=>Math.max(0,current-1));}else advancePayment();
      return;
    }
    if (e.key !== "Enter" && e.key !== "ArrowUp") return;
    const target = e.target as HTMLInputElement;
    if (
      !["INPUT", "SELECT"].includes(target.tagName) ||
      target.type === "checkbox"
    )
      return;
    if (target.tagName === "SELECT" && e.key === "ArrowUp") return;
    e.preventDefault();
    const fields = Array.from(
      e.currentTarget.querySelectorAll<HTMLInputElement | HTMLSelectElement>(
        "input:not([type=checkbox]),select",
      ),
    ).filter(
      (x) =>
        !x.disabled &&
        x.getClientRects().length &&
        !(x instanceof HTMLInputElement && x.readOnly),
    );
    const index = fields.indexOf(target);
    const next = fields[index + (e.key === "ArrowUp" ? -1 : 1)];
    next?.focus();
  }
  useEffect(()=>{
    fiscalGeneration.current++;setFiscal(null);setFiscalOffset(0);setFiscalError('');setFiscalLoading(false);
    if(modal!=="fiscal"||fiscalQuery.trim().length<2||!company||!plan||!(passwords.fiscal||passwords.contabil))return;
    fiscalTimer.current=window.setTimeout(()=>{void fiscalSearch();},350);
    return()=>{window.clearTimeout(fiscalTimer.current);fiscalGeneration.current++;};
  },[modal,fiscalQuery,fiscalMode,company,plan,passwords.fiscal,passwords.contabil,profiles.fiscal]);
  const [fiscalSort,setFiscalSort]=useState<FiscalSort>('default');
  function changeFiscalSort(sort:FiscalSort){setFiscalSort(sort);void fiscalSearch(0,sort);}
  async function fiscalSearch(offset = 0, sort:FiscalSort=fiscalSort) {
    window.clearTimeout(fiscalTimer.current);
    if(!fiscalQuery.trim())return;
    const generation=++fiscalGeneration.current;
    setFiscalLoading(true);setFiscalError('');
    try {
      const d = await api("fiscal", {
        ...scope,
        settings: profiles.fiscal,
        password: passwords.fiscal || passwords.contabil,
        document: fiscalMode === "number" ? fiscalQuery.trim() : "",
        supplier_name: fiscalMode === "name" ? fiscalQuery.trim() : undefined,
        offset,
        sort,
      });
      if(generation!==fiscalGeneration.current)return;
      setFiscal(d);setFiscalOffset(offset);
    } catch(error){
      if(generation===fiscalGeneration.current){setFiscal(null);setFiscalError(String(error));}
    } finally{
      if(generation===fiscalGeneration.current)setFiscalLoading(false);
    }
  }
  function openFiscal(mode: "number" | "name") {
    setFiscalSort('default');
    setFiscalMode(mode);
    setFiscalQuery(mode === "number" ? selectedFiscalNotes.length>1?'':form.document : form.supplier_name);
    setFiscalSelection([...selectedFiscalNotes]);
    setFiscal(null);
    setModal("fiscal");
  }
  async function exportSelection(selection:ExportSelection) {
    await work("Exportando",async()=>{
      const portable=selection.format==='conciliador';
      const extension=portable?'conciliador':'xlsx';
      const path=await saveFile({defaultPath:`Pagamentos-${selection.period||'todos'}.${extension}`,filters:[{name:portable?'Conciliador':'Excel',extensions:[extension]}]});
      if(!path)return;
      const action=portable?'payment_transfer_export':'payment_export_excel';
      const payload={...scope,range:selection.range,period:selection.period,path,include_company_installments:portable&&selection.includeCompanyInstallments};
      try{await api(action,payload);}
      catch(error){
        if(!portable&&String(error).includes('pend')&&await confirmNative(String(error),{title:'Exportar com pendências?',kind:'warning'}))await api(action,{...payload,allow_pending:true});
        else throw error;
      }
      setExportDialog(false);notify(portable?selection.includeCompanyInstallments?'Arquivo salvo com os lançamentos e todos os parcelamentos da empresa.':'Arquivo do Conciliador salvo com os pagamentos do período.':'Planilha Excel exportada.');
    });
  }
  async function exportPortablePayment(id:number){
    const path=await saveFile({title:'Levar lançamento para outro computador',defaultPath:`lancamento-${id}.conciliador`,filters:[{name:'Lançamento do Conciliador',extensions:['conciliador']}]});
    if(!path)return;
    await work('Exportando lançamento',async()=>{const result=await api('payment_transfer_export',{...scope,id,path});notify(`Arquivo salvo com ${result.parts} partidas e os códigos das contas.`);});
  }
  async function importPortablePayment(){
    const path=await openFile({title:'Importar lançamento de outro computador',multiple:false,filters:[{name:'Lançamento do Conciliador',extensions:['conciliador']}]});
    if(!path||Array.isArray(path))return;
    await work('Importando lançamento',async()=>{
      const preview=await api('payment_transfer_preview',{path});
      const periods=preview.periods||[preview.period];
      const periodLabel=periods.length>1?`${periods[0]} até ${periods[periods.length-1]} (${periods.length} meses)`:periods[0];
      if(!await confirmNative(`Empresa(s): ${preview.companies.join(', ')}\n${preview.payments||1} pagamento(s) · ${preview.parts} partidas\nPeríodo: ${periodLabel}\n${preview.accounts} contas · ${preview.installments} parcelas${preview.include_company_installments?'\nInclui todos os parcelamentos da empresa e os pagamentos vinculados.':''}\n\n${(preview.payments||1)===1?`Fornecedor: ${preview.supplier}\nDocumento: ${preview.document||'Sem documento'}\n\n`:''}Importar para a base local? Pagamentos excluídos presentes neste arquivo serão restaurados. Os existentes serão preservados, sem duplicar.`,{title:'Importar lançamento',kind:'info'}))return;
      const result=await api('payment_transfer_import',{path,digest:preview.digest,restore_deleted:true});
      pendingOrigin.current={...result,company_name:preview.companies.join(', '),list_only:result.payments>1};
      await boot();setAllMonths(true);setPage('list');
      localStorage.setItem('aden.activeCompany',String(result.company));
      if(company!==result.company)setCompany(result.company);
      else if(plan!==result.plan)setPlan(result.plan);
      else setBook(result.workbook);
      const installmentsSummary=preview.include_company_installments?` ${result.imported_installments||0} parcelas adicionadas · ${result.reused_installments||0} já cadastradas preservadas.`:'';
      notify((result.restored_parts?`${result.restored_parts} partidas restauradas. `:'')+(result.reused_parts>0
        ? `${result.imported_parts} partidas adicionadas · ${result.reused_parts} já existentes preservadas, sem duplicar.`
        : 'Lançamento importado com as partidas e contas.')+installmentsSummary);
    });
  }
  const invalidDateRange=!!(dateFrom&&dateTo&&dateFrom>dateTo);
  const hasSearch=!!(filter||dateFrom||dateTo);
  const visible = entries.filter((e) => withinPaymentDates(e.payment_date,dateFrom,dateTo) &&
    [e.supplier_name, e.document, e.bank_name, e.description]
      .join(" ")
      .toLowerCase()
      .includes(filter.toLowerCase()),
  );
  return (
    <div className="app" data-welcome={welcomeRevealed?"revealed":"waiting"}>
      <AppUpdater settings={page==='settings'} blocked={page==='form'||!!busy}/>
      {modal==="delete-month"&&<Modal title="Excluir mês completo" subtitle="Todos os pagamentos e partidas da competência serão excluídos, incluindo contrapartidas vinculadas entre empresas." onClose={()=>setModal("")}>
        <label>Mês dos lançamentos<select aria-label="Mês a excluir" value={deleteMonth} onChange={e=>setDeleteMonth(e.target.value)}>{[...new Set(books.map(b=>b.period))].sort().reverse().map(period=><option key={period} value={period}>{period.split('-').reverse().join('/')}</option>)}</select></label>
        <p>A exclusão inclui todos os lançamentos do mês, mesmo os ocultos pelos filtros.</p>
        <div className="modal-actions"><button className="secondary" onClick={()=>setModal("")}>Cancelar</button><button className="danger" disabled={!!busy||!deleteMonth} onClick={()=>void work("Excluindo mês",async()=>{
          const preview=await api("delete_month_preview",{...scope,period:deleteMonth});
          if(!await confirmNative(`Excluir TODOS os lançamentos de ${deleteMonth.split('-').reverse().join('/')} da empresa selecionada? São ${preview.parts} partidas, incluindo ${preview.external_parts} vinculadas em outras empresas. Os filtros não limitam esta exclusão.`,{title:'Confirmar exclusão do mês completo',kind:'warning'}))return;
          await api("delete_month",{...scope,period:deleteMonth,revisions:preview.revisions});setModal("");const context=await api('context',scope);setBooks(context.workbooks);const nextBook=context.workbooks[0]?.id||0;setBook(nextBook);setEntries(nextBook?(await api('list',{...scope,workbook:nextBook,all_months:allMonths})).rows:[]);notify("Lançamentos do mês excluídos.");
        })}>Excluir mês completo</button></div>
      </Modal>}
      {exportDialog&&<ExportPaymentsDialog period={activeBook?.period||''} busy={!!busy} onClose={()=>setExportDialog(false)} onExport={selection=>void exportSelection(selection)}/>}
      <ContiaWelcome ready={!loading&&!lumenStarting} onReveal={()=>setWelcomeRevealed(true)}/>
      <header className="topbar">
        <a
          className="brand"
          href="#"
          onClick={(e) => {
            e.preventDefault();
            guard(() => setPage("list"));
          }}
        >
          <span className="brand-mark">
            <Layers3 size={21} />
          </span>
          Conciliador<span className="brand-sub">Contábil</span>
        </a>
        <nav aria-label="Navegação principal" inert={!!busy || lumenStarting}>
          <button className={page==='guia'?'active':''} onClick={()=>guard(()=>setPage('guia'))}><Bot size={14}/>Contia</button>
          <button
            className={page === "list" || page === "form" ? "active" : ""}
            disabled={bankChecking}
            onClick={() => setPage("list")}
          >
            Lançamentos
          </button>
          <button className={page==='installments'?'active':''} onClick={()=>guard(()=>setPage('installments'))}><Layers3 size={14}/>Parcelamentos</button>
          <button className={page==='links'?'active':''} onClick={()=>guard(()=>setPage('links'))}><Layers3 size={14}/>Vínculos</button>
          <button className={page==='reports'?'active':''} onClick={()=>guard(()=>setPage('reports'))}><FileText size={14}/>Relatórios</button>
          <button className={page==='rules'?'active':''} onClick={()=>guard(()=>setPage('rules'))}><ShieldCheck size={14}/>Regras</button>
          <button
            className={page === "settings" ? "active" : ""}
            onClick={() => guard(() => setPage("settings"))}
          >
            Configurações
          </button>
        </nav>
        <CompanySwitcher companies={selectableCompanies} selected={companies.find(c=>c.id===company)} portfolio={portfolio} disabled={!!busy||planLoading||lumenStarting}
          onPortfolio={value=>guard(()=>{
            setPortfolio(value);const available=companies.filter(c=>value!=='lumen'||lumen.wallet_company_ids.includes(c.id));
            if(!available.some(c=>c.id===company)){reset();setCompany(available[0]?.id||0);setPage('list');}
          })}
          onSelect={value=>guard(()=>{reset();setCompany(value);localStorage.setItem('aden.activeCompany',String(value));setPage(page==='links'?'links':'list');})}/>
      </header>
      {error && page!=="form" && (
        <div className="error-banner" role="alert">
          <Info size={17} />
          <span>{error}</span>
          <button
            className="icon"
            aria-label="Dispensar erro"
            onClick={() => setError("")}
          >
            <X size={16} />
          </button>
        </div>
      )}
      {loading || lumenStarting ? (
        <main className="loading">
          <Loader2 className="spin" />
          {lumenStarting?"Preparando carteira de clientes…":"Abrindo seus lançamentos…"}
        </main>
      ) : (
        <main key={settingsPage} inert={!!busy || planLoading} className={"page " + (page==='form'?'list':page)}>
          {(page === "list" || page === "form") && (
            <>
              <div className="page-heading">
                <div>
                  <div className="eyebrow">SEU FINANCEIRO, EM ORDEM</div>
                  <h1>
                    Lançamentos<span className="dot">.</span>
                  </h1>
                  <p>{planLoading?"Carregando plano de contas do Contábil…":!accounts.length&&activeCompany?.external_code?"Conecte o Contábil em Configurações para carregar o plano desta empresa.":"Pagamentos organizados. Contabilidade conectada."}</p>
                </div>
                <button
                  className="primary"
                  disabled={!plan || !!busy}
                  onClick={newPayment}
                >
                  <Plus size={17} /> Novo pagamento <kbd>↗</kbd>
                </button>
              </div>
              <OverviewCards entries={visible} />
              <section className="ledger-panel" aria-label="Lista de pagamentos">
                <div className="ledger-toolbar">
                  <div className="book-select">
                    <FileText size={16} />
                    <select
                      aria-label="Planilha"
                      value={allMonths ? 0 : book}
                      onChange={(e) => {const selected=+e.target.value;setAllMonths(!selected);if(selected)setBook(selected);}}
                    >
                      <option value={0}>Todos os meses</option>
                      {!books.length && (
                        <option value={0}>Nenhuma planilha</option>
                      )}
                      {books.map((b) => (
                        <option key={b.id} value={b.id}>
                          {b.name} · {b.period.split("-").reverse().join("/")}
                        </option>
                      ))}
                    </select>
                    <button
                      className="icon"
                      title="Nova planilha"
                      aria-label="Nova planilha"
                      onClick={() => setModal("book")}
                      disabled={!plan}
                    >
                      <Plus size={16} />
                    </button>
                  </div>
                  <div className="search">
                    <Search size={16} />
                    <input
                      aria-label="Buscar lançamentos"
                      placeholder="Buscar fornecedor ou documento"
                      value={filter}
                      onChange={(e) => setFilter(e.target.value)}
                    />
                  </div>
                  <button
                    className="quiet"
                    disabled={!plan || !!busy}
                    title="Exportar lançamentos por mês, ano ou todos"
                    onClick={() => setExportDialog(true)}
                  >
                    <Download size={16} />
                    Exportar
                  </button>
                  <button type="button" className="quiet" disabled={!plan||!books.length||!!busy} title="Excluir todos os lançamentos de um mês" onClick={()=>{setDeleteMonth(activeBook?.period||books[0]?.period||'');setModal('delete-month');}}><Trash2 size={16}/>Excluir mês</button>
                  <button type="button" className="quiet" disabled={!!busy} onClick={()=>guard(()=>void importPortablePayment())} title="Abrir arquivo .conciliador de outro computador"><Download size={16}/>Importar lançamento</button>
                </div>
                <div className="payment-date-range">
                  <DateRangeField label="De" ariaLabel="Data inicial dos lançamentos" value={dateFrom} onChange={setDateFrom} onEnter={()=>dateToInput.current?.focus()}/>
                  <DateRangeField label="Até" ariaLabel="Data final dos lançamentos" value={dateTo} onChange={setDateTo} inputRef={dateToInput} onEnter={()=>dateToInput.current?.blur()}/>
                  {(dateFrom||dateTo)&&<button type="button" className="quiet" onClick={()=>{setDateFrom('');setDateTo('');}}>Limpar período</button>}
                  {invalidDateRange?<span role="alert">A data inicial não pode ser posterior à final.</span>:<small>Filtrar pela data do pagamento.</small>}
                </div>
                {visible.length ? (
                  <div className="table-wrap">
                    <table>
                      <thead>
                        <tr>
                          <th>Pagamento</th>
                          <th>Fornecedor / documento</th>
                          <th>Descrição</th>
                          <th>Conta pagadora</th>
                          <th className="numeric">Valor pago</th>
                          <th>Conferência</th>
                          <th />
                        </tr>
                      </thead>
                      <tbody>
                        {visible.map((e) => (
                          <React.Fragment key={e.id}><tr data-payment-id={e.id} className={[highlightedPayment===e.id?'saved-payment':'',e.installment?'installment-payment':'',e.reviewed?'reviewed-payment':''].join(' ')}>
                            <td>{isoToDate(e.payment_date || "") || "—"}<small>{e.period?.split('-').reverse().join('/')}</small></td>
                            <td>
                              <button
                                className="table-link"
                                onClick={() => void loadEntry(e.id)}
                              >
                                {e.supplier_name || "Sem fornecedor"}
                              </button>
                              <small>
                                {e.document
                                  ? "NF " + e.document
                                  : "Sem documento"}
                              </small>
                            </td>
                            <td>{e.description || "—"}{e.installment&&<small className="installment-badge">Parcelamento {e.installment.number}/{e.installment.total}</small>}</td>
                            <td>{e.bank_name || "—"}</td>
                            <td className="numeric strong">
                              {currency(e.amount_cents || 0)}
                            </td>
                            <td>
                              <PaymentReviewButton id={e.id} reviewed={e.reviewed} onChange={()=>reviewPayment(e)}/>
                            </td>
                            <td><div className="payment-row-actions"><PaymentPreviewToggle id={e.id} open={expandedPayments.has(e.id)} onToggle={()=>setExpandedPayments(current=>{const next=new Set(current);if(next.has(e.id))next.delete(e.id);else next.add(e.id);return next;})}/>
                              <button
                                className="icon"
                                title="Abrir pagamento"
                                aria-label={"Abrir pagamento " + e.id}
                                onClick={() => void loadEntry(e.id)}
                              >
                                <ArrowUpRight size={17} />
                              </button>
                              <button type="button" className="icon" disabled={!!busy} aria-label={'Exportar lançamento '+e.id} title="Levar lançamento para outro computador" onClick={()=>void exportPortablePayment(e.id)}><Download size={15}/></button>
                            </div></td>
                          </tr>{expandedPayments.has(e.id)&&<PaymentInlinePreview id={e.id} scope={scope} accounts={accounts}/>}</React.Fragment>
                        ))}
                      </tbody>
                    </table>
                  </div>
                ) : (
                  <div className="empty">
                    <span className="empty-icon">
                      <FileText size={28} />
                    </span>
                    <h2>
                      {hasSearch
                        ? "Nenhum resultado"
                        : "Tudo começa com um pagamento"}
                    </h2>
                    <p>
                      {hasSearch
                        ? "Tente outro período, fornecedor ou documento."
                        : "Selecione uma planilha e registre seu primeiro lançamento."}
                    </p>
                    {!books.length && (
                      <button
                        className="secondary"
                        disabled={!plan}
                        onClick={() => setModal("book")}
                      >
                        <Plus size={16} />
                        Criar planilha
                      </button>
                    )}
                  </div>
                )}
                <div className="ledger-foot">
                  <span>
                    {visible.length} pagamento{visible.length !== 1 ? "s" : ""}
                    {filter ? " encontrado(s)" : ""}
                  </span>
                  <span>
                    {activeCompany?.external_code
                      ? "Empresa Alterdata " + activeCompany.external_code
                      : "Empresa local"}
                    <span className="sep">·</span>
                    {accounts.length} contas no plano
                  </span>
                </div>
              </section>
              <div className="bottom-note">
                <span className="tiny-dot" />
                Seus dados permanecem na base local do Conciliador Contábil.
                <span>v0.3 · Tauri</span>
              </div>
            </>
          )}
          {page === "form" && (
            <PaymentWindow title={editing?'Editar pagamento':'Novo pagamento'} onClose={()=>guard(()=>{reset();setPage('list');})}>
              <div className="form-heading">
                <div className="eyebrow">
                  {activeBook?.name} <span className="sep">/</span>{" "}
                  {activeBook?.period}
                </div>
              </div>
              <div className="form-title">
                <h1>{editing ? "Editar pagamento" : "Novo pagamento"}</h1>
                <p>Os dados essenciais. A classificação completa.</p>
                <div className="connection-pills">
                  {editing && (
                    <button
                      className="connection"
                      type="button"
                      onClick={() => setModal("delete")}
                    >
                      <Trash2 size={12} />
                      Excluir pagamento
                    </button>
                  )}
                  <button
                    type="button"
                    className={
                      "connection " +
                      (activeCompany?.external_code ? "online" : "")
                    }
                    onClick={() => guard(() => setPage("settings"))}
                  >
                    <span className="tiny-dot" />
                    {activeCompany?.external_code
                      ? "Contábil vinculado"
                      : "Vincular contábil"}
                  </button>
                  <button
                    type="button"
                    className={
                      "connection " + (connected.fiscal ? "online" : "")
                    }
                    onClick={() => guard(() => setPage("settings"))}
                  >
                    <span className="tiny-dot" />
                    {connected.fiscal ? "Fiscal conectado" : "Conectar fiscal"}
                  </button>
                </div>
              </div>
              {toast&&<div className="payment-window-toast" role="status">{toast}</div>}
              {error&&<div className="error-banner" role="alert"><Info size={17}/><span>{error}</span><button type="button" className="icon" aria-label="Dispensar erro" onClick={()=>setError('')}><X size={16}/></button></div>}
              <form
                ref={formRef}
                className="payment-card"
                data-installment={!!installment}
                onKeyDown={formKeys}
                onSubmit={(e) => {
                  e.preventDefault();
                  void submit();
                }}
              >
                <WorksWheel index={paymentStep} onNavigate={navigatePayment} busy={!!busy} summaries={[form.payment_date,activeCompany?.name||'',form.supplier_name,form.document,form.description,form.bank_name,form.amount]}>

                  <Field label="01 · Data do pagamento">
                    <input
                      name="date"
                      autoComplete="off"
                      spellCheck={false}
                      required
                      inputMode="numeric"
                      placeholder="DD/MM/AAAA"
                      maxLength={10}
                      value={form.payment_date}
                      onFocus={(e) => e.currentTarget.select()}
                      onChange={(e) =>
                        change("payment_date", maskDate(e.target.value))
                      }
                    />
                  </Field>
                  <Field label="02 · Empresa titular" className="span2">
                    <input
                      readOnly
                      value={activeCompany?.name || ""}
                      tabIndex={-1}
                    />
                  </Field>
                  <Field label="03 · Fornecedor" className="full">
                    <SupplierInput
                      value={form.supplier_name}
                      onChange={(value) => change("supplier_name", value)}
                      onSearch={() => openFiscal("name")}
                      company={company}
                      plan={plan}
                      externalCode={activeCompany?.external_code}
                      settings={profiles.fiscal}
                      password={passwords.fiscal || passwords.contabil || ""}
                      cacheKey={supplierSession}
                    />
                  </Field>
                  <Field label="04 · Número do documento" className="half">
                    <DocumentInput value={form.document}
                      selectedNumber={selectedFiscalNotes.length?form.document:selectedFiscalNote?.number}
                      onChange={(value: string) => change("document", value)}
                      onSearch={() => openFiscal("number")}
                      company={company} plan={plan} settings={profiles.fiscal}
                      password={passwords.fiscal || passwords.contabil || ""}
                      onSelect={selectFiscalNote} />
                    {installmentOffer()}
                  </Field>
                  <Field label="05 · Descrição" className="half">
                    <input
                      placeholder="Ex.: Parcela 1/3"
                      value={form.description}
                      onChange={(e) => change("description", e.target.value)}
                    />
                  </Field>
                  <Field label="06 · Conta pagadora" className="half">
                    <input
                      list="banks"
                      placeholder="Banco ou origem do pagamento"
                      value={form.bank_name}
                      onChange={(e) => change("bank_name", e.target.value)}
                    />
                    <datalist id="banks">
                      {banks.map((b: any) => (
                        <option key={b.id} value={b.name} />
                      ))}
                    </datalist>
                  </Field>
                  <Field label="07 · Valor pago (R$)" className="half">
                    <input
                      required
                      inputMode="numeric"
                      placeholder="0,00"
                      className="money"
                      value={form.amount}
                      onChange={(e) => changePaymentAmount(maskMoney(e.target.value))}
                    />
                    {installmentOffer()}
                  </Field>
                <div className="payment-final">
                  <Intercompany company={company} plan={plan} companies={companies}
                    bank={form.bank_name} period={activeBook?.period || ""}
                    value={relation} onChange={updateRelation} onStatus={updateBankStatus}/>

                <section className="classification">
                  {installment&&<div className="installment-classification"><div><Layers3 size={20}/><span><strong>Pagamento parcelado · {installment.current||installment.number}/{installment.total}</strong><small>{currency(installment.boleto_cents)} nesta parcela · nota de {currency(installment.invoice_cents||0)}</small></span></div><button type="button" onClick={()=>setModal('installment')}>Revisar parcelas<ArrowUpRight size={13}/></button><button type="button" onClick={()=>{setInstallment(null);setForm(current=>({...current,description:current.description.replace(/Parcelamento \d+\/\d+/gi,'').replace(/^\s*[-·]\s*|\s*[-·]\s*$/g,'').trim()}));setDirty(true);}}>Desvincular</button></div>}
                  <div className="section-title">
                    <h2>Classificação contábil</h2>
                    <button
                      className="text-button"
                      type="button"
                      disabled={!form.supplier_name || !!busy}
                      onClick={() =>
                        void work("Buscando sugestões", async () => {
                          const d = await api("suggestions", {
                            ...scope,
                            supplier: form.supplier_name,
                          });
                          setSuggestions(d);
                          setModal("suggestions");
                        })
                      }
                    >
                      Sugestões
                      <ArrowUpRight size={14} />
                    </button>
                  </div>
                  <div className="part-labels">
                    <span>Conta</span>
                    <span>Tipo</span>
                    <span>Descrição da conta</span>
                    <span>Valor (R$)</span>
                    <span />
                  </div>
                  <div className="parts">
                    {parts.map((p, i) => (
                      <div className="part-group" key={p.key} data-part-key={p.key}
                        data-part-dragging={partReorder.drag?.key===p.key||undefined}
                        data-part-drop={partReorder.dropPosition(p.key)}
                        style={partReorder.drag?.key===p.key?{transform:`translateY(${partReorder.drag.offset}px)`}:undefined}>
                        <button type="button" className="part-drag-handle" aria-label={`Arrastar partida ${i+1}`} title="Arraste para reordenar. Use as setas para cima ou para baixo pelo teclado." {...partReorder.handle(p.key)}><GripVertical size={16}/></button>
                        <div className="part-row">
                          <div className="input-action code">
                            <input
                              aria-label={"Conta da partida " + (i + 1)}
                              placeholder="Código"
                              value={p.code}
                              onChange={(e) =>
                                updatePart(p.key, { code: e.target.value })
                              }
                            />
                            <button
                              type="button"
                              aria-label={
                                "Pesquisar conta da partida " + (i + 1)
                              }
                              onClick={() => {
                                setAccountTarget(p.key);
                                setQuery(p.code);
                                setModal("accounts");
                              }}
                            >
                              <Search size={14} />
                            </button>
                          </div>
                          <select
                            aria-label={"Lado da partida " + (i + 1)}
                            value={p.side}
                            onChange={(e) =>
                              updatePart(p.key, {
                                side: e.target.value as Part["side"],
                              })
                            }
                          >
                            <option value="debit">Débito</option>
                            <option value="credit">Crédito</option>
                          </select>
                          <button
                            className="account-name"
                            type="button"
                            onClick={() => {
                              setAccountTarget(p.key);
                              setQuery("");
                              setModal("accounts");
                            }}
                          >
                            {accounts.find((a) => a.code === p.code)
                              ?.description || "Selecionar conta"}
                            <ChevronRight size={14} />
                          </button>
                          <input
                            aria-label={"Valor da partida " + (i + 1)}
                            inputMode="numeric"
                            placeholder="0,00"
                            value={p.amount}
                            onChange={(e) =>
                              updatePart(p.key, {
                                amount: maskMoney(e.target.value),
                              })
                            }
                          />
                          <button
                            type="button"
                            className="icon remove"
                            aria-label={"Excluir partida " + (i + 1)}
                            disabled={parts.length <= 2}
                            onClick={() => {
                              setParts((rows) =>
                                rows.filter((x) => x.key !== p.key),
                              );
                              setDirty(true);
                            }}
                          >
                            <Trash2 size={16} />
                          </button>
                        </div>
                        <button
                          type="button"
                          className="part-more"
                          aria-label={"Detalhes da partida " + (i + 1)}
                          aria-expanded={partDetails.includes(p.key)}
                          onClick={() =>
                            setPartDetails((keys) =>
                              keys.includes(p.key)
                                ? keys.filter((k) => k !== p.key)
                                : [...keys, p.key],
                            )
                          }
                        >
                          {p.name || p.document
                            ? [p.name, p.document ? "NF " + p.document : ""]
                                .filter(Boolean)
                                .join(" · ")
                            : "Complemento ou outra nota"}
                          <MoreHorizontal size={12} />
                        </button>
                        {partDetails.includes(p.key) && (
                          <div className="part-details">
                            <input
                              aria-label={"Complemento da partida " + (i + 1)}
                              placeholder="Complemento opcional · Ex.: Juros de mora"
                              value={p.name}
                              onChange={(e) =>
                                updatePart(p.key, { name: e.target.value })
                              }
                            />
                            <input
                              aria-label={"Documento da partida " + (i + 1)}
                              placeholder="Outra nota? Número"
                              value={p.document}
                              onChange={(e) =>
                                updatePart(p.key, { document: e.target.value })
                              }
                            />
                          </div>
                        )}
                      </div>
                    ))}
                  </div>
                  <span className="part-reorder-announcement" role="status" aria-live="polite">{partReorder.announcement}</span>
                  <button
                    className="add-part"
                    type="button"
                    onClick={() => {
                      setParts((rows) => [...rows, part()]);
                      setDirty(true);
                    }}
                  >
                    <Plus size={15} />
                    Adicionar partida<kbd>F2</kbd>
                  </button>
                  <div className="part-hint">
                    D: classificação do pagamento <span>·</span> C: conta de
                    contrapartida
                  </div>
                </section>
                <section className="payment-review">
                  <div className="totals">
                    <div>
                      <span>Valor pago</span>
                      <strong>{currency(cents(form.amount))}</strong>
                    </div>
                    <div>
                      <span>Total classificado</span>
                      <strong>{currency(total.debit)}</strong>
                    </div>
                    <div className={total.balanced ? "balanced" : "unbalanced"}>
                      <span>Diferença</span>
                      <strong>{currency(total.difference)}</strong>
                    </div>
                  </div>
                  <details className="accounting-preview">
                    <summary>
                      <Eye size={17} />
                      <span className="preview-closed-label">Ver lançamentos contábeis</span>
                      <span className="preview-open-label">Ocultar lançamentos contábeis</span>
                    </summary>
                    <div className="accounting-preview-content">
                      <h3>Prévia contábil — {activeCompany?.name || "Empresa atual"}</h3>
                      <table>
                        <thead><tr><th>Débito</th><th>Crédito</th><th className="numeric">Valor</th><th>Documento</th></tr></thead>
                        <tbody>{parts.filter(p => p.code.trim() || cents(p.amount)).map(p => (
                          <tr key={p.key}>
                            <td>{p.side === "debit" ? p.code || "—" : "—"}</td>
                            <td>{p.side === "credit" ? p.code || "—" : "—"}</td>
                            <td className="numeric">{currency(cents(p.amount))}</td>
                            <td>{p.document || form.document || "—"}</td>
                          </tr>
                        ))}</tbody>
                      </table>
                      {!parts.some(p => p.code.trim() || cents(p.amount)) && <p className="empty-message">Adicione as partidas para visualizar os lançamentos.</p>}
                      <PayerPreview relation={relation} companies={companies} amount={cents(form.amount)} document={form.document}/>
                    </div>
                  </details>
                  <div className="history-preview">
                    <span>Complemento histórico</span>
                    <p>
                      {history(form) ||
                        "O histórico será montado com os dados informados."}
                    </p>
                  </div>
                  <div className="balance-status">
                    <span className={total.balanced ? "balanced" : ""}>
                      {total.balanced ? (
                        <CheckCircle2 size={15} />
                      ) : (
                        <Info size={15} />
                      )}{" "}
                      {total.balanced
                        ? "Valores equilibrados"
                        : "Classifique o valor e informe a contrapartida"}
                    </span>
                    <small>Créditos: {currency(total.credit)}</small>
                  </div>
                  <details className="internal">
                    <summary>
                      Conferência e comentário interno
                      <ChevronRight size={14} />
                    </summary>
                    <label className="check">
                      <input
                        type="checkbox"
                        checked={form.reviewed}
                        onChange={(e) => change("reviewed", e.target.checked)}
                      />
                      Conferi os dados e a classificação
                    </label>
                    <textarea
                      placeholder="Lembrete apenas no Conciliador. Não sai no Excel."
                      value={form.internal_comment}
                      onChange={(e) =>
                        change("internal_comment", e.target.value)
                      }
                    />
                  </details>
                </section>
                </div>
                </WorksWheel>
                <footer className="form-footer">
                  <label className="check" style={{visibility:paymentStep===7?'visible':'hidden'}}>
                    <input
                      type="checkbox"
                      checked={retained}
                      onChange={(e) => setRetained(e.target.checked)}
                    />
                    Manter data e banco
                  </label>
                  <div className="payment-step-actions">
                    {paymentStep>0&&<button type="button" className="text-button payment-step-back" disabled={!!busy} onClick={()=>{setError('');setPaymentStep(current=>current-1);}}><ArrowLeft size={14}/>Voltar</button>}
                    <button
                      type="button"
                      className="secondary"
                      disabled={!!busy}
                      onClick={() =>
                        guard(() => {
                          reset();
                          setPage("list");
                        })
                      }
                    >
                      Cancelar<kbd>Esc</kbd>
                    </button>
                    {paymentStep<7?<button key="continue" type="button" className="primary payment-step-next" disabled={!!busy} onClick={event=>{event.preventDefault();advancePayment();}}>Continuar<ArrowRight size={15}/></button>:<button
                      className="primary save"
                      type="submit"
                      disabled={!!busy || !total.balanced}
                    >
                      {busy.startsWith("Salvando") ? (
                        <Loader2 size={17} className="spin" />
                      ) : (
                        <Check size={17} />
                      )}
                      Salvar<kbd>F9 + novo</kbd>
                    </button>}
                  </div>
                </footer>
              </form>
              <p className="keyboard-note">
                Enter avança <span>·</span> ↑ volta ao campo anterior{" "}
                <span>·</span> F2 adiciona partida <span>·</span> F9 salva e
                prepara outro
              </p>
            </PaymentWindow>
          )}
          {page==='reports'&&<PaymentReports key={`reports:${company}:${plan}`} company={company} plan={plan} onOpen={loadEntry}/>}
          {page==='links'&&<LinksWorkspace key={`links:${company}:${plan}`} company={company} plan={plan} onOpen={node=>{
            if(node.company===company&&node.plan===plan){void loadEntry(node.entry!);return;}
            pendingOrigin.current={id:node.entry!,company:node.company!,plan:node.plan!,workbook:node.workbook!,company_name:node.title};
            localStorage.setItem('aden.activeCompany',String(node.company));if(node.company!==company)setCompany(node.company!);else setPlan(node.plan!);
          }}/>}
          {page==='installments'&&<><header className="page-heading"><div><span className="eyebrow">HISTÓRICO COMPLETO DA EMPRESA</span><h1>Parcelamentos<span className="dot">.</span></h1><p>Notas, parcelas e pagamentos de todas as competências.</p></div></header><InstallmentHistory key={`installments:${company}:${plan}`} scope={scope} onOpenPayment={loadEntry}/></>}
          {page==='rules'&&<RulesWorkspace key={`rules:${company}:${plan}`} company={activeCompany} plan={plan} accounts={accounts} connections={{fiscal:{settings:profiles.fiscal,password:passwords.fiscal||passwords.contabil||''},contabil:{settings:profiles.contabil,password:passwords.contabil||''}}}/>}
          {page==='guia'&&<Contia key={`${company}:${plan}`} company={activeCompany} plan={plan} connections={{fiscal:{settings:profiles.fiscal,password:passwords.fiscal||passwords.contabil||''},contabil:{settings:profiles.contabil,password:passwords.contabil||''}}} onApplied={afterGuia} onViewPayment={loadEntry}/>}
          {page === "settings" && (
            <>
              <div className="page-heading">
                <div>
                  <div className="eyebrow">TUDO NO SEU LUGAR</div>
                  <h1>
                    Configurações<span className="dot">.</span>
                  </h1>
                  <p>Conecte as fontes. Mantenha o controle.</p>
                </div>
                <button
                  className="secondary"
                  onClick={() => {
                    setNewName("");
                    setModal("company");
                  }}
                >
                  <Plus size={16} />
                  Nova empresa
                </button>
              </div>
              <LumenSettings status={lumen} onUpdate={applyLumen} work={work} busy={!!busy}/>
              <section className="settings-block">
                <div>
                  <h2>Empresa e plano de contas</h2>
                  <p>
                    {activeCompany?.name ||
                      "Cadastre uma empresa para começar."}
                  </p>
                </div>
                <div className="settings-grid">
                  <Field label="Plano local">
                    <select
                      aria-label="Plano de contas"
                      value={plan}
                      onChange={(e) => setPlan(+e.target.value)}
                    >
                      {plans.map((p) => (
                        <option key={p.id} value={p.id}>
                          {p.name}
                        </option>
                      ))}
                    </select>
                  </Field>
                  <Field label="Código da empresa no Alterdata">
                    <input
                      placeholder={activeCompany?.external_code || "Ex.: 219"}
                      value={externalCode}
                      onChange={(e) => setExternalCode(e.target.value)}
                    />
                  </Field>
                </div>
                <p className="muted">
                  {accounts.length} contas disponíveis. O código é validado
                  contra o cadastro do Alterdata na sincronização.
                </p>
              </section>
              <section className="connections-grid">
                {(["contabil", "fiscal"] as const).map((kind) => (
                  <div className="settings-block" key={kind}>
                    <div className="section-title">
                      <h2>
                        {kind === "contabil"
                          ? "Banco Contábil"
                          : "Banco Fiscal"}
                      </h2>
                      <span
                        className={"status " + (connected[kind] ? "done" : "")}
                      >
                        {autoConnecting[kind] ? "Conectando automaticamente…" : connected[kind]
                          ? "Conectado nesta sessão"
                          : "Somente leitura"}
                      </span>
                    </div>
                    <p>
                      {kind === "contabil"
                        ? "Plano de contas e histórico de lançamentos."
                        : "Notas de entrada e saída, ISS, receitas e deduções."}
                    </p>
                    {profiles[kind] && (
                      <>
                        <div className="settings-grid">
                          <Field label="Servidor">
                            <input
                              value={profiles[kind].host}
                              onChange={(e) => {
                                setConnected((c) => ({ ...c, [kind]: false }));
                                setProfiles((p) => ({
                                  ...p,
                                  [kind]: { ...p[kind], host: e.target.value },
                                }));
                              }}
                            />
                          </Field>
                          <Field label="Porta">
                            <input
                              inputMode="numeric"
                              value={profiles[kind].port}
                              onChange={(e) =>
                                setProfiles((p) => ({
                                  ...p,
                                  [kind]: { ...p[kind], port: +e.target.value },
                                }))
                              }
                            />
                          </Field>
                          <Field label="Banco">
                            <input
                              value={profiles[kind].dbname}
                              onChange={(e) =>
                                setProfiles((p) => ({
                                  ...p,
                                  [kind]: {
                                    ...p[kind],
                                    dbname: e.target.value,
                                  },
                                }))
                              }
                            />
                          </Field>
                          <Field label="Usuário">
                            <input
                              value={profiles[kind].user}
                              onChange={(e) =>
                                setProfiles((p) => ({
                                  ...p,
                                  [kind]: { ...p[kind], user: e.target.value },
                                }))
                              }
                            />
                          </Field>
                        </div>
                        <Field label={autoLogin[kind] ? "Senha · protegida pelo Windows" : "Senha · somente nesta sessão"}>
                          <input
                            type="password"
                            autoComplete="off"
                            value={passwords[kind] || ""}
                            onChange={(e) => {
                              credentialEpoch.current[kind]=(credentialEpoch.current[kind]||0)+1;
                              setAutoConnecting(current=>({...current,[kind]:false}));
                              setAutoLoginErrors(current=>({...current,[kind]:""}));
                              setConnected((c) => ({ ...c, [kind]: false }));
                              setPasswords((p) => ({
                                ...p,
                                [kind]: e.target.value,
                              }));
                            }}
                          />
                        </Field>
                        <label className="connection-auto-login">
                          <input type="checkbox" role="switch" aria-label={`Login automático do Banco ${kind==="contabil"?"Contábil":"Fiscal"}`}
                            checked={!!autoLogin[kind]} disabled={!!busy||(!autoLogin[kind]&&!passwords[kind])}
                            onChange={event=>void work("Configurando login automático",()=>rememberConnection(kind,event.target.checked))}/>
                          <span><strong>Login automático</strong><small>Conectar ao abrir o programa. Senha protegida para este usuário do Windows.</small></span>
                        </label>
                        {autoLoginErrors[kind]&&<p className="connection-auto-error" role="status">{autoLoginErrors[kind]}</p>}
                        <div className="connection-actions">
                          <button
                            className="secondary"
                            disabled={!!busy || !company || !passwords[kind]}
                            onClick={() =>
                              void work("Testando conexão", async () => {
                                await api("connection_test", {
                                  ...scope,
                                  kind,
                                  settings: profiles[kind],
                                  password: passwords[kind],
                                });
                                setConnected((c) => ({ ...c, [kind]: true }));
                                setAutoLoginErrors(current=>({...current,[kind]:""}));
                                if(kind==="contabil")await linkAccountingCompanies();
                                notify(
                                  "Conexão validada em modo somente leitura.",
                                );
                              })
                            }
                          >
                            <Link2 size={15} />
                            Testar conexão
                          </button>
                          <button
                            className="quiet"
                            disabled={!!busy||(!passwords[kind]&&!autoLogin[kind])}
                            onClick={() => void work("Removendo senha salva",async()=>{
                              await rememberConnection(kind,false);
                              setPasswords((p) => ({ ...p, [kind]: "" }));
                              setConnected((c) => ({ ...c, [kind]: false }));
                            })}
                          >
                            <Unplug size={14} />
                            Esquecer senha
                          </button>
                        </div>
                        {kind === "contabil" && (
                          <>
                            <button className="text-button" disabled={!!busy || !passwords.contabil}
                              onClick={()=>void work("Vinculando empresas do Contábil",linkAccountingCompanies)}>
                              <Building2 size={14}/> Vincular todas as empresas do Contábil
                            </button>
                            <p className="muted">As empresas ficam disponíveis no seletor superior. O plano é carregado ao acessar cada uma, mesmo sem lançamentos.</p>
                            <button
                              className="text-button"
                              disabled={!!busy || !passwords.contabil || !plan}
                              onClick={() => setModal("sync")}
                            >
                              <RefreshCw size={14} />
                              Atualizar plano de contas
                            </button>
                            <details className="history-sync">
                              <summary>
                                Atualizar histórico para sugestões
                                <ChevronRight size={14} />
                              </summary>
                              <div className="settings-grid">
                                <Field label="De">
                                  <input
                                    type="date"
                                    value={syncStart}
                                    onChange={(e) =>
                                      setSyncStart(e.target.value)
                                    }
                                  />
                                </Field>
                                <Field label="Até">
                                  <input
                                    type="date"
                                    value={syncEnd}
                                    onChange={(e) => setSyncEnd(e.target.value)}
                                  />
                                </Field>
                              </div>
                              <button
                                className="secondary"
                                disabled={
                                  !!busy ||
                                  !passwords.contabil ||
                                  !activeCompany?.external_code
                                }
                                onClick={() =>
                                  void work(
                                    "Atualizando histórico contábil",
                                    async () => {
                                      await api("sync_history", {
                                        ...scope,
                                        settings: profiles.contabil,
                                        password: passwords.contabil,
                                        start: syncStart,
                                        end: syncEnd,
                                      });
                                      notify(
                                        "Histórico atualizado. As sugestões estão disponíveis no formulário.",
                                      );
                                    },
                                  )
                                }
                              >
                                Atualizar histórico
                              </button>
                            </details>
                          </>
                        )}
                      </>
                    )}
                  </div>
                ))}
              </section>
              <div id="app-update-settings"/>
              <div className="settings-foot">
                <Info size={16} />
                <p>
                  Sem login automático, a senha fica apenas na sessão. Quando ativado,
                  ela é salva com proteção do usuário do Windows. As consultas remotas são somente
                  leitura. Os lançamentos são salvos na base local do Conciliador Contábil e
                  exportados em Excel.
                </p>
              </div>
              <details className="migration-note">
                <summary>
                  Recursos da versão anterior
                  <ChevronRight size={14} />
                </summary>
                <p>
                  A interface Tauri já permite criar, editar, excluir e exportar
                  pagamentos, pesquisar notas e atualizar contas e histórico.
                  O parcelamento de notas está disponível no lançamento por etapas.
                  Importações de Excel e cadastros antigos continuam na versão anterior, que
                  usa a mesma base. Grupos antigos complexos são consultados
                  aqui e editados no editor anterior para preservar os vínculos.
                </p>
                <button
                  className="secondary"
                  onClick={() =>
                    void work("Abrindo editor anterior", async () => {
                      await invoke("aden_legacy");
                    })
                  }
                >
                  <ArrowUpRight size={15} />
                  Abrir editor anterior
                </button>
              </details>
            </>
          )}
        </main>
      )}
      {busy && (
        <div className="working" role="status">
          <Loader2 size={15} className="spin" />
          {busy}…
        </div>
      )}
      {toast && page!=="form" && (
        <div className="toast" role="status">
          <CheckCircle2 size={17} />
          {toast}
        </div>
      )}
      {modal === "accounts" && (
        <Modal
          title="Escolher conta"
          subtitle="Contas do plano da empresa selecionada."
          onClose={() => setModal("")}
        >
          <div className="search modal-search">
            <Search size={17} />
            <input
              autoFocus
              placeholder="Código, classificação ou descrição"
              value={query}
              onChange={(e) => setQuery(e.target.value)}
            />
          </div>
          <div className="account-results">
            {accounts
              .filter((a) =>
                (a.code + " " + a.description + " " + (a as any).classification)
                  .normalize("NFD")
                  .replace(/[\u0300-\u036f]/g, "")
                  .toLowerCase()
                  .includes(
                    query
                      .normalize("NFD")
                      .replace(/[\u0300-\u036f]/g, "")
                      .toLowerCase(),
                  ),
              )
              .map((a) => (
                <button
                  key={a.code}
                  disabled={!a.active || !a.verified || a.kind !== "analitica"}
                  onClick={() => {
                    updatePart(accountTarget, { code: a.code });
                    setModal("");
                  }}
                >
                  <span className="account-code">{a.code}</span>
                  <span>
                    {a.description}
                    <small>
                      {!a.active
                        ? "Inativa"
                        : !a.verified
                          ? "Pendente de confirmação"
                          : a.kind !== "analitica"
                            ? "Conta sintética"
                            : "Conta analítica"}
                    </small>
                  </span>
                  <ArrowUpRight size={15} />
                </button>
              ))}
            {!accounts.length && (
              <p className="empty-message">
                Sincronize o plano contábil em Configurações.
              </p>
            )}
          </div>
        </Modal>
      )}
      {modal === "installment" && <InstallmentDialog scope={scope} note={selectedFiscalNote||{number:form.document,supplier:form.supplier_name,amount_cents:installment?.invoice_cents}} paid={form.amount} date={form.payment_date} initial={installment} entryId={editing?.id} onOpenPayment={id=>{setModal("");loadEntry(id);}} onApply={applyInstallment} onClose={()=>setModal("")}/>}
      {modal === "fiscal" && (
        <Modal
          wide
          title="Pesquisar no Fiscal"
          subtitle={
            (activeCompany?.name || "") +
            " · empresa " +
            (activeCompany?.external_code || "não vinculada")
          }
          onClose={() => {
            if (!busy) setModal("");
          }}
        >
          <div className="fiscal-controls">
            <select
              aria-label="Tipo de pesquisa fiscal"
              value={fiscalMode}
              onChange={(e) => {
                setFiscalMode(e.target.value as any);
                setFiscal(null);
              }}
            >
              <option value="number">Número da nota</option>
              <option value="name">Nome do fornecedor</option>
            </select>
            <input
              autoFocus
              placeholder={
                fiscalMode === "number"
                  ? "Número da nota"
                  : "Parte do nome do fornecedor"
              }
              value={fiscalQuery}
              onChange={(e) => {
                setFiscalQuery(e.target.value);
                setFiscal(null);
              }}
              onKeyDown={(e) => {
                if (e.key === "Enter"&&!e.nativeEvent.isComposing){e.preventDefault();void fiscalSearch();}
              }}
            />
            <button
              className="primary"
              disabled={!!busy || fiscalLoading || !fiscalQuery.trim()}
              onClick={() => void fiscalSearch()}
            >
              Pesquisar
            </button>
          </div>
          <section className="fiscal-selection-summary" aria-label="Notas selecionadas">
            <div><span>{fiscalSelection.length} nota(s) selecionada(s)</span><strong aria-live="polite">{currency(Number.isSafeInteger(fiscalSelectionTotal)?fiscalSelectionTotal:0)}</strong></div>
            <button type="button" className="primary" disabled={!!busy||!fiscalSelection.length||!Number.isSafeInteger(fiscalSelectionTotal)} onClick={applyFiscalSelection}>Aplicar seleção<ArrowRight size={15}/></button>
            {!!fiscalSelection.length&&<FiscalSelectedNotes notes={fiscalSelection} setNotes={setFiscalSelection} noteKey={fiscalNoteKey}/>}
          </section>
          {fiscalLoading&&<p className="notice" role="status" aria-live="polite">Buscando notas no Fiscal…</p>}
          {fiscalError&&<p className="notice" role="alert">{fiscalError}</p>}
          {!passwords.fiscal && !passwords.contabil && (
            <p className="notice">
              Informe a senha do banco Fiscal em Configurações para consultar as
              notas.
            </p>
          )}
          {fiscal && (
            <>
              <div className="fiscal-summary">
                {fiscal.total_count} nota(s) encontrada(s). Confira fornecedor e
                valores antes de usar.
              </div>
              {fiscal.warnings?.map((w: string) => (
                <p className="notice" key={w}>
                  {w}
                </p>
              ))}
              <div className="table-wrap fiscal-results">
                <table>
                  <thead>
                    <tr>
                      <th>Nota / fornecedor</th>
                      <FiscalSortHeader column="date" sort={fiscalSort} busy={!!busy||fiscalLoading} onChange={changeFiscalSort}/>
                      <FiscalSortHeader column="amount" sort={fiscalSort} busy={!!busy||fiscalLoading} onChange={changeFiscalSort}/>
                      <th>Situação / origem</th>
                      <th />
                    </tr>
                  </thead>
                  <tbody>
                    {fiscal.notes.map((n: any) => (
                      <tr key={n.record_key} className={fiscalSelection.some(note=>fiscalNoteKey(note)===fiscalNoteKey(n))?'fiscal-note-selected':''}>
                        <td>
                          <strong>{n.number}</strong>
                          <small>{n.supplier}</small>
                        </td>
                        <td>
                          {isoToDate(n.issue_date || n.reference_date || "")}
                        </td>
                        <td className="numeric">
                          {currency(n.amount_cents || 0)}
                        </td>
                        <td>
                          {n.status || n.cancelled || "—"}
                          <small>{n.source}</small>
                        </td>
                        <td>
                          <button
                            className="text-button fiscal-note-toggle"
                            aria-pressed={fiscalSelection.some(note=>fiscalNoteKey(note)===fiscalNoteKey(n))}
                            aria-label={`${fiscalSelection.some(note=>fiscalNoteKey(note)===fiscalNoteKey(n))?'Remover':'Selecionar'} nota ${n.number}`}
                            disabled={
                              !!busy || fiscalLoading ||
                              !canSelectFiscalNote(n)
                            }
                            onClick={() => {
                              toggleFiscalNote(n);
                            }}
                          >
                            {fiscalSelection.some(note=>fiscalNoteKey(note)===fiscalNoteKey(n))?<><Check size={14}/>Selecionada</>:<><Plus size={14}/>Selecionar</>}
                          </button>
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
                {!fiscal.notes.length && (
                  <p className="empty-message">
                    Nenhuma nota encontrada. Tente buscar pelo nome.
                  </p>
                )}
              </div>
              <div className="pagination">
                <button
                  className="quiet"
                  disabled={!fiscalOffset || !!busy || fiscalLoading}
                  onClick={() =>
                    void fiscalSearch(Math.max(0, fiscalOffset - 100))
                  }
                >
                  Anterior
                </button>
                <span>Página {fiscalOffset / 100 + 1}</span>
                <button
                  className="quiet"
                  disabled={!fiscal.has_more || !!busy || fiscalLoading}
                  onClick={() => void fiscalSearch(fiscalOffset + 100)}
                >
                  Próxima
                </button>
              </div>
            </>
          )}
        </Modal>
      )}
      {modal === "suggestions" && (
        <Modal
          title="Sugestões do histórico"
          subtitle={form.supplier_name + " · operações de pagamento"}
          onClose={() => setModal("")}
        >
          <p className="notice">
            Cada sugestão mantém o lado em que apareceu no histórico. Aplique
            somente após conferir.
          </p>
          <div className="account-results">
            {(["debit", "credit"] as const).map((side) => (
              <div key={side}>
                <h3>{side === "debit" ? "Débito" : "Crédito"}</h3>
                {suggestions?.[side]?.length ? (
                  suggestions[side].map((s: any) => (
                    <button
                      key={s.code}
                      disabled={!s.can_apply}
                      onClick={() => {
                        const target =
                          parts.find((p) => p.side === side && !p.code) ||
                          parts.find((p) => p.side === side);
                        if (target) {
                          setAccountTarget(target.key);
                          setQuery(s.code);
                          setModal("applySuggestion");
                          snapshot.current = JSON.stringify({
                            key: target.key,
                            code: s.code,
                          });
                        }
                      }}
                    >
                      <span className="account-code">{s.code}</span>
                      <span>
                        {s.description}
                        <small>
                          {s.occurrences} ocorrência(s) · último uso{" "}
                          {isoToDate(s.last_date)}
                        </small>
                      </span>
                      <ArrowRight size={15} />
                    </button>
                  ))
                ) : (
                  <p className="empty-message">Sem evidência para este lado.</p>
                )}
              </div>
            ))}
          </div>
          {!suggestions?.sync && (
            <p className="muted">
              Atualize o histórico contábil em Configurações para obter
              sugestões.
            </p>
          )}
        </Modal>
      )}
      {modal === "applySuggestion" && (
        <Modal
          title="Aplicar sugestão?"
          subtitle="A conta atual desta partida será substituída. O lado e o valor permanecem."
          onClose={() => setModal("suggestions")}
        >
          <div className="modal-actions">
            <button
              className="secondary"
              onClick={() => setModal("suggestions")}
            >
              Voltar
            </button>
            <button
              className="primary"
              onClick={() => {
                const s = JSON.parse(snapshot.current);
                updatePart(s.key, { code: s.code });
                setModal("");
              }}
            >
              Aplicar conta
            </button>
          </div>
        </Modal>
      )}
      {(modal === "book" || modal === "company") && (
        <Modal
          title={modal === "book" ? "Nova planilha" : "Nova empresa"}
          subtitle={
            modal === "book"
              ? "Uma planilha independente, sem copiar lançamentos."
              : "Cadastros e lançamentos separados das demais empresas."
          }
          onClose={() => setModal("")}
        >
          <form
            className="small-form"
            onSubmit={(e) => {
              e.preventDefault();
              void work("Criando cadastro", async () => {
                if (modal === "company") {
                  const r = await api("create_company", { name: newName });
                  await boot();
                  setCompany(r.id);
                  setPage("settings");
                } else {
                  const r = await api("create_workbook", {
                    ...scope,
                    name: newName,
                    period: newPeriod,
                  });
                  const d = await api("context", scope);
                  setBooks(d.workbooks);
                  setBook(r.id);
                }
                setNewName("");
                setModal("");
                notify("Cadastro criado.");
              });
            }}
          >
            <Field label="Nome">
              <input
                autoFocus
                required
                value={newName}
                onChange={(e) => setNewName(e.target.value)}
              />
            </Field>
            {modal === "book" && (
              <Field label="Competência">
                <input
                  type="month"
                  required
                  value={newPeriod}
                  onChange={(e) => setNewPeriod(e.target.value)}
                />
              </Field>
            )}
            <button className="primary" disabled={!!busy || !newName.trim()}>
              Criar
            </button>
          </form>
        </Modal>
      )}
      {modal === "discard" && (
        <Modal
          title="Sair sem salvar?"
          subtitle="As alterações deste pagamento ainda não foram gravadas."
          onClose={() => {
            setModal("");
            setPending(null);
          }}
        >
          <div className="modal-actions">
            <button
              className="secondary"
              onClick={() => {
                setModal("");
                setPending(null);
              }}
            >
              Continuar editando
            </button>
            <button
              className="danger"
              onClick={() => {
                setDirty(false);
                reset();
                setModal("");
                pending?.();
                setPending(null);
              }}
            >
              Descartar alterações
            </button>
          </div>
        </Modal>
      )}
      {modal === "delete" && editing && (
        <Modal
          title="Excluir este pagamento?"
          subtitle="Todas as partidas serão excluídas juntas. A operação permanece no histórico de alterações."
          onClose={() => setModal("")}
        >
          <div className="modal-actions">
            <button className="secondary" onClick={() => setModal("")}>
              Cancelar
            </button>
            <button
              className="danger"
              disabled={!!busy}
              onClick={() =>
                void work("Excluindo pagamento", async () => {
                  await api("delete", {
                    ...scope,
                    workbook: book,
                    id: editing.id,
                    revisions: editing.revisions,
                  });
                  setModal("");
                  reset();
                  setPage("list");
                  await refreshList();
                  notify("Pagamento excluído.");
                })
              }
            >
              Excluir pagamento
            </button>
          </div>
        </Modal>
      )}
      {modal === "sync" && (
        <Modal
          title="Atualizar plano de contas?"
          subtitle="As contas serão lidas do Contábil e sincronizadas na empresa atual. O banco remoto não será alterado."
          onClose={() => setModal("")}
        >
          <p>
            {activeCompany?.name} · código{" "}
            {externalCode || activeCompany?.external_code || "não informado"}
          </p>
          <div className="modal-actions">
            <button className="secondary" onClick={() => setModal("")}>
              Cancelar
            </button>
            <button
              className="primary"
              disabled={
                !!busy || !(externalCode || activeCompany?.external_code)
              }
              onClick={() =>
                void work("Sincronizando plano", async () => {
                  const r = await api("sync_accounts", {
                    ...scope,
                    external_code: externalCode || activeCompany?.external_code,
                    settings: profiles.contabil,
                    password: passwords.contabil,
                  });
                  const d = await api("context", scope);
                  setAccounts(d.accounts);
                  await boot();
                  setModal("");
                  notify(r.count + " contas sincronizadas.");
                })
              }
            >
              Atualizar contas
            </button>
          </div>
        </Modal>
      )}
    </div>
  );
}
createRoot(document.getElementById("root")!).render(<App />);
