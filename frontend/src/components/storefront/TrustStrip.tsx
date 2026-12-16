import { icons } from "@/components/ui/icons";
import { siteDetails } from "@/lib/site";

const rupees = new Intl.NumberFormat("en-IN", {
  style: "currency", currency: "INR", maximumFractionDigits: 0,
});

export function TrustStrip() {
  const { freeShippingThreshold } = siteDetails();
  const items = [
    freeShippingThreshold
      ? { icon: icons.delivery, title: "Free shipping", text: `On orders above ${rupees.format(freeShippingThreshold)}` }
      : { icon: icons.delivery, title: "Delivery across India", text: "Shipping cost shown before you pay" },
    { icon: icons.warranty, title: "Warranty", text: "Cover is listed on each product page" },
    { icon: icons.securePayment, title: "Secure payments", text: "Processed by Razorpay" },
    { icon: icons.support, title: "Support", text: "Raise a ticket and follow the reply" },
  ];
  return (
    <section aria-label="Why shop with us">
      <ul className="store-trust">
        {items.map(({ icon: Icon, title, text }) => (
          <li key={title}>
            <Icon size={20} aria-hidden="true" />
            <div><strong>{title}</strong><span>{text}</span></div>
          </li>
        ))}
      </ul>
    </section>
  );
}
