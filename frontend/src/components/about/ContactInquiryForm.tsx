"use client";

import { FormEvent, useState } from "react";
import { Alert } from "@/components/ui/alert";
import { Button } from "@/components/ui/button";
import { Card, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Field } from "@/components/ui/field";
import { Input } from "@/components/ui/input";
import { Select } from "@/components/ui/select";
import { Textarea } from "@/components/ui/textarea";
import { submitContactInquiry, type ContactInquiryPayload } from "@/services/about";

export function ContactInquiryForm() {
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
      setError(err instanceof Error ? err.message : "Could not send your inquiry. Please try again.");
    } finally {
      setSending(false);
    }
  }

  return (
    <Card>
      <CardHeader>
        <CardTitle>Send us a message</CardTitle>
        <CardDescription>
          Questions about printers, custom 3D printing, or B2B orders? Write to us directly.
        </CardDescription>
      </CardHeader>
      <form onSubmit={handleSubmit} className="space-y-4">
        <div className="grid gap-4 sm:grid-cols-2">
          <Field label="Your name">
            <Input
              required
              value={name}
              onChange={(e) => setName(e.target.value)}
              placeholder="Asha Rao"
            />
          </Field>
          <Field label="Email address">
            <Input
              type="email"
              required
              value={email}
              onChange={(e) => setEmail(e.target.value)}
              placeholder="you@example.com"
            />
          </Field>
        </div>

        <div className="grid gap-4 sm:grid-cols-2">
          <Field label="Phone number (optional)">
            <Input
              type="tel"
              value={phone}
              onChange={(e) => setPhone(e.target.value)}
              placeholder="+91 98765 43210"
            />
          </Field>
          <Field label="Topic">
            <Select
              value={topic}
              onChange={(e) => setTopic(e.target.value as ContactInquiryPayload["topic"])}
            >
              <option value="general">General Inquiry</option>
              <option value="custom_print">Custom 3D Printing</option>
              <option value="b2b">Corporate / B2B</option>
              <option value="support">Technical Support</option>
            </Select>
          </Field>
        </div>

        <Field label="Subject">
          <Input
            required
            value={subject}
            onChange={(e) => setSubject(e.target.value)}
            placeholder="How can we help?"
          />
        </Field>

        <Field label="Message">
          <Textarea
            required
            minLength={10}
            rows={4}
            value={message}
            onChange={(e) => setMessage(e.target.value)}
            placeholder="Share details about your project, printer, or order..."
          />
        </Field>

        {error && <Alert tone="danger">{error}</Alert>}
        {feedback && <Alert tone="success">{feedback}</Alert>}

        <Button type="submit" disabled={sending} className="w-full sm:w-auto">
          {sending ? "Sending..." : "Send Inquiry"}
        </Button>
      </form>
    </Card>
  );
}
