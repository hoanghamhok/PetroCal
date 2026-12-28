import { mock, test } from "node:test";
import assert from "node:assert/strict";
import { db } from "../lib/db";
import { announcement, prices } from "../lib/sync";

const plx = "https://www.petrolimex.com.vn";
const path = (time: string) =>
  "/ndi/thong-cao-bao-chi/petrolimex-dieu-chinh-gia-xang-dau-tu-" +
  time +
  ".html";
const link = (href: string) => `<a href="${href}">Thông cáo</a>`;
const at = (time: string) => Date.parse(time + ":00+07:00");

test("Chọn thông cáo có hiệu lực muộn nhất, không theo thứ tự trên trang", () => {
  const old = link(path("15-gio-00-phut-ngay-17-12-2026"));
  const morning = link(path("8-gio-30-phut-ngay-24-12-2026"));
  const latest = path("15-gio-00-phut-ngay-24-12-2026");
  const now = at("2026-12-24T15:00");
  for (const home of [
    old + morning + link(latest),
    link(latest) + morning + old,
  ])
    assert.equal(announcement(home, "2026-12-24", now), plx + latest);
});
test("Bỏ qua liên kết của trang khác hoặc sai định dạng", () => {
  const good = path("15-gio-00-phut-ngay-24-12-2026");
  const home = [
    "https://example.com" + path("15-gio-00-phut-ngay-31-12-2026"),
    path("24-gio-00-phut-ngay-25-12-2026"),
    path("15-gio-ngay-31-12-2026"),
    good,
  ].map(link);
  assert.equal(
    announcement(home.join(""), "2026-12-24", at("2026-12-31T23:00")),
    plx + good,
  );
});
test("Từ chối bảng giá lệch ngày thông cáo hoặc chưa tới giờ hiệu lực", () => {
  const home = link(path("15-gio-00-phut-ngay-24-12-2026"));
  const check = (day: string, now: string, html = home) =>
    announcement(html, day, at(now));
  assert.throws(() => check("2026-12-17", "2026-12-24T16:00"), /chưa khớp/);
  assert.throws(() => check("2026-12-24", "2026-12-24T16:00", ""), /chưa khớp/);
  assert.throws(
    () => check("2026-12-24", "2026-12-24T14:59"),
    /chưa có hiệu lực/,
  );
});
test("Giữ giá mới trong bộ nhớ khi database chỉ có kỳ cũ", async () => {
  const row = (name: string, day: string) =>
    `<tr><td>${name}</td><td>21.000</td><td>▼ 120</td><td>21.420</td><td>▲ 20</td><td>${day}</td></tr>`;
  const site = (day: string) => (url: string) =>
    new Response(
      url.startsWith(plx)
        ? link(path("15-gio-00-phut-ngay-" + day.replaceAll("/", "-")))
        : "<table><tr><th>Vùng 1 Vùng 2 Hiệu lực</th></tr>" +
            row("Xăng E5 RON 92-II", day) +
            row("Dầu diesel 0,05S-II", day) +
            "</table>",
    );
  let answer = site("13/03/2025");
  mock.method(console, "warn", () => {});
  mock.method(globalThis, "fetch", async (url: string) => answer(url));
  const offline = async () => {
    throw Error("offline");
  };
  let findFirst: () => Promise<unknown> = offline;
  Object.defineProperty(db, "pricePeriod", {
    value: { upsert: offline, findFirst: () => findFirst() },
  });

  // Lấy được giá nhưng không lưu được.
  const fresh = await prices(true);
  assert.equal(fresh.day, "2025-03-13");
  assert.match(fresh.warning!, /chưa lưu được/);

  // Database hoạt động lại nhưng chỉ có kỳ trước, còn trang giá thì lỗi.
  findFirst = async () => ({
    ...fresh,
    day: "2025-03-06",
    checked: new Date(),
  });
  answer = () => new Response("", { status: 500 });
  const kept = await prices(true);
  assert.equal(kept.day, "2025-03-13");
  assert.match(kept.warning!, /bộ nhớ/);

  // Trang giá trả về kỳ cũ hơn cũng không được ghi đè.
  answer = site("06/03/2025");
  assert.equal((await prices(true)).day, "2025-03-13");
});
