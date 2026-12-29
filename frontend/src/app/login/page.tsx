import type { Metadata } from "next";
import { AuthFrame } from "@/components/account/AuthFrame";
import { GuestOnly } from "@/components/account/GuestOnly";
import { SignInForm } from "@/components/account/SignInForm";
import { safeNext } from "@/lib/safeNext";

export const metadata: Metadata = { title: "Sign In | AVN Nexora", description: "Sign in to see your orders, quotations, invoices and saved addresses." };

export default async function LoginPage({ searchParams }: { searchParams: Promise<{ next?: string | string[] }> }) {
  const next = safeNext([(await searchParams).next].flat()[0]);
  return <AuthFrame><GuestOnly next={next}><SignInForm next={next} /></GuestOnly></AuthFrame>;
}
