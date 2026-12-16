import { CompatibilityChecker } from "./CompatibilityChecker";

export function PrinterCompatibilitySelector({
  productSlug,
  printers,
}: {
  productSlug: string;
  printers: { slug: string; name: string }[];
}) {
  if (!printers.length) return null;
  return (
    <section className="space-y-5 border-t border-border pt-8">
      <h2 className="text-2xl font-bold">Does it fit your printer?</h2>
      <CompatibilityChecker sourceSlug={productSlug} targetOptions={printers} />
    </section>
  );
}
