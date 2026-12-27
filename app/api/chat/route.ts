import { z } from "zod";

const question = z.object({ question: z.string().trim().min(2).max(500) });
const reply = z.object({
  answer: z.string(),
  refused: z.boolean(),
  sources: z.array(
    z.object({
      title: z.string(),
      url: z.url({ protocol: /^https?$/ }),
      section: z.string().nullish(),
      page: z.number().nullish(),
    }),
  ),
});
export type Reply = z.infer<typeof reply>;

let windowStart = 0,
  count = 0;
const error = (status: number, message: string) =>
  Response.json({ error: message }, { status });

// Trình duyệt không gọi thẳng API Python: ở đây giới hạn số câu hỏi và giấu địa chỉ thật.
export async function POST(req: Request) {
  const base = process.env.ASSISTANT_URL;
  if (!base) return error(503, "Trợ lý chưa được bật.");
  if (
    req.headers.get("sec-fetch-site") === "cross-site" ||
    !req.headers.get("content-type")?.includes("application/json")
  )
    return error(403, "Yêu cầu không hợp lệ.");
  const parsed = question.safeParse(await req.json().catch(() => null));
  if (!parsed.success) return error(400, "Câu hỏi cần dài từ 2 đến 500 ký tự.");
  if (Date.now() - windowStart > 60000) {
    windowStart = Date.now();
    count = 0;
  }
  if (++count > 20)
    return error(429, "Có quá nhiều câu hỏi, bạn thử lại sau một phút.");
  try {
    const res = await fetch(new URL("/chat", base), {
      method: "POST",
      headers: { "content-type": "application/json" },
      body: JSON.stringify(parsed.data),
      signal: AbortSignal.timeout(90000),
      cache: "no-store",
    });
    if (!res.ok) return error(502, "Trợ lý đang bận, bạn thử lại sau.");
    return Response.json(reply.parse(await res.json()));
  } catch {
    return error(502, "Không kết nối được với trợ lý.");
  }
}
