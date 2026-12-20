"use client";

import React, { useEffect, useState } from "react";
import Link from "next/link";
import { Button } from "@/components/ui/button";
import { Card } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { AccessDenied, accessDeniedStatus, type DeniedStatus } from "@/components/layout/AccessDenied";
import { ApiError } from "@/services/api";
import {
  createLabelPrinter,
  createPrintAgent,
  getSigningKey,
  listLabelPrinters,
  listPrintAgents,
  revokePrintAgent,
  updateLabelPrinter,
  type CreatedAgent,
  type LabelPrinterChanges,
  type LabelPrinter,
  type PrintAgent,
} from "@/services/labelprint";
import type { LabelDpi } from "@/services/labels";

/** An active agent polls every few seconds; silence for this long means it is not running. */
const SILENT_AFTER_MS = 60_000;

const message = (err: unknown, fallback: string) => (err instanceof ApiError ? err.message : fallback);
const errorBox = "rounded-md border border-red-500/40 bg-red-500/10 p-3 text-sm text-red-700 dark:text-red-300";

export function agentHealth(agent: PrintAgent, now: number): string {
  if (agent.status === "revoked") return "Revoked";
  if (agent.status === "pending") return "Waiting for enrolment";
  if (!agent.last_seen_at) return "Not responding";
  return now - new Date(agent.last_seen_at).getTime() > SILENT_AFTER_MS ? "Not responding" : "Online";
}

type EditForm = { name: string; windows_queue: string; dpi: string; media_width_mm: string; agent_id: string };
const EDIT_FIELDS: (keyof EditForm)[] = ["name", "windows_queue", "dpi", "media_width_mm", "agent_id"];

const toForm = (p: LabelPrinter): EditForm => ({
  name: p.name, windows_queue: p.windows_queue, dpi: String(p.dpi),
  media_width_mm: String(Number(p.media_width_mm)), agent_id: p.agent_id ? String(p.agent_id) : "",
});

/** The server's messages per field (DRF answers {"field": ["message"]}), for fields on this form. */
export function fieldErrors(err: unknown): Partial<Record<keyof EditForm, string>> {
  if (!(err instanceof ApiError) || !err.details) return {};
  const out: Partial<Record<keyof EditForm, string>> = {};
  for (const key of EDIT_FIELDS) {
    const value = err.details[key];
    if (Array.isArray(value) && typeof value[0] === "string") out[key] = value[0];
  }
  return out;
}

/** Only what changed, so an edit never resends (and re-audits) untouched values. */
export function printerChanges(p: LabelPrinter, f: EditForm): LabelPrinterChanges {
  const was = toForm(p);
  const changes: LabelPrinterChanges = {};
  if (f.name !== was.name) changes.name = f.name;
  if (f.windows_queue !== was.windows_queue) changes.windows_queue = f.windows_queue;
  if (f.dpi !== was.dpi) changes.dpi = Number(f.dpi) as LabelDpi;
  if (Number(f.media_width_mm) !== Number(was.media_width_mm) || f.media_width_mm.trim() === "") changes.media_width_mm = f.media_width_mm;
  if (f.agent_id !== was.agent_id) changes.agent_id = f.agent_id ? Number(f.agent_id) : null;
  return changes;
}

