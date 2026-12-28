"use client";

import Link from "next/link";
import { type FormEvent, useState } from "react";
import { Alert } from "@/components/ui/alert";
import { Button } from "@/components/ui/button";
import { Field } from "@/components/ui/field";
import { Input } from "@/components/ui/input";
import { Select } from "@/components/ui/select";
import { Textarea } from "@/components/ui/textarea";
import { useHydrated } from "@/hooks/useHydrated";
import { submitContactInquiry } from "@/services/about";

/** A question about a service. It becomes a support ticket, like the form on the About page. */
export function ServiceEnquiryForm({ services }: { services: string[] }) {
  const hydrated = useHydrated();
  const [sending, setSending] = useState(false);
  const [feedback, setFeedback] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);

  async function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const form = event.currentTarget;
    const data = new FormData(form);
    const text = (name: string) => String(data.get(name) ?? "").trim();
    const company = text("company");
    setError(null);
    setFeedback(null);
    setSending(true);
    try {
      const sent = await submitContactInquiry({
        name: text("name"),
        email: text("email"),
        phone: text("phone"),
        topic: "custom_print",
        subject: `Service: ${text("service") || "not sure yet"}`,
        message: company ? `Company: ${company}\n\n${text("message")}` : text("message"),
      });
      form.reset();
      setFeedback(`${sent.message} Reference: ${sent.ticket_number}`);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not send your message. Try again.");
    } finally {
      setSending(false);
    }
  }

  return (
    <form onSubmit={handleSubmit} aria-labelledby="ask-us" className="pg-box pg-form grid gap-4 p-5 sm:p-7">
      <h2 id="ask-us" className="pg-small">Ask about your project</h2>
      <div className="grid gap-4 sm:grid-cols-2">
        <Field label="Your name"><Input name="name" required maxLength={120} autoComplete="name" /></Field>
        <Field label="Mobile number (optional)"><Input name="phone" type="tel" maxLength={30} autoComplete="tel" /></Field>
        <Field label="Email"><Input name="email" type="email" required autoComplete="email" /></Field>
        <Field label="Company (optional)"><Input name="company" maxLength={120} autoComplete="organization" /></Field>
      </div>
      <Field label="Service">
        <Select name="service" defaultValue="">
          <option value="">Not sure yet</option>
          {services.map((title) => <option key={title} value={title}>{title}</option>)}
        </Select>
      </Field>
      <Field label="Message">
        <Textarea name="message" required minLength={10} maxLength={3800} rows={4} placeholder="What is the part for, how big is it, and how many do you need?" />
      </Field>
      {error && <Alert tone="danger">{error}</Alert>}
      {feedback && <Alert tone="success">{feedback}</Alert>}
      <Button type="submit" size="lg" variant="cart" disabled={!hydrated} loading={sending} className="w-full">
        {sending ? "Sending…" : "Send message"}
      </Button>
      <p className="pg-mute text-sm">We use these details only to answer you. See our <Link href="/legal/privacy" className="pg-link">Privacy Policy</Link>.</p>
    </form>
  );
}
