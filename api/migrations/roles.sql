-- Run once for each database server, by its owner, before the first migration.
-- Set passwords separately. Never write them here.
CREATE ROLE brains_app LOGIN NOBYPASSRLS;
CREATE ROLE brains_privacy LOGIN NOBYPASSRLS;
-- The owner's look at a project. It can read and never write, whatever the code asks.
CREATE ROLE brains_viewer LOGIN NOBYPASSRLS;
ALTER ROLE brains_viewer SET default_transaction_read_only = on;
-- The nightly backup. It must see every row, so row security does not hold it back, but it can only
-- read. "python migrate.py" lets it read each new table.
CREATE ROLE brains_backup LOGIN BYPASSRLS;
ALTER ROLE brains_backup SET default_transaction_read_only = on;
