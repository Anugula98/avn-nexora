import type { Metadata } from "next";
import "./globals.css";
import "./pages.css";
import { ThemeProvider } from "@/components/layout/ThemeProvider";
import { Header } from "@/components/layout/Header";
import { Footer } from "@/components/layout/Footer";
import { Toaster } from "@/components/ui/toast";
import { bannerAnnouncement, getBanners } from "@/services/banners";
import { getContactEmail, getPublishedPolicies, getStorefront, shareMetadata } from "@/services/storefront";

export async function generateMetadata(): Promise<Metadata> {
  return {
    metadataBase: new URL(process.env.NEXT_PUBLIC_SITE_URL || "http://localhost"),
    title: "AVN Nexora — Imagine. Print. Create.",
    description: "3D printing e-commerce and custom manufacturing platform for India.",
    ...shareMetadata(await getStorefront()),
  };
}

export default async function RootLayout({
  children,
}: Readonly<{
  children: React.ReactNode;
}>) {
  const [storefront, policies, banners, contactEmail] = await Promise.all([getStorefront(), getPublishedPolicies(), getBanners(), getContactEmail()]);
  return (
    <html lang="en" className="dark" suppressHydrationWarning>
      <body className="min-h-screen flex flex-col bg-background text-foreground antialiased">
        <ThemeProvider>
          <a className="skip-link" href="#main-content">Skip to content</a>
          <Header navigation={storefront?.navigation} productTypes={storefront?.productTypes} announcement={bannerAnnouncement(banners) ?? storefront?.announcement[0]} />
          <main id="main-content" tabIndex={-1} className="store-width flex-1 w-full py-8">{children}</main>
          <Footer groups={storefront?.footer} published={policies} contactEmail={contactEmail} />
          <Toaster />
        </ThemeProvider>
      </body>
    </html>
  );
}