function PrinterEditor({ printer, agents, onSaved, onCancel }: { printer: LabelPrinter; agents: PrintAgent[]; onSaved: (p: LabelPrinter) => void; onCancel: () => void }) {
  const [f, setF] = useState<EditForm>(() => toForm(printer));
  const [errors, setErrors] = useState<Partial<Record<keyof EditForm, string>>>({});
  const [general, setGeneral] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  const id = (k: string) => `edit-${printer.id}-${k}`;
  // Active agents, plus the current one so a revoked or pending agent still shows what is set.
  const choices = agents.filter((a) => a.status === "active" || a.id === printer.agent_id);

  async function save(e: React.FormEvent) {
    e.preventDefault();
    setErrors({});
    setGeneral(null);
    const changes = printerChanges(printer, f);
    if (Object.keys(changes).length === 0) {
      onCancel();
      return;
    }
    setBusy(true);
    try {
      onSaved(await updateLabelPrinter(printer.id, changes));
    } catch (err) {
      const perField = fieldErrors(err);
      setErrors(perField);
      if (Object.keys(perField).length === 0) setGeneral(message(err, "Could not change the printer."));
    } finally {
      setBusy(false);
    }
  }

  const field = (k: keyof EditForm) => ({
    id: id(k),
    "aria-invalid": errors[k] ? true : undefined,
    "aria-describedby": errors[k] ? id(`${k}-error`) : undefined,
  });
  const fieldError = (k: keyof EditForm) => errors[k] && <p id={id(`${k}-error`)} className="text-xs text-red-700 dark:text-red-300">{errors[k]}</p>;

  return (
    <form onSubmit={save} className="grid items-start gap-3 md:grid-cols-3" aria-label={`Edit ${printer.name}`}>
      {general && <div role="alert" className={`${errorBox} md:col-span-3`}>{general}</div>}
      <div><Label htmlFor={id("name")}>Name</Label><Input {...field("name")} required value={f.name} onChange={(e) => setF({ ...f, name: e.target.value })} />{fieldError("name")}</div>
      <div><Label htmlFor={id("windows_queue")}>Printer name in Windows</Label><Input {...field("windows_queue")} required value={f.windows_queue} onChange={(e) => setF({ ...f, windows_queue: e.target.value })} />{fieldError("windows_queue")}</div>
      <div>
        <Label htmlFor={id("dpi")}>Resolution</Label>
        <select {...field("dpi")} className="min-h-11 w-full rounded-md border border-input bg-surface px-2" value={f.dpi} onChange={(e) => setF({ ...f, dpi: e.target.value })}>
          <option value="203">203 dpi</option><option value="300">300 dpi</option><option value="600">600 dpi</option>
        </select>
        {fieldError("dpi")}
      </div>
      <div><Label htmlFor={id("media_width_mm")}>Label roll width (mm)</Label><Input {...field("media_width_mm")} required type="number" step="0.01" min={0.01} value={f.media_width_mm} onChange={(e) => setF({ ...f, media_width_mm: e.target.value })} />{fieldError("media_width_mm")}</div>
      <div>
        <Label htmlFor={id("agent_id")}>Print agent</Label>
        <select {...field("agent_id")} className="min-h-11 w-full rounded-md border border-input bg-surface px-2" value={f.agent_id} onChange={(e) => setF({ ...f, agent_id: e.target.value })}>
          <option value="">None</option>
          {choices.map((a) => <option key={a.id} value={a.id}>{a.name}{a.status === "active" ? "" : ` (${a.status})`}</option>)}
        </select>
        {fieldError("agent_id")}
      </div>
      <div className="flex items-end gap-2 self-end">
        <Button type="submit" disabled={busy}>Save {printer.name}</Button>
        <Button type="button" variant="ghost" onClick={onCancel}>Cancel</Button>
      </div>
    </form>
  );
}

