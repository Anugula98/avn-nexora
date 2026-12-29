/** The one real shop. Every other public copy of it is for development and tests (PROD-025). */
export const REAL_SHOP = "https://avnnexora.com";

const TEST_HOSTS = [".onrender.com", ".vercel.app"];

/**
 * True on the copies that Render and Vercel serve. They name themselves in the address of the site,
 * or in a variable that these hosts always set, so nobody has to remember a setting.
 * Anything unknown counts as the real shop: a missing setting must never hide it from Google.
 */
export function isTestSite(env: Record<string, string | undefined> = process.env): boolean {
  const site = env.NEXT_PUBLIC_SITE_URL;
  if (site && URL.canParse(site)) {
    const { hostname } = new URL(site);
    return TEST_HOSTS.some((host) => hostname.endsWith(host));
  }
  return Boolean(env.VERCEL || env.RENDER);
}
