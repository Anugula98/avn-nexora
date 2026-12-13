import type { Metadata } from "next";
import "./globals.css";
import { ThemeProvider } from "@/components/layout/ThemeProvider";
import { Header } from "@/components/layout/Header";
import { Footer } from "@/components/layout/Footer";
import { SHARE_IMAGE } from "@/lib/site";
import { getStorefront } from "@/services/storefront";

export const metadata: Metadata = {
  metadataBase: new URL(process.env.NEXT_PUBLIC_SITE_URL || "http://localhost"),
  title: "AVN Nexora — Print • Innovate • Explore",
  description: "3D printing e-commerce and custom manufacturing platform for India.",
  openGraph: { siteName: "AVN Nexora", type: "website", images: [SHARE_IMAGE] },
  twitter: { card: "summary_large_image", images: [SHARE_IMAGE] },
};

export default async function RootLayout({
  children,
}: Readonly<{
  children: React.ReactNode;
}>) {
  const storefront = await getStorefront();
  return (
    <html lang="en" className="dark" suppressHydrationWarning>
      <body className="min-h-screen flex flex-col bg-background text-foreground antialiased">
        <ThemeProvider>
          <a className="skip-link" href="#main-content">Skip to content</a>
          <Header navigation={storefront?.navigation} announcement={storefront?.announcement[0]} />
          <main id="main-content" tabIndex={-1} className="store-width flex-1 w-full py-8">{children}</main>
          <Footer groups={storefront?.footer} />
        </ThemeProvider>
      </body>
    </html>
  );
}
