import { Loading, Skeleton, SkeletonCards } from "@/components/ui/skeleton";

// Route loading boundary. Besides showing feedback at once, it keeps link prefetches to the
// static shell: without it, every visible product link prefetched a full server render (F3).
export default function ShopLoading() {
  return (
    // A full screen tall, so the footer does not jump when the content arrives.
    <Loading className="min-h-screen space-y-6">
      <Skeleton className="h-10 w-2/3 max-w-md" />
      <SkeletonCards />
    </Loading>
  );
}
