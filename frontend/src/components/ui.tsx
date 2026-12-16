import { CircleAlert, Info, TriangleAlert } from "lucide-react";
import type { ButtonHTMLAttributes, ReactNode, SelectHTMLAttributes } from "react";
import { useApp } from "../hooks/app";
import type { Category, Severity } from "../types";

const VARIANTS = {
  primary: "bg-accent text-on-accent hover:brightness-110 font-medium",
  secondary: "bg-raised text-ink border border-line hover:border-muted",
  ghost: "text-muted hover:text-ink hover:bg-raised",
  danger: "bg-critical text-bg hover:brightness-110 font-medium",
};

export function Button({ variant = "secondary", icon, children, className = "", ...rest }:
  ButtonHTMLAttributes<HTMLButtonElement> & { variant?: keyof typeof VARIANTS; icon?: ReactNode }) {
  return (
    <button type="button" {...rest}
      className={`inline-flex min-h-9 items-center justify-center gap-2 rounded-lg px-3.5 py-1.5 text-sm whitespace-nowrap transition disabled:opacity-45 disabled:hover:brightness-100 ${VARIANTS[variant]} ${className}`}>
      {icon}
      {children}
    </button>
  );
}

export function IconButton({ label, active, className = "", ...rest }: ButtonHTMLAttributes<HTMLButtonElement> & { label: string; active?: boolean }) {
  return (
    <button type="button" aria-label={label} title={label} aria-pressed={active} {...rest}
      className={`inline-grid size-9 place-items-center rounded-lg transition disabled:opacity-35 ${active ? "bg-accent text-on-accent" : "text-muted hover:bg-raised hover:text-ink"} ${className}`} />
  );
}

export function Panel({ title, action, children, className = "" }: { title?: string; action?: ReactNode; children: ReactNode; className?: string }) {
  return (
    <section className={`rounded-xl border border-line bg-surface ${className}`}>
      {title && (
        <header className="flex min-h-12 flex-wrap items-center justify-between gap-x-3 gap-y-1 border-b border-line px-4 py-2">
          <h2 className="text-sm font-semibold">{title}</h2>
          {action}
        </header>
      )}
      {children}
    </section>
  );
}

export function PageHeader({ title, lead, badge, children }: { title: string; lead?: string; badge?: string; children?: ReactNode }) {
  return (
    <header className="mb-6 flex flex-wrap items-end justify-between gap-x-6 gap-y-4">
      <div>
        <h1 className="flex flex-wrap items-center gap-3 text-2xl font-semibold tracking-tight">
          {title}
          {badge && <span className="rounded-md border border-medium/50 px-2 py-0.5 text-xs font-medium tracking-normal text-medium">{badge}</span>}
        </h1>
        {lead && <p className="mt-1 max-w-2xl text-muted">{lead}</p>}
      </div>
      {children && <div className="flex flex-wrap items-center gap-2">{children}</div>}
    </header>
  );
}

export function Select({ label, className = "", children, ...rest }: SelectHTMLAttributes<HTMLSelectElement> & { label: string }) {
  return (
    <label className={`flex items-center gap-2 text-sm text-muted ${className}`}>
      <span className="whitespace-nowrap">{label}</span>
      <select {...rest} className="min-h-9 min-w-0 flex-1 rounded-lg border border-line bg-raised px-2.5 py-1.5 text-sm text-ink">{children}</select>
    </label>
  );
}

const NOTICE = {
  error: ["border-critical/50 text-critical", CircleAlert],
  warn: ["border-medium/50 text-medium", TriangleAlert],
  info: ["border-line text-muted", Info],
} as const;

export function Notice({ kind = "info", children, action }: { kind?: keyof typeof NOTICE; children: ReactNode; action?: ReactNode }) {
  const [tone, Icon] = NOTICE[kind];
  return (
    <div role={kind === "error" ? "alert" : "status"} className={`flex items-start gap-3 rounded-lg border bg-surface px-4 py-3 text-sm ${tone}`}>
      <Icon className="mt-0.5 size-4 shrink-0" aria-hidden />
      <div className="min-w-0 flex-1 text-ink">{children}</div>
      {action}
    </div>
  );
}

