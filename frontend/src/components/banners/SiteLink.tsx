import Link from "next/link";
import type { ComponentPropsWithoutRef } from "react";

/** A link that editors typed: a page of the shop, or an https address elsewhere. */
export function SiteLink({ href, ...rest }: ComponentPropsWithoutRef<"a"> & { href: string }) {
  return href.startsWith("/") ? <Link href={href} {...rest} /> : <a href={href} {...rest} />;
}
