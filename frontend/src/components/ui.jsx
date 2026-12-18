import { DIFFICULTIES, GRADES, gradeLabel } from "../lib/constants.js";

export function Card({ title, description, actions, children, className = "" }) {
  return (
    <section className={`rounded-xl border border-slate-200 bg-white shadow-sm ${className}`}>
      {(title || actions) && (
        <div className="flex flex-wrap items-start justify-between gap-3 border-b border-slate-100 px-5 py-4">
          <div>
            {title && <h2 className="text-base font-semibold text-slate-900">{title}</h2>}
            {description && <p className="mt-1 text-sm text-slate-500">{description}</p>}
          </div>
          {actions && <div className="flex flex-wrap gap-2">{actions}</div>}
        </div>
      )}
      <div className="p-5">{children}</div>
    </section>
  );
}

const buttonStyles = {
  primary: "bg-brand text-white hover:bg-brand-dark disabled:bg-slate-300",
  secondary: "border border-slate-300 bg-white text-slate-700 hover:bg-slate-50 disabled:text-slate-400",
  danger: "border border-red-200 bg-white text-red-700 hover:bg-red-50 disabled:text-red-300",
  ghost: "text-brand hover:bg-blue-50 disabled:text-slate-400",
};

export function Button({ variant = "primary", className = "", busy = false, children, ...props }) {
  return (
    <button
      className={`inline-flex min-h-10 items-center justify-center gap-2 rounded-lg px-4 text-sm font-semibold transition-colors focus-visible:outline focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-brand disabled:cursor-not-allowed ${buttonStyles[variant]} ${className}`}
      disabled={busy || props.disabled}
      type={props.type || "button"}
      {...props}
    >
      {busy && <Spinner />}
      {children}
    </button>
  );
}

export function Spinner() {
  return (
    <span
      aria-hidden="true"
      className="h-4 w-4 animate-spin rounded-full border-2 border-current border-r-transparent"
    />
  );
}

export function Field({ label, hint, children, required }) {
  return (
    <label className="block text-sm font-medium text-slate-700">
      {label}
      {required && <span className="text-red-600"> *</span>}
      <div className="mt-1.5">{children}</div>
      {hint && <span className="mt-1.5 block text-xs font-normal text-slate-500">{hint}</span>}
    </label>
  );
}

export const inputClass =
  "block min-h-11 w-full rounded-lg border border-slate-300 bg-white px-3 text-sm font-normal text-slate-900 outline-none transition placeholder:text-slate-400 hover:border-slate-400 focus:border-brand focus:ring-2 focus:ring-brand/15 disabled:bg-slate-50";

export function Segmented({ options, value, onChange, name }) {
  return (
    <div className="flex flex-wrap gap-2" role="radiogroup" aria-label={name}>
      {options.map((option) => {
        const active = option.id === value;
        return (
          <button
            aria-checked={active}
            className={`min-h-11 rounded-lg border px-4 py-2 text-left text-sm transition-colors ${
              active
                ? "border-brand bg-blue-50 font-semibold text-brand ring-1 ring-brand"
                : "border-slate-300 bg-white text-slate-700 hover:border-slate-400"
            }`}
            key={option.id}
            onClick={() => onChange(option.id)}
            role="radio"
            type="button"
          >
            {option.label}
            {option.description && (
              <span className="block text-xs font-normal text-slate-500">{option.description}</span>
            )}
          </button>
        );
      })}
    </div>
  );
}

export function Alert({ tone = "error", children }) {
  if (!children) return null;
  const styles = {
    error: "border-red-200 bg-red-50 text-red-800",
    success: "border-green-200 bg-green-50 text-green-800",
    info: "border-blue-100 bg-blue-50 text-slate-700",
    warning: "border-amber-200 bg-amber-50 text-amber-900",
  };
  return (
    <div className={`rounded-lg border px-4 py-3 text-sm leading-6 ${styles[tone]}`} role={tone === "error" ? "alert" : "status"}>
      {children}
    </div>
  );
}

export function GradeSelect({ value, onChange, className = "" }) {
  return (
    <select aria-label="Standard" className={`${inputClass} ${className}`} onChange={(event) => onChange(Number(event.target.value))} value={value}>
      {GRADES.map((grade) => (
        <option key={grade} value={grade}>
          {gradeLabel(grade)}
        </option>
      ))}
    </select>
  );
}

export function DifficultyBadge({ difficulty }) {
  const item = DIFFICULTIES.find((d) => d.id === difficulty) || DIFFICULTIES[1];
  return (
    <span className={`inline-flex rounded-full px-2 py-0.5 text-[11px] font-semibold ring-1 ring-inset print:hidden ${item.badge}`}>
      {item.label}
    </span>
  );
}

export function EmptyState({ title, children }) {
  return (
    <div className="rounded-lg border border-dashed border-slate-300 px-6 py-10 text-center">
      <p className="text-sm font-semibold text-slate-700">{title}</p>
      {children && <div className="mt-1 text-sm text-slate-500">{children}</div>}
    </div>
  );
}

export function SubjectInput({ value, onChange, subjects, id = "subject-options" }) {
  return (
    <>
      <input
        className={inputClass}
        list={id}
        maxLength={80}
        onChange={(event) => onChange(event.target.value)}
        placeholder="e.g. Science Part 1"
        required
        value={value}
      />
      <datalist id={id}>
        {subjects.map((subject) => (
          <option key={subject} value={subject} />
        ))}
      </datalist>
    </>
  );
}
