import { useState } from "react";
import { ApiError } from "@/services/api";
import { addToWishlist, removeFromWishlist } from "@/services/catalog";

/**
 * Saves variants to the wishlist and takes them off again. It knows what was saved since the
 * page opened; the wishlist page has the full list.
 */
export function useWishlist() {
  const [saved, setSaved] = useState<number[]>([]);
  const [error, setError] = useState<{ text: string; signIn: boolean } | null>(null);

  async function toggle(variantId: number) {
    setError(null);
    const remove = saved.includes(variantId);
    try {
      if (remove) await removeFromWishlist(variantId);
      else await addToWishlist(variantId);
      setSaved((ids) => remove ? ids.filter((id) => id !== variantId) : [...ids, variantId]);
    } catch (problem) {
      const signIn = problem instanceof ApiError && [401, 403].includes(problem.status);
      setError({
        signIn,
        text: signIn ? "Sign in to save products to your wishlist."
          : problem instanceof ApiError ? problem.message : "Could not change your wishlist.",
      });
    }
  }

  return { saved, error, toggle, clearError: () => setError(null) };
}
