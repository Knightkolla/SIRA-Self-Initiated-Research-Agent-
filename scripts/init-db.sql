-- Initialize SIRA database with required extensions and basic setup

-- Enable required PostgreSQL extensions
CREATE EXTENSION IF NOT EXISTS "uuid-ossp";
CREATE EXTENSION IF NOT EXISTS "pg_trgm";
CREATE EXTENSION IF NOT EXISTS "btree_gin";

-- Create basic tables that will be managed by Alembic migrations
-- This is just for initial setup, actual schema will be in migrations

-- Create a basic health check table
CREATE TABLE IF NOT EXISTS system_health (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    service_name VARCHAR(50) NOT NULL,
    status VARCHAR(20) NOT NULL DEFAULT 'healthy',
    last_check TIMESTAMP WITH TIME ZONE DEFAULT NOW(),
    metadata JSONB DEFAULT '{}'::jsonb
);

-- Insert initial health check record
INSERT INTO system_health (service_name, status) 
VALUES ('database', 'healthy') 
ON CONFLICT DO NOTHING;