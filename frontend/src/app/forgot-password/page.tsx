import type { Metadata } from "next";
import { AuthFrame } from "@/components/account/AuthFrame";
import { ForgotPasswordForm } from "@/components/account/ForgotPasswordForm";

export const metadata: Metadata = { title: "Reset Your Password | AVN Nexora", description: "Get a link by email to set a new password." };

export default function ForgotPasswordPage() {
  return <AuthFrame><ForgotPasswordForm /></AuthFrame>;
}
