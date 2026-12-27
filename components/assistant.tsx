"use client";
import { useEffect, useRef, useState, type FormEvent } from "react";
import { ExternalLink, SendHorizontal } from "lucide-react";
import type { Reply } from "@/app/api/chat/route";
import { Button } from "./ui/button";

export type Turn = { question: string; reply?: Reply; error?: string };
const examples = [
  "Air Blade 2019 đi 300 km hết bao nhiêu tiền?",
  "Xe gia đình 5 chỗ mới mua thì bao lâu phải đăng kiểm?",
  "Giá dầu diesel ở Nghệ An hôm nay là bao nhiêu?",
];

function Sources({ list }: { list: Reply["sources"] }) {
  return (
    <ul className="chat-sources">
      {list.map((s) => {
        const place = [s.section, s.page && "trang " + s.page]
          .filter(Boolean)
          .join(", ");
        // Trình duyệt mở PDF đúng trang nhờ phần #page ở cuối đường dẫn.
        const url = s.page ? s.url + "#page=" + s.page : s.url;
        return (
          <li key={url + s.title}>
            <a href={url} target="_blank" rel="noreferrer">
              {s.title} <ExternalLink />
            </a>
            {place && <small>{place}</small>}
          </li>
        );
      })}
    </ul>
  );
}

export function Assistant({
  turns,
  update,
}: {
  turns: Turn[];
  update: (change: (turns: Turn[]) => Turn[]) => void;
}) {
  const [draft, setDraft] = useState("");
  const end = useRef<HTMLDivElement>(null);
  const last = turns.at(-1);
  const busy = !!last && !last.reply && !last.error;
  useEffect(() => {
    end.current?.scrollIntoView({ block: "nearest" });
  }, [turns]);

  async function ask(question: string) {
    if (busy || question.trim().length < 2) return;
    setDraft("");
    update((old) => [...old, { question }]);
    const finish = (result: Partial<Turn>) =>
      update((old) => [...old.slice(0, -1), { question, ...result }]);
    try {
      const res = await fetch("/api/chat", {
        method: "POST",
        headers: { "content-type": "application/json" },
        body: JSON.stringify({ question }),
      });
      const data = await res.json();
      finish(res.ok ? { reply: data } : { error: data.error });
    } catch {
      finish({ error: "Mất kết nối, bạn thử lại nhé." });
    }
  }
  function submit(e: FormEvent) {
    e.preventDefault();
    ask(draft);
  }

  return (
    <div className="chat">
      <div
        className="chat-turns"
        role="log"
        aria-label="Các câu hỏi đã trả lời"
      >
        {!turns.length && (
          <div className="stack">
            <p className="note">
              Hỏi về mức tiêu hao, giá xăng dầu, tiền xăng của chuyến đi hoặc
              quy định đăng kiểm. Mỗi câu được trả lời riêng, trợ lý không nhớ
              câu trước.
            </p>
            {examples.map((x) => (
              <Button key={x} variant="outline" onClick={() => ask(x)}>
                {x}
              </Button>
            ))}
          </div>
        )}
        {turns.map((t, i) => (
          <div className="chat-turn" key={i}>
            <p className="chat-question">{t.question}</p>
            {t.reply && (
              <div className="chat-answer">
                <p>{t.reply.answer}</p>
                {!!t.reply.sources.length && <Sources list={t.reply.sources} />}
              </div>
            )}
            {t.error && (
              <p role="alert" className="warning">
                {t.error}
              </p>
            )}
            {!t.reply && !t.error && (
              <p className="note" role="status">
                Đang tra cứu, thường mất khoảng 10 giây…
              </p>
            )}
          </div>
        ))}
        <div ref={end} />
      </div>
      <form className="chat-form" onSubmit={submit}>
        <input
          className="standalone"
          aria-label="Câu hỏi"
          placeholder="Nhập câu hỏi…"
          enterKeyHint="send"
          maxLength={500}
          value={draft}
          onChange={(e) => setDraft(e.target.value)}
        />
        <Button
          aria-label="Gửi"
          disabled={busy || draft.trim().length < 2}
          type="submit"
        >
          <SendHorizontal size={18} />
        </Button>
      </form>
      <p className="note">
        Câu trả lời do AI viết từ dữ liệu của PetroCal, có thể sai. Hãy mở nguồn
        để kiểm tra khi cần chắc chắn.
      </p>
    </div>
  );
}
