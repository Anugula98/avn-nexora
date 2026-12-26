"use client";

import { FormEvent, useEffect, useState } from "react";
import Link from "next/link";
import { LiveNote } from "@/components/account/LiveNote";
import { Alert } from "@/components/ui/alert";
import { StatusBadge, statusLabel } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Field } from "@/components/ui/field";
import { icons, type LucideIcon } from "@/components/ui/icons";
import { Input } from "@/components/ui/input";
import { Questions } from "@/components/ui/questions";
import { Select } from "@/components/ui/select";
import { EmptyState } from "@/components/ui/states";
import { Textarea } from "@/components/ui/textarea";
import { useHydrated } from "@/hooks/useHydrated";
import { usePolling } from "@/hooks/usePolling";
import { useSignedIn } from "@/hooks/useSignedIn";
import { ACCOUNT_POLL_MS, withLatest } from "@/lib/accountRecords";
import { apiRequest } from "@/services/api";
import type { HelpArticle, SupportTicket } from "@/services/responses";

/** By the icon that staff choose for a topic in Wagtail (HelpTopic.icon). */
const topicIcons: Record<string, LucideIcon | undefined> = {
  delivery: icons.delivery, payment: icons.payment, print: icons.model, filament: icons.filaments,
  return: icons.returns, help: icons.unknown,
};
const signIn = "/login?next=/support";

