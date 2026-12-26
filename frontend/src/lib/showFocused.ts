/**
 * Tab reached something in a row that scrolls sideways: bring it into view. The browser itself
 * leaves the row where it is when a corner of the link already shows.
 */
export function showFocused(event: FocusEvent): void {
  const target = event.target;
  if (!(target instanceof HTMLElement) || !target.matches(":focus-visible")) return;
  for (let row = target.parentElement; row && row !== document.body; row = row.parentElement) {
    if (row.scrollWidth <= row.clientWidth + 1 || !/auto|scroll/.test(getComputedStyle(row).overflowX)) continue;
    // A product's whole card, when the row has room for it.
    const card = target.closest<HTMLElement>("li, .product-card");
    const item = card && row.contains(card) && card.offsetWidth <= row.clientWidth ? card : target;
    const frame = row.getBoundingClientRect();
    const box = item.getBoundingClientRect();
    if (box.left < frame.left || box.right > frame.right) {
      row.scrollLeft += box.left + box.width / 2 - (frame.left + frame.width / 2);
    }
    return;
  }
}
