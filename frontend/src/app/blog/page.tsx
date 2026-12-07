import Link from "next/link";
import type { Metadata } from "next";
import { getBlogIndex } from "@/services/storefront";

export const metadata: Metadata = { title: "3D Printing Blog | AVN Nexora", alternates: { canonical: "/blog" } };

export default async function BlogPage() {
  const blog = await getBlogIndex();
  return (
    <div className="space-y-6">
      <h1 className="text-4xl font-bold tracking-tight">3D printing blog</h1>
      {blog?.items.length ? (
        <ul className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
          {blog.items.map((post) => (
            <li key={post.slug} className="rounded-md border border-border bg-surface p-5">
              <time dateTime={post.published_date} className="text-sm text-muted-foreground">
                {new Intl.DateTimeFormat("en-IN", { dateStyle: "medium", timeZone: "UTC" }).format(new Date(post.published_date))}
              </time>
              <h2 className="my-2 text-xl font-bold"><Link href={`/blog/${post.slug}`} className="hover:text-primary">{post.title}</Link></h2>
              {post.intro && <p className="text-sm text-muted-foreground">{post.intro}</p>}
            </li>
          ))}
        </ul>
      ) : <p className="text-muted-foreground">No published articles are available.</p>}
    </div>
  );
}
