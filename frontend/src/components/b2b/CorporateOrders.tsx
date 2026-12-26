"use client";

import { FormEvent, useEffect, useState } from "react";
import Link from "next/link";
import { stateAfterPinChange } from "@/components/address/pinState";
import { StateSelect } from "@/components/address/StateSelect";
import { Alert } from "@/components/ui/alert";
import { StatusBadge, statusLabel } from "@/components/ui/badge";
import { Button, buttonVariants } from "@/components/ui/button";
import { Field } from "@/components/ui/field";
import { icons } from "@/components/ui/icons";
import { Input } from "@/components/ui/input";
import { Select } from "@/components/ui/select";
import { Textarea } from "@/components/ui/textarea";
import { useHydrated } from "@/hooks/useHydrated";
import { useSignedIn } from "@/hooks/useSignedIn";
import { apiRequest } from "@/services/api";
import type { SpoolPrices } from "@/services/help";
import type { OrgSummary } from "@/services/responses";
import { SpoolPacks } from "./SpoolPacks";

type FormName = "registration" | "enquiry";

/** Addresses of the two forms. "#enterprise-enquiry" is linked from product pages and e-mails. */
const anchors: Record<string, FormName> = { "#enterprise-enquiry": "enquiry", "#register-business": "registration" };
const benefits = [
  { title: "Volume pricing", text: "Pay less per spool in packs. Ask us about larger quantities." },
  { title: "Batches of parts", text: "Send one model and the quantity you need." },
  { title: "One place to ask", text: "Filament and printed parts in the same request." },
];
const steps = [
  { title: "We read your request", text: "We may ask for a drawing, a 3D file or a sample." },
  { title: "You get a written offer", text: "Price, material, quantity and date in one place." },
  { title: "You approve, we start", text: "Nothing is made before you say yes." },
];
const quantities = ["1 to 10", "11 to 50", "51 to 200", "More than 200"];

