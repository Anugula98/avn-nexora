import type { Metadata } from "next";
import { AuthFrame } from "@/components/account/AuthFrame";
import { ResetPasswordForm } from "@/components/account/ResetPasswordForm";

export const metadata: Metadata = {
  title: "Choose a New Password | AVN Nexora",
  referrer: "no-referrer", // the address of this page holds the code from the email
};

export default async function ResetPasswordPage({ searchParams }: { searchParams: Promise<Record<string, string | string[] | undefined>> }) {
  const params = await searchParams;
  const one = (name: string) => [params[name]].flat()[0] ?? "";
  return <AuthFrame><ResetPasswordForm uid={one("uid")} token={one("token")} /></AuthFrame>;
}
