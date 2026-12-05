import Link from "next/link";

export function Footer() {
  return (
    <footer className="border-t border-border bg-surface py-8 text-sm text-muted-foreground">
      <div className="mx-auto flex max-w-6xl flex-col gap-4 px-4 sm:flex-row sm:items-center sm:justify-between">
        <div>
          <p className="font-semibold text-foreground">AVN Nexora</p>
          <p>Print • Innovate • Explore — India</p>
        </div>
        <div className="flex flex-wrap gap-4">
          <Link href="/" className="hover:text-foreground transition-colors">
            Home
          </Link>
          <Link href="/login" className="hover:text-foreground transition-colors">
            Sign In
          </Link>
          <Link href="/register" className="hover:text-foreground transition-colors">
            Register
          </Link>
          <Link href="/account" className="hover:text-foreground transition-colors">
            Account
          </Link>
        </div>
      </div>
    </footer>
  );
}
