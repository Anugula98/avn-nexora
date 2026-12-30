import { render, screen } from "@testing-library/react";
import { expect, it } from "vitest";
import { SocialLinks } from "@/components/contact/SocialLinks";

const items = [
  { label: "Instagram", kind: "instagram", href: "https://www.instagram.com/demo", places: ["footer", "support"] },
  { label: "YouTube", kind: "youtube", href: "https://www.youtube.com/@demo", places: ["about"] },
  { label: "Forum", kind: "", href: "https://example.com/forum" }, // from an older API
];

it.each([
  ["footer", ["Follow us on Instagram", "Forum"]],
  ["about", ["Subscribe on YouTube", "Forum"]],
  ["support", ["Follow us on Instagram"]],
] as const)("shows in %s only the links chosen for it", (place, names) => {
  render(<SocialLinks items={items} place={place} />);
  expect(screen.getAllByRole("link").map((link) => link.getAttribute("aria-label"))).toEqual(names);
});

it("shows no empty list", () => {
  const { container } = render(<SocialLinks items={[items[1]]} place="support" />);
  expect(container).toBeEmptyDOMElement();
});
