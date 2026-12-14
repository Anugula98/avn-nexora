/**
 * Compile-time contract between the hand-written client types in src/services and the
 * backend OpenAPI schema (src/services/generated/schema.d.ts, generated from
 * frontend/openapi/schema.yml). `npm run typecheck` fails when they disagree.
 *
 * Rule: every field a client type declares must exist on the server type, and the server's
 * value must be assignable to the client's declared type (so the client never assumes a
 * shape or nullability the backend does not promise).
 */
import type { components, paths } from "../generated/schema";

export type Schema = components["schemas"];

type SuccessBody<Operation> = Operation extends { responses: infer Responses }
  ? {
      [Status in keyof Responses & (200 | 201)]: Responses[Status] extends {
        content: { "application/json": infer Body };
      } ? Body : never;
    }[keyof Responses & (200 | 201)]
  : never;

/**
 * The success body one endpoint sends. Prefer this over a schema name: it also fails when the
 * endpoint starts to answer with something else, or stops publishing a shape.
 */
export type ResponseOf<
  Path extends keyof paths,
  Method extends "get" | "post" | "delete" = "get",
> = SuccessBody<paths[Path][Method]>;

/** One row of an endpoint that answers with a list. */
export type RowOf<
  Path extends keyof paths,
  Method extends "get" | "post" | "delete" = "get",
> = ResponseOf<Path, Method> extends readonly (infer Row)[] ? Row : never;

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
export type Agrees<Client, Server> = string extends keyof Server
  // A free-form object, or no body at all: the endpoint publishes nothing to check against.
  ? { untypedOnServer: true }
  : [MissingOnServer<Client, Server>] extends [never]
  ? [WrongType<Client, Server>] extends [never]
    ? true
    : { wrongType: WrongType<Client, Server> }
  : { missingOnServer: MissingOnServer<Client, Server> };

/** Compiles only when its argument is `true`. */
export type Expect<T extends true> = T;
