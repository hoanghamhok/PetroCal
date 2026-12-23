import "dotenv/config";
import { prices } from "../lib/sync";
import { db } from "../lib/db";
prices(true)
  .then((b) => {
    console.log(b);
    if (b.warning) process.exitCode = 1;
  })
  .finally(() => db.$disconnect());
