import { useEffect, useRef, useState } from "react";
import type { KeyboardEvent } from "react";
import { api } from "../lib/api";
import { cx } from "../lib/cx";
import { providerLabel } from "../lib/format";
import type { ChatContext, ChatTurn } from "../lib/types";
import { Close, Globe, MessageSquare, MirrorMark, Send, Sparkle } from "./Icons";
import { Button } from "./ui";

interface ChatWidgetProps {
  context: ChatContext;
  provider: string | null;
}

interface ChatMessage {
  id: string;
  role: "user" | "assistant";
  content: string;
}

const LANGUAGES = [
  { code: "auto", label: "Auto-detect" },
  { code: "en", label: "English" },
  { code: "hi", label: "हिन्दी · Hindi" },
  { code: "mr", label: "मराठी · Marathi" },
  { code: "es", label: "Español · Spanish" },
  { code: "fr", label: "Français · French" },
  { code: "de", label: "Deutsch · German" },
  { code: "pt", label: "Português · Portuguese" },
  { code: "it", label: "Italiano · Italian" },
];

const WELCOME_SUGGESTIONS = [
  "What does the risk score mean?",
  "Explain the readings",
  "What is stored?",
];

const MAX_TURNS = 20;

function newId(): string {
  if (typeof crypto !== "undefined" && "randomUUID" in crypto) {
    return `msg_${crypto.randomUUID().replace(/-/g, "").slice(0, 12)}`;
  }
  return `msg_${Math.random().toString(36).slice(2, 14)}`;
}

