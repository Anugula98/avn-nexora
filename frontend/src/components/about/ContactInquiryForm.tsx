"use client";

import { FormEvent, useState } from "react";
import { Alert } from "@/components/ui/alert";
import { Button } from "@/components/ui/button";
import { Field } from "@/components/ui/field";
import { Input } from "@/components/ui/input";
import { Select } from "@/components/ui/select";
import { Textarea } from "@/components/ui/textarea";
import { useHydrated } from "@/hooks/useHydrated";
import { submitContactInquiry, type ContactInquiryPayload } from "@/services/about";

export function ContactInquiryForm() {
  const hydrated = useHydrated();
  const [name, setName] = useState("");
  const [email, setEmail] = useState("");
  const [phone, setPhone] = useState("");
  const [topic, setTopic] = useState<ContactInquiryPayload["topic"]>("general");
  const [subject, setSubject] = useState("");
  const [message, setMessage] = useState("");
  const [sending, setSending] = useState(false);
  const [feedback, setFeedback] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);

  async function handleSubmit(event: FormEvent) {
    event.preventDefault();
    setError(null);
    setFeedback(null);
    setSending(true);
    try {
      const res = await submitContactInquiry({
        name,
        email,
        phone,
        topic,
        subject,
        message,
      });
      setFeedback(`${res.message} Reference: ${res.ticket_number}`);
      setName("");
      setEmail("");
      setPhone("");
      setTopic("general");
      setSubject("");
      setMessage("");
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not send your message. Try again.");
    } finally {
      setSending(false);
    }
  }

  return (
    <form onSubmit={handleSubmit} aria-labelledby="talk-to-us" className="pg-box pg-form space-y-4 p-6 sm:p-7">
      <div className="grid gap-4 sm:grid-cols-2">
        <Field label="Your name">
          <Input
            required
            value={name}
            onChange={(e) => setName(e.target.value)}
            autoComplete="name"
          />
        </Field>
        <Field label="Email">
          <Input
            type="email"
            required
            value={email}
            onChange={(e) => setEmail(e.target.value)}
            autoComplete="email"
            placeholder="you@example.com"
          />
        </Field>
      </div>

      <div className="grid gap-4 sm:grid-cols-2">
        <Field label="Phone (optional)">
          <Input
            type="tel"
            value={phone}
            onChange={(e) => setPhone(e.target.value)}
            autoComplete="tel"
            placeholder="+91 98765 43210"
          />
        </Field>
        <Field label="Topic">
          <Select
            value={topic}
            onChange={(e) => setTopic(e.target.value as ContactInquiryPayload["topic"])}
          >
            <option value="general">General question</option>
            <option value="custom_print">Custom 3D printing</option>
            <option value="b2b">Corporate orders</option>
          </Select>
        </Field>
      </div>

      <Field label="Subject">
        <Input
          required
          value={subject}
          onChange={(e) => setSubject(e.target.value)}
        />
      </Field>

      <Field label="Message">
        <Textarea
          required
          minLength={10}
          rows={4}
          value={message}
          onChange={(e) => setMessage(e.target.value)}
          placeholder="Tell us about your project"
        />
      </Field>

      {error && <Alert tone="danger">{error}</Alert>}
      {feedback && <Alert tone="success">{feedback}</Alert>}

      <Button type="submit" size="lg" variant="cart" disabled={!hydrated} loading={sending} className="w-full sm:w-auto">
        {sending ? "Sending…" : "Send message"}
      </Button>
    </form>
  );
}
