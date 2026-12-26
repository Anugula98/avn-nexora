"use client";

import { useState, type ComponentProps } from "react";
import { Input } from "@/components/ui/input";

/** A password box with a button that shows what was typed. Put it in a Field. */
export function PasswordInput(props: Omit<ComponentProps<typeof Input>, "type">) {
  const [shown, setShown] = useState(false);
  return (
    <div className="pg-password">
      <Input {...props} type={shown ? "text" : "password"} autoCapitalize="none" spellCheck={false} />
      <button type="button" aria-pressed={shown} onClick={() => setShown(!shown)}>
        {shown ? "Hide" : "Show"}<span className="sr-only"> what you typed</span>
      </button>
    </div>
  );
}
