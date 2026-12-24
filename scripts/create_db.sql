-- CREATEDB lets pytest create its temporary test database.
CREATE ROLE analytics LOGIN CREATEDB PASSWORD :'app_password';
CREATE DATABASE analytics OWNER analytics;
