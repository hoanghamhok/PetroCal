import { test } from "node:test";
import assert from "node:assert/strict";
import { buildIndex, searchVehicles, pageSize } from "../lib/catalogue";
import { calculate, defaults, vehicleYear } from "../lib/calc";
import { bundledVehicles } from "../lib/vehicles";

const rows = bundledVehicles();
const index = rows.then(buildIndex);

test("Xe đời sâu có thể tìm theo năm, tách năm ra mắt khỏi đời xe", async () => {
  const all = await index;
  for (const q of ["Dream 1997", "1997 Dream"]) {
    const v = searchVehicles(all, "bike", q).vehicles[0];
    assert.equal(v.model, "Super Dream");
    assert.equal(vehicleYear(v), "Ra mắt 1997");
    assert.equal(v.cc, 97);
    assert.equal(v.combined, null);
  }
  assert.equal(searchVehicles(all, "bike", "1999 Sirius").vehicles[0].cc, 105);
  assert.equal(searchVehicles(all, "car", "Camry 1990").vehicles[0].cc, 1998);
  assert.equal(searchVehicles(all, "car", "1990 Camry", "", "1991").total, 0);
});

test("Không sao chép số liệu giữa các phiên bản cùng dung tích", async () => {
  const cars = searchVehicles(await index, "car", "Morning 2005").vehicles;
  const get = (version: string) => cars.find((v) => v.version === version)!;
  assert.equal(get("Van 1.0 AT").combined, 6.45);
  assert.equal(get("Van 1.0 MT").combined, 5.46);
  assert.equal(get("LX 1.0 MT").combined, null);
  assert.equal(get("LX 1.0 MT").tank, 35);
  assert.ok(cars.every((v) => v.cc === 999));
  const items = await rows;
  for (const id of ["vr-1640", "vr-1641"])
    assert.equal(items.find((v) => v.id === id)?.brand, "Honda");
  const vision = items.find((v) => v.id === "vr-2229")!;
  assert.equal(vision.cc, 109.5);
  assert.equal(vision.combined, 1.85);
  assert.ok(vision.source.includes("/Attachments/2229/"));
  const prado = items.find(
    (v) =>
      v.id.startsWith("ad-") &&
      v.model === "Prado" &&
      v.year === 2016 &&
      v.version === "TXL 2.7L",
  )!;
  assert.equal(vehicleYear(prado), "2016");
  assert.equal(prado.combined, 11.4);
});

test("Có dữ liệu từ 2006, định danh duy nhất và nguồn đi kèm", async () => {
  const data = await rows;
  assert.equal(new Set(data.map((v) => v.id)).size, data.length);
  for (const v of data) {
    assert.ok(v.model && v.brand && v.source.startsWith("https://"), v.id);
    assert.ok(v.combined === null || v.combined > 0, v.id);
    if (["Ford", "Mitsubishi", "Mercedes-Benz"].includes(v.brand))
      assert.equal(v.kind, "car", v.id);
  }
  for (const kind of ["car", "bike"]) {
    const r = searchVehicles(await index, kind, "");
    assert.equal(r.vehicles.length, pageSize);
    for (let y = 2006; y <= 2026; y++)
      assert.ok(r.years.includes(String(y)), kind + " " + y);
  }
});

test("Gõ đời trước hoặc sau tên xe và ưu tiên xe có thông số", async () => {
  const all = await index;
  for (const q of ["2006 innova g", "INNOVA G 2006", "Innova 2006 Toyota G"]) {
    const v = searchVehicles(all, "car", q).vehicles[0];
    assert.equal(v.model, "Innova");
    assert.equal(v.version, "G");
    assert.equal(v.year, 2006);
    assert.equal(v.combined, 9.5);
  }
  assert.equal(
    searchVehicles(all, "bike", "innova 2006").vehicles[0].kind,
    "car",
  );
  assert.equal(searchVehicles(all, "bike", "innova 2006", "Honda").total, 0);
  assert.equal(searchVehicles(all, "car", "Fadil").vehicles[0].combined, 5.85);
});

test("Từ viết tắt, bộ lọc kết hợp và năm công bố", async () => {
  const all = await index;
  assert.equal(
    searchVehicles(all, "bike", "ab 2019").vehicles[0].model,
    "Air Blade",
  );
  assert.match(
    searchVehicles(all, "bike", "ex 2006").vehicles[0].model,
    /exciter/i,
  );
  const matches = searchVehicles(all, "bike", "vision", "Honda", "202");
  assert.ok(matches.total > 0);
  assert.ok(
    matches.vehicles.every(
      (v) => v.brand === "Honda" && String(v.year).startsWith("202"),
    ),
  );
  assert.equal(
    vehicleYear((await rows).find((v) => v.id === "vr-2229")!),
    "Công bố 2022",
  );
});

test("Năm đăng ký và mức tiêu hao tự nhập được phân biệt", async () => {
  const v = searchVehicles(await index, "bike", "wave 2006", "Honda")
    .vehicles[0];
  assert.equal(vehicleYear(v), "Đăng ký 2006");
  assert.equal(v.combined, null);
  assert.equal(calculate(defaults, v, 20000), null);
  assert.equal(calculate({ ...defaults, rate: 2 }, v, 20000)?.total, 20000);
});

test("Phân trang không lặp, phân biệt tên Peugeot 2008 và năm", async () => {
  const all = await index;
  const first = searchVehicles(all, "car", "");
  const next = searchVehicles(all, "car", "", "", "", pageSize);
  assert.equal(next.total, first.total);
  assert.equal(
    new Set([...first.vehicles, ...next.vehicles].map((v) => v.id)).size,
    2 * pageSize,
  );
  const peugeot = searchVehicles(all, "car", "peugeot 2008");
  assert.ok(peugeot.vehicles.length);
  assert.equal(peugeot.vehicles[0].model, "2008");
  assert.equal(
    searchVehicles(all, "bike", "wave 2006", "Honda", "2025").total,
    0,
  );
});
