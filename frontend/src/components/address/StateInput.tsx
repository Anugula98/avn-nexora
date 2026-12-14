"use client";

import { useId, useState } from "react";
import { Input } from "@/components/ui/input";
import { apiRequest } from "@/services/api";

/** State field that suggests the official names. The backend checks the value, as GST depends on it. */
export function StateInput(props: React.ComponentProps<typeof Input>) {
  const listId = useId();
  const [states, setStates] = useState<string[] | null>(null);

  function loadStates() {
    if (states) return;
    setStates([]);
    apiRequest<{ state_name: string }[]>("/tax/jurisdictions/").then(
      (rows) => setStates(rows.map((row) => row.state_name).sort()),
      () => setStates(null), // typing still works; try again on the next focus
    );
  }

  return (
    <>
      <Input {...props} list={listId} autoComplete="address-level1" onFocus={loadStates} />
      <datalist id={listId}>{states?.map((name) => <option key={name} value={name} />)}</datalist>
    </>
  );
}
