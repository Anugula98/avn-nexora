import { REAL_SHOP } from "@/lib/testSite";

/** Tells a visitor who lands on a copy for development or tests where the real shop is. */
export function TestSiteNotice() {
  return (
    <aside aria-label="Test shop" className="bg-amber-300 px-4 py-2 text-center text-sm font-semibold text-black">
      This is a test shop. Nothing you order here is real.{" "}
      <a href={REAL_SHOP} className="underline underline-offset-2">
        Go to avnnexora.com
      </a>
    </aside>
  );
}
