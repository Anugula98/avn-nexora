/**
 * Proof that the contract fails on drift. Each line below must be a type error; if a check
 * stopped catching it, the `@ts-expect-error` would be unused and `tsc` would fail.
 * Nothing here runs: the function is never called.
 */
import { apiRequest } from "../api";
import type { Agrees, Expect, ResponseOf, RowOf, Schema } from "./agreement";

export function contractNegativeCases(): void {
  // @ts-expect-error -- a path the backend does not serve
  void apiRequest("/catalog/no-such-endpoint/");
  // @ts-expect-error -- missing the /api/v1-relative leading slash form
  void apiRequest("catalog/products/");
}

// @ts-expect-error -- client expects a field the server never sends
export type MissingField = Expect<Agrees<{ received_at: string }, Schema["GoodsReceipt"]>>;
// @ts-expect-error -- client narrows a nullable server field to non-null
export type NullDrift = Expect<Agrees<{ mrp_inr: string }, Schema["ProductVariant"]>>;
// @ts-expect-error -- client declares a number where the server sends a decimal string
export type DecimalDrift = Expect<Agrees<{ price_inr: number }, Schema["ProductVariant"]>>;
// @ts-expect-error -- client assumes a tracking number the courier may not have issued yet
export type NestedNullDrift = Expect<Agrees<{ shipment: { awb_number: string } | null }, ResponseOf<"/api/v1/orders/{order_number}/tracking/", "post">>>;
// @ts-expect-error -- client expects a list row field the endpoint does not send
export type RowDrift = Expect<Agrees<{ pan: string }, RowOf<"/api/v1/invoices/">>>;
// @ts-expect-error -- an endpoint that publishes no response shape cannot satisfy a client type
export type UntypedEndpoint = Expect<Agrees<{ quantity_on_hand: number }, ResponseOf<"/api/v1/catalog/facets/">>>;
