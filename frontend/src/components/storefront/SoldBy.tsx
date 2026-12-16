import type { PublicSeller } from "@/services/responses";

export function SoldBy({ seller, address = false }: { seller?: PublicSeller; address?: boolean }) {
  // During a deployment the shop can briefly run ahead of an API that does not send the seller.
  if (!seller) return null;
  return (
    <p className="text-sm text-muted-foreground">
      Sold by {seller.trade_name || seller.legal_name}
      {seller.trade_name && seller.trade_name !== seller.legal_name && ` (${seller.legal_name})`}
      {seller.gstin && ` • GSTIN ${seller.gstin}`}
      {address && seller.address && <span className="block">{seller.address}</span>}
    </p>
  );
}
