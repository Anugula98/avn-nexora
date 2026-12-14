// Route loading boundary. Besides showing feedback at once, it keeps link prefetches to the
// static shell: without it, every visible product link prefetched a full server render (F3).
export default function Loading() {
  return (
    // A full screen tall, so the footer does not jump when the content arrives.
    <div role="status" aria-live="polite" className="mx-auto min-h-screen max-w-6xl space-y-4 py-8">
      <span className="sr-only">Loading…</span>
      <div aria-hidden="true" className="h-9 w-2/3 animate-pulse rounded bg-surface" />
      <div aria-hidden="true" className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
        {[0, 1, 2].map((i) => <div key={i} className="h-48 animate-pulse rounded-lg bg-surface" />)}
      </div>
    </div>
  );
}
