import React from "react";
import { fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import LabelPrinters, { agentHealth, fieldErrors, printerChanges } from "@/components/labels/LabelPrinters";
import { ApiError } from "@/services/api";
import LabelPrint from "@/components/labels/LabelPrint";
import { mockApi } from "@/test/mockApi";

vi.mock("next/navigation", () => ({
  usePathname: () => "/admin/labels/printers",
  useRouter: () => ({ push: vi.fn() }),
  useSearchParams: () => new URLSearchParams(),
}));
vi.mock("@/lib/download", () => ({ downloadBlob: vi.fn() }));

const click = (el: HTMLElement) => fireEvent.click(el);
const type = (el: HTMLElement, value: string) => fireEvent.change(el, { target: { value } });

const NOW = new Date("2026-12-19T10:00:00Z").getTime();
const agent = (over: object) => ({ id: 1, name: "Counter PC", status: "active", agent_version: "0.1", last_seen_at: new Date(NOW - 5_000).toISOString(), created_at: "", ...over });
const printer = { id: 3, code: "zebra-1", name: "Zebra ZD", windows_queue: "ZDesigner ZD220", dpi: 203, media_width_mm: "100.00", agent_id: 1, is_active: true };

beforeEach(() => {
  vi.useFakeTimers({ toFake: ["Date"] });
  vi.setSystemTime(NOW);
});
afterEach(() => vi.useRealTimers());

describe("agent health", () => {
  it("tells online, silent, waiting and revoked agents apart", () => {
    expect(agentHealth(agent({}) as never, NOW)).toBe("Online");
    expect(agentHealth(agent({ last_seen_at: new Date(NOW - 120_000).toISOString() }) as never, NOW)).toBe("Not responding");
    expect(agentHealth(agent({ last_seen_at: null }) as never, NOW)).toBe("Not responding");
    expect(agentHealth(agent({ status: "pending" }) as never, NOW)).toBe("Waiting for enrolment");
    expect(agentHealth(agent({ status: "revoked" }) as never, NOW)).toBe("Revoked");
  });
});

describe("Printers and agents screen", () => {
  it("lists printers and agents and flags a silent agent", async () => {
    mockApi([
      { path: "/labelprint/printers/", body: [printer] },
      { path: "/labelprint/agents/", body: [agent({ last_seen_at: new Date(NOW - 300_000).toISOString() })] },
    ]);
    render(<LabelPrinters />);
    expect(await screen.findByText("ZDesigner ZD220")).toBeInTheDocument();
    expect(screen.getAllByText("Counter PC").length).toBeGreaterThan(0);
    expect(screen.getByText("Not responding")).toBeInTheDocument();
  });

  it("shows the enrolment code once after creating an agent", async () => {
    const calls = mockApi([
      { path: "/labelprint/printers/", body: [] },
      { path: "/labelprint/agents/", body: [] },
      { method: "POST", path: "/labelprint/agents/", status: 201, body: { agent: agent({ id: 2, name: "Back office", status: "pending", last_seen_at: null }), enrolment_code: "ABCD-EFGH-JKLM", expires_in_minutes: 15 } },
    ]);
    render(<LabelPrinters />);
    type(await screen.findByLabelText("New agent name"), "Back office");
    click(screen.getByRole("button", { name: "Create agent" }));
    const box = await screen.findByText("ABCD-EFGH-JKLM");
    expect(within(box.closest("div")!).getByText(/only now, works once and expires in 15 minutes/)).toBeInTheDocument();
    const status = box.closest("div")!;
    expect(within(status).getByText(/printagent\.exe enrol -server https:\/\/YOUR-SITE -code ABCD-EFGH-JKLM/)).toBeInTheDocument();
    expect(within(status).getByText("printagent.exe selftest")).toBeInTheDocument();
    expect(status).toHaveTextContent("takes no order");
    expect(calls.find((c) => c.method === "POST")!.body).toEqual({ name: "Back office" });
  });

  it("asks for a second click before revoking an agent", async () => {
    const calls = mockApi([
      { path: "/labelprint/printers/", body: [printer] },
      { path: "/labelprint/agents/", body: [agent({})] },
      { method: "POST", path: "/labelprint/agents/1/revoke/", body: agent({ status: "revoked" }) },
    ]);
    render(<LabelPrinters />);
    click(await screen.findByRole("button", { name: "Revoke Counter PC" }));
    expect(calls.some((c) => c.path.endsWith("/revoke/"))).toBe(false); // nothing sent yet
    click(screen.getByRole("button", { name: "Confirm revoke Counter PC" }));
    await waitFor(() => expect(calls.some((c) => c.path === "/labelprint/agents/1/revoke/")).toBe(true));
    expect(await screen.findByRole("status")).toHaveTextContent(/waiting print orders were cancelled/);
  });

  it("adds a printer with the chosen agent and resolution", async () => {
    const calls = mockApi([
      { path: "/labelprint/printers/", body: [] },
      { path: "/labelprint/agents/", body: [agent({})] },
      { method: "POST", path: "/labelprint/printers/", status: 201, body: printer },
    ]);
    render(<LabelPrinters />);
    type(await screen.findByLabelText("Code"), "zebra-1");
    type(screen.getByLabelText("Name"), "Zebra ZD");
    type(screen.getByLabelText("Printer name in Windows"), "ZDesigner ZD220");
    type(screen.getByLabelText("Resolution"), "300");
    type(screen.getByLabelText("Print agent"), "1");
    click(screen.getByRole("button", { name: "Add printer" }));
    await waitFor(() => expect(calls.some((c) => c.method === "POST")).toBe(true));
    expect(calls.find((c) => c.method === "POST")!.body).toEqual({
      code: "zebra-1", name: "Zebra ZD", windows_queue: "ZDesigner ZD220", dpi: 300, media_width_mm: "100", agent_id: 1,
    });
  });

  it("hides agent and printer management from staff who may only print", async () => {
    mockApi([
      { path: "/labelprint/printers/", body: [printer] },
      { path: "/labelprint/agents/", status: 403, body: { detail: "No." } },
    ]);
    render(<LabelPrinters />);
    expect(await screen.findByText("ZDesigner ZD220")).toBeInTheDocument();
    await waitFor(() => expect(screen.getByText(/needs the Product Manager role/)).toBeInTheDocument());
    expect(screen.queryByRole("button", { name: /Create agent|Add printer|Switch off/ })).toBeNull();
  });
});

describe("Thermal print queue on the print screen", () => {
  const jobs = [
    { id: 4, job_number: "LBL-NEW", status: "created", template: "mrp-50x30", labels: 2, created_at: "" },
    { id: 9, job_number: "LBL-OLD", status: "rendered", template: "mrp-50x30", labels: 4, created_at: "" },
  ];
  const templates = [{ id: 1, code: "mrp-50x30", name: "Standard MRP", category: "mrp", width_mm: "50.00", height_mm: "30.00", is_system: true, is_active: true, is_published: true }];
  const task = { id: 7, label_job_id: 9, printer: "zebra-1", status: "queued", dpi: 203, expires_at: "", sent_at: null, finished_at: null, error: "", created_at: "", stuck: false, job_number: "LBL-OLD", template: "mrp-50x30", labels: 4 };

  it("queues a first print without a reason, and a repeat only with one", async () => {
    const calls = mockApi([
      { path: "/labels/templates/", body: templates },
      { path: "/labels/jobs/", body: jobs },
      { path: "/labelprint/printers/", body: [printer] },
      { path: "/labelprint/tasks/", body: [] },
      { method: "POST", path: "/labelprint/tasks/", status: 201, body: task },
    ]);
    render(<LabelPrint />);
    type(await screen.findByLabelText("Job"), "4");
    expect(screen.queryByLabelText("Reason for printing again")).toBeNull();
    click(screen.getByRole("button", { name: "Send to printer" }));
    await waitFor(() => expect(calls.some((c) => c.method === "POST" && c.path === "/labelprint/tasks/")).toBe(true));
    expect(calls.find((c) => c.method === "POST")!.body).toEqual({ label_job_id: 4, printer_id: 3 });

    type(screen.getByLabelText("Job"), "9");
    expect(screen.getByLabelText("Reason for printing again")).toBeRequired();
  });

  it("flags a stuck order and cancels a waiting one", async () => {
    const calls = mockApi([
      { path: "/labels/templates/", body: templates },
      { path: "/labels/jobs/", body: jobs },
      { path: "/labelprint/printers/", body: [printer] },
      { path: "/labelprint/tasks/", body: [{ ...task, id: 8, status: "sent", stuck: true }, task] },
      { method: "POST", path: "/labelprint/tasks/7/cancel/", body: { ...task, status: "cancelled" } },
    ]);
    render(<LabelPrint />);
    expect(await screen.findByText(/Stuck: the agent never reported back/)).toBeInTheDocument();
    click(screen.getByRole("button", { name: "Cancel order 7" }));
    await waitFor(() => expect(calls.some((c) => c.path === "/labelprint/tasks/7/cancel/")).toBe(true));
  });

  it("shows each order's job, template and label count, and the printer's error", async () => {
    mockApi([
      { path: "/labels/templates/", body: templates },
      { path: "/labels/jobs/", body: [] }, // the job is no longer among the recent ones
      { path: "/labelprint/printers/", body: [printer] },
      { path: "/labelprint/tasks/", body: [{ ...task, id: 11, status: "failed", error: "Printer out of labels", job_number: "LBL-ARCHIVE", template: "warranty-50x25", labels: 120 }] },
    ]);
    render(<LabelPrint />);
    const table = await screen.findByRole("table", { name: "Recent print orders" });
    const row = (await within(table).findByText("#11")).closest("tr")!;
    const cells = within(row).getAllByRole("cell").map((c) => c.textContent);
    expect(cells.slice(0, 5)).toEqual(["#11", "LBL-ARCHIVE", "warranty-50x25", "120", "zebra-1"]);
    expect(within(row).getByText("Printer reported: Printer out of labels")).toBeInTheDocument();
  });

  it("shows nothing for the queue when it is unavailable", async () => {
    mockApi([
      { path: "/labels/templates/", body: templates },
      { path: "/labels/jobs/", body: jobs },
    ]);
    render(<LabelPrint />);
    await screen.findByText("Recent jobs");
    expect(screen.queryByText("Thermal print queue")).toBeNull();
  });
});

describe("Editing a printer", () => {
  const agents = [agent({}), agent({ id: 2, name: "Back office" }), agent({ id: 4, name: "Old PC", status: "revoked" })];

  it("sends only the changed fields and shows the saved printer", async () => {
    const calls = mockApi([
      { path: "/labelprint/printers/", body: [printer] },
      { path: "/labelprint/agents/", body: agents },
      { method: "PATCH", path: "/labelprint/printers/3/", body: { ...printer, name: "Zebra counter", dpi: 300, agent_id: 2 } },
    ]);
    render(<LabelPrinters />);
    click(await screen.findByRole("button", { name: "Edit Zebra ZD" }));
    const form = screen.getByRole("form", { name: "Edit Zebra ZD" });
    const agentSelect = within(form).getByLabelText("Print agent") as HTMLSelectElement;
    // A revoked agent is not offered unless it is the current one.
    expect(Array.from(agentSelect.options).map((o) => o.textContent)).toEqual(["None", "Counter PC", "Back office"]);
    type(within(form).getByLabelText("Name"), "Zebra counter");
    type(within(form).getByLabelText("Resolution"), "300");
    type(agentSelect, "2");
    click(within(form).getByRole("button", { name: "Save Zebra ZD" }));
    expect(await screen.findByText("Zebra counter saved.")).toBeInTheDocument();
    expect(calls.find((c) => c.method === "PATCH")!.body).toEqual({ name: "Zebra counter", dpi: 300, agent_id: 2 });
  });

  it("shows the server's message next to each field it refused", async () => {
    mockApi([
      { path: "/labelprint/printers/", body: [printer] },
      { path: "/labelprint/agents/", body: agents },
      { method: "PATCH", path: "/labelprint/printers/3/", status: 400, body: { media_width_mm: ["Ensure this value is greater than or equal to 0.01."], windows_queue: ["This field may not be blank."] } },
    ]);
    render(<LabelPrinters />);
    click(await screen.findByRole("button", { name: "Edit Zebra ZD" }));
    const form = screen.getByRole("form", { name: "Edit Zebra ZD" });
    type(within(form).getByLabelText("Label roll width (mm)"), "5");
    click(within(form).getByRole("button", { name: "Save Zebra ZD" }));
    const width = within(form).getByLabelText("Label roll width (mm)");
    await waitFor(() => expect(width).toHaveAttribute("aria-invalid", "true"));
    expect(width).toHaveAccessibleDescription("Ensure this value is greater than or equal to 0.01.");
    expect(within(form).getByLabelText("Printer name in Windows")).toHaveAccessibleDescription("This field may not be blank.");
  });

  it("shows a refusal that is not about one field, such as a revoked agent", async () => {
    mockApi([
      { path: "/labelprint/printers/", body: [{ ...printer, agent_id: 4 }] },
      { path: "/labelprint/agents/", body: agents },
      { method: "PATCH", path: "/labelprint/printers/3/", status: 400, body: { detail: "That agent has been revoked." } },
    ]);
    render(<LabelPrinters />);
    click(await screen.findByRole("button", { name: "Edit Zebra ZD" }));
    const form = screen.getByRole("form", { name: "Edit Zebra ZD" });
    const agentSelect = within(form).getByLabelText("Print agent") as HTMLSelectElement;
    expect(agentSelect.value).toBe("4");
    expect(Array.from(agentSelect.options).map((o) => o.textContent)).toContain("Old PC (revoked)");
    type(within(form).getByLabelText("Name"), "Renamed");
    click(within(form).getByRole("button", { name: "Save Zebra ZD" }));
    expect(await within(form).findByRole("alert")).toHaveTextContent("That agent has been revoked.");
  });

  it("printing staff see printers but no edit button", async () => {
    mockApi([
      { path: "/labelprint/printers/", body: [printer] },
      { path: "/labelprint/agents/", status: 403, body: { detail: "You do not have permission to perform this action." } },
    ]);
    render(<LabelPrinters />);
    expect(await screen.findByText("ZDesigner ZD220")).toBeInTheDocument();
    await waitFor(() => expect(screen.getByText(/needs the Product Manager role/)).toBeInTheDocument());
    expect(screen.queryByRole("button", { name: "Edit Zebra ZD" })).not.toBeInTheDocument();
  });
});

describe("printer edit helpers", () => {
  it("sends nothing when nothing changed and clears the agent with null", () => {
    const form = { name: "Zebra ZD", windows_queue: "ZDesigner ZD220", dpi: "203", media_width_mm: "100", agent_id: "1" };
    expect(printerChanges(printer as never, form)).toEqual({});
    expect(printerChanges(printer as never, { ...form, agent_id: "" })).toEqual({ agent_id: null });
    expect(printerChanges(printer as never, { ...form, media_width_mm: "58.5" })).toEqual({ media_width_mm: "58.5" });
  });

  it("reads field messages only for fields on the form", () => {
    const err = new ApiError("x", 400, { name: ["Required."], code: ["Not editable."], detail: "x" });
    expect(fieldErrors(err)).toEqual({ name: "Required." });
    expect(fieldErrors(new Error("x"))).toEqual({});
  });
});