export default function LabelPrinters() {
  const [printers, setPrinters] = useState<LabelPrinter[] | null>(null);
  const [agents, setAgents] = useState<PrintAgent[] | null>(null); // null = not allowed to manage agents
  const [denied, setDenied] = useState<DeniedStatus | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [notice, setNotice] = useState<string | null>(null);
  const [created, setCreated] = useState<CreatedAgent | null>(null);
  const [agentName, setAgentName] = useState("");
  const [revoking, setRevoking] = useState<number | null>(null);
  const [editing, setEditing] = useState<number | null>(null);
  const [key, setKey] = useState<string | null>(null);
  const [now, setNow] = useState(() => Date.now());
  const [form, setForm] = useState({ code: "", name: "", windows_queue: "", dpi: "203", media_width_mm: "100", agent_id: "" });

  useEffect(() => {
    listLabelPrinters()
      .then((p) => {
        setPrinters(p);
        // Managing agents needs the designer permission; printing staff just see printers.
        listPrintAgents().then(setAgents).catch(() => setAgents(null));
      })
      .catch((err) => {
        const status = accessDeniedStatus(err);
        if (status) setDenied(status);
        else setError(err instanceof ApiError && err.status === 404 ? "Label printing is switched off. Turn on the label_management flag to use it." : message(err, "Could not load printers."));
      });
    const timer = setInterval(() => setNow(Date.now()), 15_000);
    return () => clearInterval(timer);
  }, []);

  async function refresh() {
    setPrinters(await listLabelPrinters());
    if (agents) setAgents(await listPrintAgents());
  }

  async function addAgent(e: React.FormEvent) {
    e.preventDefault();
    setError(null);
    try {
      setCreated(await createPrintAgent(agentName));
      setAgentName("");
      await refresh();
    } catch (err) {
      setError(message(err, "Could not create the agent."));
    }
  }

  async function revoke(id: number) {
    setError(null);
    try {
      await revokePrintAgent(id);
      setRevoking(null);
      setNotice("Agent revoked. Its waiting print orders were cancelled.");
      await refresh();
    } catch (err) {
      setError(message(err, "Could not revoke the agent."));
    }
  }

  async function addPrinter(e: React.FormEvent) {
    e.preventDefault();
    setError(null);
    try {
      await createLabelPrinter({
        code: form.code, name: form.name, windows_queue: form.windows_queue,
        dpi: Number(form.dpi) as LabelDpi, media_width_mm: form.media_width_mm,
        agent_id: form.agent_id ? Number(form.agent_id) : null,
      });
      setForm({ ...form, code: "", name: "", windows_queue: "" });
      setNotice("Printer added.");
      await refresh();
    } catch (err) {
      setError(message(err, "Could not add the printer."));
    }
  }

  async function toggle(p: LabelPrinter) {
    setError(null);
    try {
      await updateLabelPrinter(p.id, { is_active: !p.is_active });
      await refresh();
    } catch (err) {
      setError(message(err, "Could not change the printer."));
    }
  }

  if (denied) return <AccessDenied title="Printers and agents" status={denied} />;

  const activeAgents = (agents ?? []).filter((a) => a.status === "active");
  const agentName_ = (id: number | null) => agents?.find((a) => a.id === id)?.name ?? (id ? `Agent ${id}` : "None");

  return (
    <div className="space-y-6 py-4">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <h1 className="text-3xl font-bold">Printers and agents</h1>
        {printers && <Link href="/admin/labels" className="text-sm font-semibold text-primary underline">Back to label printing</Link>}
      </div>
      {error && <div role="alert" className={errorBox}>{error}</div>}
      {notice && <div role="status" className="rounded-md border border-green-600/40 bg-green-600/10 p-3 text-sm">{notice}</div>}

      {printers && (
        <>
          <Card className="overflow-x-auto p-4">
            <h2 className="mb-3 text-xl font-semibold">Label printers</h2>
            <table className="w-full text-left text-sm">
              <caption className="sr-only">Label printers</caption>
              <thead><tr><th scope="col" className="p-2">Name</th><th scope="col" className="p-2">Windows printer</th><th scope="col" className="p-2">Resolution</th><th scope="col" className="p-2">Media</th><th scope="col" className="p-2">Agent</th><th scope="col" className="p-2">State</th><th scope="col" className="p-2"><span className="sr-only">Actions</span></th></tr></thead>
              <tbody>
                {printers.map((p) => (
                  <React.Fragment key={p.id}>
                  <tr className="border-t">
                    <td className="p-2">{p.name} <span className="text-muted-foreground">({p.code})</span></td>
                    <td className="p-2">{p.windows_queue}</td>
                    <td className="p-2">{p.dpi} dpi</td>
                    <td className="p-2">{Number(p.media_width_mm)} mm</td>
                    <td className="p-2">{agentName_(p.agent_id)}</td>
                    <td className="p-2">{p.is_active ? "On" : "Off"}</td>
                    <td className="p-2">
                      {agents && (
                        <span className="flex flex-wrap gap-2">
                          <Button size="sm" variant="outline" aria-expanded={editing === p.id} onClick={() => setEditing(editing === p.id ? null : p.id)}>Edit {p.name}</Button>
                          <Button size="sm" variant="outline" onClick={() => toggle(p)}>{p.is_active ? `Switch off ${p.name}` : `Switch on ${p.name}`}</Button>
                        </span>
                      )}
                    </td>
                  </tr>
                  {agents && editing === p.id && (
                    <tr><td colSpan={7} className="p-2">
                      <PrinterEditor
                        printer={p}
                        agents={agents}
                        onCancel={() => setEditing(null)}
                        onSaved={(saved) => {
                          setEditing(null);
                          setNotice(`${saved.name} saved.`);
                          void refresh();
                        }}
                      />
                    </td></tr>
                  )}
                  </React.Fragment>
                ))}
                {printers.length === 0 && <tr><td colSpan={7} className="p-2 text-muted-foreground">No printers yet.</td></tr>}
              </tbody>
            </table>
          </Card>

          {agents ? (
            <>
              <Card className="p-4">
                <h2 className="mb-3 text-xl font-semibold">Add a printer</h2>
                <form onSubmit={addPrinter} className="grid items-end gap-3 md:grid-cols-4">
                  <div><Label htmlFor="p-code">Code</Label><Input id="p-code" required pattern="[a-z0-9-]+" title="Lower-case letters, digits and -" value={form.code} onChange={(e) => setForm({ ...form, code: e.target.value })} /></div>
                  <div><Label htmlFor="p-name">Name</Label><Input id="p-name" required value={form.name} onChange={(e) => setForm({ ...form, name: e.target.value })} /></div>
                  <div><Label htmlFor="p-queue">Printer name in Windows</Label><Input id="p-queue" required value={form.windows_queue} onChange={(e) => setForm({ ...form, windows_queue: e.target.value })} /></div>
                  <div>
                    <Label htmlFor="p-dpi">Resolution</Label>
                    <select id="p-dpi" className="min-h-11 w-full rounded-md border border-input bg-surface px-2" value={form.dpi} onChange={(e) => setForm({ ...form, dpi: e.target.value })}>
                      <option value="203">203 dpi</option><option value="300">300 dpi</option><option value="600">600 dpi</option>
                    </select>
                  </div>
                  <div><Label htmlFor="p-width">Label roll width (mm)</Label><Input id="p-width" required type="number" min={10} max={400} value={form.media_width_mm} onChange={(e) => setForm({ ...form, media_width_mm: e.target.value })} /></div>
                  <div>
                    <Label htmlFor="p-agent">Print agent</Label>
                    <select id="p-agent" className="min-h-11 w-full rounded-md border border-input bg-surface px-2" value={form.agent_id} onChange={(e) => setForm({ ...form, agent_id: e.target.value })}>
                      <option value="">None yet</option>
                      {activeAgents.map((a) => <option key={a.id} value={a.id}>{a.name}</option>)}
                    </select>
                  </div>
                  <Button type="submit">Add printer</Button>
                </form>
              </Card>

              <Card className="space-y-4 overflow-x-auto p-4">
                <h2 className="text-xl font-semibold">Print agents</h2>
                <p className="text-sm text-muted-foreground">An agent is the small program on the shop PC that prints for you. Create one here, then give its one-time code to the installer.</p>
                <form onSubmit={addAgent} className="flex max-w-md items-end gap-2">
                  <div className="flex-1"><Label htmlFor="a-name">New agent name</Label><Input id="a-name" required value={agentName} onChange={(e) => setAgentName(e.target.value)} /></div>
                  <Button type="submit">Create agent</Button>
                </form>
                {created && (
                  <div role="status" className="rounded-md border border-amber-500/40 bg-amber-500/10 p-3 text-sm">
                    <p>Enrolment code for <strong>{created.agent.name}</strong>: <code className="text-base font-bold">{created.enrolment_code}</code></p>
                    <p>It is shown only now, works once and expires in {created.expires_in_minutes} minutes.</p>
                    <p className="mt-2 font-semibold">Next, on the shop PC:</p>
                    <ol className="list-decimal pl-5">
                      <li>Enrol: <code>printagent.exe enrol -server https://YOUR-SITE -code {created.enrolment_code} -printer CODE=&quot;Windows printer name&quot;@203</code></li>
                      <li>Check without printing: <code>printagent.exe selftest</code>. It tests the key, the link to this server, the PC clock and each printer queue, and takes no order.</li>
                      <li>Only when the self-test passes, add the printer here and start <code>printagent.exe run</code>.</li>
                    </ol>
                  </div>
                )}
                <table className="w-full text-left text-sm">
                  <caption className="sr-only">Print agents</caption>
                  <thead><tr><th scope="col" className="p-2">Name</th><th scope="col" className="p-2">State</th><th scope="col" className="p-2">Version</th><th scope="col" className="p-2"><span className="sr-only">Actions</span></th></tr></thead>
                  <tbody>
                    {agents.map((a) => {
                      const health = agentHealth(a, now);
                      return (
                        <tr key={a.id} className="border-t">
                          <td className="p-2">{a.name}</td>
                          <td className="p-2"><span className={health === "Not responding" ? "font-semibold text-red-700 dark:text-red-300" : ""}>{health}</span></td>
                          <td className="p-2">{a.agent_version || "-"}</td>
                          <td className="p-2">
                            {a.status !== "revoked" && (revoking === a.id
                              ? <span className="flex items-center gap-2"><Button size="sm" variant="destructive" onClick={() => revoke(a.id)}>Confirm revoke {a.name}</Button><Button size="sm" variant="ghost" onClick={() => setRevoking(null)}>Keep</Button></span>
                              : <Button size="sm" variant="outline" onClick={() => setRevoking(a.id)}>Revoke {a.name}</Button>)}
                          </td>
                        </tr>
                      );
                    })}
                    {agents.length === 0 && <tr><td colSpan={4} className="p-2 text-muted-foreground">No agents yet.</td></tr>}
                  </tbody>
                </table>
                <div>
                  <Button variant="outline" size="sm" onClick={async () => { setError(null); try { setKey((await getSigningKey()).public_key); } catch (err) { setKey(null); setError(message(err, "Could not read the key.")); } }}>Show server signing key</Button>
                  {key && <p className="mt-2 break-all text-sm">Agents pin this public key: <code>{key}</code></p>}
                </div>
              </Card>
            </>
          ) : (
            <p className="text-sm text-muted-foreground">Adding printers and agents needs the Product Manager role.</p>
          )}
        </>
      )}
    </div>
  );
}
