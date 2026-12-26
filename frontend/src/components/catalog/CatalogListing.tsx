import Link from "next/link";
import { Alert } from "@/components/ui/alert";
import { Breadcrumb } from "@/components/ui/breadcrumb";
import { buttonVariants } from "@/components/ui/button";
import { Checkbox } from "@/components/ui/checkbox";
import { icons } from "@/components/ui/icons";
import { Pagination } from "@/components/ui/pagination";
import { EmptyState, ErrorState } from "@/components/ui/states";
import { formatPrice, hasGst } from "@/lib/price";
import { fetchBrands, fetchCategories, fetchProductFacets, fetchProducts, type Category, type ProductFacets } from "@/services/catalog";
import { Choose, FromTo, Keyword, type Choice } from "./CatalogFields";
import { CatalogFilters, CatalogSort } from "./CatalogFilters";
import { ProductCard } from "./ProductCard";

export type CatalogParams = Record<string, string | string[] | undefined>;

interface Range { code: string; label: string; min?: number; max?: number }

/** Attribute filters for a catalogue whose attributes are not set up as filters yet. */
const FALLBACK_FILTERS: Record<string, [code: string, label: string][]> = {
  filament: [["diameter", "Diameter (mm)"], ["spool_weight", "Spool weight"], ["finish", "Finish"]],
  printer: [
    ["technology", "Printing technology"], ["build_volume", "Build volume"], ["nozzle_size", "Nozzle size (mm)"],
    ["supported_materials", "Supported materials"], ["enclosure", "Enclosure"],
  ],
};
const SORT_OPTIONS: Choice[] = [
  { value: "", label: "Recommended" }, { value: "newest", label: "Newest" }, { value: "name", label: "Name" },
  { value: "price_asc", label: "Price: low to high" }, { value: "price_desc", label: "Price: high to low" },
];

function normalize(params: CatalogParams): Record<string, string> {
  const safe: Record<string, string> = {};
  for (const [key, value] of Object.entries(params)) {
    if (!/^[a-z][a-z0-9_]{0,63}$/.test(key)) continue;
    if (typeof value === "string" && value.trim()) safe[key] = value.trim().slice(0, 100);
  }
  if (safe.page && !/^[1-9]\d{0,5}$/.test(safe.page)) delete safe.page;
  return safe;
}

/** The dropdowns and from-to boxes that fit this category and product type. */
function describeFilters(facets: ProductFacets, type: string) {
  const texts = (key: string): string[] => {
    const values = facets[key];
    return Array.isArray(values) ? values.filter((value) => typeof value === "string") : [];
  };
  const attributes = facets.attribute_filters ?? [];
  const numeric = attributes.filter((item) => item.data_type === "integer" || item.data_type === "decimal");
  const named = (item: { name: string; unit: string }) => item.unit ? `${item.name} (${item.unit})` : item.name;
  return {
    material: texts("material"),
    colour: texts("colour"),
    // A range with one value gives nothing to choose.
    ranges: numeric.filter((item) => item.min === undefined || item.min !== item.max)
      .map((item): Range => ({ code: item.code, label: named(item), min: item.min, max: item.max })),
    choices: attributes.length
      ? attributes.filter((item) => !numeric.includes(item)).map((item) => ({ code: item.code, label: named(item), values: item.options ?? [] }))
      : (FALLBACK_FILTERS[type] ?? []).map(([code, label]) => ({ code, label, values: texts(code) })),
  };
}

