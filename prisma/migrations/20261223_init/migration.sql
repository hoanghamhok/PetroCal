-- CreateSchema
CREATE SCHEMA IF NOT EXISTS "public";

-- CreateTable
CREATE TABLE "Vehicle" (
    "id" TEXT NOT NULL,
    "kind" TEXT NOT NULL,
    "brand" TEXT NOT NULL,
    "model" TEXT NOT NULL,
    "version" TEXT,
    "year" INTEGER,
    "cc" DOUBLE PRECISION,
    "tank" DOUBLE PRECISION,
    "fuel" TEXT NOT NULL,
    "combined" DOUBLE PRECISION NOT NULL,
    "urban" DOUBLE PRECISION,
    "extra" DOUBLE PRECISION,
    "source" TEXT NOT NULL,
    "checked" TEXT NOT NULL,

    CONSTRAINT "Vehicle_pkey" PRIMARY KEY ("id")
);

-- CreateTable
CREATE TABLE "PricePeriod" (
    "day" TEXT NOT NULL,
    "checked" TIMESTAMP(3) NOT NULL,
    "source" TEXT NOT NULL,
    "official" TEXT,
    "rates" JSONB NOT NULL,

    CONSTRAINT "PricePeriod_pkey" PRIMARY KEY ("day")
);

-- CreateIndex
CREATE INDEX "Vehicle_brand_model_idx" ON "Vehicle"("brand", "model");
