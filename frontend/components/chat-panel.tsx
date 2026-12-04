"use client";

import { useState } from "react";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { api, type ChatAnswer } from "@/lib/api";

type Message = {
  role: "user" | "assistant";
  text: string;
  citations: string[];
  provider?: string;
  model?: string | null;
};

const SUGGESTIONS = [
  "What passed?",
  "Why did you flag the allergen statement?",
  "Is the barcode valid?",
];

export function ChatPanel({ analysisId }: { analysisId: string }) {
  const [question, setQuestion] = useState("");
  const [messages, setMessages] = useState<Message[]>([]);
  const [pending, setPending] = useState(false);
  const [error, setError] = useState<string | null>(null);

  async function ask(text: string) {
    const trimmed = text.trim();
    if (!trimmed || pending) return;
    setPending(true);
    setError(null);
    setMessages((current) => [...current, { role: "user", text: trimmed, citations: [] }]);
    setQuestion("");
    try {
      const answer = await api<ChatAnswer>(`/api/chat/${analysisId}/ask`, {
        method: "POST",
        headers: { "content-type": "application/json" },
        body: JSON.stringify({ question: trimmed }),
      });
      setMessages((current) => [
        ...current,
        {
          role: "assistant",
          text: answer.answer,
          citations: answer.citations.map((citation) => citation.code),
          provider: answer.provider,
          model: answer.model,
        },
      ]);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not answer");
    } finally {
      setPending(false);
    }
  }

  return (
    <Card>
      <CardHeader>
        <CardTitle>Ask about this audit</CardTitle>
      </CardHeader>
      <CardContent className="space-y-4">
        {messages.length === 0 ? (
          <div className="flex flex-wrap gap-2">
            {SUGGESTIONS.map((suggestion) => (
              <button
                key={suggestion}
                onClick={() => ask(suggestion)}
                className="rounded-full border border-slate-200 bg-white px-3 py-1 text-xs text-slate-600 hover:bg-slate-100"
              >
                {suggestion}
              </button>
            ))}
          </div>
        ) : null}

        <div className="space-y-3">
          {messages.map((message, index) => (
            <div
              key={index}
              className={
                message.role === "user"
                  ? "ml-auto max-w-[85%] rounded-lg bg-slate-900 px-3 py-2 text-sm text-white"
                  : "max-w-[95%] rounded-lg bg-slate-50 px-3 py-2 text-sm text-slate-800"
              }
            >
              <p className="whitespace-pre-wrap">{message.text}</p>
              {message.role === "assistant" ? (
                <p className="mt-2 text-[10px] text-slate-400">
                  {message.provider === "llm"
                    ? `AI answer · ${message.model ?? "model"}`
                    : "Rules-based answer"}
                </p>
              ) : null}
              {message.citations.length > 0 ? (
                <p className="mt-2 flex flex-wrap gap-1">
                  {message.citations.map((code, index) => (
                    <span
                      key={`${code}-${index}`}
                      className="rounded border border-slate-200 bg-white px-1.5 py-0.5 font-mono text-[10px] text-slate-500"
                    >
                      {code}
                    </span>
                  ))}
                </p>
              ) : null}
            </div>
          ))}
        </div>

        {error ? <p className="text-xs text-red-600">{error}</p> : null}

        <form
          onSubmit={(event) => {
            event.preventDefault();
            ask(question);
          }}
          className="flex gap-2"
        >
          <Input
            value={question}
            onChange={(event) => setQuestion(event.target.value)}
            placeholder="Ask about a finding or check..."
          />
          <Button type="submit" disabled={pending || !question.trim()}>
            {pending ? "..." : "Ask"}
          </Button>
        </form>
      </CardContent>
    </Card>
  );
}
