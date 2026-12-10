import Link from "next/link";
import { ArrowRight, LayoutGrid, List, X } from "lucide-react";
import { ProductCard } from "./ProductCard";
import { CatalogFilters } from "./CatalogFilters";
import { fetchBrands, fetchCategories, fetchProductFacets, fetchProducts, type Category, type ProductFacets } from "@/services/catalog";

export type CatalogParams = Record<string, string | string[] | undefined>;

const sharedFilters = [
  ["q", "Keyword or SKU"], ["category", "Category"], ["brand", "Brand"], ["product_type", "Product type"],
  ["min_price", "Minimum price"], ["max_price", "Maximum price"], ["in_stock", "In stock"],
];
const materialFilters = [["material", "Material"], ["colour", "Colour"]];
const filamentFilters = [["diameter", "Diameter (mm)"], ["spool_weight", "Spool weight"], ["finish", "Finish"]];
const printerFilters = [
  ["technology", "Printing technology"], ["build_volume", "Build volume"],
  ["nozzle_size", "Nozzle size (mm)"], ["supported_materials", "Supported materials"], ["enclosure", "Enclosure"],
];
const acceptedFilters = [...sharedFilters, ...materialFilters, ...filamentFilters, ...printerFilters];
const fieldClass = "min-h-10 w-full min-w-0 rounded-md border border-border bg-surface px-3 text-sm text-foreground";

