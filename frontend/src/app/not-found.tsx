import Link from "next/link";
import { buttonVariants } from "@/components/ui/button";
import { icons } from "@/components/ui/icons";
import { EmptyState } from "@/components/ui/states";

export default function NotFound() {
  return (
    <div className="mx-auto max-w-2xl py-8 md:py-16">
      <EmptyState icon={icons.search} heading="h1" title="Page not found" text="This page may have moved or been removed. Search at the top, or start again from here.">
        <Link href="/shop" className={buttonVariants()}>Browse the shop</Link>
        <Link href="/" className={buttonVariants({ variant: "outline" })}>Go to the homepage</Link>
      </EmptyState>
    </div>
  );
}
