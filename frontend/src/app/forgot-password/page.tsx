import type { Metadata } from "next";
import { AuthFrame } from "@/components/account/AuthFrame";
import { ForgotPasswordForm } from "@/components/account/ForgotPasswordForm";

export const metadata: Metadata = { title: "Reset Your Password | AVN Nexora" };

export default function ForgotPasswordPage() {
  return <AuthFrame><ForgotPasswordForm /></AuthFrame>;
}
