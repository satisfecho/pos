-- Migration 20261205090000: Tenant MCP integration keys (#494)
-- Description: Optional MCP server keys (hashed secrets), scopes, audit log, tenant enable flags
-- Date: 2026-12-05 09:00:00

ALTER TABLE tenant
    ADD COLUMN IF NOT EXISTS mcp_enabled BOOLEAN NOT NULL DEFAULT FALSE;

ALTER TABLE tenant
    ADD COLUMN IF NOT EXISTS mcp_admin_may_manage_keys BOOLEAN NOT NULL DEFAULT TRUE;

CREATE TABLE IF NOT EXISTS tenant_mcp_key (
    id SERIAL PRIMARY KEY,
    tenant_id INTEGER NOT NULL REFERENCES tenant(id) ON DELETE CASCADE,
    name VARCHAR(120) NOT NULL DEFAULT 'MCP key',
    scope VARCHAR(32) NOT NULL DEFAULT 'mcp:read',
    token_hash VARCHAR(64) NOT NULL,
    token_prefix VARCHAR(16) NOT NULL,
    created_by_user_id INTEGER REFERENCES "user"(id) ON DELETE SET NULL,
    last_used_at TIMESTAMP WITH TIME ZONE,
    revoked_at TIMESTAMP WITH TIME ZONE,
    created_at TIMESTAMP WITH TIME ZONE NOT NULL DEFAULT NOW(),
    CONSTRAINT uq_tenant_mcp_key_token_hash UNIQUE (token_hash)
);

CREATE INDEX IF NOT EXISTS idx_tenant_mcp_key_tenant
    ON tenant_mcp_key (tenant_id, created_at DESC);

CREATE INDEX IF NOT EXISTS idx_tenant_mcp_key_tenant_active
    ON tenant_mcp_key (tenant_id)
    WHERE revoked_at IS NULL;

CREATE TABLE IF NOT EXISTS tenant_mcp_audit (
    id SERIAL PRIMARY KEY,
    tenant_id INTEGER NOT NULL REFERENCES tenant(id) ON DELETE CASCADE,
    key_id INTEGER REFERENCES tenant_mcp_key(id) ON DELETE SET NULL,
    tool_name VARCHAR(64) NOT NULL DEFAULT '',
    args_summary VARCHAR(500) NOT NULL DEFAULT '',
    client_ip VARCHAR(64),
    success BOOLEAN NOT NULL DEFAULT TRUE,
    error_message VARCHAR(300),
    created_at TIMESTAMP WITH TIME ZONE NOT NULL DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS idx_tenant_mcp_audit_tenant_created
    ON tenant_mcp_audit (tenant_id, created_at DESC);

CREATE INDEX IF NOT EXISTS idx_tenant_mcp_audit_key_created
    ON tenant_mcp_audit (key_id, created_at DESC);
