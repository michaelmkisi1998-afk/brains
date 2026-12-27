-- Run once for each database server, by its owner, before the first migration.
-- Set passwords separately. Never write them here.
CREATE ROLE brains_app LOGIN NOBYPASSRLS;
CREATE ROLE brains_privacy LOGIN NOBYPASSRLS;