export function CorporateOrders({ prices, contact }: { prices: SpoolPrices | null; contact: { email: string; hours: string } }) {
  const [form, setForm] = useState<FormName>("enquiry");
  const [orgData, setOrgData] = useState<OrgSummary | null>(null);
  // The form is in the pre-rendered HTML: keep it disabled until a submit can be handled.
  const hydrated = useHydrated();
  const [legalName, setLegalName] = useState("");
  const [gstin, setGstin] = useState("");
  const [addressLine1, setAddressLine1] = useState("");
  const [city, setCity] = useState("");
  const [stateName, setStateName] = useState("");
  const [pinCode, setPinCode] = useState("");
  const [companyName, setCompanyName] = useState("");
  const [contactName, setContactName] = useState("");
  const [email, setEmail] = useState("");
  const [quantity, setQuantity] = useState("");
  const [message, setMessage] = useState("");
  const [sending, setSending] = useState<FormName>();
  /** Shown in the form that it is about. */
  const [answer, setAnswer] = useState<{ form: FormName; tone: "success" | "danger"; text: string }>();
  const signedIn = useSignedIn();

  useEffect(() => {
    const follow = () => { const target = anchors[window.location.hash]; if (target) setForm(target); };
    follow();
    window.addEventListener("hashchange", follow);
    return () => window.removeEventListener("hashchange", follow);
  }, []);

  useEffect(() => {
    if (!signedIn) return;
    let active = true;
    apiRequest<OrgSummary>("/b2b/organisations/me/").then(
      (res) => { if (active) setOrgData(res); },
      () => { if (active) setOrgData(null); },
    );
    return () => { active = false; };
  }, [signedIn]);

  async function handleRegisterOrg(e: FormEvent) {
    e.preventDefault();
    setAnswer(undefined);
    setSending("registration");
    try {
      const res = await apiRequest<{ legal_name: string; status: string }>("/b2b/organisations/register/", {
        method: "POST",
        body: JSON.stringify({ legal_name: legalName, gstin, address_line1: addressLine1, city, state: stateName, pin_code: pinCode }),
      });
      setAnswer({ form: "registration", tone: "success", text: `Registered ${res.legal_name} (${statusLabel(res.status)}).` });
      // Show the new organisation now: the one loaded with the page said there was none.
      try {
        setOrgData(await apiRequest<OrgSummary>("/b2b/organisations/me/"));
      } catch {
        /* the confirmation above still stands; the summary appears on the next visit */
      }
    } catch (err) {
      setAnswer({ form: "registration", tone: "danger", text: err instanceof Error ? err.message : "Could not register the business." });
    } finally {
      setSending(undefined);
    }
  }

  async function handleEnquiry(e: FormEvent) {
    e.preventDefault();
    setAnswer(undefined);
    setSending("enquiry");
    try {
      const res = await apiRequest<{ id: string }>("/b2b/enquiries/", {
        method: "POST",
        body: JSON.stringify({
          company_name: companyName,
          contact_name: contactName,
          email,
          enquiry_type: "manufacturing",
          message: `Quantity: ${quantity}\n\n${message}`, // the API has no field of its own for it
        }),
      });
      setAnswer({ form: "enquiry", tone: "success", text: `Your enquiry is with us (Ref: ${res.id}).` });
      setCompanyName("");
      setContactName("");
      setEmail("");
      setQuantity("");
      setMessage("");
    } catch (err) {
      setAnswer({ form: "enquiry", tone: "danger", text: err instanceof Error ? err.message : "Could not send the enquiry." });
    } finally {
      setSending(undefined);
    }
  }

  const answerFor = (name: FormName) => answer?.form === name && <Alert tone={answer.tone}>{answer.text}</Alert>;

  return (
    <div className="pg pg-wide">
      <section className="pg-hero">
        {/* eslint-disable-next-line @next/next/no-img-element -- a picture of our own, already in WebP */}
        <img src="/storefront/pages/corp.webp" alt="Rows of printed gears in white, blue and orange" fetchPriority="high" />
        <div className="store-width">
          <div>
            <h1>Corporate Orders</h1>
            <p className="pg-lead">Filament by the pack and printed parts by the batch, for your business.</p>
            <div className="pg-actions">
              <a href="#enterprise-enquiry" onClick={() => setForm("enquiry")} className={buttonVariants({ size: "lg", variant: "cart" })}>Ask for an offer</a>
              <a href="#register-business" onClick={() => setForm("registration")} className={buttonVariants({ size: "lg", variant: "outline" })}>Register your business</a>
            </div>
          </div>
        </div>
      </section>

      <section className="store-width pt-6" aria-label="For businesses">
        <ul className="pg-three">
          {benefits.map((item) => (
            <li key={item.title} className="pg-box p-6"><h3>{item.title}</h3><p className="mt-2 text-muted-foreground">{item.text}</p></li>
          ))}
        </ul>
      </section>

      {prices && <SpoolPacks prices={prices} onAsk={() => setForm("enquiry")} />}

      <section className="store-width pg-section pg-ask" aria-labelledby="corporate-forms">
        <span id="enterprise-enquiry" className="sr-only" /><span id="register-business" className="sr-only" />
        <div className="pg-box pg-form p-7">
          <h2 id="corporate-forms">Tell us what you need</h2>
          <div role="group" aria-label="Choose a form" className="pg-tabs">
            <button type="button" disabled={!hydrated} aria-pressed={form === "enquiry"} onClick={() => setForm("enquiry")}>Ask for an offer</button>
            <button type="button" disabled={!hydrated} aria-pressed={form === "registration"} onClick={() => setForm("registration")}>Register your business</button>
          </div>

          {form === "enquiry" ? (
            <form onSubmit={handleEnquiry} aria-label="Ask for an offer" className="grid gap-5">
              <fieldset disabled={!hydrated} className="grid gap-4 sm:grid-cols-2">
                <Field label="Company name">
                  <Input value={companyName} onChange={(e) => setCompanyName(e.target.value)} autoComplete="organization" required />
                </Field>
                <Field label="Contact name">
                  <Input value={contactName} onChange={(e) => setContactName(e.target.value)} autoComplete="name" required />
                </Field>
                <Field label="Work email">
                  <Input type="email" value={email} onChange={(e) => setEmail(e.target.value)} autoComplete="email" placeholder="you@company.com" required />
                </Field>
                <Field label="Quantity">
                  <Select value={quantity} onChange={(e) => setQuantity(e.target.value)} required>
                    <option value="">Choose</option>
                    {quantities.map((item) => <option key={item}>{item}</option>)}
                  </Select>
                </Field>
                <Field label="What do you need?" hint="Name the part or filament, the material and the date." className="sm:col-span-2">
                  <Textarea rows={5} value={message} onChange={(e) => setMessage(e.target.value)} placeholder="For example 200 cable clips in black PETG, by 15 February" required />
                </Field>
              </fieldset>
              {answerFor("enquiry")}
              <Button type="submit" size="lg" variant="cart" className="justify-self-start" disabled={!hydrated} loading={sending === "enquiry"}>
                {sending === "enquiry" ? "Sending…" : "Send enquiry"}
              </Button>
            </form>
          ) : (
            <form onSubmit={handleRegisterOrg} aria-label="Register your business" className="grid gap-5">
              {orgData?.organisation && (
                <div className="flex flex-wrap items-start gap-4 rounded-md border border-border bg-surface p-4">
                  <icons.corporate size={24} className="mt-1 shrink-0 text-primary" aria-hidden="true" />
                  <div className="min-w-0 flex-1">
                    <h3 className="break-words">{orgData.organisation.legal_name}</h3>
                    <p className="text-muted-foreground">GSTIN: {orgData.organisation.gstin}</p>
                    {orgData.membership && <p className="text-sm text-muted-foreground">Your role: {statusLabel(orgData.membership.role)}</p>}
                  </div>
                  <StatusBadge status={orgData.organisation.status} />
                </div>
              )}
              {signedIn === false && (
                <p className="pg-note"><Link href="/login?next=/b2b%23register-business">Sign in</Link> first, so that we can link the business to your account.</p>
              )}
              <fieldset disabled={!hydrated} className="grid gap-4 sm:grid-cols-2">
                <Field label="Legal company name">
                  <Input value={legalName} onChange={(e) => setLegalName(e.target.value)} autoComplete="organization" required />
                </Field>
                <Field label="GSTIN" hint="15 characters">
                  <Input value={gstin} onChange={(e) => setGstin(e.target.value)} autoComplete="off" placeholder="27AABCU9603R1ZM" minLength={15} maxLength={15} required />
                </Field>
                <Field label="Address" className="sm:col-span-2">
                  <Input value={addressLine1} onChange={(e) => setAddressLine1(e.target.value)} autoComplete="address-line1" required />
                </Field>
                <Field label="PIN Code">
                  <Input
                    value={pinCode} inputMode="numeric" autoComplete="postal-code" required
                    onChange={(e) => {
                      setPinCode(e.target.value);
                      setStateName(stateAfterPinChange(pinCode, e.target.value, stateName));
                    }}
                  />
                </Field>
                <Field label="City">
                  <Input value={city} onChange={(e) => setCity(e.target.value)} autoComplete="address-level2" required />
                </Field>
                <Field label="State" className="sm:col-span-2">
                  <StateSelect value={stateName} onChange={(e) => setStateName(e.target.value)} required />
                </Field>
              </fieldset>
              {answerFor("registration")}
              <Button type="submit" size="lg" variant="cart" className="justify-self-start" disabled={!hydrated} loading={sending === "registration"}>
                {sending === "registration" ? "Registering…" : "Register business"}
              </Button>
            </form>
          )}
        </div>

        <aside>
          <h3 className="mb-6 mt-2">After you write to us</h3>
          <ol className="pg-numbered">
            {steps.map((step) => <li key={step.title}><strong className="font-semibold">{step.title}</strong><span className="text-muted-foreground">{step.text}</span></li>)}
          </ol>
          {contact.email && (
            <div className="mt-7 border-t border-border pt-5">
              <p className="text-muted-foreground">Prefer email?</p>
              <a className="pg-link inline-flex min-h-11 items-center break-all" href={`mailto:${contact.email}`}>{contact.email}</a>
              {contact.hours && <p className="text-muted-foreground">{contact.hours}</p>}
            </div>
          )}
        </aside>
      </section>
    </div>
  );
}
