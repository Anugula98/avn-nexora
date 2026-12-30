"use client";

import { useEffect, useState } from "react";
import Link from "next/link";
import { mapProduct, NEUTRAL_COLOUR } from "@/components/catalog/mapProduct";
import { SpoolPicture } from "@/components/catalog/SpoolPicture";
import { FallbackImage } from "@/components/media/FallbackImage";
import { Alert } from "@/components/ui/alert";
import { statusLabel } from "@/components/ui/badge";
import { Button, buttonVariants } from "@/components/ui/button";
import { Checkbox } from "@/components/ui/checkbox";
import { icons, productTypeIcons } from "@/components/ui/icons";
import { PageHeader } from "@/components/ui/page-header";
import { Loading, SkeletonCards } from "@/components/ui/skeleton";
import { EmptyState, ErrorState } from "@/components/ui/states";
import { Table } from "@/components/ui/table";
import { formatPrice, gstSuffix, priceWithGst } from "@/lib/price";
import { ApiError } from "@/services/api";
import { compareProductsApi, fetchProducts, type CompareResult, type Product } from "@/services/catalog";

const MOST = 4;
const STORED = "avn-compare";

function readIds(text: string | null): number[] {
  return [...new Set((text || "").split(",").map(Number))].filter((id) => Number.isSafeInteger(id) && id > 0).slice(0, MOST);
}

function readStored(): number[] {
  try { return readIds(window.sessionStorage.getItem(STORED)); } catch { return []; }
}

/** Reads the product list page by page until it has every wanted product. */
async function findProducts(wanted: number[]): Promise<Product[]> {
  const found = new Map<number, Product>();
  for (let page = 1; page <= 20 && wanted.some((id) => !found.has(id)); page += 1) {
    const list = await fetchProducts({ page: String(page) });
    for (const product of list.results) found.set(product.id, product);
    if (!list.next) break;
  }
  return wanted.flatMap((id) => found.get(id) ?? []);
}

/** The product that was just added joins the earlier choice, if the two can be compared. */
function joinChoice(products: Product[], added: number | undefined): { chosen: Product[]; notice: string } {
  const last = products.find((product) => product.id === added) ?? products[0];
  const same = products.filter((product) => product.product_type === last?.product_type);
  if (same.length < products.length) {
    return { chosen: same.slice(0, MOST), notice: "Only products of the same kind can be compared, so the others were removed." };
  }
  return products.length > MOST
    ? { chosen: products.slice(0, MOST), notice: `You can compare ${MOST} products. Remove one to add ${last.name}.` }
    : { chosen: products, notice: "" };
}

function Picture({ product, className }: { product: Product; className: string }) {
  const Icon = productTypeIcons[product.product_type] ?? icons.model;
  const card = mapProduct(product);
  const { photo } = card;
  const colour = card.variants.find((variant) => variant.hex)?.hex ?? NEUTRAL_COLOUR;
  const empty = card.model === "spool" && card.ownBrand
    ? <SpoolPicture colour={colour} spools={card.spools} />
    : <Icon size={24} aria-hidden="true" className="text-muted-foreground" />;
  return (
    <span className={`grid shrink-0 place-items-center overflow-hidden rounded-md [background:var(--stage)] ${className}`}>
      {photo ? <FallbackImage src={photo.src} srcSet={photo.srcSet} sizes="8rem" alt="" loading="lazy" className="size-full object-contain" fallback={empty} /> : empty}
    </span>
  );
}

