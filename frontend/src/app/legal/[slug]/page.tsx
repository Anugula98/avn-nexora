import type { Metadata } from "next";
import { notFound } from "next/navigation";
import { Alert } from "@/components/ui/alert";
import { PageHeader } from "@/components/ui/page-header";
import { RichText } from "@/components/ui/rich-text";
import { apiUrl } from "@/services/api";

interface CmsPagePayload {
  title: string;
  slug: string;
  body: string;
  /** Written in Wagtail: clean HTML from its editor. Empty for a page from Django admin. */
  body_html?: string;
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
    <div className="mx-auto max-w-3xl space-y-6 py-4">
      {page.structured_data && (
        <script
          type="application/ld+json"
          dangerouslySetInnerHTML={{
            __html: JSON.stringify(page.structured_data).replace(/</g, "\\u003c"),
          }}
        />
      )}
      <PageHeader title={page.title} />
      {page.requires_professional_review && (
        <Alert tone="warning">{page.review_disclaimer || "Requires professional legal review before launch."}</Alert>
      )}
      <article>
        {page.body_html
          ? <div className="rich-text" dangerouslySetInnerHTML={{ __html: page.body_html }} />
          : <RichText text={page.body} title={page.title} />}
      </article>
    </div>
  );
}
