-- Run once on the previous PostgreSQL schema. Review historical bets after backfill.
BEGIN;
ALTER TYPE "Bet type" RENAME VALUE 'TOTAL_MORE' TO 'TOTAL_OVER';
ALTER TYPE "Bet type" RENAME VALUE 'TOTAL_LESS' TO 'TOTAL_UNDER';
CREATE TYPE "Bet status" AS ENUM ('LOST', 'PENDING', 'WON');
ALTER TABLE bet ADD COLUMN status "Bet status" NOT NULL DEFAULT 'PENDING';
COMMIT;
