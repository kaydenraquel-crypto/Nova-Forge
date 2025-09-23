-- Nova Forge Database Initialization Script
-- This script is run when the PostgreSQL container starts for the first time

-- Create the nova_forge database (already created by POSTGRES_DB env var)
-- Additional database setup can be added here

-- Create any additional schemas if needed
-- CREATE SCHEMA IF NOT EXISTS forge_data;

-- Grant necessary permissions
GRANT ALL PRIVILEGES ON DATABASE nova_forge TO nova_forge;

-- Optional: Create additional users or roles for different environments
-- CREATE ROLE nova_forge_readonly;
-- GRANT CONNECT ON DATABASE nova_forge TO nova_forge_readonly;
-- GRANT USAGE ON SCHEMA public TO nova_forge_readonly;
-- GRANT SELECT ON ALL TABLES IN SCHEMA public TO nova_forge_readonly;

-- Set default privileges for future tables
-- ALTER DEFAULT PRIVILEGES IN SCHEMA public GRANT SELECT ON TABLES TO nova_forge_readonly;