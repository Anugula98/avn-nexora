"use client";

import { FormEvent, useEffect, useState } from "react";
import Link from "next/link";
import { AccountShell } from "@/components/account/AccountShell";
import { LiveNote } from "@/components/account/LiveNote";
import { Accordion } from "@/components/ui/accordion";
import { Alert } from "@/components/ui/alert";
import { StatusBadge, statusLabel } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card } from "@/components/ui/card";
import { Field } from "@/components/ui/field";
import { icons } from "@/components/ui/icons";
import { Input } from "@/components/ui/input";
import { PageHeader } from "@/components/ui/page-header";
import { Select } from "@/components/ui/select";
import { EmptyState, SignInNeeded } from "@/components/ui/states";
import { Textarea } from "@/components/ui/textarea";
import { useHydrated } from "@/hooks/useHydrated";
import { usePolling } from "@/hooks/usePolling";
import { useSignedIn } from "@/hooks/useSignedIn";
import { ACCOUNT_POLL_MS, withLatest } from "@/lib/accountRecords";
import { siteDetails } from "@/lib/site";
import { apiRequest } from "@/services/api";
import type { HelpArticle, SupportTicket } from "@/services/responses";

export default function SupportCenterPage() {
  const [searchQuery, setSearchQuery] = useState("");
  const [articles, setArticles] = useState<HelpArticle[]>([]);
  const [hasArticles, setHasArticles] = useState(false);
  const [suggestions, setSuggestions] = useState<HelpArticle[]>([]);
  const [tickets, setTickets] = useState<SupportTicket[]>([]);
  const [subject, setSubject] = useState("");
  const [category, setCategory] = useState("technical");
  const [body, setBody] = useState("");
  const [feedback, setFeedback] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [sending, setSending] = useState(false);
  const [ticketsReady, setTicketsReady] = useState(false);
  const hydrated = useHydrated();
  const signedIn = useSignedIn();
  const { email, phone } = siteDetails();

  useEffect(() => {
    let active = true; // an answer for an earlier word must not replace a later one
    apiRequest<HelpArticle[]>(`/support/kb/?q=${encodeURIComponent(searchQuery)}`).then(
      (res) => { 
        if (!active) return;
        setArticles(res);
        if (res.length) setHasArticles(true);
      },
      () => { if (active) setArticles([]); },
    );
    return () => { active = false; };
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
      setFeedback(`Ticket ${created.ticket_number} created.`);
      setSubject("");
      setBody("");
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to create ticket.");
    } finally {
      setSending(false);
    }
  }

  return (
    <AccountShell menu={signedIn === true} className="space-y-8">
      <PageHeader title="Support &amp; Help Center" text="Read a help article, or write to our team." />

      {(email || phone) && (
        <p className="flex flex-wrap items-center gap-x-6 text-sm">
          {email && <a href={`mailto:${email}`} className="inline-flex min-h-11 items-center font-semibold text-primary hover:underline">{email}</a>}
          {phone && <a href={`tel:${phone.replace(/[^+\d]/g, "")}`} className="inline-flex min-h-11 items-center font-semibold text-primary hover:underline">{phone}</a>}
        </p>
      )}

      {/* Hidden while the shop has no help articles at all. */}
      {hasArticles && (
        <section aria-labelledby="help-articles" className="space-y-4">
          <h2 id="help-articles" className="text-2xl font-bold">Questions and answers</h2>
          <Field label="Search help articles">
            <Input type="search" value={searchQuery} onChange={(e) => setSearchQuery(e.target.value)} placeholder="For example: first layer" />
          </Field>
          {articles.length ? (
            <Accordion items={articles.map((article) => ({
              id: article.id, title: article.title,
              content: (
                <div className="space-y-2">
                  {article.summary && <p className="font-medium text-foreground">{article.summary}</p>}
                  <p className="whitespace-pre-wrap break-words">{article.body}</p>
                </div>
              ),
            }))} />
          ) : <p role="status" className="text-muted-foreground">No help article matches “{searchQuery}”.</p>}
        </section>
      )}

      <div className="grid items-start gap-6 lg:grid-cols-2">
        <form onSubmit={handleCreateTicket}>
          <Card className="space-y-4">
            <h2 className="text-xl font-bold">Write to us</h2>
            {signedIn === false && <Alert tone="info"><Link href="/login">Sign in</Link> first, so that you can read our answer here.</Alert>}
            <Field label="Category">
              <Select id="ticket-category" value={category} onChange={(e) => setCategory(e.target.value)}>
                <option value="order">Order</option>
                <option value="product">Product</option>
                <option value="technical">Technical</option>
                <option value="installation">Installation</option>
                <option value="repair">Repair</option>
                <option value="warranty">Warranty</option>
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
                <p className="font-semibold">These articles may help:</p>
                <ul className="mt-1 list-disc space-y-1 pl-4">
                  {suggestions.map((item) => (
                    <li key={item.id}>{item.title}{item.summary && <span className="block text-muted-foreground">{item.summary}</span>}</li>
                  ))}
                </ul>
              </Alert>
            )}
            <Field label="Describe your issue">
              <Textarea rows={5} value={body} onChange={(e) => setBody(e.target.value)} required />
            </Field>
            {error && <Alert>{error}</Alert>}
            {feedback && <Alert tone="success">{feedback}</Alert>}
            <Button type="submit" size="lg" disabled={!hydrated} loading={sending}>Submit Ticket</Button>
          </Card>
        </form>

        <section aria-labelledby="your-tickets" className="space-y-4">
          <div className="flex flex-wrap items-center justify-between gap-x-4 gap-y-2">
            <h2 id="your-tickets" className="text-xl font-bold">Your tickets</h2>
            {live && <LiveNote />}
          </div>
          {!tickets.length ? (
            signedIn === false ? <SignInNeeded what="see your tickets" heading="h3" />
              : ticketsReady && <EmptyState icon={icons.support} title="No tickets yet" heading="h3" text="Your messages and our answers will appear here." />
          ) : (
            <ul className="space-y-4">
              {tickets.map((t) => (
                <li key={t.id} aria-label={`Ticket ${t.ticket_number}`} className="rounded-lg border border-border bg-surface p-4">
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
      </div>
    </AccountShell>
  );
}