export default function ComparePage() {
  /** Undefined until the choice in the address has been read. */
  const [chosen, setChosen] = useState<Product[]>();
  const [notice, setNotice] = useState("");
  const [failed, setFailed] = useState(false);
  const [attempt, setAttempt] = useState(0);
  const [list, setList] = useState<{ kind: string; products: Product[]; page: number; more: boolean }>();
  const [onlyDifferent, setOnlyDifferent] = useState(false);
  const [loadingMore, setLoadingMore] = useState(false);
  const [result, setResult] = useState<{ key: string; table?: CompareResult; error?: string }>();

  useEffect(() => {
    let active = true;
    const asked = readIds(new URLSearchParams(window.location.search).get("ids"));
    // "Compare" on a product gives one number: it joins the earlier choice. A longer address is a whole choice.
    const ids = asked.length > 1 ? asked : [...new Set([...readStored(), ...asked])];
    findProducts(ids).then((products) => {
      if (!active) return;
      const start = joinChoice(products, asked[0]);
      setChosen(start.chosen);
      setNotice(start.notice);
      setFailed(false);
    }, () => { if (active) setFailed(true); });
    return () => { active = false; };
  }, [attempt]);

  const key = chosen?.map((product) => product.id).join(",");
  useEffect(() => {
    if (key === undefined) return;
    window.history.replaceState(null, "", key ? `?ids=${key}` : window.location.pathname);
    try { window.sessionStorage.setItem(STORED, key); } catch { /* private mode: the address still has it */ }
    const ids = readIds(key);
    if (ids.length < 2) return;
    let active = true;
    compareProductsApi(ids).then(
      (table) => { if (active) setResult({ key, table }); },
      (err) => { if (active) setResult({ key, error: err instanceof ApiError ? err.message : "Comparison failed." }); },
    );
    return () => { active = false; };
  }, [key]);

  // With a first choice made, only products of the same kind are offered.
  const ready = chosen !== undefined;
  const kind = chosen?.[0]?.product_type ?? "";
  useEffect(() => {
    if (!ready) return;
    let active = true;
    fetchProducts({ product_type: kind }).then(
      (first) => { if (active) { setList({ kind, products: first.results, page: 1, more: Boolean(first.next) }); setFailed(false); } },
      () => { if (active) setFailed(true); },
    );
    return () => { active = false; };
  }, [ready, kind, attempt]);

  async function showMore() {
    if (!list) return;
    setLoadingMore(true);
    try {
      const next = await fetchProducts({ product_type: list.kind, page: String(list.page + 1) });
      setList((now) => now === list
        ? { ...list, products: [...list.products, ...next.results], page: list.page + 1, more: Boolean(next.next) } : now);
    } catch {
      setNotice("More products could not be loaded. Please try again.");
    } finally {
      setLoadingMore(false);
    }
  }

  function toggle(product: Product) {
    setNotice("");
    setChosen((now = []) => now.some((item) => item.id === product.id)
      ? now.filter((item) => item.id !== product.id)
      : now.length < MOST ? [...now, product] : now);
  }

  const picture = (id: number) => {
    const product = chosen?.find((item) => item.id === id);
    return product && <Picture product={product} className="mb-2 h-28 w-32 max-w-full" />;
  };
  const count = chosen?.length ?? 0;
  const shown = list?.kind === kind ? list : undefined;
  const current = result?.key === key ? result : undefined;

  const rows = current?.table?.attribute_rows ?? [];
  const differing = rows.filter((row) => new Set(row.values.map((value) => (value || "").trim().toLowerCase())).size > 1);

  return (
    <div className="space-y-8 py-4">
      <PageHeader title="Compare products" text={`Choose 2 to ${MOST} products of the same kind to see them side by side.`} />
      {notice && <Alert tone="info">{notice}</Alert>}

      {!!chosen?.length && (
        <section aria-labelledby="your-choice" className="space-y-3">
          <div className="flex flex-wrap items-center justify-between gap-x-4">
            <h2 id="your-choice" className="text-xl font-bold">Your choice ({count} of {MOST})</h2>
            <Button variant="ghost" size="sm" onClick={() => { setNotice(""); setChosen([]); }}>Clear all</Button>
          </div>
          <ul className="grid gap-3 sm:grid-cols-2 xl:grid-cols-4">
            {chosen.map((product) => (
              <li key={product.id} className="flex items-center gap-3 rounded-lg border border-border bg-surface p-3">
                <Picture product={product} className="size-14" />
                <Link href={`/products/${product.slug}`} className="flex min-h-11 min-w-0 flex-1 items-center break-words text-sm font-semibold hover:text-primary">{product.name}</Link>
                <button type="button" aria-label={`Remove ${product.name}`} className={buttonVariants({ variant: "ghost", size: "icon" })} onClick={() => toggle(product)}>
                  <icons.close size={20} aria-hidden="true" />
                </button>
              </li>
            ))}
          </ul>
          {count === 1 && <p className="text-muted-foreground">Add one more product below to see the comparison.</p>}
        </section>
      )}

      {count >= 2 && (!current
        ? <Loading label="Comparing…"><div className="h-64 animate-pulse rounded-lg bg-muted" /></Loading>
        : current.error ? <Alert>{current.error}</Alert>
          : current.table && (
            <div className="space-y-3">
              {!!differing.length && differing.length < rows.length && (
                <Checkbox className="w-fit text-base" checked={onlyDifferent} onChange={(event) => setOnlyDifferent(event.target.checked)}>
                  Show only the differences ({differing.length} of {rows.length})
                </Checkbox>
              )}
              <Table label="Comparison" className="min-w-[40rem] [&_td]:align-top">
                <thead>
                  <tr>
                    <th scope="col" className="w-32 sm:w-48">Feature</th>
                    {current.table.products.map((product) => (
                      <th key={product.id} scope="col">
                        {picture(product.id)}
                        <Link href={`/products/${product.slug}`} className="inline-flex min-h-11 items-center text-primary hover:underline">{product.name}</Link>
                        <p className="font-normal text-muted-foreground">{formatPrice(priceWithGst(product.min_price_inr, product.gst_rate))}{gstSuffix(product.gst_rate)}</p>
                      </th>
                    ))}
                  </tr>
                </thead>
                <tbody>
                  {(onlyDifferent && differing.length ? differing : rows).map((row) => (
                    <tr key={row.code}>
                      <th scope="row">
                        {row.group_name && <span className="block font-normal text-muted-foreground">{row.group_name}</span>}
                        {row.name}{row.unit ? ` (${row.unit})` : ""}
                      </th>
                      {row.values.map((value, index) => <td key={index}>{value || "—"}</td>)}
                    </tr>
                  ))}
                </tbody>
              </Table>
            </div>
          ))}

      {failed ? <ErrorState title="The product list could not be loaded" onRetry={() => setAttempt(attempt + 1)} /> : (
        <section aria-labelledby="choose-products" className="space-y-4">
          <h2 id="choose-products" className="text-xl font-bold">{kind ? `Add a product: ${statusLabel(kind)}` : "Choose a product"}</h2>
          {!shown ? <Loading><SkeletonCards count={4} /></Loading>
            : !shown.products.length ? <EmptyState icon={icons.compare} title="There are no products to compare yet" />
              : (
                <ul className="grid gap-3 sm:grid-cols-2 lg:grid-cols-3">
                  {shown.products.map((product) => {
                    const selected = !!chosen?.some((item) => item.id === product.id);
                    return (
                      <li key={product.id} className="flex items-center gap-4 rounded-lg border border-border bg-surface p-3">
                        <Picture product={product} className="size-20" />
                        <div className="min-w-0 flex-1">
                          <p className="break-words font-semibold">{product.name}</p>
                          <p className="text-sm text-muted-foreground">{statusLabel(product.product_type)}</p>
                          <Button
                            variant={selected ? "default" : "outline"} size="sm" className="mt-2"
                            aria-pressed={selected} disabled={!selected && count >= MOST} onClick={() => toggle(product)}
                          >
                            {selected ? <icons.done size={16} aria-hidden="true" /> : <icons.plus size={16} aria-hidden="true" />}
                            {selected ? "Chosen" : "Compare"}<span className="sr-only"> {product.name}</span>
                          </Button>
                        </div>
                      </li>
                    );
                  })}
                </ul>
              )}
          {shown?.more && <Button variant="outline" loading={loadingMore} onClick={() => void showMore()}>Show more products</Button>}
        </section>
      )}
    </div>
  );
}
