import Link from "next/link";
import { Button } from "@/components/ui/button";
import { Card, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";

export default function HomePage() {
  return (
    <div className="space-y-12 py-6">
      <section className="rounded-xl border border-border bg-surface p-8 md:p-12">
        <p className="text-xs font-semibold uppercase tracking-widest text-primary mb-3">
          Print • Innovate • Explore
        </p>
        <h1 className="text-3xl md:text-5xl font-bold tracking-tight text-foreground max-w-3xl">
          AVN Nexora — Precision 3D Printing &amp; Custom Manufacturing for India
        </h1>
        <p className="mt-4 max-w-2xl text-base text-muted-foreground">
          Create your account to manage your profile, saved Indian delivery addresses, and
          two-factor security.
        </p>
        <div className="mt-6 flex flex-wrap gap-3">
          <Link href="/shop">
            <Button size="lg">Browse Catalog</Button>
          </Link>
          <Link href="/register">
            <Button variant="outline" size="lg">
              Create Account
            </Button>
          </Link>
          <Link href="/login">
            <Button variant="ghost" size="lg">
              Sign In
            </Button>
          </Link>
        </div>
      </section>

      <section className="grid gap-6 md:grid-cols-3">
        <Card>
          <CardHeader>
            <CardTitle>Secure Access</CardTitle>
            <CardDescription>
              Email-based authentication with session cookies, CSRF protection, and optional TOTP
              two-factor authentication.
            </CardDescription>
          </CardHeader>
        </Card>
        <Card>
          <CardHeader>
            <CardTitle>Saved Addresses</CardTitle>
            <CardDescription>
              Store delivery addresses with validated 6-digit Indian PIN codes from your account
              dashboard.
            </CardDescription>
          </CardHeader>
        </Card>
        <Card>
          <CardHeader>
            <CardTitle>Light &amp; Dark Themes</CardTitle>
            <CardDescription>
              High-contrast graphite, silver, and cyan palette designed for readability across
              themes.
            </CardDescription>
          </CardHeader>
        </Card>
      </section>
    </div>
  );
}
