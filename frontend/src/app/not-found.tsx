import Link from "next/link";

export default function NotFound() {
  return (
    <div className="store-empty">
      <h1>Page not found</h1>
      <p className="text-muted-foreground">This page may have moved or been removed.</p>
      <div className="flex flex-wrap gap-2">
        <Link href="/" className="store-button">Go to the homepage</Link>
        <Link href="/shop" className="store-button store-button-secondary">Browse the shop</Link>
      </div>
    </div>
  );
}
