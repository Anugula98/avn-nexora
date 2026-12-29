import type { Metadata } from "next";
import { AuthFrame } from "@/components/account/AuthFrame";
import { GuestOnly } from "@/components/account/GuestOnly";
import { RegisterForm } from "@/components/account/RegisterForm";
import { safeNext } from "@/lib/safeNext";
import { getPublishedPolicies } from "@/services/storefront";

export const metadata: Metadata = { title: "Create an Account | AVN Nexora", description: "Create an account to follow your orders, save addresses and see your quotations." };

export default async function RegisterPage({ searchParams }: { searchParams: Promise<{ next?: string | string[] }> }) {
  const [params, policies] = await Promise.all([searchParams, getPublishedPolicies()]);
  const next = safeNext([params.next].flat()[0]);
  return (
    <AuthFrame picture="spools">
      <GuestOnly next={next}><RegisterForm next={next} policies={policies ?? []} /></GuestOnly>
    </AuthFrame>
  );
}
