import Link from "next/link";
import type { Metadata } from "next";
import { buttonVariants } from "@/components/ui/button";
import { icons } from "@/components/ui/icons";
import { PageHeader } from "@/components/ui/page-header";
import { EmptyState } from "@/components/ui/states";
import { formatDate } from "@/lib/date";
import { getBlogIndex } from "@/services/storefront";

export const metadata: Metadata = { title: "3D Printing Blog | AVN Nexora", description: "Tips and news about filament and 3D printing from AVN Nexora in Bengaluru.", alternates: { canonical: "/blog" } };

export default async function BlogPage() {
  const blog = await getBlogIndex();
  return (
    <div className="space-y-8 py-4">
      <PageHeader title="3D printing blog" />
      {blog?.items.length ? (
        <ul className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
          {blog.items.map((post) => (
            <li key={post.slug} className="relative rounded-lg border border-border bg-surface p-5 hover:border-primary">
              <time dateTime={post.published_date} className="text-sm text-muted-foreground">{formatDate(post.published_date)}</time>
              {/* The link covers the whole card. */}
              <h2 className="mt-2 text-xl font-bold">
                <Link href={`/blog/${post.slug}`} className="after:absolute after:inset-0 after:rounded-lg hover:text-primary">{post.title}</Link>
              </h2>
              {post.intro && <p className="mt-2 text-muted-foreground">{post.intro}</p>}
            </li>
          ))}
        </ul>
      ) : (
        <EmptyState icon={icons.quotations} title="No articles yet" text="New articles will appear here.">
          <Link href="/shop" className={buttonVariants()}>Browse the shop</Link>
        </EmptyState>
      )}
    </div>
  );
}
