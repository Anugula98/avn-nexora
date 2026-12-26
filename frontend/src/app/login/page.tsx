import type { Metadata } from "next";
import { AuthFrame } from "@/components/account/AuthFrame";
import { SignInForm } from "@/components/account/SignInForm";
import { safeNext } from "@/lib/safeNext";

export const metadata: Metadata = { title: "Sign In | AVN Nexora" };

export default async function LoginPage({ searchParams }: { searchParams: Promise<{ next?: string | string[] }> }) {
  const next = [(await searchParams).next].flat()[0];
  return <AuthFrame><SignInForm next={safeNext(next)} /></AuthFrame>;
}
