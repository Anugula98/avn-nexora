import type { CSSProperties } from "react";

export interface Swatch {
  key: string | number;
  name: string;
  /** Null draws a pattern: the catalogue has no colour value. */
  hex: string | null;
  soldOut?: boolean;
}

export function Swatches({ label, items, selected, onSelect, onMore, more = 0, size }: {
  label: string;
  items: Swatch[];
  selected?: Swatch["key"];
  onSelect: (key: Swatch["key"]) => void;
  onMore?: () => void;
  more?: number;
  /** Larger circles, for the product page. */
  size?: "large";
}) {
  return (
    <div className="swatches" data-size={size} role="group" aria-label={label}>
      {items.map((item) => (
        <button
          key={item.key} type="button" title={item.name}
          aria-label={item.soldOut ? `${item.name}, out of stock` : item.name}
          aria-pressed={item.key === selected} data-sold-out={item.soldOut || undefined}
          data-no-colour={item.hex === null || undefined}
          style={item.hex ? { "--swatch": item.hex } as CSSProperties : undefined}
          onClick={() => onSelect(item.key)}
        />
      ))}
      {more > 0 && (
        <button type="button" className="swatches-more" onClick={onMore} aria-label={`Show ${more} more colours`}>+{more}</button>
      )}
    </div>
  );
}
