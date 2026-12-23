import { test } from "node:test";
import assert from "node:assert/strict";
import { baseRate, calculate, defaults, normalize, split } from "../lib/calc";
import { provinces, zoneOf } from "../lib/prices";
import { parsePrices } from "../lib/sync";
import { readRoute } from "../lib/map";
import data from "../prisma/vehicles.json";
const v = data.find((x) => x.id === defaults.id)!;
test("100 km và định mức công bố", () => {
  const r = calculate({ ...defaults, km: 100 }, v, 20000)!;
  assert.equal(r.liters, 1.82);
  assert.equal(r.total, 36400);
  assert.equal(r.unit, 364);
});
test("Khứ hồi, chi phí định kỳ và giá cá nhân", () => {
  const r = calculate(
    { ...defaults, round: true, km: 30, rate: 2, price: 25000, trips: 2 },
    v,
    20000,
  )!;
  assert.equal(r.km, 60);
  assert.equal(r.total, 30000);
  assert.equal(r.one, 15000);
  assert.equal(r.daily, 60000);
  assert.equal(r.week, 300000);
  assert.equal(r.month, 1320000);
});
test("Định mức theo đường và xe nhập tay", () => {
  const car = data.find((v) => v.id === "toyota-vios-1-5e-cvt")!;
  assert.equal(baseRate(car, 1), 7.6);
  assert.equal(baseRate(car, 2), 4.84);
  assert.equal(baseRate(v, 1), v.combined);
  assert.equal(
    calculate({ ...defaults, rate: 2 }, undefined, 20000)?.total,
    20000,
  );
});
test("Tính ngược, có xét giao thông và tải", () => {
  for (const kind of ["bike", "car"] as const) {
    const o = { ...defaults, kind, traffic: 3, load: 25, people: 2, road: 6 };
    const forward = calculate(o, v, 21000)!;
    const r = calculate(
      { ...o, reverse: true, budget: forward.total },
      v,
      21000,
    )!;
    assert.ok(Math.abs(r.km - 50) < 1e-8);
    assert.ok(r.scenarios[4] < r.scenarios[1]);
    assert.equal(
      calculate({ ...o, peak: true }, v, 21000)?.total,
      forward.total,
    );
  }
});
test("Dữ liệu rỗng và không hợp lệ", () => {
  for (const n of [0, -5, NaN, Infinity])
    assert.equal(calculate({ ...defaults, price: n }, v), null);
  assert.equal(calculate(defaults, undefined, 21000), null);
  assert.equal(calculate(defaults, v), null);
});
test("Chia số lẻ, bảo toàn tổng và loại người lái", () => {
  assert.deepEqual(split(10001, 3, true), [3334, 3334, 3333]);
  assert.deepEqual(split(10001, 3, false), [0, 5001, 5000]);
  assert.throws(() => split(1, 1, false));
});
test("Dữ liệu xe, tìm không dấu và phân vùng", () => {
  assert.equal(normalize("Đặc biệt"), normalize("dac biet"));
  assert.equal(new Set(provinces).size, 34);
  assert.equal(zoneOf("An Giang"), 1);
  assert.equal(zoneOf("Đà Nẵng"), null);
  assert.equal(zoneOf("Hà Nội"), 0);
  assert.equal(new Set(data.map((v) => v.id)).size, data.length);
  for (const x of data) {
    assert.ok(x.combined > 0);
    assert.equal(new URL(x.source).protocol, "https:");
    if (x.cc !== null)
      assert.ok(x.cc >= (x.kind === "car" ? 300 : 30) && x.cc < 10000, x.id);
  }
});
test("Đọc bảng vùng, kiểm tra giá và ngày", () => {
  const item = (s: string) =>
    "<tr><th>" +
    s +
    "</th><td>21.000</td><td>▼ 120</td><td>21.420</td><td>▲ 20</td><td>12/03/2025</td></tr>";
  const html =
    "<table><tr><th>Vùng 1 Vùng 2 Hiệu lực</th></tr>" +
    item("Xăng E5 RON 92-II") +
    item("Dầu diesel 0,05S-II") +
    "</table>";
  const b = parsePrices(html);
  assert.equal(b.day, "2025-03-12");
  assert.deepEqual(b.rates[0].changes, [-120, 20]);
  assert.throws(() => parsePrices(html.replace("21.000", "0")));
  assert.throws(() => parsePrices(html.replace("12/03", "13/03")));
  assert.throws(() => parsePrices(""));
});
test("VIETMAP đổi mét, mili giây và thứ tự tọa độ GeoJSON", () => {
  const r = readRoute({
    paths: [
      {
        distance: 1250,
        time: 120000,
        points: {
          coordinates: [
            [105, 21],
            [106, 22],
          ],
        },
        annotations: [{ congestion: ["heavy"] }],
      },
    ],
  });
  assert.deepEqual(r.coords[0], [21, 105]);
  assert.equal(r.km, 1.25);
  assert.equal(r.minutes, 2);
  assert.equal(r.congestion, 3);
});
