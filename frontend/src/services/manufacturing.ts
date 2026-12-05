import { apiRequest } from "./api";

export interface PrinterDto {
  id: string;
  name: string;
  model_name: string;
  status: string;
}

export interface SpoolDto {
  id: string;
  spool_code: string;
  material_code: string;
  color_name: string;
  remaining_weight_g: string;
  low_weight_threshold_g: string;
}

export interface PrintJobDto {
  id: string;
  job_number: string;
  source_type: string;
  order_id: number | null;
  material_code: string;
  color_name: string;
  priority: number;
  due_at: string | null;
  status: string;
  assigned_printer: string | null;
  assigned_printer_name: string;
  assigned_spool: string | null;
  suggested_printer: { id: string; name: string } | null;
  estimated_grams: string;
  actual_grams: string | null;
  estimated_time_hours: string;
  actual_time_hours: string | null;
  failure_reason: string;
  wasted_grams: string;
}

export async function listPrinters(): Promise<PrinterDto[]> {
  return apiRequest<PrinterDto[]>("/manufacturing/printers/");
}

export async function listSpools(): Promise<SpoolDto[]> {
  return apiRequest<SpoolDto[]>("/manufacturing/spools/");
}

export async function listProductionJobs(): Promise<PrintJobDto[]> {
  return apiRequest<PrintJobDto[]>("/manufacturing/jobs/");
}

export async function assignPrintJob(jobId: string, printerId: string): Promise<PrintJobDto> {
  return apiRequest<PrintJobDto>(`/manufacturing/jobs/${jobId}/assign/`, {
    method: "POST",
    body: JSON.stringify({ printer_id: printerId }),
  });
}

export async function startPrintJob(jobId: string, spoolId?: string): Promise<PrintJobDto> {
  return apiRequest<PrintJobDto>(`/manufacturing/jobs/${jobId}/start/`, {
    method: "POST",
    body: JSON.stringify(spoolId ? { spool_id: spoolId } : {}),
  });
}

export async function pausePrintJob(jobId: string): Promise<PrintJobDto> {
  return apiRequest<PrintJobDto>(`/manufacturing/jobs/${jobId}/pause/`, {
    method: "POST",
  });
}

export async function completePrintJob(
  jobId: string,
  payload: { actual_grams: string; actual_time_hours: string; spool_id?: string }
): Promise<PrintJobDto & { low_spool_alert?: boolean }> {
  return apiRequest<PrintJobDto & { low_spool_alert?: boolean }>(
    `/manufacturing/jobs/${jobId}/complete/`,
    {
      method: "POST",
      body: JSON.stringify(payload),
    }
  );
}

export async function failPrintJob(
  jobId: string,
  payload: { failure_reason: string; wasted_grams: string; spool_id?: string }
): Promise<PrintJobDto & { low_spool_alert?: boolean }> {
  return apiRequest<PrintJobDto & { low_spool_alert?: boolean }>(
    `/manufacturing/jobs/${jobId}/fail/`,
    {
      method: "POST",
      body: JSON.stringify(payload),
    }
  );
}

export async function reprintFailedJob(jobId: string): Promise<PrintJobDto> {
  return apiRequest<PrintJobDto>(`/manufacturing/jobs/${jobId}/reprint/`, {
    method: "POST",
  });
}

export interface ManufacturingDashboardDto {
  printer_utilisation_percent: number;
  active_printers: number;
  printing_printers: number;
  queue_length: number;
  failure_rate_percent: number;
  total_material_used_grams: string;
  on_time_delivery_percent: number;
}

export async function getManufacturingDashboard(): Promise<ManufacturingDashboardDto> {
  return apiRequest<ManufacturingDashboardDto>("/manufacturing/dashboard/");
}

export async function inspectPrintJob(
  jobId: string,
  payload: { passed: boolean; notes?: string }
): Promise<{ job: PrintJobDto; inspection_passed: boolean; rework_job_id: string | null }> {
  return apiRequest(`/manufacturing/jobs/${jobId}/inspect/`, {
    method: "POST",
    body: JSON.stringify(payload),
  });
}

export async function packPrintJob(jobId: string): Promise<PrintJobDto> {
  return apiRequest<PrintJobDto>(`/manufacturing/jobs/${jobId}/pack/`, {
    method: "POST",
    body: JSON.stringify({ checklist_results: { bubble_wrap: true, label_attached: true } }),
  });
}

export async function handoffOrderToShipping(orderId: number): Promise<{ awb_number: string }> {
  return apiRequest<{ awb_number: string }>(`/manufacturing/orders/${orderId}/ship/`, {
    method: "POST",
    body: JSON.stringify({}),
  });
}
