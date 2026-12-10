import type { Metadata } from "next";
import { notFound } from "next/navigation";
import { apiUrl } from "@/services/api";

interface CmsPagePayload {
  title: string;
  slug: string;
  body: string;
  seo_title: string;
  seo_description: string;
  canonical_url: string;
  requires_professional_review: boolean;
  review_disclaimer: string;
  structured_data?: Record<string, unknown>;
}

const API_BASE =
  process.env.INTERNAL_API_URL?.replace(/\/$/, "") ||
  process.env.NEXT_PUBLIC_API_URL?.replace(/\/$/, "") ||
  "http://localhost/api/v1";

const SITE_URL = process.env.NEXT_PUBLIC_SITE_URL?.replace(/\/$/, "") || "http://localhost";

async function fetchCmsPage(slug: string): Promise<CmsPagePayload | null> {
  try {
    const res = await fetch(apiUrl(API_BASE, `/cms/pages/${encodeURIComponent(slug)}/`), {
      cache: "no-store",
    });
    if (!res.ok) return null;
    return (await res.json()) as CmsPagePayload;
  } catch {
    return null;
  }
}

export async function generateMetadata({
  params,
}: {
  params: Promise<{ slug: string }>;
}): Promise<Metadata> {
  const { slug } = await params;
  const page = await fetchCmsPage(slug);
  if (!page) {
    return { title: "Legal Information | AVN Nexora" };
  }
  const canonical = page.canonical_url
    ? page.canonical_url.startsWith("http")
      ? page.canonical_url
      : `${SITE_URL}${page.canonical_url}`
    : `${SITE_URL}/legal/${slug}`;

  return {
    title: page.seo_title || page.title,
    description: page.seo_description || undefined,
    alternates: { canonical },
  };
}

export default async function LegalPage({
  params,
}: {
  params: Promise<{ slug: string }>;
}) {
  const { slug } = await params;
  const page = await fetchCmsPage(slug);
  if (!page) {
    notFound();
  }

  return (
    <main className="mx-auto max-w-3xl px-4 py-10 space-y-6">
      {page.structured_data && (
        <script
          type="application/ld+json"
          dangerouslySetInnerHTML={{
            __html: JSON.stringify(page.structured_data).replace(/</g, "\\u003c"),
          }}
        />
      )}
      <h1 className="text-3xl font-bold">{page.title}</h1>
      {page.requires_professional_review && (
        <div className="rounded border border-amber-500/40 bg-amber-500/10 p-3 text-xs">
          {page.review_disclaimer || "Requires professional legal review before launch."}
        </div>
      )}
      <article className="prose dark:prose-invert max-w-none whitespace-pre-wrap text-sm leading-relaxed">
        {page.body}
      </article>
    </main>
  );
}