export const SEVERITY_TEXT: Record<Severity, string> = {
  CRITICAL: "text-critical", HIGH: "text-high", MEDIUM: "text-medium", LOW: "text-low", INFO: "text-muted",
};

/** A shape as well as a colour, so that severity never depends on colour vision alone. */
export function SeverityMark({ severity, label = true }: { severity: Severity; label?: boolean }) {
  const { t } = useApp();
  const bars = { CRITICAL: 4, HIGH: 3, MEDIUM: 2, LOW: 1, INFO: 0 }[severity];
  return (
    <span className={`inline-flex items-center gap-1.5 text-xs font-medium ${SEVERITY_TEXT[severity]}`}>
      <svg viewBox="0 0 16 12" className="h-3 w-4" aria-hidden>
        {[0, 1, 2, 3].map((i) => (
          <rect key={i} x={i * 4} y={9 - i * 3} width="3" height={3 + i * 3} rx="0.8" fill="currentColor" opacity={i < bars ? 1 : 0.22} />
        ))}
      </svg>
      {label ? t(`severity.${severity}`) : <span className="sr-only">{t(`severity.${severity}`)}</span>}
    </span>
  );
}

const NAMES: Partial<Record<Category, string>> = {
  IBAN: "IBAN", BIC: "BIC / SWIFT", JWT: "JSON Web Token", API_KEY: "API key", QR_CODE: "QR code", ID_NUMBER: "ID number",
  SECRET_URL: "URL with a secret", EMAIL: "E-mail address", PHONE: "Phone number", CREDIT_CARD: "Payment card", MANUAL: "Your mask",
  MEDICAL: "Medical information", ADDRESS: "Postal address", FINANCIAL_AMOUNT: "Financial amount", LICENSE_PLATE: "Vehicle plate",
  CUSTOM_KEYWORD: "Your keyword", REFERENCE: "Reference number", PERSONAL_DETAIL: "Personal detail", BANK_ACCOUNT: "Bank account", SESSION_ID: "Session ID",
};
export const categoryName = (c: string) => {
  const plain = c.toLowerCase().replaceAll("_", " ");
  return NAMES[c as Category] ?? plain.charAt(0).toUpperCase() + plain.slice(1);
};

export function Progress({ value, label }: { value: number; label: string }) {
  return (
    <div>
      <div className="mb-1.5 flex justify-between text-sm"><span>{label}</span><span className="tabular-nums text-muted">{Math.round(value * 100)} %</span></div>
      <div role="progressbar" aria-label={label} aria-valuenow={Math.round(value * 100)} aria-valuemin={0} aria-valuemax={100} className="h-2 overflow-hidden rounded-full bg-raised">
        <div className="h-full rounded-full bg-accent transition-[width]" style={{ width: `${value * 100}%` }} />
      </div>
    </div>
  );
}

export function PolicyPicker({ disabled, modes = true }: { disabled?: boolean; modes?: boolean }) {
  const { prefs, setPrefs, policies, capabilities, t } = useApp();
  return (
    <>
      <Select label={t("common.policy")} value={prefs.policy} disabled={disabled} onChange={(e) => setPrefs({ policy: e.target.value })}>
        {policies.length === 0 && <option value={prefs.policy}>{prefs.policy}</option>}
        {policies.map((p) => <option key={p.id} value={p.id}>{p.name}</option>)}
      </Select>
      {modes && (
        <Select label={t("common.mode")} value={prefs.mode} disabled={disabled} onChange={(e) => setPrefs({ mode: e.target.value as typeof prefs.mode })}>
          {(["fast", "intelligent", "advanced"] as const).map((m) => (
            <option key={m} value={m} disabled={capabilities ? !capabilities.modes[m] && m === "advanced" : false}>{t(`mode.${m}`)}</option>
          ))}
        </Select>
      )}
    </>
  );
}
