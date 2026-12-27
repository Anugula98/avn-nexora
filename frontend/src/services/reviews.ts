import { apiRequest, apiUrl, type ApiPath } from "./api";
import { getServerApiBase } from "./catalog";

export interface RatingSummary {
  /** Null while nobody's review is published. */
  average: number | null;
  count: number;
  /** Number of reviews by stars, "5" to "1". */
  spread: Record<string, number>;
}

export interface Review {
  id: number;
  display_name: string;
  rating: number;
  title: string;
  body: string;
  staff_reply: string;
  created_at: string;
}

export interface ReviewList {
  summary: RatingSummary;
  page: number;
  pages: number;
  results: Review[];
}

export interface Question {
  id: number;
  display_name: string;
  question: string;
  answer: string;
  created_at: string;
}

export interface QuestionList {
  page: number;
  pages: number;
  results: Question[];
}

export interface MyReview {
  can_review: boolean;
  review: { rating: number; title: string; body: string; status: "pending" | "published" | "rejected" } | null;
}

const reviewsPath = (slug: string): ApiPath => `/catalog/products/${encodeURIComponent(slug)}/reviews/`;
const questionsPath = (slug: string): ApiPath => `/catalog/products/${encodeURIComponent(slug)}/questions/`;

/** Null when it failed: the product page still opens, and says so in that section. */
async function firstPage<T>(path: ApiPath, init: RequestInit): Promise<T | null> {
  try {
    const response = await fetch(apiUrl(getServerApiBase(), path), init);
    return response.ok ? ((await response.json()) as T) : null;
  } catch {
    return null;
  }
}

export const fetchProductReviews = (slug: string, init: RequestInit) => firstPage<ReviewList>(reviewsPath(slug), init);
export const fetchProductQuestions = (slug: string, init: RequestInit) => firstPage<QuestionList>(questionsPath(slug), init);

export const getReviews = (slug: string, page: number) => apiRequest<ReviewList>(`${reviewsPath(slug)}?page=${page}`);
export const getQuestions = (slug: string, page: number) => apiRequest<QuestionList>(`${questionsPath(slug)}?page=${page}`);

export const getMyReview = (slug: string) =>
  apiRequest<MyReview>(`/catalog/products/${encodeURIComponent(slug)}/reviews/mine/`);

export const sendReview = (slug: string, review: { rating: number; title: string; body: string }) =>
  apiRequest<{ status: string }>(reviewsPath(slug), { method: "POST", body: JSON.stringify(review) });

export const askQuestion = (slug: string, question: string) =>
  apiRequest<{ status: string }>(questionsPath(slug), { method: "POST", body: JSON.stringify({ question }) });
