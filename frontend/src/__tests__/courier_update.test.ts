import { describe, expect, it } from "vitest";
import { courierUpdate } from "@/lib/courierUpdate";

const event = (courier_status: string, description = "") => ({ courier_status, description, location: "Bengaluru" });

describe("courier updates in plain words", () => {
  it("explains the courier's jargon and leaves its description out", () => {
    expect(courierUpdate(event("manifested", "Shipment details manifested")))
      .toEqual({ title: "Parcel registered with the courier", detail: "Bengaluru" });
    expect(courierUpdate(event("return_to_origin_in_transit", "RTO"))).toEqual({ title: "Going back to us", detail: "Bengaluru" });
  });
  it("says that a delivery failed, and why", () => {
    expect(courierUpdate(event("undelivered", "Customer not available")))
      .toEqual({ title: "The courier could not deliver it", detail: "Customer not available" });
  });
  it("shows other updates as words, with the courier's description", () => {
    expect(courierUpdate(event("in_transit", "Left the hub"))).toEqual({ title: "In transit", detail: "Left the hub" });
    expect(courierUpdate(event("Picked up"))).toEqual({ title: "Picked up", detail: "Bengaluru" });
  });
});
