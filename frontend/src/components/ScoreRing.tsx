import { useApp } from "../hooks/app";
import type { RiskScore } from "../types";
import { SEVERITY_TEXT } from "./ui";

export function ScoreRing({ risk, caption }: { risk: RiskScore; caption?: string | undefined }) {
  const { t } = useApp();
  const tone = risk.score === 0 ? "text-muted" : SEVERITY_TEXT[risk.level];
  return (
    <div className="flex items-center gap-4" data-testid="score" data-score={risk.score}>
      <svg viewBox="0 0 80 80" className={`size-20 shrink-0 -rotate-90 ${tone}`} aria-hidden>
        <circle cx="40" cy="40" r="34" fill="none" stroke="var(--raised)" strokeWidth="7" />
        <circle cx="40" cy="40" r="34" fill="none" stroke="currentColor" strokeWidth="7" strokeLinecap="round" pathLength="100"
          strokeDasharray={`${risk.score} 100`} className="transition-[stroke-dasharray] duration-500" opacity={risk.score ? 1 : 0} />
        <text x="40" y="40" transform="rotate(90 40 40)" textAnchor="middle" dominantBaseline="central" className="fill-ink text-[22px] font-semibold tabular-nums">{risk.score}</text>
      </svg>
      <div className="min-w-0">
        <p className="text-sm font-semibold">{t("shot.score")}</p>
        <p className={`text-sm ${tone}`}>{risk.score === 0 ? t("score.zero") : t(`severity.${risk.level}`)}{caption && <span className="text-muted"> {caption}</span>}</p>
        <p className="mt-0.5 text-xs text-muted">{t("score.note")}</p>
      </div>
    </div>
  );
}
