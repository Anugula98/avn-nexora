"use client";

import React, { useEffect, useState } from "react";
import { Button } from "@/components/ui/button";
import { ApiError } from "@/services/api";
import { AccessDenied, accessDeniedStatus, type DeniedStatus } from "@/components/layout/AccessDenied";
import {
  assignPrintJob,
  completePrintJob,
  failPrintJob,
  getManufacturingDashboard,
  handoffOrderToShipping,
  inspectPrintJob,
  listPrinters,
  listProductionJobs,
  listSpools,
  type ManufacturingDashboardDto,
  packPrintJob,
  pausePrintJob,
  type PrinterDto,
  type PrintJobDto,
  reprintFailedJob,
  type SpoolDto,
  startPrintJob,
} from "@/services/manufacturing";

export default function ManufacturingOperatorPage() {
  const [jobs, setJobs] = useState<PrintJobDto[]>([]);
  const [printers, setPrinters] = useState<PrinterDto[]>([]);
  const [spools, setSpools] = useState<SpoolDto[]>([]);
  const [dashboard, setDashboard] = useState<ManufacturingDashboardDto | null>(null);
  const [error, setError] = useState("");
  const [denied, setDenied] = useState<DeniedStatus | null>(null);
  const [loaded, setLoaded] = useState(false);
  const [statusMsg, setStatusMsg] = useState("");
  const [gramsMap, setGramsMap] = useState<Record<string, string>>({});
  const [hoursMap, setHoursMap] = useState<Record<string, string>>({});
  const [reasonMap, setReasonMap] = useState<Record<string, string>>({});
  const [spoolMap, setSpoolMap] = useState<Record<string, string>>({});

  async function refresh() {
    const [j, p, s, d] = await Promise.all([
      listProductionJobs(),
      listPrinters(),
      listSpools(),
      getManufacturingDashboard(),
    ]);
    setJobs(j);
    setPrinters(p);
    setSpools(s);
    setDashboard(d);
  }

  useEffect(() => {
    Promise.allSettled([
      listProductionJobs(),
      listPrinters(),
      listSpools(),
      getManufacturingDashboard(),
    ])
      .then((results) => {
        const [j, p, s, d] = results;
        const rejected = results.filter(
          (r): r is PromiseRejectedResult => r.status === "rejected"
        );
        if (rejected.length > 0) {
          const deniedErr = rejected.map((r) => accessDeniedStatus(r.reason)).find(Boolean);
          if (deniedErr) {
            setDenied(deniedErr);
          } else {
            const firstErr = rejected[0].reason;
            setError(
              firstErr instanceof ApiError ? firstErr.message : "Could not load manufacturing queue."
            );
          }
          return;
        }
        if (j.status === "fulfilled") setJobs(j.value);
        if (p.status === "fulfilled") setPrinters(p.value);
        if (s.status === "fulfilled") setSpools(s.value);
        if (d.status === "fulfilled") setDashboard(d.value);
      })
      .finally(() => setLoaded(true));
  }, []);

  async function runAction(fn: () => Promise<void>) {
    setError("");
    setStatusMsg("");
    try {
      await fn();
      await refresh();
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Action failed.");
    }
  }

  if (denied) return <AccessDenied title="Manufacturing Operator Console" status={denied} />;

  return (
    <div className="mx-auto max-w-6xl px-4 py-8 space-y-6">
      <div>
        <h1 className="text-2xl font-bold text-foreground">Manufacturing Operator Console</h1>
        <p className="text-sm text-muted-foreground">
          Manual printer dispatch, job execution, spool deduction, and failure/reprint tracking.
        </p>
      </div>

      {error && (
        <p role="alert" className="text-sm text-red-700 dark:text-red-400">
          {error}
        </p>
      )}
      {statusMsg && (
        <p role="status" className="text-sm text-emerald-600 dark:text-emerald-400">
          {statusMsg}
        </p>
      )}

      {dashboard && (
        <section className="grid gap-3 sm:grid-cols-5">
          <div className="rounded-lg border border-border bg-surface p-3">
            <p className="text-xs text-muted-foreground">Printer Utilisation</p>
            <p className="text-lg font-bold text-foreground">{dashboard.printer_utilisation_percent}%</p>
          </div>
          <div className="rounded-lg border border-border bg-surface p-3">
            <p className="text-xs text-muted-foreground">Queue Length</p>
            <p className="text-lg font-bold text-foreground">{dashboard.queue_length}</p>
          </div>
          <div className="rounded-lg border border-border bg-surface p-3">
            <p className="text-xs text-muted-foreground">Failure Rate</p>
            <p className="text-lg font-bold text-foreground">{dashboard.failure_rate_percent}%</p>
          </div>
          <div className="rounded-lg border border-border bg-surface p-3">
            <p className="text-xs text-muted-foreground">Material Used</p>
            <p className="text-lg font-bold text-foreground">{dashboard.total_material_used_grams}g</p>
          </div>
          <div className="rounded-lg border border-border bg-surface p-3">
            <p className="text-xs text-muted-foreground">On-Time Delivery</p>
            <p className="text-lg font-bold text-foreground">{dashboard.on_time_delivery_percent}%</p>
          </div>
        </section>
      )}

      <div className="space-y-4">
        {!loaded && (
          <p role="status" className="text-sm text-muted-foreground">Loading the print queue…</p>
        )}
        {loaded && !error && jobs.length === 0 && (
          <p className="text-sm text-muted-foreground">No print jobs in the queue.</p>
        )}
        {jobs.map((job) => (
          <div key={job.id} role="group" aria-label={`Job ${job.job_number}`} className="rounded-xl border border-border bg-surface p-4 space-y-3">
            <div className="flex flex-wrap items-center justify-between gap-2">
              <div>
                <p className="font-semibold text-foreground">
                  {job.job_number} — {job.material_code.toUpperCase()} ({job.color_name})
                </p>
                <p className="text-xs text-muted-foreground">
                  Status: <strong className="text-foreground">{job.status}</strong> • Priority:{" "}
                  {job.priority} • Printer: {job.assigned_printer_name || "Unassigned"}
                </p>
              </div>
              <span className="text-xs text-muted-foreground">
                Est: {job.estimated_grams}g / {job.estimated_time_hours}h
              </span>
            </div>

            <div className="flex flex-wrap gap-2 items-center">
              {job.status === "queued" && printers.length > 0 && (
                <select
                  aria-label={`Assign printer for ${job.job_number}`}
                  defaultValue=""
                  onChange={(e) => {
                    if (e.target.value) {
                      runAction(async () => {
                        await assignPrintJob(job.id, e.target.value);
                      });
                    }
                  }}
                  className="rounded-md border border-border bg-background px-2.5 py-1.5 text-xs"
                >
                  <option value="">Assign Printer...</option>
                  {printers.map((p) => (
                    <option key={p.id} value={p.id}>
                      {p.name} ({p.status})
                    </option>
                  ))}
                </select>
              )}

              {spools.length > 0 && (
                <select
                  aria-label={`Select spool for ${job.job_number}`}
                  value={spoolMap[job.id] ?? job.assigned_spool ?? ""}
                  onChange={(e) => setSpoolMap({ ...spoolMap, [job.id]: e.target.value })}
                  className="rounded-md border border-border bg-background px-2.5 py-1.5 text-xs"
                >
                  <option value="">Select Spool...</option>
                  {spools.map((s) => (
                    <option key={s.id} value={s.id}>
                      {s.spool_code} ({s.remaining_weight_g}g)
                    </option>
                  ))}
                </select>
              )}

              {["assigned", "paused"].includes(job.status) && (
                <Button
                  size="sm"
                  onClick={() =>
                    runAction(async () => {
                      await startPrintJob(job.id, spoolMap[job.id] || undefined);
                    })
                  }
                >
                  Start
                </Button>
              )}

              {job.status === "printing" && (
                <Button
                  size="sm"
                  variant="outline"
                  onClick={() =>
                    runAction(async () => {
                      await pausePrintJob(job.id);
                    })
                  }
                >
                  Pause
                </Button>
              )}

              {["printing", "paused"].includes(job.status) && (
                <>
                  <input
                    type="number"
                    step="0.1"
                    placeholder="Actual g" aria-label={`Actual grams for ${job.job_number}`}
                    value={gramsMap[job.id] ?? job.estimated_grams}
                    onChange={(e) => setGramsMap({ ...gramsMap, [job.id]: e.target.value })}
                    className="w-24 rounded-md border border-border bg-background px-2 py-1 text-xs"
                  />
                  <input
                    type="number"
                    step="0.1"
                    placeholder="Actual h" aria-label={`Actual hours for ${job.job_number}`}
                    value={hoursMap[job.id] ?? job.estimated_time_hours}
                    onChange={(e) => setHoursMap({ ...hoursMap, [job.id]: e.target.value })}
                    className="w-24 rounded-md border border-border bg-background px-2 py-1 text-xs"
                  />
                  <Button
                    size="sm"
                    onClick={() =>
                      runAction(async () => {
                        const res = await completePrintJob(job.id, {
                          actual_grams: gramsMap[job.id] ?? job.estimated_grams ?? "10",
                          actual_time_hours: hoursMap[job.id] ?? job.estimated_time_hours ?? "1",
                          spool_id: spoolMap[job.id] || undefined,
                        });
                        if (res.low_spool_alert) {
                          setStatusMsg("Job completed — low spool weight alert triggered.");
                        }
                      })
                    }
                  >
                    Complete
                  </Button>
                </>
              )}

              {["assigned", "printing", "paused"].includes(job.status) && (
                <>
                  <input
                    type="text"
                    placeholder="Failure reason" aria-label={`Failure reason for ${job.job_number}`}
                    value={reasonMap[job.id] ?? ""}
                    onChange={(e) => setReasonMap({ ...reasonMap, [job.id]: e.target.value })}
                    className="w-40 rounded-md border border-border bg-background px-2 py-1 text-xs"
                  />
                  <Button
                    size="sm"
                    variant="destructive"
                    onClick={() =>
                      runAction(async () => {
                        await failPrintJob(job.id, {
                          failure_reason: reasonMap[job.id] || "Print failure",
                          wasted_grams: gramsMap[job.id] ?? "0",
                          spool_id: spoolMap[job.id] || undefined,
                        });
                      })
                    }
                  >
                    Fail
                  </Button>
                </>
              )}

              {job.status === "failed" && (
                <Button
                  size="sm"
                  onClick={() =>
                    runAction(async () => {
                      await reprintFailedJob(job.id);
                    })
                  }
                >
                  Create Reprint
                </Button>
              )}

              {job.status === "completed" && (
                <>
                  <Button
                    size="sm"
                    onClick={() =>
                      runAction(async () => {
                        await inspectPrintJob(job.id, { passed: true, notes: "QC Passed" });
                      })
                    }
                  >
                    QC Pass
                  </Button>
                  <Button
                    size="sm"
                    variant="destructive"
                    onClick={() =>
                      runAction(async () => {
                        await inspectPrintJob(job.id, { passed: false, notes: "QC Failed" });
                      })
                    }
                  >
                    QC Fail (Rework)
                  </Button>
                </>
              )}

              {job.status === "qc_passed" && (
                <Button
                  size="sm"
                  onClick={() =>
                    runAction(async () => {
                      await packPrintJob(job.id);
                    })
                  }
                >
                  Pack Job
                </Button>
              )}

              {job.status === "packed" && job.order_id && (
                <Button
                  size="sm"
                  onClick={() =>
                    runAction(async () => {
                      const res = await handoffOrderToShipping(job.order_id as number);
                      setStatusMsg(`Shipment created: AWB ${res.awb_number}`);
                    })
                  }
                >
                  Ship Order
                </Button>
              )}
            </div>
          </div>
        ))}
      </div>
    </div>
  );
}
