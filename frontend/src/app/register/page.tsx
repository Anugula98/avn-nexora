import type { Metadata } from "next";
import { AuthFrame } from "@/components/account/AuthFrame";
import { RegisterForm } from "@/components/account/RegisterForm";
import { safeNext } from "@/lib/safeNext";
import { getPublishedPolicies } from "@/services/storefront";

export const metadata: Metadata = { title: "Create an Account | AVN Nexora", description: "Create an account to follow your orders, save addresses and see your quotations." };

export default async function RegisterPage({ searchParams }: { searchParams: Promise<{ next?: string | string[] }> }) {
  const [params, policies] = await Promise.all([searchParams, getPublishedPolicies()]);
  return <AuthFrame picture="spools"><RegisterForm next={safeNext([params.next].flat()[0])} policies={policies ?? []} /></AuthFrame>;
}
