import type { AboutContactInfo } from "@/services/about";
import { contactRows } from "./contactRows";

/** The shop's contact details, each with its icon and its link. */
export function ContactList({ contact, className }: { contact: AboutContactInfo; className?: string }) {
  const rows = contactRows(contact);
  if (!rows.length) return null;
  return (
    <address className={`contact-list ${className ?? ""}`}>
      {rows.map(({ name, value, icon: Icon, href, outside }) => {
        const inside = <><Icon size={20} aria-hidden="true" /><span>{value}</span></>;
        return href
          ? <a key={name} href={href} {...(outside && { target: "_blank", rel: "noopener noreferrer" })}>{inside}</a>
          : <p key={name}>{inside}</p>;
      })}
    </address>
  );
}
