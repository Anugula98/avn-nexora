"use client";

import React, { useCallback, useEffect, useState } from "react";
import { Button } from "@/components/ui/button";
import { Card } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { ApiError } from "@/services/api";
import {
  cancelPrintTask,
  listLabelPrinters,
  listPrintTasks,
  queuePrintTask,
  type LabelPrinter,
  type PrintTask,
} from "@/services/labelprint";
import type { LabelJobSummary } from "@/services/labels";

const message = (err: unknown, fallback: string) => (err instanceof ApiError ? err.message : fallback);
const REFRESH_MS = 10_000;

/** Send a job to a thermal printer through its print agent. Shows nothing if the queue is unavailable. */
export default function PrintQueue({ jobs, onQueued }: { jobs: LabelJobSummary[]; onQueued?: () => void }) {
  const [printers, setPrinters] = useState<LabelPrinter[] | null>(null);
  const [tasks, setTasks] = useState<PrintTask[]>([]);
  const [jobId, setJobId] = useState("");
  const [printerId, setPrinterId] = useState("");
  const [reason, setReason] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [notice, setNotice] = useState<string | null>(null);

  const reload = useCallback(async () => {
    setTasks(await listPrintTasks());
  }, []);

  useEffect(() => {
    Promise.all([listLabelPrinters(), listPrintTasks()])
      .then(([p, t]) => {
        setPrinters(p.filter((x) => x.is_active));
        setTasks(t);
        const first = p.find((x) => x.is_active);
        if (first) setPrinterId(String(first.id));
      })
      .catch(() => setPrinters(null));
    const timer = setInterval(() => { listPrintTasks().then(setTasks).catch(() => undefined); }, REFRESH_MS);
    return () => clearInterval(timer);
  }, []);

  if (printers === null) return null;

  const selected = jobs.find((j) => String(j.id) === jobId);
  const needsReason = selected?.status === "rendered";

  async function send(e: React.FormEvent) {
    e.preventDefault();
    setError(null);
    setNotice(null);
    try {
      await queuePrintTask({ label_job_id: Number(jobId), printer_id: Number(printerId), ...(needsReason ? { reason } : {}) });
      setNotice("Sent to the print queue. The agent prints it within a few seconds.");
      setReason("");
      await reload();
      onQueued?.();
    } catch (err) {
      setError(message(err, "Could not queue the print."));
    }
  }

  async function cancel(id: number) {
    setError(null);
    try {
      await cancelPrintTask(id);
      await reload();
    } catch (err) {
      setError(message(err, "Could not cancel."));
    }
  }

  return (
    <Card className="space-y-4 overflow-x-auto p-4">
      <h2 className="text-xl font-semibold">Thermal print queue</h2>
      {error && <div role="alert" className="rounded-md border border-red-500/40 bg-red-500/10 p-3 text-sm text-red-700 dark:text-red-300">{error}</div>}
      {notice && <div role="status" className="rounded-md border border-green-600/40 bg-green-600/10 p-3 text-sm">{notice}</div>}
      {printers.length === 0 ? (
        <p className="text-sm text-muted-foreground">No active label printers. Add one under Printers and agents.</p>
      ) : (
        <form onSubmit={send} className="grid max-w-3xl items-end gap-3 md:grid-cols-4">
          <div>
            <Label htmlFor="q-job">Job</Label>
            <select id="q-job" required className="min-h-11 w-full rounded-md border border-input bg-surface px-2" value={jobId} onChange={(e) => setJobId(e.target.value)}>
              <option value="">Choose…</option>
              {jobs.map((j) => <option key={j.id} value={j.id}>{j.job_number} ({j.labels} labels)</option>)}
            </select>
          </div>
          <div>
            <Label htmlFor="q-printer">Printer</Label>
            <select id="q-printer" required className="min-h-11 w-full rounded-md border border-input bg-surface px-2" value={printerId} onChange={(e) => setPrinterId(e.target.value)}>
              {printers.map((p) => <option key={p.id} value={p.id}>{p.name} ({p.dpi} dpi)</option>)}
            </select>
          </div>
          {needsReason && (
            <div><Label htmlFor="q-reason">Reason for printing again</Label><Input id="q-reason" required minLength={5} maxLength={255} value={reason} onChange={(e) => setReason(e.target.value)} /></div>
          )}
          <Button type="submit">Send to printer</Button>
        </form>
      )}
      <table className="w-full text-left text-sm">
        <caption className="sr-only">Recent print orders</caption>
        <thead><tr><th scope="col" className="p-2">Order</th><th scope="col" className="p-2">Job</th><th scope="col" className="p-2">Template</th><th scope="col" className="p-2">Labels</th><th scope="col" className="p-2">Printer</th><th scope="col" className="p-2">Status</th><th scope="col" className="p-2"><span className="sr-only">Actions</span></th></tr></thead>
        <tbody>
          {tasks.map((t) => (
            <tr key={t.id} className="border-t">
              <td className="p-2">#{t.id}</td>
              <td className="p-2">{t.job_number || jobs.find((j) => j.id === t.label_job_id)?.job_number || `Job ${t.label_job_id}`}</td>
              <td className="p-2">{t.template || "-"}</td>
              <td className="p-2">{t.labels || "-"}</td>
              <td className="p-2">{t.printer}</td>
              <td className="p-2">
                {t.stuck ? <span className="font-semibold text-red-700 dark:text-red-300">Stuck: the agent never reported back. Queue it again with a reason.</span> : t.status}
                {t.error && <span className={`block text-xs ${t.status === "failed" ? "font-semibold text-red-700 dark:text-red-300" : "text-muted-foreground"}`}>{t.status === "failed" ? "Printer reported: " : ""}{t.error}</span>}
              </td>
              <td className="p-2">{t.status === "queued" && <Button size="sm" variant="outline" onClick={() => cancel(t.id)}>Cancel order {t.id}</Button>}</td>
            </tr>
          ))}
          {tasks.length === 0 && <tr><td colSpan={7} className="p-2 text-muted-foreground">No print orders yet.</td></tr>}
        </tbody>
      </table>
    </Card>
  );
}
