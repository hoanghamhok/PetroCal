import "dotenv/config";
import { prices } from "../lib/sync";
import { db } from "../lib/db";
prices(true)
  .then((b) => {
    console.log(b.day, b.checked, b.source, b.official);
    console.table(
      b.rates.map(({ name, prices, changes }) => ({
        name,
        region1: prices[0],
        region2: prices[1],
        change1: changes[0],
        change2: changes[1],
      })),
    );
    if (b.warning) console.warn(b.warning);
    if (b.warning) process.exitCode = 1;
  })
  .finally(() => db.$disconnect());
