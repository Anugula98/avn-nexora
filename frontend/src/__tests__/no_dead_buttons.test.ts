/**
 * Guard: every button must do something. A JSX <button>/<Button> needs an onClick, must
 * submit a form (type="submit", or no type inside a <form>), wrap a link (asChild), or get
 * its props from a spread. Anything else renders a control that does nothing. A button
 * nested inside a link is also rejected: style the link with `buttonVariants` instead.
 */
import fs from "node:fs";
import path from "node:path";
import ts from "typescript";
import { describe, expect, it } from "vitest";

const SRC = path.resolve(__dirname, "..");

function sourceFiles(dir: string, out: string[] = []): string[] {
  for (const name of fs.readdirSync(dir)) {
    const full = path.join(dir, name);
    if (fs.statSync(full).isDirectory()) {
      if (!/node_modules|generated|__tests__|[\\/]test$/.test(full)) sourceFiles(full, out);
    } else if (name.endsWith(".tsx") && !name.includes(".test.")) {
      out.push(full);
    }
  }
  return out;
}

export function findDeadButtons(file: string, text: string): string[] {
  const sf = ts.createSourceFile(file, text, ts.ScriptTarget.Latest, true, ts.ScriptKind.TSX);
  const found: string[] = [];
  const visit = (node: ts.Node) => {
    if (ts.isJsxOpeningElement(node) || ts.isJsxSelfClosingElement(node)) {
      const tag = node.tagName.getText(sf);
      if (tag === "button" || tag === "Button") {
        const attrs = new Map<string, string>();
        let spread = false;
        for (const attr of node.attributes.properties) {
          if (ts.isJsxSpreadAttribute(attr)) spread = true;
          else attrs.set(attr.name.getText(sf), attr.initializer?.getText(sf) ?? "true");
        }
        let inForm = false;
        let inLink = false;
        for (let p: ts.Node | undefined = node.parent; p; p = p.parent) {
          const parentTag = ts.isJsxElement(p) ? p.openingElement.tagName.getText(sf) : "";
          if (parentTag === "form") inForm = true;
          if (parentTag === "Link" || parentTag === "a") inLink = true;
        }
        if (inLink) {
          // A button inside a link is invalid HTML: two controls for one action.
          const line = sf.getLineAndCharacterOfPosition(node.getStart()).line + 1;
          found.push(`${path.relative(SRC, file)}:${line} <${tag}> inside a link`);
          return;
        }
        const type = attrs.get("type") ?? "";
        const works =
          attrs.has("onClick") ||
          type.includes("submit") ||
          attrs.has("asChild") ||
          attrs.has("formAction") ||
          spread ||
          (inForm && !attrs.has("type"));
        if (!works) {
          const line = sf.getLineAndCharacterOfPosition(node.getStart()).line + 1;
          found.push(`${path.relative(SRC, file)}:${line} <${tag}>`);
        }
      }
    }
    ts.forEachChild(node, visit);
  };
  visit(sf);
  return found;
}

describe("no button that does nothing", () => {
  it("detects a dead button (guard self-test)", () => {
    const dead = findDeadButtons("x.tsx", 'export const A = () => <Button type="button">Go</Button>;');
    expect(dead).toHaveLength(1);
    const live = findDeadButtons("y.tsx", "export const B = () => <form><Button>Save</Button></form>;");
    expect(live).toHaveLength(0);
    const nested = findDeadButtons("z.tsx", 'export const C = () => <Link href="/x"><Button>Go</Button></Link>;');
    expect(nested).toEqual(["z.tsx:1 <Button> inside a link"].map((s) => s.replace("z.tsx", path.relative(SRC, "z.tsx"))));
  });

  it("finds none in the app", () => {
    const dead = sourceFiles(SRC).flatMap((f) => findDeadButtons(f, fs.readFileSync(f, "utf8")));
    expect(dead).toEqual([]);
  });
});
