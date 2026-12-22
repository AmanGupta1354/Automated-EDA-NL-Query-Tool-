import { useEffect, useRef, useState } from "react";
import QueryResult from "./QueryResult";

const EXAMPLE_GROUPS = [
  {
    label: "Your data",
    questions: [
      "How many rows have at least one missing value?",
      "What is the mean of each numeric column?",
    ],
  },
  {
    label: "What to do",
    questions: [
      "Which model should I use for this dataset?",
      "How should I fill the missing values?",
      "Which encoder and scaler should I use?",
    ],
  },
  {
    label: "Learn",
    questions: ["What is the median?", "What is overfitting?", "One-hot vs label encoding?"],
  },
];

const QUICK = EXAMPLE_GROUPS.flatMap((g) => g.questions);

export default function NlQueryChat({ onQuery, engine, waitingForChoice, onAnswered }) {
  const [question, setQuestion] = useState("");
  const [messages, setMessages] = useState([]);
  const [asking, setAsking] = useState(false);
  const scrollRef = useRef(null);

  // Keep the newest answer in view so nobody has to scroll for it.
  useEffect(() => {
    const el = scrollRef.current;
    if (el) el.scrollTo({ top: el.scrollHeight, behavior: "smooth" });
  }, [messages.length, asking]);

  const ask = async (text) => {
    const trimmed = text.trim();
    if (!trimmed || asking) return;

    setAsking(true);
    setQuestion("");

    try {
      const body = await onQuery(trimmed);
      setMessages((prev) => [...prev, { question: trimmed, result: body }]);
    } catch (err) {
      setMessages((prev) => [...prev, { question: trimmed, error: err.message }]);
    } finally {
      setAsking(false);
      onAnswered?.();
    }
  };

  const handleSubmit = (e) => {
    e.preventDefault();
    ask(question);
  };

  return (
    <div className="flex flex-col rounded-xl border border-gray-200 bg-white xl:h-full xl:min-h-0">
      <div className="border-b border-gray-200 px-6 py-4">
        <h2 className="text-lg font-semibold text-gray-800">Ask</h2>
        <p className="text-xs text-gray-500">
          Tap a question or type your own: your data, what to do with it, or any ML concept.
        </p>
      </div>

      <div ref={scrollRef} className="flex max-h-[32rem] flex-col gap-4 overflow-y-auto px-6 py-4 xl:max-h-none xl:min-h-0 xl:flex-1">
        {messages.length === 0 && (
          <div className="flex flex-col gap-2">
            <p className="text-sm text-gray-400">Try one of these:</p>
            {EXAMPLE_GROUPS.map((group) => (
              <div key={group.label} className="flex flex-wrap items-center gap-2">
                <span className="w-24 shrink-0 text-xs font-medium text-gray-500">{group.label}</span>
                {group.questions.map((q) => (
                  <button
                    key={q}
                    type="button"
                    onClick={() => ask(q)}
                    disabled={asking}
                    className="rounded-full border border-gray-200 px-3 py-1 text-xs text-gray-600 hover:bg-gray-50 disabled:opacity-50"
                  >
                    {q}
                  </button>
                ))}
              </div>
            ))}
          </div>
        )}
        {messages.map((m, i) => (
          <div key={i} className="flex flex-col gap-1">
            <div className="self-end rounded-lg bg-gray-100 px-3 py-1.5 text-sm text-gray-800">
              {m.question}
            </div>
            {m.error ? (
              <div className="rounded-lg bg-red-50 px-3 py-2 text-sm text-red-700">
                {m.error}
              </div>
            ) : (
              <QueryResult result={m.result} onAsk={ask} />
            )}
          </div>
        ))}
        {asking && (
          <p className="text-sm text-gray-400">
            {waitingForChoice
              ? "The cloud model failed. Pixel is asking you on the right…"
              : engine === "local"
                ? "Thinking… the local model is slower than the cloud one."
                : "Thinking…"}
          </p>
        )}
      </div>

      {messages.length > 0 && (
        <div className="flex gap-2 overflow-x-auto border-t border-gray-200 px-6 pt-3" aria-label="Quick questions">
          {QUICK.map((q) => (
            <button
              key={q}
              type="button"
              onClick={() => ask(q)}
              disabled={asking}
              className="shrink-0 rounded-full border border-gray-200 px-3 py-1 text-xs text-gray-600 hover:bg-gray-50 disabled:opacity-50"
            >
              {q}
            </button>
          ))}
        </div>
      )}

      <form onSubmit={handleSubmit} className="flex gap-2 border-t border-gray-200 px-6 py-4">
        <input
          type="text"
          value={question}
          onChange={(e) => setQuestion(e.target.value)}
          placeholder="Ask about your data or an ML concept…"
          disabled={asking}
          aria-label="Question about the dataset or machine learning"
          className="flex-1 rounded-lg border border-gray-300 px-3 py-2 text-sm disabled:opacity-50"
        />
        <button
          type="submit"
          disabled={asking || !question.trim()}
          className="rounded-lg bg-indigo-600 px-4 py-2 text-sm font-medium text-white hover:bg-indigo-700 disabled:opacity-40"
        >
          {asking ? "Thinking…" : "Ask"}
        </button>
      </form>
    </div>
  );
}
