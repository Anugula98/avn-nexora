/**
 * Compile-time contract between the hand-written client types in src/services and the
 * backend OpenAPI schema (src/services/generated/schema.d.ts, generated from
 * frontend/openapi/schema.yml). `npm run typecheck` fails when they disagree.
 *
 * Rule: every field a client type declares must exist on the server type, and the server's
 * value must be assignable to the client's declared type (so the client never assumes a
 * shape or nullability the backend does not promise).
 */
import type { components } from "../generated/schema";

export type Schema = components["schemas"];

type MissingOnServer<Client, Server> = Exclude<keyof Client, keyof Server>;
// A server value typed `unknown` is a raw JSONField: the schema promises no shape, so the
// client's narrower type cannot be checked. Those fields are listed in docs/TESTING.md.
type WrongType<Client, Server> = {
  [K in keyof Client & keyof Server]-?: unknown extends Server[K]
    ? never
    : Server[K] extends Client[K]
      ? never
      : K;
}[keyof Client & keyof Server];

/** `true` when Client agrees with Server; otherwise an object naming the offending keys. */
export type Agrees<Client, Server> = [MissingOnServer<Client, Server>] extends [never]
  ? [WrongType<Client, Server>] extends [never]
    ? true
    : { wrongType: WrongType<Client, Server> }
  : { missingOnServer: MissingOnServer<Client, Server> };

/** Compiles only when its argument is `true`. */
export type Expect<T extends true> = T;
