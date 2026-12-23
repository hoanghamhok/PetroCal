import { load } from "cheerio";
import { db } from "./db";
import { type Board, rateSchema } from "./prices";
const source = "https://webgia.tv/xang-dau";
const plx = "https://www.petrolimex.com.vn/";
const clean = (s: string) => s.replace(/\s+/g, " ").trim();
function amount(s: string) {
  if (!/^[▼▲+−±-]?\s*\d{1,3}(?:\.\d{3})?$/.test(s))
    throw Error("Định dạng giá thay đổi");
  return Number(s.replace(/\D/g, "")) * (/[▼−-]/.test(s) ? -1 : 1);
}
export function parsePrices(html: string) {
  const $ = load(html);
  const table = $("table")
    .filter((_, el) => /Vùng 1.*Vùng 2.*Hiệu lực/.test(clean($(el).text())))
    .first();
  let day = "";
  const rates = [];
  for (const row of table.find("tr").toArray()) {
    const [name, v1, c1, v2, c2, date] = $(row)
      .find("th,td")
      .toArray()
      .map((e) => clean($(e).text()));
    if (!/^(Xăng|Dầu diesel) /i.test(name)) continue;
    const iso = date.split("/").reverse().join("-");
    if (
      (day && day !== iso) ||
      new Date(iso).toISOString().slice(0, 10) !== iso ||
      Date.parse(iso) > Date.now() + 7 * 3600000
    )
      throw Error("Kỳ giá không hợp lệ");
    day = iso;
    const rate = rateSchema.parse({
      name: name.replace(/^Xăng /, "").replace(/^Dầu diesel /i, "DO "),
      prices: [amount(v1), amount(v2)],
      changes: [amount(c1), amount(c2)],
    });
    if (
      rate.prices.some((p) => p < 1000 || p > 150000) ||
      rate.prices[1] < rate.prices[0]
    )
      throw Error("Giá ngoài phạm vi");
    rates.push(rate);
  }
  const order = (name: string) =>
    name.startsWith("E5")
      ? 0
      : name.includes("95-III")
        ? 1
        : name.includes("0,05S")
          ? 2
          : 3;
  if (
    !rates.some((r) => r.name.includes("RON")) ||
    !rates.some((r) => r.name.startsWith("DO")) ||
    new Set(rates.map((r) => r.name)).size !== rates.length
  )
    throw Error("Bảng giá thiếu hoặc trùng dữ liệu");
  return { day, rates: rates.sort((a, b) => order(a.name) - order(b.name)) };
}
async function html(url: string) {
  const res = await fetch(url, {
    cache: "no-store",
    signal: AbortSignal.timeout(9500),
  });
  if (!res.ok) throw Error("HTTP " + res.status);
  return res.text();
}
async function pull(): Promise<Board> {
  const [raw, home] = await Promise.all([html(source), html(plx)]);
  const { day, rates } = parsePrices(raw);
  const $ = load(home);
  const href = $('a[href*="petrolimex-dieu-chinh-gia-xang-dau-tu-"]')
    .first()
    .attr("href");
  const official = href ? new URL(href, plx) : null;
  if (
    !official ||
    official.origin !== new URL(plx).origin ||
    !official.pathname.includes(day.split("-").reverse().join("-"))
  )
    throw Error("Kỳ giá chưa khớp thông cáo Petrolimex");
  const data = { day, rates, source, official: official.toString() };
  const latest = await db.pricePeriod
    .findFirst({ orderBy: { day: "desc" } })
    .catch(() => null);
  if (latest && latest.day > day) throw Error("Kỳ giá cũ");
  const saved = await db.pricePeriod
    .upsert({
      where: { day },
      create: data,
      update: { ...data, checked: new Date() },
    })
    .catch(() => null);
  if (!saved)
    return {
      ...data,
      checked: new Date().toISOString(),
      warning: "Đã lấy giá mới, nhưng chưa lưu được lịch sử vào cơ sở dữ liệu.",
    };
  return { ...data, checked: saved.checked.toISOString() };
}
export const interval = 30 * 60 * 1000;
let recent: Board | undefined;
let pending: Promise<Board> | undefined;
let attempted = 0;
export async function prices(force = false): Promise<Board> {
  if (pending) return pending;
  if (!force && recent && Date.now() - attempted < interval) return recent;
  attempted = Date.now();
  pending = pull()
    .catch(async (error) => {
      console.warn("Đồng bộ giá:", error.message);
      const last = await db.pricePeriod
        .findFirst({ orderBy: { day: "desc" } })
        .catch(() => null);
      if (last)
        return {
          ...last,
          rates: rateSchema.array().parse(last.rates),
          checked: last.checked.toISOString(),
          warning: "Chưa đồng bộ được. Giá lưu gần nhất có thể đã cũ.",
        };
      return {
        ...(recent ?? {
          day: "",
          source,
          checked: "",
          rates: [],
          official: null,
        }),
        warning: "Chưa cập nhật được giá. Bạn có thể nhập giá thủ công.",
      };
    })
    .then((board) => (recent = board))
    .finally(() => {
      pending = undefined;
    });
  return pending;
}
