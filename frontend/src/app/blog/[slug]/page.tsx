import type { Metadata } from "next";
import Link from "next/link";
import { notFound } from "next/navigation";
import { StorefrontHome } from "@/components/storefront/StorefrontHome";
import { getBlogPost } from "@/services/storefront";

type PageProps = { params: Promise<{ slug: string }> };

export async function generateMetadata({ params }: PageProps): Promise<Metadata> {
  const { slug } = await params;
  const post = await getBlogPost(slug);
  if (!post) return {};
  return {
    title: post.seoTitle || post.title,
    description: post.seoDescription || post.intro,
    alternates: { canonical: `/blog/${slug}` },
  };
}

export default async function ArticlePage({ params }: PageProps) {
  const post = await getBlogPost((await params).slug);
  if (!post) notFound();
  return (
    <article className="mx-auto max-w-4xl space-y-7">
      <Link href="/blog" className="text-sm font-semibold text-primary hover:underline">Back to blog</Link>
      <StorefrontHome home={{ ...post, subtitle: "", description: post.intro, announcement: [], navigation: [], footer: [] }} />
    </article>
  );
}
