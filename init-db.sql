-- Database initialization script
-- This will be run when the PostgreSQL container starts

-- Enable required extensions
CREATE EXTENSION IF NOT EXISTS "uuid-ossp";

-- Create database if it doesn't exist (this is typically not needed as it's created by env vars)
-- CREATE DATABASE orders_db;

-- The database user and password are created automatically by the postgres image
-- using the POSTGRES_USER and POSTGRES_PASSWORD environment variables
