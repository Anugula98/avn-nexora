import { apiRequest } from "./api";

export interface UserProfile {
  id: number;
  email: string;
  full_name: string;
  phone: string;
  is_email_verified: boolean;
  mfa_enabled: boolean;
  is_active: boolean;
  roles: string[];
  date_joined: string;
}

export interface Address {
  id: number;
  label: string;
  recipient_name: string;
  phone: string;
  line1: string;
  line2: string;
  city: string;
  state: string;
  pin_code: string;
  is_default: boolean;
  created_at: string;
  updated_at: string;
}

export async function registerUser(payload: {
  email: string;
  password: string;
  full_name?: string;
  phone?: string;
}): Promise<{ detail: string; user: UserProfile }> {
  return apiRequest("/auth/register/", {
    method: "POST",
    body: JSON.stringify(payload),
  });
}

/** Email a guest used at checkout, kept in this tab for the sign-up form. Never put in a URL. */
export const SIGNUP_EMAIL_KEY = "avn.signupEmail";

export async function verifyEmail(token: string): Promise<{ detail: string; user: UserProfile; guest_orders_added?: number }> {
  return apiRequest("/auth/verify-email/", {
    method: "POST",
    body: JSON.stringify({ token }),
  });
}

export async function resendVerification(email: string): Promise<{ detail: string }> {
  return apiRequest("/auth/verify-email/resend/", {
    method: "POST",
    body: JSON.stringify({ email }),
  });
}

export async function loginUser(payload: {
  email: string;
  password: string;
  totp_code?: string;
}): Promise<{ user: UserProfile }> {
  return apiRequest("/auth/login/", {
    method: "POST",
    body: JSON.stringify(payload),
  });
}

export async function logoutUser(): Promise<{ detail: string }> {
  return apiRequest("/auth/logout/", { method: "POST" });
}

export async function requestPasswordReset(email: string): Promise<{ detail: string }> {
  return apiRequest("/auth/password-reset/", {
    method: "POST",
    body: JSON.stringify({ email }),
  });
}

export async function confirmPasswordReset(payload: {
  uid: string;
  token: string;
  new_password: string;
}): Promise<{ detail: string }> {
  return apiRequest("/auth/password-reset/confirm/", {
    method: "POST",
    body: JSON.stringify(payload),
  });
}

export async function getMe(): Promise<{ user: UserProfile; mfa_required_flag: boolean }> {
  return apiRequest("/auth/me/", { method: "GET" });
}

export async function updateProfile(payload: {
  full_name?: string;
  phone?: string;
}): Promise<{ user: UserProfile }> {
  return apiRequest("/auth/me/", {
    method: "PATCH",
    body: JSON.stringify(payload),
  });
}

export async function listAddresses(): Promise<Address[]> {
  return apiRequest("/auth/addresses/", { method: "GET" });
}

export async function createAddress(payload: {
  label: string;
  recipient_name: string;
  phone: string;
  line1: string;
  line2?: string;
  city: string;
  state: string;
  pin_code: string;
  is_default?: boolean;
}): Promise<Address> {
  return apiRequest("/auth/addresses/", {
    method: "POST",
    body: JSON.stringify(payload),
  });
}

export async function updateAddress(
  id: number,
  payload: Partial<Omit<Address, "id" | "created_at" | "updated_at">>,
): Promise<Address> {
  return apiRequest(`/auth/addresses/${id}/`, { method: "PATCH", body: JSON.stringify(payload) });
}

export async function deleteAddress(id: number): Promise<void> {
  return apiRequest(`/auth/addresses/${id}/`, { method: "DELETE" });
}

export async function setupMfa(): Promise<{ secret: string; provisioning_uri: string }> {
  return apiRequest("/auth/mfa/setup/", { method: "POST" });
}

export async function enableMfa(code: string): Promise<{ user: UserProfile }> {
  return apiRequest("/auth/mfa/enable/", {
    method: "POST",
    body: JSON.stringify({ code }),
  });
}

export async function disableMfa(code: string): Promise<{ user: UserProfile }> {
  return apiRequest("/auth/mfa/disable/", {
    method: "POST",
    body: JSON.stringify({ code }),
  });
}

/** Everything we hold about the signed-in customer. */
export async function exportMyData(): Promise<Record<string, unknown>> {
  return apiRequest("/auth/me/export/", { method: "GET" });
}

/** Erases the account and signs out. Orders and invoices stay. */
export async function deleteMyAccount(password: string): Promise<{ status: string }> {
  return apiRequest("/auth/me/delete/", { method: "POST", body: JSON.stringify({ password }) });
}
