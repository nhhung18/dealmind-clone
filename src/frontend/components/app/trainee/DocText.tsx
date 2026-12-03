import { Fragment, type ReactNode } from "react";

/** Chữ đậm `**x**` và mã `` `x` `` trong một dòng. */
function inline(text: string): ReactNode[] {
  return text.split(/(\*\*[^*]+\*\*|`[^`]+`)/g).map((part, i) => {
    if (part.startsWith("**") && part.endsWith("**")) return <b key={i} className="font-semibold text-ink">{part.slice(2, -2)}</b>;
    if (part.startsWith("`") && part.endsWith("`")) return <code key={i} className="rounded bg-mist px-1 font-mono text-[14px]">{part.slice(1, -1)}</code>;
    return <Fragment key={i}>{part}</Fragment>;
  });
}

const cells = (row: string) => row.trim().replace(/^\||\|$/g, "").split("|").map((c) => c.trim());

/**
 * Hiển thị văn bản tài liệu (Markdown đơn giản do backend ghép từ các đoạn đã lập chỉ mục):
 * tiêu đề, gạch đầu dòng, danh sách số, bảng và đoạn văn. Không dùng thư viện Markdown.
 */
export default function DocText({ text }: { text: string }) {
  const lines = text.split("\n");
  const blocks: ReactNode[] = [];
  for (let i = 0; i < lines.length; i++) {
    const line = lines[i];
    if (!line.trim()) continue;
    const heading = line.match(/^(#{1,3})\s+(.*)$/);
    if (heading) {
      const size = ["text-[23px]", "text-[19px]", "text-[17px]"][heading[1].length - 1];
      blocks.push(<h3 key={i} className={`mt-5 mb-2 font-display font-bold text-ink first:mt-0 ${size}`}>{inline(heading[2])}</h3>);
      continue;
    }
    if (line.startsWith("|")) {
      const rows: string[] = [];
      while (i < lines.length && lines[i].startsWith("|")) rows.push(lines[i++]);
      i--;
      const [head, ...body] = rows.filter((r) => !/^\|[\s:|-]+\|$/.test(r));
      blocks.push(
        <div key={i} className="my-3 overflow-x-auto rounded-lg border border-line">
          <table className="w-full border-collapse text-[14px]">
            <thead className="bg-mist">
              <tr>{cells(head).map((c, j) => <th key={j} className="border-b border-line px-3 py-2 text-left font-semibold text-ink">{inline(c)}</th>)}</tr>
            </thead>
            <tbody>
              {body.map((r, k) => (
                <tr key={k}>{cells(r).map((c, j) => <td key={j} className="border-b border-line-soft px-3 py-2 text-ink2">{inline(c)}</td>)}</tr>
              ))}
            </tbody>
          </table>
        </div>,
      );
      continue;
    }
    const bullet = line.match(/^\s*([-*]|\d+\.)\s+(.*)$/);
    if (bullet) {
      const numbered = /\d/.test(bullet[1]);
      blocks.push(
        <p key={i} className="my-1.5 flex gap-2 text-[14px] leading-[1.7] text-ink2 max-w-[72ch]">
          <span aria-hidden="true" className={numbered ? "min-w-[1.5em] font-mono text-[14px] leading-[1.95] text-muted tabular-nums" : "text-muted"}>
            {numbered ? bullet[1] : "•"}
          </span>
          <span>{inline(bullet[2])}</span>
        </p>,
      );
      continue;
    }
    blocks.push(<p key={i} className="my-2.5 text-[14px] leading-[1.7] text-ink2 max-w-[72ch]">{inline(line)}</p>);
  }
  return <div>{blocks}</div>;
}
