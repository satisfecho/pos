-- Migration 20261130171827: Tenant reservation agent Settings toggles (#466)
-- Description: Productize LiveKit reservation voice/chat agent with per-tenant enablement
-- Date: 2026-11-30 17:18:27
-- Master toggle default off; chat/voice default on (effective only when master is on).

ALTER TABLE tenant
ADD COLUMN IF NOT EXISTS reservation_agent_enabled BOOLEAN NOT NULL DEFAULT FALSE;

ALTER TABLE tenant
ADD COLUMN IF NOT EXISTS reservation_agent_chat_enabled BOOLEAN NOT NULL DEFAULT TRUE;

ALTER TABLE tenant
ADD COLUMN IF NOT EXISTS reservation_agent_voice_enabled BOOLEAN NOT NULL DEFAULT TRUE;