function normalize(params: CatalogParams): Record<string, string> {
  const safe: Record<string, string> = {};
  for (const [key, value] of Object.entries(params)) {
    if (!/^[a-z][a-z0-9_]{0,63}$/.test(key)) continue;
    if (typeof value === "string" && value.trim()) safe[key] = value.trim().slice(0, 100);
  }
  if (safe.page && !/^[1-9]\d{0,5}$/.test(safe.page)) delete safe.page;
  return safe;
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
  const productTypes: [string, string][] = Array.isArray(facets.product_types)
    ? facets.product_types.map((item) => [item.value, item.label])
    : [];
  const isSearch = route === "/search";
  const title = category?.name || (isSearch ? "Search Catalog" : productTypes.find(([key]) => key === type)?.[1] || "Shop");
  const currentPage = Number(filters.page || 1);
  const isList = filters.view === "list";

  function href(update: Record<string, string | undefined>) {
    const next = new URLSearchParams({ ...filters });
    for (const [key, value] of Object.entries(update)) {
      if (value === undefined || value === "") next.delete(key);
      else next.set(key, value);
    }
    const query = next.toString();
    return query ? `${route}?${query}` : route;
  }

  return (
    <div className="space-y-6">
      <nav aria-label="Breadcrumb" className="flex flex-wrap gap-2 text-sm text-muted-foreground">
        <Link href="/">Home</Link><span aria-hidden="true">/</span>
        {route !== "/shop" && <><Link href="/shop">Shop</Link><span aria-hidden="true">/</span></>}
        <span aria-current="page">{title}</span>
      </nav>
      <header className="rounded-md border border-border bg-surface p-6 md:p-9">
        <h1 className="text-4xl font-bold tracking-tight md:text-5xl">{title}</h1>
        {category?.description && <p className="mt-3 max-w-prose text-muted-foreground">{category.description}</p>}
        {filters.q && <p className="mt-3 text-muted-foreground">Results for “{filters.q}”</p>}
      </header>
      <div className="grid items-start gap-6 lg:grid-cols-[16rem_minmax(0,1fr)]">
        <CatalogFilters>
          <form action={route} className="grid gap-3 border-t border-border p-4">
            {isList && <input type="hidden" name="view" value="list" />}
            <label className="grid gap-1 text-sm font-medium">
              Keyword or SKU <input name="q" className={fieldClass} defaultValue={filters.q} maxLength={100} />
            </label>
            <label className="grid gap-1 text-sm font-medium">
              Product type
              <select name="product_type" defaultValue={filters.product_type || ""} className={fieldClass}>
                <option value="">All types</option>
                {productTypes.map(([key, label]) => <option key={key} value={key}>{label}</option>)}
              </select>
            </label>
            {!category && !!categories.length && (
              <label className="grid gap-1 text-sm font-medium">
                Category
                <select name="category" defaultValue={filters.category || ""} className={fieldClass}>
                  <option value="">All categories</option>
                  {categories.map((item) => <option key={item.slug} value={item.slug}>{item.name}</option>)}
                </select>
              </label>
            )}
            {!!brands.length && (
              <label className="grid gap-1 text-sm font-medium">
                Brand
                <select name="brand" defaultValue={filters.brand || ""} className={fieldClass}>
                  <option value="">All brands</option>
                  {brands.map((item) => <option key={item.slug} value={item.slug}>{item.name}</option>)}
                </select>
              </label>
            )}
            {(() => {
              const richFilters = Array.isArray(facets.attribute_filters) ? facets.attribute_filters : [];
              if (richFilters.length > 0) {
                return (
                  <>
                    {materialFilters.map(([key, label]) => {
                      const rawOptions = facets[key];
                      const options = Array.isArray(rawOptions) && rawOptions.every((v) => typeof v === "string")
                        ? rawOptions
                        : [];
                      return (
                        <label key={key} className="grid gap-1 text-sm font-medium">
                          {label}
                          {options.length ? (
                            <select name={key} className={fieldClass} defaultValue={filters[key] || ""}>
                              <option value="">Any</option>
                              {Array.from(new Set([...(filters[key] ? [filters[key]] : []), ...options])).map((option) => (
                                <option key={option} value={option}>{option}</option>
                              ))}
                            </select>
                          ) : <input name={key} className={fieldClass} defaultValue={filters[key]} maxLength={100} />}
                        </label>
                      );
                    })}
                    {richFilters.map((facet) => {
                      const label = facet.unit ? `${facet.name} (${facet.unit})` : facet.name;
                      const isNumeric = facet.data_type === "integer" || facet.data_type === "decimal";
                      if (isNumeric) {
                        return (
                          <div key={facet.code} className="space-y-1">
                            <p className="text-sm font-medium">{label}</p>
                            <div className="grid grid-cols-2 gap-2">
                              <input
                                type="number"
                                step="any"
                                name={`min_${facet.code}`}
                                placeholder={facet.min !== undefined ? `Min ${facet.min}` : "Min"}
                                className={fieldClass}
                                defaultValue={filters[`min_${facet.code}`]}
                              />
                              <input
                                type="number"
                                step="any"
                                name={`max_${facet.code}`}
                                placeholder={facet.max !== undefined ? `Max ${facet.max}` : "Max"}
                                className={fieldClass}
                                defaultValue={filters[`max_${facet.code}`]}
                              />
                            </div>
                          </div>
                        );
                      }
                      const options = Array.isArray(facet.options) ? facet.options : [];
                      return (
                        <label key={facet.code} className="grid gap-1 text-sm font-medium">
                          {label}
                          {options.length ? (
                            <select name={facet.code} className={fieldClass} defaultValue={filters[facet.code] || ""}>
                              <option value="">Any</option>
                              {Array.from(new Set([...(filters[facet.code] ? [filters[facet.code]] : []), ...options])).map((option) => (
                                <option key={option} value={option}>{option}</option>
                              ))}
                            </select>
                          ) : <input name={facet.code} className={fieldClass} defaultValue={filters[facet.code]} maxLength={100} />}
                        </label>
                      );
                    })}
                  </>
                );
              }
              const fallbackFilters = [
                ...(!type || ["filament", "resin"].includes(type) ? materialFilters : []),
                ...(type === "filament" ? filamentFilters : []),
                ...(type === "printer" ? printerFilters : []),
              ];
              return fallbackFilters.map(([key, label]) => {
                const rawOptions = facets[key];
                const options = Array.isArray(rawOptions) && rawOptions.every((v) => typeof v === "string")
                  ? rawOptions
                  : [];
                return (
                  <label key={key} className="grid gap-1 text-sm font-medium">
                    {label}
                    {options.length ? (
                      <select name={key} className={fieldClass} defaultValue={filters[key] || ""}>
                        <option value="">Any</option>
                        {Array.from(new Set([...(filters[key] ? [filters[key]] : []), ...options])).map((option) => (
                          <option key={option} value={option}>{option}</option>
                        ))}
                      </select>
                    ) : <input name={key} className={fieldClass} defaultValue={filters[key]} maxLength={100} />}
                  </label>
                );
              });
            })()}
            <div className="grid grid-cols-2 gap-2">
              {[["min_price", "Min ₹"], ["max_price", "Max ₹"]].map(([key, label]) => (
                <label key={key} className="grid gap-1 text-sm font-medium">
                  {label}
                  <input type="number" min="0" step="0.01" name={key} className={fieldClass} defaultValue={filters[key]} />
                </label>
              ))}
            </div>
            <label className="flex items-center gap-2 text-sm">
              <input type="checkbox" name="in_stock" value="true" defaultChecked={filters.in_stock === "true"} /> In stock only
            </label>
            <label className="grid gap-1 text-sm font-medium">
              Sort by
              <select name="sort" defaultValue={filters.sort || ""} className={fieldClass}>
                <option value="">Recommended</option><option value="newest">Newest</option>
                <option value="name">Name</option><option value="price_asc">Price low to high</option>
                <option value="price_desc">Price high to low</option>
              </select>
            </label>
            <button type="submit" className="store-button">Apply filters</button>
          </form>
        </CatalogFilters>
        <section aria-labelledby="product-results-heading" className="min-w-0 space-y-4">
          {/* Product cards use h3, so the results need an h2 beneath the page h1 (heading order). */}
          <h2 id="product-results-heading" className="sr-only">Product results</h2>
          <div className="flex flex-wrap items-center justify-between gap-3">
            {products && <p className="text-sm text-muted-foreground">{products.count} {products.count === 1 ? "product" : "products"}</p>}
            <div className="flex gap-1">
              <Link aria-label="Grid view" aria-current={!isList ? "true" : undefined} className={`store-icon ${!isList ? "bg-muted" : ""}`} href={href({ view: undefined })}><LayoutGrid size={18} aria-hidden="true" /></Link>
              <Link aria-label="List view" aria-current={isList ? "true" : undefined} className={`store-icon ${isList ? "bg-muted" : ""}`} href={href({ view: "list" })}><List size={18} aria-hidden="true" /></Link>
            </div>
          </div>
          {acceptedFilters.some(([key]) => filters[key]) && (
            <ul className="flex flex-wrap items-center gap-2">
              {acceptedFilters.filter(([key]) => filters[key]).map(([key, label]) => (
                <li key={key}>
                  <Link aria-label={`${key === "in_stock" ? label : `${label} · ${filters[key]}`}, remove filter`} href={href({ [key]: undefined, page: undefined })} className="inline-flex items-center gap-2 rounded-md border border-border bg-surface px-3 py-1.5 text-sm">
                    {key === "in_stock" ? label : `${label} · ${filters[key]}`} <X size={14} aria-hidden="true" />
                  </Link>
                </li>
              ))}
              <li><Link href={route} className="px-2 text-sm font-semibold text-primary underline">Clear filters</Link></li>
            </ul>
          )}
          {!products ? (
            <p role="status" className="rounded-md border border-border bg-surface p-6">The catalog is temporarily unavailable.</p>
          ) : products.results.length === 0 ? (
            <div className="rounded-md border border-border bg-surface p-8">
              <h2 className="text-xl font-bold">No matching products</h2>
              <Link href={route} className="mt-3 inline-flex items-center gap-2 text-sm font-semibold text-primary">Browse all results <ArrowRight size={16} aria-hidden="true" /></Link>
            </div>
          ) : (
            <div className={`grid gap-4 ${isList ? "grid-cols-1" : "grid-cols-1 min-[460px]:grid-cols-2 xl:grid-cols-3"}`}>
              {products.results.map((product) => <ProductCard key={product.id} product={product} list={isList} />)}
            </div>
          )}
          {(products?.previous || products?.next) && (
            <nav className="flex flex-wrap items-center justify-center gap-4 py-3 text-sm" aria-label="Catalog pagination">
              {products.previous && <Link className="store-button store-button-secondary" href={href({ page: currentPage > 2 ? String(currentPage - 1) : undefined })}>Previous</Link>}
              <span aria-current="page">Page {currentPage}</span>
              {products.next && <Link className="store-button store-button-secondary" href={href({ page: String(currentPage + 1) })}>Next</Link>}
            </nav>
          )}
        </section>
      </div>
    </div>
  );
}
