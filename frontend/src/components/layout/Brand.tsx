import Link from "next/link";

/** The name of the shop; in the header with its mark and the tagline below the name. */
export function Brand({ mark = false }: { mark?: boolean }) {
  return (
    <Link href="/" className="store-brand">
      {mark && (
        <svg width="36" height="34" viewBox="0 0 36 34" aria-hidden="true">
          <defs>
            <linearGradient id="brand-mark" x1="0" y1="0" x2="1" y2="1">
              <stop offset="0" stopColor="#12d8fb" /><stop offset="1" stopColor="#6a5bff" />
            </linearGradient>
          </defs>
          <path
            fill="url(#brand-mark)" fillRule="evenodd"
            d="M15 1.5h6a2 2 0 0 1 1.8 1.2L35 32h-6.5L18 26.5 7.5 32H1L13.2 2.7A2 2 0 0 1 15 1.5zM18 9l-5.6 14.2L18 20.4l5.6 2.8z"
          />
        </svg>
      )}
      <span>
        AVN <strong>Nexora</strong>
        {mark && <span className="store-tagline">Imagine. Print. Create.</span>}
      </span>
    </Link>
  );
}
