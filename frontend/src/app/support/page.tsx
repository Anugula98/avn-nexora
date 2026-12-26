import type { Metadata } from "next";
import { SupportCenter } from "@/components/support/SupportCenter";
import { getContact } from "@/services/about";
import { getHelpAnswers } from "@/services/help";

export const metadata: Metadata = {
  title: "Support | AVN Nexora",
  description: "Find an answer about orders, payments, custom printing, filament and returns, or write to our team.",
};
export const revalidate = 30;

export default async function SupportPage() {
  const [answers, contact] = await Promise.all([getHelpAnswers(), getContact()]);
  return <SupportCenter answers={answers} contact={contact} />;
}
