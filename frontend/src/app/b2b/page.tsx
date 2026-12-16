"use client";

import { FormEvent, useEffect, useState } from "react";
import { stateAfterPinChange } from "@/components/address/pinState";
import { StateSelect } from "@/components/address/StateSelect";
import { Alert } from "@/components/ui/alert";
import { StatusBadge, statusLabel } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card } from "@/components/ui/card";
import { Field } from "@/components/ui/field";
import { icons } from "@/components/ui/icons";
import { Input } from "@/components/ui/input";
import { PageHeader } from "@/components/ui/page-header";
import { Textarea } from "@/components/ui/textarea";
import { useHydrated } from "@/hooks/useHydrated";
import { useSignedIn } from "@/hooks/useSignedIn";
import { apiRequest } from "@/services/api";
import type { OrgSummary } from "@/services/responses";

type FormName = "registration" | "enquiry";

export default function B2BPortalPage() {
  const [orgData, setOrgData] = useState<OrgSummary | null>(null);
  // Both forms are in the pre-rendered HTML: keep them disabled until a submit can be handled.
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
  const [message, setMessage] = useState("");
  const [sending, setSending] = useState<FormName>();
  /** Shown in the form that it is about. */
  const [answer, setAnswer] = useState<{ form: FormName; tone: "success" | "danger"; text: string }>();
  const signedIn = useSignedIn();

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
      const res = await apiRequest<{ legal_name: string; status: string }>(
        "/b2b/organisations/register/",
        {
          method: "POST",
          body: JSON.stringify({
            legal_name: legalName,
            gstin,
            address_line1: addressLine1,
            city,
            state: stateName,
            pin_code: pinCode,
          }),
        }
      );
      setAnswer({ form: "registration", tone: "success", text: `Registered ${res.legal_name} (${statusLabel(res.status)}).` });
      // Show the new organisation now: the one loaded with the page said there was none.
      try {
        setOrgData(await apiRequest<OrgSummary>("/b2b/organisations/me/"));
      } catch {
        /* the confirmation above still stands; the summary appears on the next visit */
      }
    } catch (err) {
      setAnswer({ form: "registration", tone: "danger", text: err instanceof Error ? err.message : "Failed to register organisation." });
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
          message,
        }),
      });
      setAnswer({ form: "enquiry", tone: "success", text: `Enterprise enquiry submitted (Ref: ${res.id}).` });
      setCompanyName("");
      setContactName("");
      setEmail("");
      setMessage("");
    } catch (err) {
      setAnswer({ form: "enquiry", tone: "danger", text: err instanceof Error ? err.message : "Failed to submit enquiry." });
    } finally {
      setSending(undefined);
    }
  }

  const answerFor = (form: FormName) => answer?.form === form && <Alert tone={answer.tone}>{answer.text}</Alert>;

  return (
    <div className="mx-auto max-w-5xl space-y-8 py-4">
      <PageHeader
        title="B2B &amp; Enterprise Portal"
        text="Register your business with its GSTIN, or tell us what you want to have made."
      />

      {orgData?.organisation && (
        <Card className="flex flex-wrap items-start gap-4">
          <span className="grid size-12 shrink-0 place-items-center rounded-lg bg-muted text-primary"><icons.corporate size={24} aria-hidden="true" /></span>
          <div className="min-w-0 flex-1">
            <h2 className="break-words text-xl font-bold">{orgData.organisation.legal_name}</h2>
            <p className="text-muted-foreground">GSTIN: {orgData.organisation.gstin}</p>
            {orgData.membership && <p className="text-sm text-muted-foreground">Your role: {statusLabel(orgData.membership.role)}</p>}
          </div>
          <StatusBadge status={orgData.organisation.status} />
        </Card>
      )}

      <div className="grid items-start gap-6 lg:grid-cols-2">
        <form onSubmit={handleRegisterOrg}>
          <Card className="space-y-4">
            <div>
              <h2 className="text-xl font-bold">Register your business</h2>
              {signedIn === false && <p className="mt-1 text-sm text-muted-foreground">You need an account. Sign in before you register.</p>}
            </div>
            <fieldset disabled={!hydrated} className="grid gap-4 sm:grid-cols-2">
              <Field label="Legal company name" className="sm:col-span-2">
                <Input value={legalName} onChange={(e) => setLegalName(e.target.value)} autoComplete="organization" required />
              </Field>
              <Field label="GSTIN" hint="15 characters, such as 27AABCU9603R1ZM." className="sm:col-span-2">
                <Input value={gstin} onChange={(e) => setGstin(e.target.value)} autoComplete="off" required />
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
            <Button type="submit" size="lg" disabled={!hydrated} loading={sending === "registration"}>Register Organisation</Button>
          </Card>
        </form>

        <form id="enterprise-enquiry" onSubmit={handleEnquiry}>
          <Card className="space-y-4">
            <h2 className="text-xl font-bold">Ask for an offer</h2>
            <fieldset disabled={!hydrated} className="grid gap-4 sm:grid-cols-2">
              <Field label="Company name" className="sm:col-span-2">
                <Input value={companyName} onChange={(e) => setCompanyName(e.target.value)} autoComplete="organization" required />
              </Field>
              <Field label="Contact name">
                <Input value={contactName} onChange={(e) => setContactName(e.target.value)} autoComplete="name" required />
              </Field>
              <Field label="Work email">
                <Input type="email" value={email} onChange={(e) => setEmail(e.target.value)} autoComplete="email" required />
              </Field>
              <Field label="What do you need?" hint="For example the part, the material, the quantity and the date." className="sm:col-span-2">
                <Textarea rows={5} value={message} onChange={(e) => setMessage(e.target.value)} required />
              </Field>
            </fieldset>
            {answerFor("enquiry")}
            <Button type="submit" size="lg" disabled={!hydrated} loading={sending === "enquiry"}>Submit Enquiry</Button>
          </Card>
        </form>
      </div>
    </div>
  );
}
