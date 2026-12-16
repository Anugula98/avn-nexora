import { icons } from "@/components/ui/icons";

/** Every page under "Account", for the tiles on that page and the menu beside its lists. */
export const accountPages = [
  { label: "Orders", text: "Track, cancel or return", href: "/orders", icon: icons.orders },
  { label: "Quotations", text: "Custom print prices", href: "/quotes", icon: icons.quotations },
  { label: "Wishlist", text: "Products you saved", href: "/wishlist", icon: icons.wishlist },
  { label: "Invoices", text: "Download your bills", href: "/account/invoices", icon: icons.invoices },
  { label: "Returns", text: "Status and refunds", href: "/account/returns", icon: icons.returns },
  { label: "Uploaded models", text: "Your 3D files", href: "/account/models", icon: icons.model },
  { label: "Personalised designs", text: "Previews and changes", href: "/personalised", icon: icons.personalised },
  { label: "Support", text: "Ask us for help", href: "/support", icon: icons.support },
];
