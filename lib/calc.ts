import { z } from "zod";
import type { Vehicle } from "@prisma/client";
export const traffic = [
  "Thông thoáng",
  "Bình thường",
  "Đông xe",
  "Ùn tắc",
  "Ùn tắc nghiêm trọng",
];
export const roads = [
  "Hỗn hợp",
  "Nội đô",
  "Ngoại thành",
  "Quốc lộ",
  "Cao tốc",
  "Nông thôn",
  "Đèo núi",
];
const index = (max: number) => z.number().int().min(0).max(max);
const positive = (max: number) => z.number().positive().max(max);
export const options = z.object({
  id: z.string(),
  kind: z.enum(["bike", "car"]),
  name: z.string().max(90),
  fuel: z.string(),
  province: z.string(),
  zone: index(1),
  reverse: z.boolean(),
  round: z.boolean(),
  km: positive(100000),
  budget: positive(1e10),
  rate: positive(100).nullable(),
  rateSource: z.enum(["manual", "measured", "reference"]).optional(),
  engineCc: positive(10000).optional(),
  price: positive(1e6).nullable(),
  road: index(6),
  traffic: index(4),
  peak: z.boolean(),
  people: index(60).positive(),
  load: index(10000),
  ac: z.boolean(),
  condition: index(2),
  style: index(2),
  trips: index(100).positive(),
  days: index(7).positive(),
  month: index(31).positive(),
});
export type Options = z.infer<typeof options>;
export const defaults: Options = {
  id: "honda-vision-2025",
  kind: "bike",
  name: "",
  fuel: "E5 RON 92-II",
  province: "TP. Hồ Chí Minh",
  zone: 0,
  reverse: false,
  round: false,
  km: 50,
  budget: 50000,
  rate: null,
  rateSource: "manual",
  price: null,
  road: 0,
  traffic: 1,
  peak: false,
  people: 1,
  load: 0,
  ac: false,
  condition: 0,
  style: 0,
  trips: 1,
  days: 5,
  month: 22,
};
// Kịch bản minh họa. Không nhân thêm giờ cao điểm nếu đã chọn mật độ giao thông.
const estimates = {
  bike: {
    traffic: [0.97, 1, 1.08, 1.17, 1.29],
    slope: 1.16,
    perKg: 0.0008,
    condition: [1, 1.04, 1.09],
    style: [1, 0.95, 1.1],
  },
  car: {
    traffic: [0.96, 1, 1.1, 1.23, 1.4],
    slope: 1.19,
    perKg: 0.0003,
    condition: [1, 1.05, 1.12],
    style: [1, 0.94, 1.13],
  },
};
export function baseRate(v: Vehicle | undefined, road: number) {
  return (
    (road === 1 ? v?.urban : [2, 3, 4].includes(road) ? v?.extra : null) ??
    v?.combined
  );
}
export function calculate(o: Options, v: Vehicle | undefined, listed?: number) {
  const price = o.price ?? listed,
    base = o.rate ?? baseRate(v, o.road);
  if (!options.safeParse(o).success || !price || price < 0 || !base || base < 0)
    return null;
  const config = estimates[o.kind];
  const factors = {
    traffic: config.traffic[o.traffic],
    terrain: o.road === 6 ? config.slope : 1,
    load: 1 + Math.min(0.25, ((o.people - 1) * 60 + o.load) * config.perKg),
    // Direct readings already include the engine's present condition.
    condition:
      o.rate !== null && o.rateSource !== "reference"
        ? 1
        : config.condition[o.condition],
    style: config.style[o.style],
    ac: o.kind === "car" && o.ac ? 1.06 : 1,
  };
  const measured = o.rate !== null && o.rateSource === "measured";
  if (measured) {
    for (const name of Object.keys(factors) as (keyof typeof factors)[])
      factors[name] = 1;
  }
  const rate = Object.values(factors).reduce((a, b) => a * b, base);
  const unit = (price * rate) / 100;
  const km = o.reverse ? o.budget / unit : o.km * (o.round ? 2 : 1);
  const liters = o.reverse ? o.budget / price : (km * rate) / 100;
  const total = o.reverse ? o.budget : km * unit;
  const one = o.reverse || o.round ? total / 2 : total;
  const daily = total * o.trips;
  return {
    base,
    factors,
    rate,
    km,
    liters,
    total,
    one,
    unit,
    daily,
    week: daily * o.days,
    month: daily * o.month,
    scenarios: measured
      ? []
      : config.traffic.map((t) => (km * factors.traffic) / t),
  };
}
export function split(amount: number, count: number, driver: boolean) {
  if (
    !Number.isInteger(count) ||
    count < 2 ||
    count > 60 ||
    amount < 0 ||
    !Number.isFinite(amount)
  )
    throw Error("Dữ liệu chia tiền không hợp lệ");
  const n = count - Number(!driver),
    sum = Math.round(amount);
  return Array.from({ length: count }, (_, i) =>
    !driver && i === 0
      ? 0
      : Math.floor(sum / n) + Number(i - Number(!driver) < sum % n),
  );
}
export const fmt = (n: number, digits = 2) =>
  n.toLocaleString("vi-VN", { maximumFractionDigits: digits });
export const money = (n: number) => fmt(n, 0) + " ₫";
// Preserve the ID of a previously listed car after matching the exact trim
// to a model-year specification table.
export const listingOnly = (v: Vehicle) =>
  v.id.startsWith("ad-") &&
  !(
    v.source.startsWith("https://bonbanh.com/thong-so-ky-thuat-xe-") &&
    v.source.endsWith("-nam-" + v.year)
  );

export const vehicleYear = (v: Vehicle) => {
  if (!v.year) return "";
  if (v.id.startsWith("launch-")) return "Ra mắt " + v.year;
  if (/^(vr|press)-/.test(v.id)) return "Công bố " + v.year;
  if (v.id.startsWith("dk-")) return "Đăng ký " + v.year;
  if (listingOnly(v)) return v.year + " theo tin đăng";
  return String(v.year);
};
export const title = (v: Vehicle) =>
  [v.brand, v.model, v.version, vehicleYear(v)].filter(Boolean).join(" ");
export const normalize = (s: string) =>
  s
    .toLowerCase()
    .normalize("NFD")
    .replace(/\p{Diacritic}/gu, "")
    .replaceAll("đ", "d")
    .replace(/[^a-z0-9]/g, "");
