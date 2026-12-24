import { z } from "zod";

export const fillUp = z
  .object({
    from: z.number().min(0).max(9999999),
    to: z.number().positive().max(9999999),
    liters: z.number().positive().max(5000),
  })
  .refine(
    ({ from, to, liters }) => to > from && (liters * 100) / (to - from) <= 100,
  );

export type FillUp = z.infer<typeof fillUp>;
export const historySchema = z
  .array(fillUp)
  .max(500)
  .refine((entries) =>
    entries.every((e, i) => !i || e.from >= entries[i - 1].to),
  );

export function measuredRate(entries: FillUp[]) {
  if (!entries.length || !historySchema.safeParse(entries).success) return null;
  const km = entries.reduce((s, e) => s + (e.to - e.from), 0);
  const liters = entries.reduce((s, e) => s + e.liters, 0);
  return { km, liters, rate: (100 * liters) / km };
}
export const logKey = (id: string) => "petrocal-fills-" + id;

export function loadHistory(id: string) {
  return historySchema.parse(
    JSON.parse(localStorage.getItem(logKey(id)) ?? "[]"),
  );
}
