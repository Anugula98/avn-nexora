"use client";

import Link from "next/link";
import { useEffect, useState, type FormEvent } from "react";
import { Alert } from "@/components/ui/alert";
import { Button, buttonVariants } from "@/components/ui/button";
import { Field } from "@/components/ui/field";
import { icons } from "@/components/ui/icons";
import { Input } from "@/components/ui/input";
import { Textarea } from "@/components/ui/textarea";
import { useSignedIn } from "@/hooks/useSignedIn";
import { formatDate } from "@/lib/date";
import { signInHref } from "@/lib/safeNext";
import { ApiError } from "@/services/api";
import { getMyReview, getReviews, sendReview, type MyReview, type RatingSummary, type ReviewList } from "@/services/reviews";
import { panelTitle } from "./ProductSections";
import { reviewCount, Stars } from "./Stars";
import { usePages } from "./usePages";

/** Published reviews of buyers, and the form for one who received this product. */
export function ProductReviews({ slug, first, ideas = [] }: { slug: string; first: ReviewList | null; ideas?: string[] }) {
  const { rows, hasMore, more, state } = usePages(first, (page) => getReviews(slug, page));
  return (
    <section id="reviews" aria-labelledby="reviews-title" className="min-w-0 scroll-mt-6 bg-surface px-5 py-6 wide:px-7">
      <h2 id="reviews-title" className={`${panelTitle} mb-3`}>Reviews</h2>
      {!first && <p className="text-muted-foreground">Reviews could not be loaded. Try again in a minute.</p>}
      {first?.summary.average === null && (
        <>
          <p className="text-muted-foreground">No reviews yet.</p>
          {ideas.length > 0 && (
            <>
              <h3 id="review-ideas" className="mb-2 mt-4 font-semibold">Ideas for your review</h3>
              <ul aria-labelledby="review-ideas" className="grid gap-2">
                {ideas.map((idea) => (
                  <li key={idea} className="flex gap-2.5 leading-snug">
                    <icons.check size={20} className="shrink-0 text-success" aria-hidden="true" />{idea}
                  </li>
                ))}
              </ul>
            </>
          )}
        </>
      )}
      {first?.summary.average != null && <Summary summary={first.summary} average={first.summary.average} />}
      <WriteReview slug={slug} />
      {rows.length > 0 && (
        <ul aria-label="Customer reviews" className="mt-6 divide-y divide-border border-t border-border">
          {rows.map((review) => (
            <li key={review.id} className="py-5 [overflow-wrap:anywhere]">
              <Stars value={review.rating} />
              {review.title && <h3 className="mt-1.5 text-lg font-semibold">{review.title}</h3>}
              {review.body && <p className="mt-1 whitespace-pre-line leading-normal">{review.body}</p>}
              <p className="mt-2 text-sm text-muted-foreground">{review.display_name}, {formatDate(review.created_at)}. Verified buyer.</p>
              {review.staff_reply && (
                <div className="mt-3 rounded-md bg-muted px-4 py-3">
                  <p className="font-semibold">Reply from AVN Nexora</p>
                  <p className="mt-0.5 whitespace-pre-line">{review.staff_reply}</p>
                </div>
              )}
            </li>
          ))}
        </ul>
      )}
      {hasMore && <Button variant="outline" loading={state === "busy"} onClick={() => void more()}>Show more reviews</Button>}
      {state === "failed" && <Alert className="mt-3">More reviews could not be loaded. Try again.</Alert>}
    </section>
  );
}

function Summary({ summary, average }: { summary: RatingSummary; average: number }) {
  return (
    <div className="flex flex-wrap items-center gap-x-10 gap-y-4">
      <div>
        <p className="font-display text-[2.5rem] font-bold leading-none">{average.toFixed(1)}</p>
        <Stars value={average} className="mt-2" />
        <p className="mt-1 text-sm text-muted-foreground">{reviewCount(summary.count)}</p>
      </div>
      <ul aria-label="Reviews by stars" className="grid min-w-0 max-w-sm flex-[1_1_14rem] gap-1.5 text-sm">
        {["5", "4", "3", "2", "1"].map((stars) => {
          const count = summary.spread[stars] ?? 0;
          return (
            <li key={stars} className="flex items-center gap-3">
              <span className="w-14 shrink-0">{stars} {stars === "1" ? "star" : "stars"}</span>
              <span className="h-2 flex-1 overflow-hidden rounded-full bg-[color:var(--track)]" aria-hidden="true">
                <span className="block h-full bg-warning" style={{ width: `${(count / summary.count) * 100}%` }} />
              </span>
              <span className="w-8 shrink-0 text-right">{count}</span>
            </li>
          );
        })}
      </ul>
    </div>
  );
}

