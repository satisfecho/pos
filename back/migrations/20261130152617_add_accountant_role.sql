-- Migration 20261130152617: Add user_role value 'accountant'
-- Reports-only staff role (#474): view/export reports, no order or settings writes.

ALTER TYPE user_role ADD VALUE IF NOT EXISTS 'accountant';
