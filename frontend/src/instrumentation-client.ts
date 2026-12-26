import { reportError } from "@/lib/reportError";
import { showFocused } from "@/lib/showFocused";

// Runs before the page becomes interactive. Errors that React catches come from app/error.tsx.
window.addEventListener("error", (event) => reportError(event.error));
window.addEventListener("unhandledrejection", (event) => reportError(event.reason));
document.addEventListener("focusin", showFocused);
