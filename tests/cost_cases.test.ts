import { test } from "node:test";
import assert from "node:assert/strict";
import { calculate, defaults, roads, traffic } from "../lib/calc";
import cases from "./cost_cases.json";

// api/cost.py lặp lại công thức này cho trợ lý AI. Hai bên dùng chung một bộ đáp án.
test("Công thức chi phí khớp với bộ đáp án dùng chung với API", () => {
  for (const { name, input, expected } of cases) {
    const i = { ...{ road: "Hỗn hợp", traffic: "Bình thường" }, ...input };
    const options = {
      ...defaults,
      kind: input.kind as "bike" | "car",
      rateSource: "reference" as const,
      price: input.price,
      rate: input.base,
      km: input.km,
      round: "round_trip" in input,
      road: roads.indexOf(i.road),
      traffic: traffic.indexOf(i.traffic),
      people: "people" in input ? input.people! : 1,
      load: "load_kg" in input ? input.load_kg! : 0,
      ac: "air_con" in input,
    };
    const result = calculate(options, undefined)!;
    for (const key of ["km", "rate", "liters", "total"] as const)
      assert.ok(Math.abs(result[key] - expected[key]) < 1e-6, `${name}: ${key}`);
  }
});