export function SupportCenter({ answers, contact }: { answers: HelpArticle[]; contact: { email: string; hours: string } }) {
  const [query, setQuery] = useState("");
  const [topic, setTopic] = useState("");
  const [suggestions, setSuggestions] = useState<HelpArticle[]>([]);
  const [tickets, setTickets] = useState<SupportTicket[]>([]);
  const [subject, setSubject] = useState("");
  const [category, setCategory] = useState("order");
  const [body, setBody] = useState("");
  const [feedback, setFeedback] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [sending, setSending] = useState(false);
  const [ticketsReady, setTicketsReady] = useState(false);
  const hydrated = useHydrated();
  const signedIn = useSignedIn();

  const topics = [...new Map(answers.filter((item) => item.topic_name).map((item) => [item.topic_name!, item.topic_icon])).entries()];
  const words = query.trim().toLowerCase().split(/\s+/).filter(Boolean);
  const found = answers.filter((item) => {
    const text = `${item.title} ${item.summary} ${item.body} ${item.topic_name ?? ""}`.toLowerCase();
    return (!topic || item.topic_name === topic) && words.every((word) => text.includes(word));
  });

  useEffect(() => {
    if (!subject.trim()) return;
    let cancelled = false;
    apiRequest<HelpArticle[]>(`/support/kb/suggest/?q=${encodeURIComponent(subject)}&category=${encodeURIComponent(category)}`).then(
      (res) => { if (!cancelled) setSuggestions(res); },
      () => { if (!cancelled) setSuggestions([]); },
    );
    return () => { cancelled = true; };
  }, [subject, category]);

  useEffect(() => {
    if (!signedIn) return;
    let active = true;
    apiRequest<SupportTicket[]>("/support/tickets/").then(
      // Keep a ticket created while this list was on its way.
      (res) => {
        if (!active) return;
        setTickets((shown) => withLatest(shown, res));
        setTicketsReady(true);
      },
      () => undefined,
    );
    return () => { active = false; };
  }, [signedIn]);

  const live = tickets.some((ticket) => !["resolved", "closed"].includes(ticket.status));
  usePolling(async (signal) => {
    const latest = await apiRequest<SupportTicket[]>("/support/tickets/", { signal });
    if (!signal.aborted) setTickets((shown) => withLatest(shown, latest));
  }, live, false, ACCOUNT_POLL_MS);

  async function handleCreateTicket(e: FormEvent) {
    e.preventDefault();
    setError(null);
    setFeedback(null);
    setSending(true);
    try {
      const created = await apiRequest<SupportTicket>("/support/tickets/", {
        method: "POST",
        body: JSON.stringify({ subject, category, body }),
      });
      setTickets((prev) => [created, ...prev]);
      setFeedback(`Ticket ${created.ticket_number} created. You can follow it below.`);
      setSubject("");
      setBody("");
      setSuggestions([]);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not send your message. Try again.");
    } finally {
      setSending(false);
    }
  }

  return (
    <div className="pg pg-wide">
      <section className="pg-help-top">
        <div className="store-width grid justify-items-center gap-5">
          <h1>How can we help?</h1>
          {answers.length ? (
            <div className="pg-help-search">
              <input
                type="search" aria-label="Search help answers" placeholder="Try “delivery” or “STL”"
                value={query} disabled={!hydrated} onChange={(e) => { setQuery(e.target.value); setTopic(""); }}
              />
              <icons.search size={24} aria-hidden="true" />
            </div>
          ) : <p className="text-lg text-muted-foreground">Write to our team and follow the answer here.</p>}
        </div>
      </section>

      {topics.length > 1 && (
        <section className="store-width" aria-label="Topics">
          <div className="pg-topics">
            {topics.map(([name, icon]) => {
              const Icon = topicIcons[icon ?? ""] ?? icons.unknown;
              return (
                <button key={name} type="button" className="pg-box pg-lift" aria-pressed={topic === name} onClick={() => { setTopic(topic === name ? "" : name); setQuery(""); }}>
                  <Icon size={24} aria-hidden="true" />{name}
                </button>
              );
            })}
          </div>
        </section>
      )}

      <div className="store-width pg-support" data-alone={answers.length ? undefined : ""}>
        {!!answers.length && (
          <section aria-labelledby="help-answers">
            <div className="mb-4 flex flex-wrap items-baseline justify-between gap-x-6">
              <h2 id="help-answers" className="break-words">{words.length ? `Results for “${query.trim()}”` : topic || "Common questions"}</h2>
              {(!!words.length || topic) && (
                <button type="button" className="pg-link min-h-11" onClick={() => { setQuery(""); setTopic(""); }}>Show all answers</button>
              )}
            </div>
            <p role="status" className="sr-only">{words.length ? `${found.length} answers` : ""}</p>
            {found.length ? (
              <Questions
                key={topic || words.join(" ")}
                items={found.map((item) => ({
                  id: item.id, title: item.title,
                  answer: (
                    <>
                      {item.summary && <p className="mb-2 font-medium text-foreground">{item.summary}</p>}
                      <p className="whitespace-pre-wrap">{item.body}</p>
                    </>
                  ),
                }))}
              />
            ) : <p className="pg-box p-5">No answer matches that yet. Try another word, or write to us with the form.</p>}
          </section>
        )}

        <div className="grid gap-5">
          <form onSubmit={handleCreateTicket} aria-labelledby="write-to-us" className="pg-box pg-form grid gap-4 p-6">
            <h2 id="write-to-us" className="pg-small">{answers.length ? "Still stuck? Write to us" : "Write to us"}</h2>
            {signedIn === false && <p className="pg-note"><Link href={signIn}>Sign in</Link> first, so that you can read our answer here.</p>}
            <Field label="Topic">
              <Select value={category} onChange={(e) => setCategory(e.target.value)}>
                <option value="order">Order</option>
                <option value="product">Product</option>
                <option value="technical">Technical</option>
                <option value="custom_print">Custom printing</option>
                <option value="return">Return</option>
              </Select>
            </Field>
            <Field label="Subject">
              <Input
                value={subject} required
                onChange={(e) => {
                  setSubject(e.target.value);
                  if (!e.target.value.trim()) setSuggestions([]);
                }}
              />
            </Field>
            {suggestions.length > 0 && (
              <Alert tone="info">
                <p className="font-semibold">These answers may help:</p>
                <ul className="mt-1 list-disc space-y-1 pl-4">
                  {suggestions.map((item) => (
                    <li key={item.id}>{item.title}{item.summary && <span className="block text-muted-foreground">{item.summary}</span>}</li>
                  ))}
                </ul>
              </Alert>
            )}
            <Field label="What happened?">
              <Textarea rows={5} value={body} onChange={(e) => setBody(e.target.value)} placeholder="Add the order number if you have one" required />
            </Field>
            {error && <Alert>{error}</Alert>}
            {feedback && <Alert tone="success">{feedback}</Alert>}
            <Button type="submit" size="lg" variant="cart" disabled={!hydrated} loading={sending}>{sending ? "Sending…" : "Send to support"}</Button>
          </form>

          {(contact.email || contact.hours || signedIn === false) && (
            <section className="pg-box grid gap-1 p-6" aria-label="Contact">
              {contact.email && (
                <a href={`mailto:${contact.email}`} className="flex min-h-11 items-center gap-3">
                  <icons.mail size={20} className="shrink-0 text-primary" aria-hidden="true" /><span className="pg-link break-all">{contact.email}</span>
                </a>
              )}
              {contact.hours && <p className="flex min-h-11 items-center gap-3"><icons.clock size={20} className="shrink-0 text-primary" aria-hidden="true" />{contact.hours}</p>}
              {signedIn === false && (
                <p className="flex min-h-11 items-center gap-3">
                  <icons.account size={20} className="shrink-0 text-primary" aria-hidden="true" />
                  <span><Link className="pg-link underline" href={signIn}>Sign in</Link> to see your tickets</span>
                </p>
              )}
            </section>
          )}
        </div>
      </div>

      {(!!tickets.length || (signedIn && ticketsReady)) && (
        <section aria-labelledby="your-tickets" className="store-width pg-section space-y-5">
          <div className="flex flex-wrap items-center justify-between gap-x-4 gap-y-2">
            <h2 id="your-tickets">Your tickets</h2>
            {live && <LiveNote />}
          </div>
          {!tickets.length ? (
            <EmptyState icon={icons.support} title="No tickets yet" heading="h3" text="Your messages and our answers will appear here." />
          ) : (
            <ul className="space-y-4">
              {tickets.map((t) => (
                <li key={t.id} aria-label={`Ticket ${t.ticket_number}`} className="pg-box p-5">
                  <div className="flex flex-wrap items-start justify-between gap-2">
                    <p className="min-w-0 break-words font-semibold">{t.ticket_number} — {t.subject}</p>
                    <StatusBadge status={t.status} />
                  </div>
                  <p className="text-sm text-muted-foreground">{statusLabel(t.category)}</p>
                  {!!t.messages?.length && (
                    <ol className="mt-3 space-y-3 border-t border-border pt-3" aria-label="Conversation">
                      {t.messages.map((m) => (
                        <li key={m.id} className={`rounded-md p-3 text-sm ${m.direction === "outbound" ? "bg-primary/10" : "bg-muted"}`}>
                          <p className="font-semibold">{m.direction === "outbound" ? "Support team" : "You"}</p>
                          <p className="mt-1 whitespace-pre-wrap break-words">{m.body}</p>
                        </li>
                      ))}
                    </ol>
                  )}
                </li>
              ))}
            </ul>
          )}
        </section>
      )}
    </div>
  );
}
