import assert from "node:assert/strict";
import { createServer } from "node:http";
import type { AddressInfo } from "node:net";
import test, { after, before } from "node:test";
import { POST } from "../app/api/chat/route";

const reply = {
  answer: "Hết 106.863 đ.",
  refused: false,
  sources: [{ title: "Giá xăng dầu", url: "https://webgia.tv/xang-dau" }],
};
let received = "",
  answer: { status: number; body: unknown };
// Đóng vai API Python.
const api = createServer(async (req, res) => {
  received = "";
  for await (const part of req) received += part;
  res.writeHead(answer.status, { "content-type": "application/json" });
  res.end(JSON.stringify(answer.body));
});
before(async () => {
  await new Promise<void>((done) => api.listen(0, "127.0.0.1", done));
  const { port } = api.address() as AddressInfo;
  process.env.ASSISTANT_URL = "http://127.0.0.1:" + port;
});
after(() => api.close());

function ask(body: unknown, headers: Record<string, string> = {}) {
  answer = { status: 200, body: reply };
  return POST(
    new Request("http://localhost/api/chat", {
      method: "POST",
      headers: { "content-type": "application/json", ...headers },
      body: JSON.stringify(body),
    }),
  );
}

test("Chuyển câu hỏi tới API Python và chỉ trả về các trường đã kiểm tra", async () => {
  const pending = ask({ question: "  Air Blade đi 300 km?  ", admin: true });
  answer.body = { ...reply, tools: ["nội bộ"] };
  const res = await pending;
  assert.equal(res.status, 200);
  assert.deepEqual(await res.json(), reply);
  assert.deepEqual(JSON.parse(received), { question: "Air Blade đi 300 km?" });
});

test("Từ chối câu hỏi sai và trang web khác", async () => {
  assert.equal((await ask({ question: "?" })).status, 400);
  assert.equal((await ask({ question: "a".repeat(501) })).status, 400);
  const other = { "sec-fetch-site": "cross-site" };
  assert.equal((await ask({ question: "Giá xăng?" }, other)).status, 403);
});

test("Không để lộ lỗi hoặc đường dẫn lạ từ API Python", async () => {
  let pending = ask({ question: "Giá xăng?" });
  answer = { status: 500, body: { detail: "mật khẩu" } };
  let res = await pending;
  assert.equal(res.status, 502);
  assert.doesNotMatch(await res.text(), /mật khẩu/);
  pending = ask({ question: "Giá xăng?" });
  const url = "javascript:alert(1)";
  answer.body = { ...reply, sources: [{ title: "x", url }] };
  res = await pending;
  assert.equal(res.status, 502);
});

test("Giới hạn 20 câu hỏi mỗi phút", async () => {
  const statuses = [];
  for (let i = 0; i < 21; i++)
    statuses.push((await ask({ question: "Giá xăng?" })).status);
  assert.equal(statuses[0], 200);
  assert.equal(statuses.at(-1), 429);
});
