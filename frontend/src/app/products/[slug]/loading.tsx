import { Loading, Skeleton } from "@/components/ui/skeleton";

// Route loading boundary. Besides showing feedback at once, it keeps link prefetches to the
// static shell: without it, every visible product link prefetched a full server render (F3).
export default function ProductLoading() {
  return (
    // A full screen tall, so the footer does not jump when the content arrives.
    <Loading className="grid min-h-screen content-start gap-8 lg:grid-cols-2">
      <Skeleton className="aspect-square rounded-xl" />
      <div className="space-y-4">
        <Skeleton className="h-10 w-4/5" />
        <Skeleton className="h-24" />
        <Skeleton className="h-12 w-1/2" />
      </div>
    </Loading>
  );
}
