import { fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";
import { ProductQuestions } from "@/components/catalog/ProductQuestions";
import { ProductReviews } from "@/components/catalog/ProductReviews";
import type { Review, ReviewList } from "@/services/reviews";
import { mockApi } from "@/test/mockApi";

const reviews = "/catalog/products/tpu/reviews/";
const mine = `${reviews}mine/`;
const questions = "/catalog/products/tpu/questions/";
const badges = (authenticated: boolean) => ({ path: "/cart/badges/", body: { authenticated, cart_count: 0, wishlist_count: 0 } });
const review = (id: number, changes: Partial<Review> = {}): Review => ({
  id, display_name: "Asha", rating: 4, title: `Title ${id}`, body: "Prints well", staff_reply: "", created_at: "2026-12-14T10:00:00Z", ...changes,
});
const none = { "5": 0, "4": 0, "3": 0, "2": 0, "1": 0 };
const empty: ReviewList = { summary: { average: null, count: 0, spread: none }, page: 1, pages: 1, results: [] };
const some: ReviewList = {
  summary: { average: 4.5, count: 2, spread: { ...none, "5": 1, "4": 1 } }, page: 1, pages: 2, results: [review(1, { staff_reply: "Thanks!" })],
};

afterEach(() => vi.unstubAllGlobals());

describe("reviews on the product page", () => {
  it("shows no stars and no number while there is no review", async () => {
    mockApi([badges(false)]);
    render(<ProductReviews slug="tpu" first={empty} />);
    expect(screen.getByText("No reviews yet.")).toBeInTheDocument();
    expect(screen.queryByRole("img")).not.toBeInTheDocument();
    expect(await screen.findByRole("link", { name: "Sign in to write a review" })).toHaveAttribute("href", "/login?next=%2Fproducts%2Ftpu%23reviews");
  });

  it("does not say that there are none when they could not be loaded", () => {
    mockApi([badges(false)]);
    render(<ProductReviews slug="tpu" first={null} />);
    expect(screen.getByText(/could not be loaded/)).toBeInTheDocument();
    expect(screen.queryByText("No reviews yet.")).not.toBeInTheDocument();
  });

  it("shows the average, the spread, the reply, and the next page once per review", async () => {
    mockApi([badges(false), { path: reviews, body: { ...some, page: 2, results: [review(1), review(2)] } }]);
    render(<ProductReviews slug="tpu" first={some} />);
    expect(screen.getByRole("img", { name: "4.5 out of 5 stars" })).toBeInTheDocument();
    expect(screen.getByText("2 reviews")).toBeInTheDocument();
    expect(screen.getByText("Thanks!")).toBeInTheDocument();
    fireEvent.click(screen.getByRole("button", { name: "Show more reviews" }));
    expect(await screen.findByText("Title 2")).toBeInTheDocument();
    expect(within(screen.getByRole("list", { name: "Customer reviews" })).getAllByRole("listitem")).toHaveLength(2);
    expect(screen.queryByRole("button", { name: "Show more reviews" })).not.toBeInTheDocument();
  });

  it("tells a signed-in customer without a delivered order why there is no form", async () => {
    mockApi([badges(true), { path: mine, body: { can_review: false, review: null } }]);
    render(<ProductReviews slug="tpu" first={empty} />);
    expect(await screen.findByText(/after it was delivered to you/)).toBeInTheDocument();
    expect(screen.queryByRole("button")).not.toBeInTheDocument();
  });

  it("sends a buyer's review and says that it waits", async () => {
    const calls = mockApi([
      badges(true), { path: mine, body: { can_review: true, review: null } },
      { method: "POST", path: reviews, status: 201, body: { status: "pending" } },
    ]);
    render(<ProductReviews slug="tpu" first={empty} />);
    fireEvent.click(await screen.findByRole("button", { name: "Write a review" }));
    fireEvent.click(screen.getByRole("button", { name: "Send review" }));
    expect(screen.getByRole("alert")).toHaveTextContent("Choose one to five stars.");
    expect(calls.some((call) => call.method === "POST")).toBe(false);

    fireEvent.click(screen.getByRole("radio", { name: "5 stars" }));
    fireEvent.change(screen.getByLabelText("Title (optional)"), { target: { value: "Great" } });
    fireEvent.click(screen.getByRole("button", { name: "Send review" }));
    expect(await screen.findByText(/shows here after we have read it/)).toBeInTheDocument();
    expect(calls.find((call) => call.method === "POST")?.body).toEqual({ rating: 5, title: "Great", body: "" });
    expect(screen.getByRole("button", { name: "Change your review" })).toBeInTheDocument();
    expect(screen.queryByText("Great")).not.toBeInTheDocument();
  });

  it("keeps what the customer wrote when sending fails", async () => {
    mockApi([
      badges(true), { path: mine, body: { can_review: true, review: { rating: 2, title: "", body: "Late", status: "rejected" } } },
      { method: "POST", path: reviews, status: 429, body: { detail: "Too many requests. Please try again later." } },
    ]);
    render(<ProductReviews slug="tpu" first={empty} />);
    expect(await screen.findByText(/was not published/)).toBeInTheDocument();
    fireEvent.click(screen.getByRole("button", { name: "Change your review" }));
    fireEvent.click(screen.getByRole("button", { name: "Send review" }));
    expect(await screen.findByRole("alert")).toHaveTextContent("Too many requests");
    expect(screen.getByLabelText("Your review (optional)")).toHaveValue("Late");
  });
});

describe("questions on the product page", () => {
  const answered = {
    page: 1, pages: 1,
    results: [{ id: 1, display_name: "Ravi", question: "Does it fit AMS?", answer: "Yes.", created_at: "2026-12-14T10:00:00Z" }],
  };

  it("shows answered questions and asks guests to sign in", async () => {
    mockApi([badges(false)]);
    render(<ProductQuestions slug="tpu" first={answered} />);
    expect(screen.getByRole("heading", { name: "Does it fit AMS?" })).toBeInTheDocument();
    expect(screen.getByText("Yes.")).toBeInTheDocument();
    expect(await screen.findByRole("link", { name: "Sign in to ask a question" })).toHaveAttribute("href", "/login?next=%2Fproducts%2Ftpu%23questions");
  });

  it("sends a question once it has some text", async () => {
    const calls = mockApi([badges(true), { method: "POST", path: questions, status: 201, body: { status: "pending" } }]);
    render(<ProductQuestions slug="tpu" first={{ page: 1, pages: 1, results: [] }} />);
    const box = await screen.findByLabelText("Ask about this product");
    fireEvent.click(screen.getByRole("button", { name: "Send question" }));
    expect(screen.getByText("Write your question first.")).toBeInTheDocument();
    fireEvent.change(box, { target: { value: "Is it food safe?" } });
    fireEvent.click(screen.getByRole("button", { name: "Send question" }));
    expect(await screen.findByText(/once we have answered it/)).toBeInTheDocument();
    await waitFor(() => expect(box).toHaveValue(""));
    expect(calls.find((call) => call.method === "POST")?.body).toEqual({ question: "Is it food safe?" });
  });
});
