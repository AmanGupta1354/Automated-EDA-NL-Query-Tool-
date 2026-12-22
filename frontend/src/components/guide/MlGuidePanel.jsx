import BaselineTable from "./BaselineTable";
import EncodingTable from "./EncodingTable";
import Explanation from "./Explanation";
import FindingsList from "./FindingsList";
import ProblemSummary from "./ProblemSummary";
import StarterCode from "./StarterCode";
import { useState } from "react";
import { SectionTabs } from "../../workspace/SectionTabs";

function Section({ hint, children }) {
  return (
    <section className="flex flex-col gap-3">
      {hint && <p className="text-xs text-gray-500">{hint}</p>}
      {children}
    </section>
  );
}

function guideTabs(report) {
  const high = report.findings.filter((f) => f.severity === "high").length;
  return [
    { id: "check", label: "Check", badge: report.findings.length, warn: high > 0 },
    { id: "prepare", label: "Prepare" },
    { id: "encode", label: "Encode & scale" },
    { id: "models", label: "Models", badge: report.models.length },
    { id: "scores", label: "Scores" },
    { id: "code", label: "Code" },
    { id: "explain", label: "Explain" },
  ];
}

export default function MlGuidePanel({ guide, columns, engine }) {
  const { target, report, loading, error, explanation, explaining, load, explain } = guide;
  const options = report?.candidate_targets ?? columns;
  const [tab, setTab] = useState("check");
  const tabs = report ? guideTabs(report) : [];

  return (
    <div className="flex flex-col gap-6 rounded-xl border border-gray-200 bg-white p-6">
      <div className="flex flex-wrap items-end justify-between gap-4">
        <div>
          <h2 className="text-lg font-semibold text-gray-800">ML Guide</h2>
          <p className="text-xs text-gray-500">
            What kind of problem this is, what to fix in the data, and which models to try,
            with real scores from your data.
          </p>
        </div>
        <label className="flex items-center gap-2 text-sm text-gray-600">
          Column to predict
          <select
            value={target ?? ""}
            onChange={(e) => load(e.target.value)}
            disabled={loading}
            aria-label="Column to predict"
            className="rounded-md border border-gray-300 px-2 py-1.5 text-sm text-gray-800 disabled:opacity-50"
          >
            {!target && <option value="">Choose…</option>}
            {options.map((c) => (
              <option key={c} value={c}>
                {c}
                {report && c === report.suggested_target ? " (suggested)" : ""}
              </option>
            ))}
          </select>
        </label>
      </div>

      {error && (
        <div className="rounded-lg bg-red-50 px-3 py-2 text-sm text-red-700">{error}</div>
      )}

      {loading && (
        <p className="text-sm text-gray-500">
          Analyzing the data and training baseline models with cross-validation…
        </p>
      )}

      {report && !loading && (
        <>
          <ProblemSummary report={report} />
          <SectionTabs tabs={tabs} active={tab} onChange={setTab}>
            {tab === "check" && (
              <Section hint="Problems that would mislead a model, most important first.">
                <FindingsList findings={report.findings} />
              </Section>
            )}
            {tab === "prepare" && (
              <Section hint="Do these steps in order.">
                <ol className="ml-5 list-decimal space-y-1.5 text-sm text-gray-700">
                  {report.preprocessing.map((step) => (
                    <li key={step}>{step}</li>
                  ))}
                </ol>
              </Section>
            )}
            {tab === "encode" && (
              <Section hint="Models need numbers on comparable scales. The right encoder or scaler for each column, and why.">
                <EncodingTable encoding={report.encoding} />
              </Section>
            )}
            {tab === "models" && (
              <div className="grid grid-cols-1 gap-3 md:grid-cols-2">
                {report.models.map((m) => (
                  <div key={m.name} className="rounded-lg border border-gray-200 p-3 text-sm">
                    <p className="font-medium text-gray-900">{m.name}</p>
                    <p className="mt-1 text-gray-600">{m.why}</p>
                    <p className="mt-1 text-xs text-gray-500">Watch out: {m.watch_out}</p>
                  </div>
                ))}
              </div>
            )}
            {tab === "scores" && <BaselineTable baselines={report.baselines} />}
            {tab === "code" && <StarterCode code={report.starter_code} />}
            {tab === "explain" && (
              <div className="flex flex-col gap-3">
                {!explanation && (
                  <button
                    type="button"
                    onClick={explain}
                    disabled={explaining}
                    className="self-start rounded-lg border border-sky-300 bg-sky-50 px-4 py-2 text-sm font-medium text-sky-800 hover:bg-sky-100 disabled:opacity-50"
                  >
                    {explaining
                      ? engine === "local"
                        ? "Reading the analysis (the local model is slower)…"
                        : "Reading the analysis…"
                      : "Explain this in plain English"}
                  </button>
                )}
                {explanation && <Explanation text={explanation} streaming={explaining} />}
              </div>
            )}
          </SectionTabs>
        </>
      )}
    </div>
  );
}
