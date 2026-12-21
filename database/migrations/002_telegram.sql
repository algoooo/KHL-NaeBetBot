BEGIN;
ALTER TABLE "user" ADD COLUMN last_bonus date;
ALTER TABLE match ADD COLUMN khl_id integer UNIQUE,
    ALTER COLUMN home_team TYPE varchar(255),
    ALTER COLUMN guest_team TYPE varchar(255);
COMMIT;
