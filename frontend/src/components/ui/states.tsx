import { SignInLink } from "@/components/account/SignInLink";
import type { ReactNode } from "react";
import { Button, buttonVariants } from "./button";
import { icons, type LucideIcon } from "./icons";

interface StateProps {
  icon: LucideIcon;
  title: string;
  text?: string;
  /** What to do next: a Button or a Link. */
  children?: ReactNode;
  heading?: "h1" | "h2" | "h3";
}

function State({ icon: Icon, title, text, children, heading: Heading = "h2", role }: StateProps & { role?: "alert" }) {
  return (
    <div role={role} className="grid justify-items-center gap-3 rounded-lg border border-border bg-surface px-5 py-12 text-center">
      <span className="grid size-12 place-items-center rounded-lg bg-muted text-primary"><Icon size={24} aria-hidden="true" /></span>
      <Heading className="text-xl font-bold">{title}</Heading>
      {text && <p className="max-w-prose text-muted-foreground">{text}</p>}
      {children && <div className="mt-2 flex flex-wrap justify-center gap-3">{children}</div>}
    </div>
  );
}

/** There is nothing here yet. Give the customer a next step. */
export function EmptyState(props: StateProps) {
  return <State {...props} />;
}

/** The content could not be loaded. */
export function ErrorState({ title = "This could not be loaded", text = "Please try again in a moment.", onRetry, children, heading }: {
  title?: string;
  text?: string;
  onRetry?: () => void;
  children?: ReactNode;
  heading?: StateProps["heading"];
}) {
  return (
    <State icon={icons.warning} title={title} text={text} heading={heading} role="alert">
      {(onRetry || children) && <>{onRetry && <Button onClick={onRetry}>Try again</Button>}{children}</>}
    </State>
  );
}

/** For a page that needs an account. `what` completes "Sign in to …". */
export function SignInNeeded({ what, heading }: { what: string; heading?: StateProps["heading"] }) {
  return (
    <State icon={icons.account} title={`Sign in to ${what}`} heading={heading}>
      <SignInLink className={buttonVariants()}>Sign in</SignInLink>
      <SignInLink to="/register" className={buttonVariants({ variant: "outline" })}>Create account</SignInLink>
    </State>
  );
}
