import { Badge } from "@/components/ui/badge";
import { icons } from "@/components/ui/icons";

export function CompatibilityStatus({ status, isVerified, source }: {
  status: "compatible" | "potential_compatible" | "incompatible" | "unknown";
  isVerified?: boolean;
  source?: string;
}) {
  if (status === "compatible" && isVerified) {
    return (
      <Badge tone="success" title={source ? `Verified: ${source}` : "Manufacturer / lab verified compatibility"}>
        <icons.done size={16} aria-hidden="true" />
        Verified Compatible
      </Badge>
    );
  }
  if (status === "potential_compatible") {
    return (
      <Badge tone="warning">
        <icons.unverified size={16} aria-hidden="true" />
        Rule-Based Candidate (Unverified)
      </Badge>
    );
  }
  if (status === "incompatible") {
    return (
      <Badge tone="danger">
        <icons.warning size={16} aria-hidden="true" />
        Not Compatible
      </Badge>
    );
  }
  return (
    <Badge>
      <icons.unknown size={16} aria-hidden="true" />
      Compatibility Unknown
    </Badge>
  );
}
