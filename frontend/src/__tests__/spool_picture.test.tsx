import { render } from "@testing-library/react";
import { expect, it } from "vitest";
import { spoolsIn } from "@/components/catalog/mapProduct";
import { packSize, SpoolPicture } from "@/components/catalog/SpoolPicture";

it("reads the size of a pack from the variant's title", () => {
  expect(spoolsIn("Jet Black / 10 x 1 kg")).toBe(10);
  expect(spoolsIn("Jet Black / 5 x 1 kg")).toBe(5);
  expect(spoolsIn("Jet Black / 1 kg")).toBe(1);
  expect(spoolsIn()).toBe(1);
  expect([1, 3, 5, 8, 10, 25].map(packSize)).toEqual([1, 1, 5, 5, 10, 10]);
});

it("shows the filament in the colour of the variant", () => {
  const { container } = render(<SpoolPicture colour="#c9161c" spools={5} />);
  const picture = container.querySelector<HTMLElement>(".spool-picture")!;
  expect(picture.dataset.spools).toBe("5");
  expect(picture.style.getPropertyValue("--filament")).toBe("#c9161c");
});