const STATUS_TEXT = {
  pending: "Thank you. Your review shows here after we have read it.",
  published: "Your review is published.",
  rejected: "Your review was not published. You can change it and send it again.",
};

function WriteReview({ slug }: { slug: string }) {
  const signedIn = useSignedIn();
  const [mine, setMine] = useState<MyReview>();
  const [open, setOpen] = useState(false);

  useEffect(() => {
    if (!signedIn) return;
    let gone = false;
    getMyReview(slug).then((answer) => { if (!gone) setMine(answer); }, () => undefined);
    return () => { gone = true; };
  }, [signedIn, slug]);

  if (signedIn === false) {
    return (
      <p className="mt-4 flex flex-wrap items-center gap-x-4 gap-y-2">
        <Link href={signInHref(`/products/${slug}#reviews`)} className={buttonVariants({ variant: "outline" })}>Sign in to write a review</Link>
        <span className="text-sm text-muted-foreground">For customers who received this product.</span>
      </p>
    );
  }
  if (!mine) return null;
  if (!mine.can_review) {
    return <p className="mt-4 text-sm text-muted-foreground">You can review this product after it was delivered to you.</p>;
  }
  return (
    <div className="mt-4">
      <p role="status" className="mb-3 font-semibold empty:hidden">{mine.review && !open && STATUS_TEXT[mine.review.status]}</p>
      {open ? (
        <ReviewForm
          slug={slug} before={mine.review} onCancel={() => setOpen(false)}
          onSent={(review) => { setMine({ can_review: true, review: { ...review, status: "pending" } }); setOpen(false); }}
        />
      ) : (
        <Button variant="outline" onClick={() => setOpen(true)}>{mine.review ? "Change your review" : "Write a review"}</Button>
      )}
    </div>
  );
}

interface Draft { rating: number; title: string; body: string }

function ReviewForm({ slug, before, onSent, onCancel }: {
  slug: string; before: MyReview["review"]; onSent: (review: Draft) => void; onCancel: () => void;
}) {
  const [draft, setDraft] = useState<Draft>({ rating: before?.rating ?? 0, title: before?.title ?? "", body: before?.body ?? "" });
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const set = (change: Partial<Draft>) => { setDraft((now) => ({ ...now, ...change })); setError(""); };

  async function send(event: FormEvent) {
    event.preventDefault();
    if (!draft.rating) return setError("Choose one to five stars.");
    setBusy(true);
    setError("");
    try {
      await sendReview(slug, draft);
      onSent(draft);
    } catch (problem) {
      setError(problem instanceof ApiError ? problem.message : "Your review was not saved. Try again.");
      setBusy(false);
    }
  }

  return (
    <form aria-label="Your review" onSubmit={(event) => void send(event)} className="grid max-w-2xl gap-4">
      <fieldset>
        <legend className="font-semibold">Your rating</legend>
        <div className="-ml-2 flex">
          {[1, 2, 3, 4, 5].map((stars) => (
            <label key={stars} className="grid size-11 cursor-pointer place-items-center rounded-md text-warning focus-within:outline focus-within:outline-2 focus-within:outline-primary">
              <input
                type="radio" name="rating" value={stars} checked={draft.rating === stars} onChange={() => set({ rating: stars })}
                className="sr-only" aria-label={`${stars} ${stars === 1 ? "star" : "stars"}`}
              />
              <icons.rating size={24} fill={stars <= draft.rating ? "currentColor" : "none"} aria-hidden="true" />
            </label>
          ))}
        </div>
      </fieldset>
      <Field label="Title (optional)">
        <Input maxLength={120} value={draft.title} onChange={(event) => set({ title: event.target.value })} />
      </Field>
      <Field label="Your review (optional)" hint="The shop shows your first name with your review.">
        <Textarea rows={5} maxLength={3000} value={draft.body} onChange={(event) => set({ body: event.target.value })} />
      </Field>
      {error && <p role="alert" className="text-danger">{error}</p>}
      <div className="flex flex-wrap gap-3">
        <Button type="submit" loading={busy}>{busy ? "Sending…" : "Send review"}</Button>
        <Button type="button" variant="ghost" onClick={onCancel}>Cancel</Button>
      </div>
    </form>
  );
}
