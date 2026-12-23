import { PrismaClient } from "@prisma/client";
import { PrismaPg } from "@prisma/adapter-pg";
const globalDb = globalThis as typeof globalThis & { db?: PrismaClient };
export const db = (globalDb.db ??= new PrismaClient({
  adapter: new PrismaPg({
    connectionString: process.env.DATABASE_URL,
    connectionTimeoutMillis: 2500,
    max: 4,
  }),
}));
