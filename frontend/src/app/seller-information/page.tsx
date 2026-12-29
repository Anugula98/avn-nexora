import type { Metadata } from "next";
import Link from "next/link";
import { buttonVariants } from "@/components/ui/button";
import { icons } from "@/components/ui/icons";
import { PageHeader } from "@/components/ui/page-header";
import { EmptyState } from "@/components/ui/states";
import { getSellerInformation } from "@/services/seller";

export const dynamic = "force-dynamic";

export const metadata: Metadata = {
  title: "Seller Information | AVN Nexora",
  description: "Who sells on this shop, and how to reach us.",
  alternates: { canonical: "/seller-information" },
};

export default async function SellerInformationPage() {
  const seller = await getSellerInformation();
  if (!seller) {
    return (
      <div className="mx-auto max-w-3xl space-y-6 py-4">
        <PageHeader title="Seller Information" />
        <EmptyState icon={icons.info} title="The seller details are currently unavailable" text="Please try again in a moment.">
          <Link href="/support" className={buttonVariants({ size: "default" })}>Go to Support</Link>
        </EmptyState>
      </div>
    );
  }

  const rows: { name: string; value: string; href?: string }[] = [
    { name: "Company", value: seller.company_name },
    { name: "Legal name", value: seller.legal_name },
    { name: "Address", value: seller.address },
    { name: "State", value: seller.state },
    { name: "Email", value: seller.email, href: `mailto:${seller.email}` },
    { name: "Phone", value: seller.phone, href: `tel:${seller.phone.replace(/[^\d+]/g, "")}` },
    { name: "Support hours", value: seller.support_hours },
    { name: "GST", value: seller.gst_registered ? `Registered, GSTIN ${seller.gstin}` : "Not registered for GST" },
    { name: "Complaints contact", value: seller.complaints_name },
    { name: "Email for complaints", value: seller.complaints_email, href: `mailto:${seller.complaints_email}` },
  ].filter((row) => row.value);

  return (
    <div className="mx-auto max-w-3xl space-y-6 py-4">
      <PageHeader title="Seller Information" />
      <dl className="grid gap-x-8 gap-y-5 sm:grid-cols-[12rem_1fr]">
        {rows.map(({ name, value, href }) => (
          <div key={name} className="min-w-0 sm:contents">
            <dt className="text-sm text-muted-foreground">{name}</dt>
            <dd className="break-words font-semibold">{href ? <a className="underline" href={href}>{value}</a> : value}</dd>
          </div>
        ))}
      </dl>
    </div>
  );
}
