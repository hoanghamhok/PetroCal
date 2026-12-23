-- A model or registration year does not imply a measured consumption rate.
ALTER TABLE "Vehicle" ALTER COLUMN "combined" DROP NOT NULL;
