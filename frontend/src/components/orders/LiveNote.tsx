/** Says that the page reads open orders again by itself. */
export function LiveNote() {
  return (
    <p className="flex items-center gap-2 text-sm text-muted-foreground">
      <span aria-hidden="true" className="size-2 rounded-full bg-success motion-safe:animate-pulse" /> Live: the status updates by itself
    </p>
  );
}
