"use client";

import { FormEvent, useEffect, useState } from "react";
import { useHydrated } from "@/hooks/useHydrated";
import { apiRequest } from "@/services/api";
import { getCartBadges } from "@/services/catalog";

interface OrgSummary {
  organisation: {
    id: string;
    legal_name: string;
    gstin: string;
    status: string;
  } | null;
  membership: {
    role: string;
    spending_limit_inr: string | null;
  } | null;
}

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
  const [feedback, setFeedback] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    let active = true;
    const controller = new AbortController();
    getCartBadges(controller.signal).then(
      (badges) => {
        if (!active || !badges.authenticated) return;
        apiRequest<OrgSummary>("/b2b/organisations/me/")
          .then((res) => {
            if (active) setOrgData(res);
          })
          .catch(() => {
            if (active) setOrgData(null);
          });
      },
      () => undefined,
    );
    return () => {
      active = false;
      controller.abort();
    };
  }, []);

  async function handleRegisterOrg(e: FormEvent) {
    e.preventDefault();
    setError(null);
    setFeedback(null);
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
      setFeedback(`Registered ${res.legal_name} (${res.status}).`);
      // Show the new organisation now: the one loaded with the page said there was none.
      try {
        setOrgData(await apiRequest<OrgSummary>("/b2b/organisations/me/"));
      } catch {
        /* the confirmation above still stands; the summary appears on the next visit */
      }
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to register organisation.");
    }
  }

  async function handleEnquiry(e: FormEvent) {
    e.preventDefault();
    setError(null);
    setFeedback(null);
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
      setFeedback(`Enterprise enquiry submitted (Ref: ${res.id}).`);
      setCompanyName("");
      setContactName("");
      setEmail("");
      setMessage("");
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to submit enquiry.");
    }
  }

  return (
    <div className="mx-auto max-w-5xl px-4 py-10 space-y-8">
      <header>
        <h1 className="text-3xl font-bold">B2B &amp; Enterprise Portal</h1>
        <p className="text-sm text-muted-foreground mt-1">
          Register your business with GSTIN, manage RFQs and Purchase Orders, or submit an
          enterprise manufacturing enquiry.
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

      {orgData?.organisation && (
        <section className="rounded-lg border p-5 space-y-1">
          <h2 className="text-lg font-semibold">{orgData.organisation.legal_name}</h2>
          <p className="text-sm">
            GSTIN: {orgData.organisation.gstin} · Status: {orgData.organisation.status}
          </p>
          {orgData.membership && (
            <p className="text-xs text-muted-foreground">Role: {orgData.membership.role}</p>
          )}
        </section>
      )}

      <div className="grid gap-8 md:grid-cols-2">
        <form onSubmit={handleRegisterOrg} className="rounded-lg border p-5 space-y-3">
          <h2 className="text-xl font-semibold">Register Business Account</h2>
          <fieldset disabled={!hydrated} className="space-y-3">
          <input
            className="w-full rounded border px-3 py-2 text-sm bg-transparent"
            placeholder="Legal Company Name"
            value={legalName}
            onChange={(e) => setLegalName(e.target.value)}
            required
          />
          <input
            className="w-full rounded border px-3 py-2 text-sm bg-transparent"
            placeholder="15-char GSTIN (e.g. 27AABCU9603R1ZM)"
            value={gstin}
            onChange={(e) => setGstin(e.target.value)}
            required
          />
          <input
            className="w-full rounded border px-3 py-2 text-sm bg-transparent"
            placeholder="Address Line 1"
            value={addressLine1}
            onChange={(e) => setAddressLine1(e.target.value)}
            required
          />
          <div className="grid grid-cols-3 gap-2">
            <input
              className="rounded border px-3 py-2 text-sm bg-transparent"
              placeholder="City"
              value={city}
              onChange={(e) => setCity(e.target.value)}
              required
            />
            <input
              className="rounded border px-3 py-2 text-sm bg-transparent"
              placeholder="State"
              value={stateName}
              onChange={(e) => setStateName(e.target.value)}
              required
            />
            <input
              className="rounded border px-3 py-2 text-sm bg-transparent"
              placeholder="PIN Code"
              value={pinCode}
              onChange={(e) => setPinCode(e.target.value)}
              required
            />
          </div>
          <button
            type="submit"
            className="rounded bg-cyan-700 px-4 py-2 text-sm font-medium text-white hover:bg-cyan-500"
          >
            Register Organisation
          </button>
          </fieldset>
        </form>

        <form id="enterprise-enquiry" onSubmit={handleEnquiry} className="rounded-lg border p-5 space-y-3">
          <h2 className="text-xl font-semibold">Enterprise Enquiry</h2>
          <fieldset disabled={!hydrated} className="space-y-3">
          <input
            className="w-full rounded border px-3 py-2 text-sm bg-transparent"
            placeholder="Company Name"
            value={companyName}
            onChange={(e) => setCompanyName(e.target.value)}
            required
          />
          <input
            className="w-full rounded border px-3 py-2 text-sm bg-transparent"
            placeholder="Contact Name"
            value={contactName}
            onChange={(e) => setContactName(e.target.value)}
            required
          />
          <input
            type="email"
            className="w-full rounded border px-3 py-2 text-sm bg-transparent"
            placeholder="Work Email"
            value={email}
            onChange={(e) => setEmail(e.target.value)}
            required
          />
          <textarea
            className="w-full rounded border px-3 py-2 text-sm bg-transparent"
            placeholder="Describe your manufacturing or training requirements"
            rows={3}
            value={message}
            onChange={(e) => setMessage(e.target.value)}
            required
          />
          <button
            type="submit"
            className="rounded bg-neutral-800 px-4 py-2 text-sm font-medium text-white hover:bg-neutral-700"
          >
            Submit Enquiry
          </button>
          </fieldset>
        </form>
      </div>
    </div>
  );
}
