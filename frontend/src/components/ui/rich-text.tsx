import type { ReactNode } from "react";
import Link from "next/link";

const INLINE = /\*\*(.+?)\*\*|\*(\S(?:.*?\S)?)\*|\[([^\]]+)\]\(([^)\s]+)\)/g;

/** Bold, italic and links. Everything else, HTML included, stays plain text. */
function inline(text: string): ReactNode {
  const parts: ReactNode[] = [];
  let end = 0;
  for (const match of text.matchAll(INLINE)) {
    const [whole, bold, italic, label, href] = match;
    parts.push(text.slice(end, match.index));
    if (bold) parts.push(<strong key={match.index}>{inline(bold)}</strong>);
    else if (italic) parts.push(<em key={match.index}>{inline(italic)}</em>);
    else if (/^\/(?!\/)/.test(href)) parts.push(<Link key={match.index} href={href}>{label}</Link>);
    else if (/^(https?:\/\/|mailto:|tel:)/i.test(href)) parts.push(<a key={match.index} href={href}>{label}</a>);
    else parts.push(whole);
    end = match.index + whole.length;
  }
  parts.push(text.slice(end));
  return parts;
}

const isBullet = (line: string) => /^\s*[-*]\s+/.test(line);
const isNumber = (line: string) => /^\s*\d+[.)]\s+/.test(line);
const isRow = (line: string) => /^\s*\|.*\|\s*$/.test(line);
const isHeading = (line: string) => /^#{1,6}\s+/.test(line);
const isQuote = (line: string) => /^>/.test(line);
const cells = (line: string) => line.trim().slice(1, -1).split("|").map((cell) => cell.trim());

function toBlocks(text: string, title?: string): ReactNode[] {
  const lines = text.replace(/\r\n?/g, "\n").split("\n");
  const blocks: ReactNode[] = [];
  let at = 0;
  const take = (test: (line: string) => boolean) => {
    const from = at;
    while (at < lines.length && test(lines[at])) at += 1;
    return lines.slice(from, at);
  };
  while (at < lines.length) {
    const line = lines[at];
    const key = at;
    if (!line.trim()) { at += 1; continue; }
    if (isHeading(line)) {
      at += 1;
      const words = line.replace(/^#+\s+/, "").trim();
      if (words === title) continue;
      const Heading = /^#{1,2}\s/.test(line) ? "h2" : "h3"; // the page title is the only h1
      blocks.push(<Heading key={key}>{inline(words)}</Heading>);
    } else if (isBullet(line)) {
      blocks.push(<ul key={key}>{take(isBullet).map((item, index) => <li key={index}>{inline(item.replace(/^\s*[-*]\s+/, ""))}</li>)}</ul>);
    } else if (isNumber(line)) {
      blocks.push(<ol key={key} start={parseInt(line, 10)}>{take(isNumber).map((item, index) => <li key={index}>{inline(item.replace(/^\s*\d+[.)]\s+/, ""))}</li>)}</ol>);
    } else if (isQuote(line)) {
      blocks.push(<blockquote key={key}>{inline(take(isQuote).map((item) => item.replace(/^>\s?/, "")).join("\n"))}</blockquote>);
    } else if (isRow(line)) {
      const [head, ...rows] = take(isRow).map(cells).filter((row) => !row.every((cell) => /^:?-+:?$/.test(cell)));
      if (!head) continue;
      blocks.push(
        <div key={key} role="region" aria-label={`Table: ${head.join(", ")}`} tabIndex={0} className="overflow-x-auto">
          <table>
            <thead><tr>{head.map((cell, index) => <th key={index} scope="col">{inline(cell)}</th>)}</tr></thead>
            <tbody>{rows.map((row, index) => <tr key={index}>{row.map((cell, column) => <td key={column}>{inline(cell)}</td>)}</tr>)}</tbody>
          </table>
        </div>,
      );
    } else {
      const words = take((next) => !!next.trim() && !isHeading(next) && !isBullet(next) && !isNumber(next) && !isQuote(next) && !isRow(next));
      blocks.push(<p key={key}>{inline(words.join("\n"))}</p>);
    }
  }
  return blocks;
}

/**
 * Text that staff write in Django admin, with the simple marks of Markdown: # headings, - lists,
 * 1. lists, > quotes, | tables |, **bold**, *italic* and [links](/shop). Line breaks are kept.
 */
export function RichText({ text, title }: { text: string; /** Left out when the text starts with it again. */ title?: string }) {
  return <div className="rich-text">{toBlocks(text, title)}</div>;
}
