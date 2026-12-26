import { afterEach, describe, expect, it, vi } from "vitest";
import { showFocused } from "@/lib/showFocused";

/** A 300px wide row holding one 200px card that starts at `left`, with a link in it. */
function setUp(left: number, focusVisible = true) {
  document.body.innerHTML = '<div id="row" style="overflow-x:auto"><article class="product-card"><a href="/x">x</a></article></div>';
  const row = document.getElementById("row")!;
  const card = row.querySelector<HTMLElement>(".product-card")!;
  const link = row.querySelector("a")!;
  Object.defineProperties(row, { scrollWidth: { value: 900 }, clientWidth: { value: 300 } });
  Object.defineProperty(card, "offsetWidth", { value: 200 });
  row.getBoundingClientRect = () => ({ left: 0, right: 300, width: 300 }) as DOMRect;
  card.getBoundingClientRect = () => ({ left, right: left + 200, width: 200 }) as DOMRect;
  vi.spyOn(link, "matches").mockReturnValue(focusVisible);
  showFocused({ target: link } as unknown as FocusEvent);
  return row.scrollLeft;
}

afterEach(() => { document.body.innerHTML = ""; });

describe("Tab in a row that scrolls sideways", () => {
  it("centres a card that is partly outside the row", () => expect(setUp(250)).toBe(200));
  it("leaves a card alone that shows completely", () => expect(setUp(50)).toBe(0));
  it("does nothing for a mouse click", () => expect(setUp(250, false)).toBe(0));
});