export function ChatWidget({ context, provider }: ChatWidgetProps) {
  const [open, setOpen] = useState(false);
  const [messages, setMessages] = useState<ChatMessage[]>([]);
  const [input, setInput] = useState("");
  const [language, setLanguage] = useState("auto");
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [suggestions, setSuggestions] = useState<string[]>(WELCOME_SUGGESTIONS);
  const [lastLanguage, setLastLanguage] = useState<string | null>(null);
  const [grounded, setGrounded] = useState(false);

  const inputRef = useRef<HTMLTextAreaElement | null>(null);
  const scrollRef = useRef<HTMLDivElement | null>(null);
  const launcherRef = useRef<HTMLButtonElement | null>(null);
  const wasOpenRef = useRef(false);

  useEffect(() => {
    if (open) {
      wasOpenRef.current = true;
      inputRef.current?.focus();
      return;
    }
    // The launcher is unmounted while the dialog is open. Once it remounts,
    // return focus to it so keyboard users are not dropped onto <body>.
    if (wasOpenRef.current) launcherRef.current?.focus();
  }, [open]);

  useEffect(() => {
    const node = scrollRef.current;
    if (node && typeof node.scrollTo === "function") {
      node.scrollTo({ top: node.scrollHeight });
    }
  }, [messages.length, loading, error]);

  function closeChat() {
    setOpen(false);
  }

  async function send(raw: string) {
    const content = raw.trim();
    if (!content || loading) return;

    const userMessage: ChatMessage = { id: newId(), role: "user", content };
    const conversation = [...messages, userMessage];
    setMessages(conversation);
    setInput("");
    setError(null);
    setSuggestions([]);
    setLoading(true);

    const turns: ChatTurn[] = conversation
      .slice(-MAX_TURNS)
      .map(({ role, content: text }) => ({ role, content: text }));

    try {
      const response = await api.chat({
        messages: turns,
        language: language === "auto" ? null : language,
        context,
      });
      setMessages((current) => [
        ...current,
        { id: newId(), role: "assistant", content: response.reply },
      ]);
      setSuggestions(response.suggestions);
      setLastLanguage(response.language_name);
      setGrounded(response.grounded);
    } catch (caught) {
      setError(
        caught instanceof Error && caught.message
          ? caught.message
          : "Mirror could not reply. Please try again.",
      );
    } finally {
      setLoading(false);
    }
  }

  function handleKeyDown(event: KeyboardEvent<HTMLTextAreaElement>) {
    if (event.key === "Escape") {
      closeChat();
      return;
    }
    if (event.key === "Enter" && !event.shiftKey && !event.nativeEvent.isComposing) {
      event.preventDefault();
      void send(input);
    }
  }

  if (!open) {
    return (
      <button
        ref={launcherRef}
        type="button"
        onClick={() => setOpen(true)}
        aria-haspopup="dialog"
        className="fixed bottom-4 right-4 z-40 inline-flex items-center gap-2 rounded-full bg-accent px-4 py-3 text-sm font-semibold text-white shadow-lift transition-colors hover:bg-accent-strong focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent focus-visible:ring-offset-2 focus-visible:ring-offset-canvas sm:bottom-6 sm:right-6"
      >
        <MessageSquare className="h-5 w-5" />
        Ask Mirror
      </button>
    );
  }

  return (
    <section
      role="dialog"
      aria-label="Mirror assistant"
      onKeyDown={(event) => {
        if (event.key === "Escape") closeChat();
      }}
      className="fixed bottom-4 right-4 z-50 flex max-h-[min(40rem,calc(100vh-2rem))] w-[min(24rem,calc(100vw-2rem))] animate-fade-up flex-col overflow-hidden rounded-2xl border border-line bg-surface shadow-lift sm:bottom-6 sm:right-6"
    >
      <div className="flex items-center justify-between gap-3 border-b border-line px-4 py-3">
        <div className="flex min-w-0 items-center gap-2.5">
          <MirrorMark className="h-8 w-8 shrink-0" />
          <div className="min-w-0">
            <p className="font-display text-sm font-semibold leading-tight text-ink">
              Mirror assistant
            </p>
            <p className="truncate text-[11px] text-muted">
              Explains results · replies in your language
            </p>
          </div>
        </div>
        <button
          type="button"
          onClick={closeChat}
          aria-label="Close assistant"
          className="rounded-lg p-1.5 text-muted transition-colors hover:bg-ink/[0.06] hover:text-ink focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent"
        >
          <Close className="h-4 w-4" />
        </button>
      </div>

      <div className="flex items-center gap-2 border-b border-line bg-surface-2/60 px-4 py-2">
        <Globe className="h-3.5 w-3.5 shrink-0 text-muted" />
        <label htmlFor="mirror-chat-language" className="sr-only">
          Reply language
        </label>
        <select
          id="mirror-chat-language"
          value={language}
          onChange={(event) => setLanguage(event.target.value)}
          className="min-w-0 flex-1 cursor-pointer bg-transparent text-xs font-medium text-ink-soft focus:outline-none"
        >
          {LANGUAGES.map((option) => (
            <option key={option.code} value={option.code}>
              {option.label}
            </option>
          ))}
        </select>
        {lastLanguage ? (
          <span className="shrink-0 text-[10px] text-muted">Last: {lastLanguage}</span>
        ) : null}
      </div>

      <div
        ref={scrollRef}
        role="log"
        aria-live="polite"
        aria-label="Conversation with Mirror"
        className="min-h-[12rem] flex-1 space-y-3 overflow-y-auto px-4 py-4 scrollbar-thin"
      >
        {messages.length === 0 ? (
          <div className="space-y-3">
            <div className="flex items-start gap-2 rounded-xl border border-accent/15 bg-accent-soft/50 px-3 py-2.5">
              <Sparkle className="mt-0.5 h-4 w-4 shrink-0 text-accent-strong" />
              <p className="text-xs leading-relaxed text-ink-soft">
                I can explain the current analysis, the readings, the rewrite flow, or how
                your draft is protected. Write in any language, or pick one above.
              </p>
            </div>
            <div className="flex flex-wrap gap-1.5">
              {WELCOME_SUGGESTIONS.map((prompt) => (
                <button
                  key={prompt}
                  type="button"
                  onClick={() => void send(prompt)}
                  className="rounded-full border border-line bg-surface-2/70 px-2.5 py-1 text-left text-[11px] font-medium text-ink-soft transition-colors hover:border-ink/30 hover:bg-surface-2 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent"
                >
                  {prompt}
                </button>
              ))}
            </div>
          </div>
        ) : null}

        {messages.map((message) => (
          <div
            key={message.id}
            className={cx("flex", message.role === "user" ? "justify-end" : "justify-start")}
          >
            <div
              className={cx(
                "max-w-[85%] whitespace-pre-wrap rounded-2xl px-3.5 py-2.5 text-sm leading-relaxed",
                message.role === "user"
                  ? "rounded-br-md bg-ink text-surface"
                  : "rounded-bl-md border border-line/70 bg-surface-2 text-ink",
              )}
            >
              {message.content}
            </div>
          </div>
        ))}

        {loading ? (
          <div className="flex justify-start">
            <div className="inline-flex items-center gap-2 rounded-2xl rounded-bl-md border border-line/70 bg-surface-2 px-3.5 py-2.5 text-xs text-muted">
              <span className="h-1.5 w-1.5 animate-pulse rounded-full bg-accent" />
              Mirror is reading…
            </div>
          </div>
        ) : null}

        {error ? (
          <p
            role="alert"
            className="rounded-xl border border-danger/20 bg-danger-soft/70 px-3 py-2 text-xs leading-relaxed text-danger"
          >
            {error}
          </p>
        ) : null}
      </div>

      {suggestions.length > 0 && !loading ? (
        <div className="flex flex-wrap gap-1.5 border-t border-line/70 px-4 pb-2 pt-2">
          {suggestions.map((suggestion) => (
            <button
              key={suggestion}
              type="button"
              onClick={() => void send(suggestion)}
              className="rounded-full border border-line bg-surface px-2.5 py-1 text-left text-[11px] font-medium text-ink-soft transition-colors hover:border-ink/30 hover:bg-surface-2 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent"
            >
              {suggestion}
            </button>
          ))}
        </div>
      ) : null}

      <form
        onSubmit={(event) => {
          event.preventDefault();
          void send(input);
        }}
        className="border-t border-line bg-surface px-3 py-3"
      >
        <label htmlFor="mirror-chat-input" className="sr-only">
          Message Mirror
        </label>
        <div className="flex items-end gap-2">
          <textarea
            id="mirror-chat-input"
            ref={inputRef}
            value={input}
            onChange={(event) => setInput(event.target.value)}
            onKeyDown={handleKeyDown}
            rows={1}
            maxLength={4000}
            placeholder="Ask about the analysis…"
            className="field max-h-28 min-h-[2.5rem] flex-1 resize-none py-2 scrollbar-thin"
          />
          <Button
            type="submit"
            variant="primary"
            size="md"
            loading={loading}
            disabled={!input.trim()}
            aria-label="Send message"
            className="shrink-0 px-3"
          >
            {loading ? null : <Send className="h-4 w-4" />}
          </Button>
        </div>
        <p className="mt-2 text-[10px] leading-relaxed text-muted">
          {grounded ? "Grounded in your current workspace. " : ""}
          {provider ? `${providerLabel(provider)}. ` : ""}
          Replies use a third-party model; nothing is stored. Not a counselor or
          emergency service.
        </p>
      </form>
    </section>
  );
}
