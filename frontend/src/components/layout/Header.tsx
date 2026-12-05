"use client";

import React, { useState } from "react";
import Link from "next/link";
import { ChevronDown, Heart, Moon, Search, ShoppingCart, Sun } from "lucide-react";
import { Button } from "@/components/ui/button";
import { useTheme } from "./ThemeProvider";

export function Header() {
  const { theme, toggleTheme } = useTheme();
  const [menuOpen, setMenuOpen] = useState(false);

  return (
    <header className="sticky top-0 z-40 border-b border-border bg-surface/95 backdrop-blur">
      <div className="mx-auto flex max-w-6xl items-center justify-between px-4 py-3">
        <div className="flex items-center gap-6">
          <Link href="/" className="flex items-center gap-2 font-bold tracking-tight text-foreground">
            <span className="inline-block h-3 w-3 rounded-sm bg-primary" aria-hidden="true" />
            <span>AVN Nexora</span>
          </Link>

          <nav aria-label="Primary" className="hidden md:flex items-center gap-4 text-sm font-medium">
            <Link href="/shop" className="text-foreground hover:text-primary transition-colors">
              Shop
            </Link>
            <div className="relative">
              <button
                type="button"
                aria-expanded={menuOpen}
                onClick={() => setMenuOpen((prev) => !prev)}
                className="inline-flex items-center gap-1 text-foreground hover:text-primary transition-colors"
              >
                <span>Categories</span>
                <ChevronDown className="h-4 w-4" aria-hidden="true" />
              </button>
              {menuOpen && (
                <div
                  role="region"
                  aria-label="Categories menu"
                  className="absolute left-0 mt-2 w-72 rounded-lg border border-border bg-surface p-4 shadow-lg"
                >
                  <p className="text-xs font-semibold uppercase tracking-wider text-muted-foreground mb-2">
                    Hardware &amp; Materials
                  </p>
                  <ul className="space-y-1.5 text-sm">
                    {[
                      ["3D Printers", "/shop?product_type=printer"],
                      ["3D Scanners", "/shop?product_type=scanner"],
                      ["Filaments", "/shop?product_type=filament"],
                      ["Resins", "/shop?product_type=resin"],
                      ["Accessories", "/shop?product_type=accessory"],
                      ["Spare Parts", "/shop?product_type=spare_part"],
                    ].map(([label, href]) => (
                      <li key={href}>
                        <Link
                          href={href}
                          onClick={() => setMenuOpen(false)}
                          className="block rounded px-2 py-1 hover:bg-muted text-foreground"
                        >
                          {label}
                        </Link>
                      </li>
                    ))}
                  </ul>
                  <div className="mt-3 border-t border-border pt-2">
                    <Link
                      href="/compare"
                      onClick={() => setMenuOpen(false)}
                      className="block rounded px-2 py-1 text-sm font-semibold text-primary hover:bg-muted"
                    >
                      Compare Products
                    </Link>
                  </div>
                </div>
              )}
            </div>
            <Link href="/compare" className="text-foreground hover:text-primary transition-colors">
              Compare
            </Link>
            <Link href="/custom-print" className="text-foreground hover:text-primary transition-colors">
              Custom Print
            </Link>
            <Link href="/personalised" className="text-foreground hover:text-primary transition-colors">
              Personalised
            </Link>
            <Link href="/quotes" className="text-foreground hover:text-primary transition-colors">
              My Quotes
            </Link>
            <Link href="/search" className="inline-flex items-center gap-1 text-foreground hover:text-primary transition-colors">
              <Search className="h-4 w-4" aria-hidden="true" />
              <span>Search</span>
            </Link>
          </nav>
        </div>

        <div className="flex items-center gap-2">
          <Link href="/wishlist" aria-label="Wishlist">
            <Button variant="ghost" size="sm" type="button">
              <Heart className="h-4 w-4" aria-hidden="true" />
            </Button>
          </Link>
          <Link href="/cart" aria-label="Cart">
            <Button variant="ghost" size="sm" type="button">
              <ShoppingCart className="h-4 w-4" aria-hidden="true" />
            </Button>
          </Link>
          <Button
            type="button"
            variant="ghost"
            size="sm"
            onClick={toggleTheme}
            aria-label={theme === "dark" ? "Switch to light theme" : "Switch to dark theme"}
          >
            {theme === "dark" ? (
              <Sun className="h-4 w-4" aria-hidden="true" />
            ) : (
              <Moon className="h-4 w-4" aria-hidden="true" />
            )}
          </Button>
          <Link href="/account">
            <Button variant="outline" size="sm">
              Account
            </Button>
          </Link>
          <Link href="/login">
            <Button size="sm">Sign In</Button>
          </Link>
        </div>
      </div>
    </header>
  );
}
