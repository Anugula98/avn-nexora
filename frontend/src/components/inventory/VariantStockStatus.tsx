"use client";

export interface VariantStockStatusProps {
  sku?: string;
  status: "in_stock" | "low_stock" | "out_of_stock" | "backorder" | "preorder" | "made_to_order";
}

const STATUS_META: Record<
  VariantStockStatusProps["status"],
  { label: string; className: string }
> = {
  in_stock: { label: "In Stock", className: "bg-emerald-50 text-emerald-700 border-emerald-200" },
  low_stock: { label: "Low Stock", className: "bg-amber-50 text-amber-800 border-amber-200" },
  out_of_stock: { label: "Out of Stock", className: "bg-rose-50 text-rose-700 border-rose-200" },
  backorder: { label: "Available on Backorder", className: "bg-sky-50 text-sky-700 border-sky-200" },
  preorder: { label: "Pre-order Open", className: "bg-indigo-50 text-indigo-700 border-indigo-200" },
  made_to_order: {
    label: "Made to Order",
    className: "bg-violet-50 text-violet-700 border-violet-200",
  },
};

export function VariantStockStatus({ sku, status }: VariantStockStatusProps) {
  const meta = STATUS_META[status];
  return (
    <div className="inline-flex items-center gap-2">
      <span className={`rounded-md border px-2 py-0.5 text-xs font-medium ${meta.className}`}>
        {meta.label}
      </span>
      {sku ? <span className="text-xs text-slate-500">SKU: {sku}</span> : null}
    </div>
  );
}
