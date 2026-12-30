import type { Metadata } from "next";
import "./globals.css";
import "./pages.css";
import { ThemeProvider } from "@/components/layout/ThemeProvider";
import { FooterSwitch } from "@/components/layout/FooterSwitch";
import { Header } from "@/components/layout/Header";
import { CheckoutFooter, Footer } from "@/components/layout/Footer";
import { TestSiteNotice } from "@/components/layout/TestSiteNotice";
import { WhatsAppButton } from "@/components/contact/WhatsAppButton";
import { Toaster } from "@/components/ui/toast";
import { isTestSite } from "@/lib/testSite";
import { bannerAnnouncement, getBanners } from "@/services/banners";
import { getCompany, getPublishedPolicies, getStorefront, shareMetadata } from "@/services/storefront";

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
  const [storefront, policies, banners, company] = await Promise.all([getStorefront(), getPublishedPolicies(), getBanners(), getCompany()]);
  return (
    <html lang="en" className="dark" suppressHydrationWarning>
      <body className="min-h-screen flex flex-col bg-background text-foreground antialiased">
        {/* Before the first paint, so that light mode does not start dark and then change. */}
        <script dangerouslySetInnerHTML={{ __html: 'try{if(localStorage.getItem("avn-theme")==="light")document.documentElement.classList.remove("dark")}catch(e){}' }} />
        <ThemeProvider>
          <a className="skip-link" href="#main-content">Skip to content</a>
          {isTestSite() && <TestSiteNotice />}
          <Header navigation={storefront?.navigation} productTypes={storefront?.productTypes} announcement={bannerAnnouncement(banners) ?? storefront?.announcement[0]} />
          <main id="main-content" tabIndex={-1} className="store-width flex-1 w-full py-8">{children}</main>
          <FooterSwitch checkout={<CheckoutFooter published={policies} company={company} />}>
            <Footer groups={storefront?.footer} published={policies} company={company} />
          </FooterSwitch>
          <WhatsAppButton chat={company?.whatsapp} siteUrl={process.env.NEXT_PUBLIC_SITE_URL} />
          <Toaster />
        </ThemeProvider>
      </body>
    </html>
  );
}
