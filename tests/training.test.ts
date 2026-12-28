import { test } from "node:test";
import assert from "node:assert/strict";
import { measuredRate } from "../lib/fill-ups";
import { benchmark, hybrid } from "../lib/engine";
import { calculate, defaults, normalize } from "../lib/calc";
import { buildIndex } from "../lib/catalogue";
import models from "../models/engine.json";
import evaluation from "../models/evaluation.json";
import { bundledVehicles } from "../lib/vehicles";

test("Đo theo tổng số lít và km, loại các quãng trùng và mẫu lỗi", () => {
  const first = { from: 0, to: 100, liters: 2 };
  const second = { from: 100, to: 400, liters: 9 };
  assert.deepEqual(measuredRate([first, second]), {
    km: 400,
    liters: 11,
    rate: 2.75,
  });
  assert.equal(measuredRate([first, { ...second, from: 90 }]), null);
  for (const invalid of [
    { from: 110 },
    { to: 0 },
    { liters: 0 },
    { liters: NaN },
    { from: -10 },
    { liters: 120 },
  ]) {
    assert.equal(measuredRate([{ ...first, ...invalid }]), null);
  }
  assert.equal(measuredRate([]), null);
});
test("Mức đo không bị cộng hao mòn lần hai hay đổi theo kịch bản", () => {
  for (const kind of ["bike", "car"] as const) {
    const measured = {
      ...defaults,
      kind,
      rate: 2.75,
      rateSource: "measured" as const,
      condition: 2,
      traffic: 4,
      load: 40,
      people: 2,
      ac: true,
      style: 2,
      road: 6,
      km: 100,
    };
    const cost = calculate(measured, undefined, 20000)!;
    assert.equal(cost.rate, 2.75);
    assert.equal(cost.total, 55000);
    const reverse = calculate(
      { ...measured, budget: cost.total, reverse: true },
      undefined,
      20000,
    )!;
    assert.equal(reverse.km, 100);
    assert.deepEqual(reverse.scenarios, []);
  }
  assert.equal(
    calculate({ ...defaults, rate: 2, condition: 2 }, undefined, 20000)?.rate,
    2,
  );
  assert.equal(
    calculate(
      { ...defaults, rate: 2, rateSource: "reference", condition: 2 },
      undefined,
      20000,
    )?.rate,
    2.18,
  );
});
test("Mỗi dòng xe chỉ xuất hiện ở một tập kiểm thử. Mô hình bị chặn khi thiếu mẫu", () => {
  for (const kind of ["bike", "car"] as const) {
    const r = evaluation[kind],
      m = models[kind];
    const names = r.folds.flatMap((f) => f.testFamilies);
    assert.equal(names.length, r.families);
    assert.equal(new Set(names).size, names.length);
    assert.equal(
      r.folds.reduce((s, f) => s + f.accepted, 0),
      r.accepted,
    );
    assert.equal(m.engines.length, r.families);
    assert.ok(r.comparison.points > 0 && r.comparison.points <= r.accepted);
    assert.ok(r.comparison.beforeMAE > 0 && r.comparison.afterMAE > 0);
    assert.ok(m.mae < m.baseline);
    const cc = kind === "bike" ? 110 : 1500;
    const est = benchmark(m, cc)!;
    assert.ok(est.support >= 4 && est.low < est.rate && est.rate < est.high);
    for (const n of [0, NaN, 1, 999999]) assert.equal(benchmark(m, n), null);
    assert.equal(benchmark({ ...m, engines: [[cc], [cc], [cc]] }, cc), null);
    assert.equal(benchmark({ ...m, mae: m.baseline }, cc), null);
  }
  assert.equal(evaluation.bike.years2006to2018, null);
  assert.equal(evaluation.bike.years1990to2005, null);
  assert.ok(evaluation.car.years1990to2005.testedFamilies > 0);
  assert.ok(evaluation.car.comparison2006to2018.families > 0);
  assert.equal(evaluation.reasons.unspecifiedCycle, 2);
  assert.equal(evaluation.diesel.status, "insufficientFamilies");
  assert.equal(benchmark(null, 1400), null);
  for (const version of ["HEV", "600hL", "e:HEV", "350e", "Hybrid", "PHEV"])
    assert.equal(hybrid({ model: "test", version }), true);
});
test("Hiệu chỉnh theo hãng chỉ áp dụng khi mô hình dùng và hãng đủ mẫu", async () => {
  const m = { ...models.car, useBrand: true, brandEffects: { ford: 0.1 } };
  const plain = benchmark(m, 1500)!;
  const ford = benchmark(m, 1500, "ford")!;
  const near = (a: number, b: number) => assert.ok(Math.abs(a / b - 1) < 1e-9);
  near(ford.rate, plain.rate * Math.exp(0.1));
  near(ford.high / ford.low, plain.high / plain.low);
  // Tên thuộc tính có sẵn của object không được nhầm thành tên hãng.
  for (const brand of ["", "toyota", "constructor"])
    assert.equal(benchmark(m, 1500, brand)!.rate, plain.rate);
  assert.equal(
    benchmark({ ...m, useBrand: false }, 1500, "ford")!.rate,
    plain.rate,
  );
  // Ứng dụng tra hệ số bằng normalize(tên hãng), nên khóa phải viết giống vậy.
  const brands = new Set(
    (await bundledVehicles()).map((v) => normalize(v.brand)),
  );
  for (const kind of ["bike", "car"] as const) {
    const names = Object.keys(models[kind].brandEffects);
    assert.ok(names.length > 0 && names.every((name) => brands.has(name)));
  }
});
test("Đối soát tập huấn luyện và cô lập bản ghi năm 0", async () => {
  const data = await bundledVehicles();
  const count =
    Object.values(evaluation.reasons).reduce((s, n) => s + n, 0) +
    evaluation.car.rows +
    evaluation.bike.rows +
    evaluation.diesel.rows;
  assert.equal(count, data.length);
  assert.equal(evaluation.records, data.length);
  const index = buildIndex(data);
  const ids = new Set(index.map((x) => x.vehicle.id));
  assert.ok(evaluation.quarantine.every((id) => !ids.has(id)));
  assert.ok(index.every((x) => x.vehicle.year !== 0));
});
