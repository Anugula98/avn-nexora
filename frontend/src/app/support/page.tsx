"use client";

import { FormEvent, useEffect, useState } from "react";
import { apiRequest } from "@/services/api";
import { getCartBadges } from "@/services/catalog";

interface HelpArticle {
  id: string;
  title: string;
  category: string;
  summary: string;
  body: string;
}

interface SupportTicket {
  id: string;
  ticket_number: string;
  subject: string;
  category: string;
  status: string;
  // The customer API already leaves out internal staff notes.
  messages?: { id: string; direction: "inbound" | "outbound"; body: string; created_at: string }[];
}

export default function SupportCenterPage() {
  const [searchQuery, setSearchQuery] = useState("");
  const [articles, setArticles] = useState<HelpArticle[]>([]);
  const [suggestions, setSuggestions] = useState<HelpArticle[]>([]);
  const [tickets, setTickets] = useState<SupportTicket[]>([]);
  const [subject, setSubject] = useState("");
  const [category, setCategory] = useState("technical");
  const [body, setBody] = useState("");
  const [feedback, setFeedback] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    apiRequest<HelpArticle[]>(`/support/kb/?q=${encodeURIComponent(searchQuery)}`)
      .then(setArticles)
      .catch(() => setArticles([]));
  }, [searchQuery]);

  useEffect(() => {
    if (!subject.trim()) {
      return;
    }
    let cancelled = false;
    apiRequest<HelpArticle[]>(
      `/support/kb/suggest/?q=${encodeURIComponent(subject)}&category=${encodeURIComponent(category)}`
    )
      .then((res) => {
        if (!cancelled) setSuggestions(res);
      })
      .catch(() => {
        if (!cancelled) setSuggestions([]);
      });
    return () => {
      cancelled = true;
    };
  }, [subject, category]);

  useEffect(() => {
    let active = true;
    const controller = new AbortController();
    getCartBadges(controller.signal).then(
      (badges) => {
        if (!active || !badges.authenticated) return;
        apiRequest<SupportTicket[]>("/support/tickets/")
          .then((res) => {
            if (active) setTickets(res);
          })
          .catch(() => {
            if (active) setTickets([]);
          });
      },
      () => undefined,
    );
    return () => {
      active = false;
      controller.abort();
    };
  }, []);

  async function handleCreateTicket(e: FormEvent) {
    e.preventDefault();
    setError(null);
    setFeedback(null);
    try {
      const created = await apiRequest<SupportTicket>("/support/tickets/", {
        method: "POST",
        body: JSON.stringify({ subject, category, body }),
      });
      setTickets((prev) => [created, ...prev]);
      setFeedback(`Ticket ${created.ticket_number} created.`);
      setSubject("");
      setBody("");
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to create ticket.");
    }
  }

  return (
    <div className="mx-auto max-w-5xl px-4 py-10 space-y-8">
      <header>
        <h1 className="text-3xl font-bold">Support &amp; Help Center</h1>
        <p className="text-sm text-muted-foreground mt-1">
          Search troubleshooting guides or open a support ticket with our engineering team.
        </p>
      </header>

      {feedback && (
        <div className="rounded border border-emerald-500/40 bg-emerald-500/10 p-3 text-sm">
          {feedback}
        </div>
      )}
      {error && (
        <div className="rounded border border-red-500/40 bg-red-500/10 p-3 text-sm text-red-700">
          {error}
        </div>
      )}

      <section className="rounded-lg border p-5 space-y-3">
        <h2 className="text-xl font-semibold">Knowledge Base &amp; FAQs</h2>
        <input
          className="w-full rounded border px-3 py-2 text-sm bg-transparent"
          placeholder="Search help articles..."
          value={searchQuery}
          onChange={(e) => setSearchQuery(e.target.value)}
        />
        {articles.length === 0 ? (
          <p className="text-sm text-muted-foreground">No published help articles match your query.</p>
        ) : (
          <ul className="space-y-2">
            {articles.map((art) => (
              <li key={art.id} className="rounded border p-3">
                <p className="font-medium">{art.title}</p>
                <p className="text-xs text-muted-foreground">{art.summary || art.body}</p>
              </li>
            ))}
          </ul>
        )}
      </section>

      <div className="grid gap-8 md:grid-cols-2">
        <form onSubmit={handleCreateTicket} className="rounded-lg border p-5 space-y-3">
          <h2 className="text-xl font-semibold">Create Support Ticket</h2>
          <label htmlFor="ticket-category" className="block text-sm font-medium">Category</label>
          <select
            id="ticket-category"
            className="w-full rounded border px-3 py-2 text-sm bg-transparent"
            value={category}
            onChange={(e) => setCategory(e.target.value)}
          >
            <option value="order">Order</option>
            <option value="product">Product</option>
            <option value="technical">Technical</option>
            <option value="installation">Installation</option>
            <option value="repair">Repair</option>
            <option value="warranty">Warranty</option>
          </select>
          <input
            className="w-full rounded border px-3 py-2 text-sm bg-transparent"
            placeholder="Ticket Subject"
            value={subject}
            onChange={(e) => {
              const val = e.target.value;
              setSubject(val);
              if (!val.trim()) setSuggestions([]);
            }}
            required
          />
          {suggestions.length > 0 && (
            <div className="rounded border border-cyan-500/30 bg-cyan-500/5 p-3 text-xs space-y-1">
              <p className="font-semibold">Suggested Help Articles:</p>
              {suggestions.map((s) => (
                <p key={s.id}>• {s.title}</p>
              ))}
            </div>
          )}
          <textarea
            className="w-full rounded border px-3 py-2 text-sm bg-transparent"
            placeholder="Describe your issue"
            rows={4}
            value={body}
            onChange={(e) => setBody(e.target.value)}
            required
          />
          <button
            type="submit"
            className="rounded bg-cyan-700 px-4 py-2 text-sm font-medium text-white hover:bg-cyan-500"
          >
            Submit Ticket
          </button>
        </form>

        <section className="rounded-lg border p-5 space-y-3">
          <h2 className="text-xl font-semibold">Your Tickets</h2>
          {tickets.length === 0 ? (
            <p className="text-sm text-muted-foreground">No tickets found.</p>
          ) : (
            <ul className="space-y-2">
              {tickets.map((t) => (
                <li key={t.id} aria-label={`Ticket ${t.ticket_number}`} className="rounded border p-3 text-sm">
                  <p className="font-medium">
                    {t.ticket_number} — {t.subject}
                  </p>
                  <p className="text-xs text-muted-foreground">
                    {t.category} · {t.status}
                  </p>
                  {!!t.messages?.length && (
                    <ol className="mt-2 space-y-2 border-t pt-2" aria-label="Conversation">
                      {t.messages.map((m) => (
                        <li key={m.id}>
                          <p className="text-xs font-semibold">{m.direction === "outbound" ? "Support team" : "You"}</p>
                          <p className="whitespace-pre-wrap">{m.body}</p>
                        </li>
                      ))}
                    </ol>
                  )}
                </li>
              ))}
            </ul>
          )}
        </section>
      </div>
    </div>
  );
}
