import React from "react";

export function WholesalePriceDisplay({
  unitPrice,
  groupName,
  approved,
}: {
  unitPrice: string;
  groupName: string;
  approved: boolean;
}) {
  if (!approved) {
    return (
      <p className="text-xs text-muted-foreground">
        {groupName} pricing is available for approved B2B business accounts.
      </p>
    );
  }
  return (
    <div className="rounded-md border border-primary/30 bg-primary/5 px-3 py-2 text-xs">
      <span className="font-semibold text-primary">{groupName} Rate:</span>{" "}
      <span className="font-bold text-foreground">₹{unitPrice}</span> / unit
    </div>
  );
}
