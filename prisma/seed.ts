import "dotenv/config";
import { db } from "../lib/db";
import { bundledVehicles } from "../lib/vehicles";
import { prices } from "../lib/sync";
async function run() {
  const vehicles = await bundledVehicles();
  await db.$executeRaw`
   INSERT INTO "Vehicle"
   SELECT * FROM jsonb_populate_recordset(NULL::"Vehicle", ${JSON.stringify(vehicles)}::jsonb)
   ON CONFLICT ("id") DO UPDATE SET
     "kind"=EXCLUDED."kind", "brand"=EXCLUDED."brand", "model"=EXCLUDED."model",
     "version"=EXCLUDED."version", "year"=EXCLUDED."year", "cc"=EXCLUDED."cc",
     "tank"=EXCLUDED."tank", "fuel"=EXCLUDED."fuel", "combined"=EXCLUDED."combined",
     "urban"=EXCLUDED."urban", "extra"=EXCLUDED."extra", "source"=EXCLUDED."source",
     "checked"=EXCLUDED."checked"
 `;
  console.log("Đã nhập", vehicles.length, "xe");
  const b = await prices(true);
  console.log(b.warning ?? "Đã đồng bộ giá kỳ " + b.day);
}
run().finally(() => db.$disconnect());
