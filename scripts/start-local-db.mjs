import { spawnSync } from "node:child_process";
import { existsSync, mkdirSync } from "node:fs";
import { join } from "node:path";
import dotenv from "dotenv";

function startLocalDatabase() {
  if (process.platform !== "win32" || !existsSync(".pg/PG_VERSION")) return;
  dotenv.config({
    path: [".env.development.local", ".env.local", ".env.development", ".env"],
    quiet: true,
  });
  const value = process.env.DATABASE_URL;
  if (!value || !URL.canParse(value)) return;
  const url = new URL(value);
  if (
    url.hostname !== "127.0.0.1" ||
    url.port !== "55438" ||
    url.pathname !== "/petrocal"
  )
    return;
  const ctl = join(
    process.env.ProgramFiles || "C:/Program Files",
    "PostgreSQL",
    "18",
    "bin",
    "pg_ctl.exe",
  );
  const status = spawnSync(ctl, ["-D", ".pg", "status"], {
    stdio: "ignore",
    windowsHide: true,
  });
  if (status.status === 0) return;
  if (status.status === 3) {
    mkdirSync(".tmp", { recursive: true });
    const result = spawnSync(
      ctl,
      [
        "-D",
        ".pg",
        "-l",
        ".tmp/postgres.log",
        "-o",
        "-p 55438 -h 127.0.0.1",
        "-w",
        "start",
      ],
      { stdio: "inherit", windowsHide: true },
    );
    if (result.status === 0) return;
  }
  console.warn(
    "Không thể tự bật PostgreSQL riêng. Kiểm tra PostgreSQL 18 và .tmp/postgres.log.",
  );
}

startLocalDatabase();