export async function CatalogListing({
  route, params, category,
}: {
  route: string;
  params: CatalogParams;
  category?: Category;
}) {
  const filters = normalize(params);
  if (category) delete filters.category;
  const type = filters.product_type || (category?.slug === "filaments" ? "filament" : "");
  const [products, brands, categories, facets] = await Promise.all([
    fetchProducts({ ...filters, category: category?.slug || filters.category }).catch(() => null),
    fetchBrands().catch(() => []),
    fetchCategories().catch(() => []),
    fetchProductFacets(type, category?.slug || filters.category).catch(() => ({} as ProductFacets)),
  ]);
  const types = facets.product_types ?? [];
  const bySlug = (items: { slug: string; name: string }[]): Choice[] => items.map(({ slug, name }) => ({ value: slug, label: name }));
  const { material, colour, ranges, choices } = describeFilters(facets, type);

  const title = category?.name
    || (route === "/search" ? "Search" : types.find((item) => item.value === type)?.label || "Shop");
  const page = Number(filters.page || 1);
  const isList = filters.view === "list";
  const gst = products?.results.some((product) => product.variants.some((variant) => hasGst(variant.gst_rate)));

  function href(update: Record<string, string | undefined>) {
    const next = new URLSearchParams({ ...filters });
    for (const [key, value] of Object.entries(update)) {
      if (value === undefined || value === "") next.delete(key);
      else next.set(key, value);
    }
    const query = next.toString();
    return query ? `${route}?${query}` : route;
  }

  // Every filter that is on, in words.
  const nameIn = (items: Choice[], value: string) => items.find((item) => item.value === value)?.label ?? value;
  const words: Record<string, (value: string) => string> = {
    q: (value) => `“${value}”`,
    category: (value) => nameIn(bySlug(categories), value),
    brand: (value) => nameIn(bySlug(brands), value),
    product_type: (value) => nameIn(types, value),
    material: (value) => value,
    colour: (value) => value,
    min_price: (value) => `From ${formatPrice(value)}`,
    max_price: (value) => `Up to ${formatPrice(value)}`,
    in_stock: () => "In stock",
    ...Object.fromEntries(choices.map(({ code, label }) => [code, (value: string) => `${label}: ${value}`])),
    ...Object.fromEntries(ranges.flatMap(({ code, label }) => [
      [`min_${code}`, (value: string) => `${label} from ${value}`],
      [`max_${code}`, (value: string) => `${label} up to ${value}`],
    ])),
  };
  const active = Object.keys(filters).filter((key) => key in words).map((key) => ({ key, text: words[key](filters[key]) }));
  const cleared = href(Object.fromEntries([...active.map(({ key }) => [key, undefined]), ["page", undefined]]));

  // The words "for fast printers" in a filament's text are found too, so say what is not sold here.
  const wantsPrinter = /\bprinters?\b/i.test(filters.q ?? "") && types.length > 0 && !types.some((item) => item.value === "printer");

  const pages = products?.next ? Math.ceil(products.count / products.results.length) : page;

  return (
    <div className="space-y-6">
      <header>
        <Breadcrumb items={[
          { label: "Home", href: "/" }, ...(route === "/shop" ? [] : [{ label: "Shop", href: "/shop" }]), { label: title },
        ]} />
        <h1 className="mt-2 text-3xl font-bold tracking-tight md:text-4xl">{title}</h1>
        {category?.description && <p className="mt-2 max-w-prose text-muted-foreground">{category.description}</p>}
        {filters.q && <p className="mt-2 text-muted-foreground">Results for “{filters.q}”</p>}
      </header>
      <div className="grid items-start gap-x-6 gap-y-4 lg:grid-cols-[16rem_minmax(0,1fr)]">
        <CatalogFilters route={route} active={active.length}>
          {/* The key gives fresh fields when a filter is removed from the list above the products. */}
          <div key={JSON.stringify(filters)} className="grid gap-4">
            {isList && <input type="hidden" name="view" value="list" />}
            {filters.sort && <input type="hidden" name="sort" value={filters.sort} />}
            <Keyword value={filters.q} />
            {!category && <Choose name="category" label="Category" any="All categories" options={bySlug(categories)} value={filters.category} />}
            <Choose name="material" label="Material" options={material} value={filters.material} />
            <Choose name="colour" label="Colour" options={colour} value={filters.colour} />
            <FromTo
              label={gst ? "Price before GST (₹)" : "Price (₹)"} from={{ name: "min_price", value: filters.min_price }}
              to={{ name: "max_price", value: filters.max_price }}
            />
            <Choose name="brand" label="Brand" any="All brands" options={bySlug(brands)} value={filters.brand} />
            <Checkbox name="in_stock" value="true" defaultChecked={filters.in_stock === "true"}>In stock only</Checkbox>
            <Choose name="product_type" label="Product type" any="All types" options={types} value={filters.product_type} />
            {choices.map(({ code, label, values }) => (
              <Choose key={code} name={code} label={label} options={values} value={filters[code]} />
            ))}
            {ranges.map(({ code, label, min, max }) => (
              <FromTo
                key={code} label={label} from={{ name: `min_${code}`, value: filters[`min_${code}`], hint: min }}
                to={{ name: `max_${code}`, value: filters[`max_${code}`], hint: max }}
              />
            ))}
          </div>
        </CatalogFilters>

        <section aria-labelledby="product-results-heading" className="min-w-0 space-y-5">
          {/* Product cards use h3, so the results need an h2 beneath the page h1 (heading order). */}
          <h2 id="product-results-heading" className="sr-only">Product results</h2>
          <div className="!mt-0 flex flex-wrap items-center justify-between gap-3">
            <p className="text-sm text-muted-foreground">
              {products && `${products.count} ${products.count === 1 ? "product" : "products"}`}
            </p>
            <div className="flex items-center gap-2">
              <CatalogSort
                value={filters.sort ?? ""}
                options={SORT_OPTIONS.map((option) => ({ ...option, href: href({ sort: option.value, page: undefined }) }))}
              />
              {([["Grid view", !isList, icons.grid, undefined], ["List view", isList, icons.list, "list"]] as const).map(([label, on, Icon, view]) => (
                <Link
                  key={label} href={href({ view })} aria-label={label} aria-current={on ? "true" : undefined}
                  className={buttonVariants({ variant: on ? "outline" : "ghost", size: "icon" })}
                >
                  <Icon size={20} aria-hidden="true" />
                </Link>
              ))}
            </div>
          </div>
          {!!active.length && (
            <ul aria-label="Active filters" className="flex flex-wrap items-center gap-2">
              {active.map(({ key, text }) => (
                <li key={key}>
                  <Link
                    href={href({ [key]: undefined, page: undefined })} aria-label={`${text}, remove filter`}
                    className="inline-flex min-h-11 items-center gap-2 rounded-md border border-input bg-surface px-3 text-sm hover:bg-muted"
                  >
                    {text} <icons.close size={16} aria-hidden="true" />
                  </Link>
                </li>
              ))}
              <li><Link href={cleared} className="inline-flex min-h-11 items-center px-2 text-sm font-semibold text-primary underline">Clear all</Link></li>
            </ul>
          )}
          {wantsPrinter && (
            <Alert tone="info">
              We do not sell 3D printers. Need something printed?{" "}
              <Link href="/custom-print" className="font-semibold underline">Send us your model</Link> and we will print it for you.
            </Alert>
          )}
          {!products ? (
            <ErrorState title="The shop is not available right now">
              <Link href={href({})} className={buttonVariants()}>Try again</Link>
            </ErrorState>
          ) : !products.results.length ? (
            <EmptyState icon={icons.search} title="No matching products" text="Try fewer filters or another word.">
              {!!active.length && <Link href={cleared} className={buttonVariants()}>Clear all filters</Link>}
              <Link href="/shop" className={buttonVariants({ variant: "outline" })}>See all products</Link>
            </EmptyState>
          ) : (
            <div className={isList ? "grid gap-4" : "grid grid-cols-2 gap-x-3 gap-y-8 sm:gap-x-4 lg:grid-cols-3 xl:grid-cols-4"}>
              {products.results.map((product) => <ProductCard key={product.id} product={product} list={isList} compact={!isList} />)}
            </div>
          )}
          <Pagination page={page} pages={pages} href={(target) => href({ page: target > 1 ? String(target) : undefined })} />
        </section>
      </div>
    </div>
  );
}
