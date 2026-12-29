"use client";

import Link from "next/link";
import { useState, type FormEvent } from "react";
import { Alert } from "@/components/ui/alert";
import { Button, buttonVariants } from "@/components/ui/button";
import { Field } from "@/components/ui/field";
import { icons } from "@/components/ui/icons";
import { Textarea } from "@/components/ui/textarea";
import { useSignedIn } from "@/hooks/useSignedIn";
import { formatDate } from "@/lib/date";
import type { CommonQuestion } from "@/lib/productDetails";
import { signInHref } from "@/lib/safeNext";
import { ApiError } from "@/services/api";
import { askQuestion, getQuestions, type QuestionList } from "@/services/reviews";
import { panelTitle } from "./ProductSections";
import { usePages } from "./usePages";

/** Questions of customers with the shop's answers. A new one shows once it is answered. */
export function ProductQuestions({ slug, first, common = [] }: {
  slug: string;
  first: QuestionList | null;
  /** Answered from the product's own specifications. */
  common?: CommonQuestion[];
}) {
  const { rows, hasMore, more, state } = usePages(first, (page) => getQuestions(slug, page));
  return (
    <section id="questions" aria-labelledby="questions-title" className="min-w-0 scroll-mt-6 bg-surface px-5 py-6 wide:px-7">
      <h2 id="questions-title" className={`${panelTitle} mb-3`}>Questions and answers</h2>
      {!first && <p className="text-muted-foreground">Questions could not be loaded. Try again in a minute.</p>}
      {common.length > 0 && (
        <div className="mb-4 divide-y divide-border overflow-hidden rounded-button border border-border">
          {common.map(({ question, answer }, index) => (
            <details key={question} name="common-questions" open={index === 0} className="group">
              <summary className="flex min-h-12 cursor-pointer list-none items-center justify-between gap-3 px-4 py-2.5 font-semibold hover:bg-muted focus-visible:outline-offset-[-3px] [&::-webkit-details-marker]:hidden">
                {question}
                <icons.down size={20} className="shrink-0 text-primary transition-transform group-open:rotate-180" aria-hidden="true" />
              </summary>
              <p className="px-4 pb-3.5 text-muted-foreground">{answer}</p>
            </details>
          ))}
        </div>
      )}
      {first && rows.length === 0 && <p className="text-muted-foreground">{common.length ? "No questions from customers yet." : "No questions yet."}</p>}
      {rows.length > 0 && (
        <ul aria-label="Answered questions" className="divide-y divide-border">
          {rows.map((row) => (
            <li key={row.id} className="py-4 first:pt-0 [overflow-wrap:anywhere]">
              <h3 className="whitespace-pre-line font-semibold">{row.question}</h3>
              <p className="mt-1.5 whitespace-pre-line leading-normal">{row.answer}</p>
              <p className="mt-1.5 text-sm text-muted-foreground">Asked by {row.display_name}, {formatDate(row.created_at)}. Answered by AVN Nexora.</p>
            </li>
          ))}
        </ul>
      )}
      {hasMore && <Button variant="outline" loading={state === "busy"} onClick={() => void more()}>Show more questions</Button>}
      {state === "failed" && <Alert className="mt-3">More questions could not be loaded. Try again.</Alert>}
      <Ask slug={slug} />
    </section>
  );
}

function Ask({ slug }: { slug: string }) {
  const signedIn = useSignedIn();
  const [question, setQuestion] = useState("");
  const [state, setState] = useState<"asking" | "busy" | "done">("asking");
  const [error, setError] = useState("");

  async function ask(event: FormEvent) {
    event.preventDefault();
    if (question.trim().length < 5) return setError("Write your question first.");
    setState("busy");
    setError("");
    try {
      await askQuestion(slug, question.trim());
      setQuestion("");
      setState("done");
    } catch (problem) {
      setError(problem instanceof ApiError ? problem.message : "Your question was not sent. Try again.");
      setState("asking");
    }
  }

  if (signedIn === undefined) return null;
  if (!signedIn) {
    return (
      <p className="mt-4">
        <Link href={signInHref(`/products/${slug}#questions`)} className={buttonVariants({ variant: "outline" })}>Sign in to ask a question</Link>
      </p>
    );
  }
  return (
    <form onSubmit={(event) => void ask(event)} className="mt-4 grid max-w-2xl gap-3">
      <Field label="Ask about this product" hint="The shop shows your first name with your question." error={error || undefined}>
        <Textarea maxLength={1000} value={question} onChange={(event) => { setQuestion(event.target.value); setError(""); setState("asking"); }} />
      </Field>
      <div><Button type="submit" variant="outline" loading={state === "busy"}>{state === "busy" ? "Sending…" : "Send question"}</Button></div>
      <p role="status" className="font-semibold text-success empty:hidden">
        {state === "done" && "Thank you. Your question shows here once we have answered it."}
      </p>
    </form>
  );
}
