"use client";
import { useState } from "react";
import { AgentT, ToolCallT } from "../lib/api";

function ToolCallView({ tc, i }: { tc: ToolCallT; i: number }) {
  const [open, setOpen] = useState(false);
  return (
    <div className="rounded-md border border-edge bg-base/50 text-xs">
      <button
        onClick={() => setOpen((o) => !o)}
        className="flex w-full items-center justify-between px-2.5 py-1.5 text-left transition hover:bg-elev/50"
      >
        <span className="flex items-center gap-1.5">
          <span className="flex h-4 w-4 items-center justify-center rounded-full bg-sky-500/20 font-mono text-[9px] text-sky-300">
            {i + 1}
          </span>
          <span className="font-mono text-sky-300">{tc.tool}</span>
          <span className="font-mono text-[10px] text-muted/50">
            ({Object.keys(tc.arguments).join(", ") || "—"})
          </span>
        </span>
        <span className="text-muted/60">{open ? "▾" : "▸"}</span>
      </button>
      {open && (
        <div className="space-y-1 border-t border-edge px-2.5 py-1.5">
          <div>
            <span className="text-muted/60">args: </span>
            <code className="font-mono text-[10px] text-ink/80">{JSON.stringify(tc.arguments)}</code>
          </div>
          <div>
            <span className="text-muted/60">returned: </span>
            <span className="text-ink/80">{tc.result_summary}</span>
          </div>
          {tc.result != null && (
            <pre className="max-h-36 overflow-auto scrollbar-thin rounded bg-base p-1.5 font-mono text-[10px] text-muted/70">
              {JSON.stringify(tc.result, null, 2)}
            </pre>
          )}
        </div>
      )}
    </div>
  );
}

export default function ChatPanel({
  result,
  loading,
  error,
  onAsk,
}: {
  result: AgentT | null;
  loading: boolean;
  error: string | null;
  onAsk: (q: string) => void;
}) {
  const [q, setQ] = useState("Which operating window is safest?");
  const [showReasoning, setShowReasoning] = useState(false);

  function ask(question: string) {
    if (loading) return;
    setQ(question);
    onAsk(question);
  }

  return (
    <div className="panel flex flex-col p-4">
      <div className="panel-header">Ask THERMOS</div>

      <div className="mt-2 flex gap-2">
        <input
          value={q}
          onChange={(e) => setQ(e.target.value)}
          onKeyDown={(e) => {
            if (e.key === "Enter" && !loading) ask(q);
          }}
          className="w-full rounded-md border border-edge bg-base px-2.5 py-1.5 text-sm text-ink placeholder:text-muted/40 focus:border-sky-500"
          placeholder="Ask a question about heat risk…"
        />
        <button
          onClick={() => ask(q)}
          disabled={loading}
          className="rounded-md bg-sky-600 px-3.5 py-1.5 text-sm font-medium text-white transition hover:bg-sky-500 disabled:opacity-40"
        >
          {loading ? "…" : "Ask"}
        </button>
      </div>
      <button
        onClick={() => ask("Which operating window is safest?")}
        disabled={loading}
        className="mt-1.5 self-start text-[11px] text-sky-400 transition hover:text-sky-300 disabled:opacity-40"
      >
        → Which operating window is safest?
      </button>

      {error && (
        <div className="mt-2 rounded-md border border-red-500/40 bg-red-500/10 p-2 text-xs text-red-300">{error}</div>
      )}

      <div className="mt-2 max-h-72 space-y-2 overflow-y-auto scrollbar-thin">
        {loading && !result && (
          <div className="space-y-2">
            <div className="skeleton h-12 w-full" />
            <div className="skeleton h-6 w-3/4" />
            <div className="skeleton h-6 w-2/3" />
          </div>
        )}
        {result && (
          <>
            <div className="whitespace-pre-wrap rounded-md border border-edge bg-base/50 p-2.5 text-sm leading-relaxed text-ink">
              {result.response}
            </div>
            {result.tool_calls.length > 0 && (
              <div>
                <button
                  onClick={() => setShowReasoning((s) => !s)}
                  className="text-[11px] text-sky-400 transition hover:text-sky-300"
                >
                  {showReasoning ? "▾ Hide reasoning" : "▸ Show reasoning"} ({result.tool_calls.length} tool calls)
                </button>
                {showReasoning && (
                  <div className="mt-1 space-y-1">
                    {result.tool_calls.map((tc, i) => (
                      <ToolCallView key={i} tc={tc} i={i} />
                    ))}
                  </div>
                )}
              </div>
            )}
          </>
        )}
      </div>
    </div>
  );
}
