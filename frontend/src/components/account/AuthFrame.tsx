import type { ReactNode } from "react";
import { icons } from "@/components/ui/icons";

/** Each of these has its own page in the account. */
const reasons = [
  "Follow your orders and download invoices",
  "See quotations for custom prints and pay online",
  "Find the 3D models you uploaded",
  "Save your addresses for faster checkout",
];

/** The sign-in, register and password pages: why on the left, the form on the right. On a phone the form is first. */
export function AuthFrame({ picture = "printer", children }: { picture?: "printer" | "spools"; children: ReactNode }) {
  return (
    <div className="pg pg-plain pg-auth">
      <section className="pg-box pg-auth-why" aria-labelledby="account-reasons">
        {/* eslint-disable-next-line @next/next/no-img-element -- a picture of our own, already in WebP */}
        <img
          src={picture === "printer" ? "/storefront/pages/hero0.webp" : "/storefront/pages/family.webp"} alt=""
          data-whole={picture === "spools" ? "" : undefined} style={{ objectPosition: picture === "printer" ? "91% 50%" : undefined }}
        />
        <div>
          <h2 id="account-reasons">What you get with an account</h2>
          <ul>{reasons.map((text) => <li key={text}><icons.check size={20} aria-hidden="true" />{text}</li>)}</ul>
        </div>
      </section>
      <section className="pg-box pg-auth-form pg-form">{children}</section>
    </div>
  );
}

export function AuthTitle({ title, text }: { title: string; text?: ReactNode }) {
  return <div><h1>{title}</h1>{text && <p className="mt-2 text-muted-foreground">{text}</p>}</div>;
}
