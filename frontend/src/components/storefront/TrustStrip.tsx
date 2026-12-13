import { Headset, LockKeyhole, ShieldCheck, Truck } from "lucide-react";
import { siteDetails } from "@/lib/site";

const rupees = new Intl.NumberFormat("en-IN", {
  style: "currency", currency: "INR", maximumFractionDigits: 0,
});

export function TrustStrip() {
  const { freeShippingThreshold } = siteDetails();
  const items = [
    freeShippingThreshold
      ? { icon: Truck, title: "Free shipping", text: `On orders above ${rupees.format(freeShippingThreshold)}` }
      : { icon: Truck, title: "Delivery across India", text: "Shipping cost shown before you pay" },
    { icon: ShieldCheck, title: "Warranty", text: "Cover is listed on each product page" },
    { icon: LockKeyhole, title: "Secure payments", text: "Processed by Razorpay" },
    { icon: Headset, title: "Support", text: "Raise a ticket and follow the reply" },
  ];
  return (
    <section aria-label="Why shop with us">
      <ul className="store-trust">
        {items.map(({ icon: Icon, title, text }) => (
          <li key={title}>
            <Icon size={22} aria-hidden="true" />
            <div><strong>{title}</strong><span>{text}</span></div>
          </li>
        ))}
      </ul>
    </section>
  );
}
