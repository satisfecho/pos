import {
  Component,
  inject,
  OnInit,
  signal,
  computed,
  ChangeDetectionStrategy,
} from '@angular/core';
import { CommonModule } from '@angular/common';
import { FormsModule } from '@angular/forms';
import { TranslatePipe, TranslateDirective } from '@ngx-translate/core';
import { ApiService, McpAuditEvent, McpKey, McpSettings } from '../services/api.service';

/** Active first; then last_used_at desc (never/null last); then created_at desc. */
export function sortMcpKeys(rows: McpKey[]): McpKey[] {
  return [...rows].sort((a, b) => {
    if (a.active !== b.active) {
      return a.active ? -1 : 1;
    }
    const au = a.last_used_at ? Date.parse(a.last_used_at) : 0;
    const bu = b.last_used_at ? Date.parse(b.last_used_at) : 0;
    if (au !== bu) {
      return bu - au;
    }
    const ac = a.created_at ? Date.parse(a.created_at) : 0;
    const bc = b.created_at ? Date.parse(b.created_at) : 0;
    return bc - ac;
  });
}

@Component({
  selector: 'app-mcp-settings',
  standalone: true,
  imports: [CommonModule, FormsModule, TranslatePipe, TranslateDirective],
  changeDetection: ChangeDetectionStrategy.OnPush,
  template: `
    <div class="section" data-testid="settings-mcp-section">
      <div class="section-header">
        <h2>{{ 'SETTINGS.MCP_TITLE' | translate }}</h2>
        <p>{{ 'SETTINGS.MCP_SUBTITLE' | translate }}</p>
        <div class="agents-block" data-testid="mcp-supported-agents">
          <p class="hint agents-heading">{{ 'SETTINGS.MCP_AGENTS_HEADING' | translate }}</p>
          <ul class="agent-list">
            <li data-testid="mcp-agents-oss">{{ 'SETTINGS.MCP_AGENTS_OSS' | translate }}</li>
            <li data-testid="mcp-agents-commercial">
              {{ 'SETTINGS.MCP_AGENTS_COMMERCIAL' | translate }}
            </li>
          </ul>
        </div>
      </div>

      @if (loading()) {
        <p class="hint">{{ 'COMMON.LOADING' | translate }}</p>
      } @else if (settings()) {
        @if (!settings()!.platform_enabled) {
          <p class="hint warn" data-testid="mcp-platform-disabled">
            {{ 'SETTINGS.MCP_PLATFORM_DISABLED' | translate }}
          </p>
        }

        <div class="form-group">
          <label class="chk">
            <input
              type="checkbox"
              [ngModel]="settings()!.mcp_enabled"
              (ngModelChange)="toggleEnabled($event)"
              [disabled]="!settings()!.can_manage_keys || saving()"
              data-testid="mcp-enabled-toggle"
            />
            <span>{{ 'SETTINGS.MCP_ENABLE' | translate }}</span>
          </label>
          <small class="hint">{{ 'SETTINGS.MCP_ENABLE_HINT' | translate }}</small>
        </div>

        <div class="form-group">
          <label class="chk">
            <input
              type="checkbox"
              [ngModel]="settings()!.mcp_admin_may_manage_keys"
              (ngModelChange)="toggleAdminManage($event)"
              [disabled]="!isOwner() || saving()"
              data-testid="mcp-admin-manage-toggle"
            />
            <span>{{ 'SETTINGS.MCP_ADMIN_MAY_MANAGE' | translate }}</span>
          </label>
        </div>

        <div class="form-card url-card">
          <strong>{{ 'SETTINGS.MCP_SERVER_URL' | translate }}</strong>
          <code class="mono wrap" data-testid="mcp-server-url">{{ settings()!.server_url }}</code>
          <p class="hint" data-testid="mcp-transport-note">
            <strong>{{ 'SETTINGS.MCP_TRANSPORT_LABEL' | translate }}:</strong>
            {{ 'SETTINGS.MCP_TRANSPORT_STREAMABLE' | translate }}.
            {{ 'SETTINGS.MCP_TRANSPORT_NOTE' | translate }}
          </p>
          <p class="hint">{{ 'SETTINGS.MCP_SERVER_URL_HINT' | translate }}</p>
          @if (settings()?.rate_limits; as rl) {
            <p class="hint" data-testid="mcp-rate-limits">
              {{
                'SETTINGS.MCP_RATE_LIMITS'
                  | translate
                    : {
                        keyMin: rl.per_key_per_minute,
                        keyHour: rl.per_key_per_hour,
                        tenantMin: rl.per_tenant_per_minute,
                      }
              }}
            </p>
          }
        </div>

        @if (settings()!.can_manage_keys) {
          <div class="form-card create-card" data-testid="mcp-create-key">
            <h3>{{ 'SETTINGS.MCP_CREATE_KEY' | translate }}</h3>
            <div class="form-row">
              <label>
                <span>{{ 'SETTINGS.MCP_KEY_NAME' | translate }}</span>
                <input type="text" [(ngModel)]="newName" name="mcpNewName" maxlength="120" />
              </label>
              <label>
                <span>{{ 'SETTINGS.MCP_KEY_SCOPE' | translate }}</span>
                <select [(ngModel)]="newScope" name="mcpNewScope" data-testid="mcp-key-scope">
                  <option value="mcp:read">{{ 'SETTINGS.MCP_SCOPE_READ' | translate }}</option>
                  <option value="mcp:write_menu">{{ 'SETTINGS.MCP_SCOPE_WRITE_MENU' | translate }}</option>
                </select>
              </label>
              <button
                type="button"
                class="btn btn-primary"
                [disabled]="creating() || !settings()!.mcp_enabled"
                (click)="createKey()"
                data-testid="mcp-create-btn"
              >
                {{ creating() ? ('COMMON.SAVING' | translate) : ('SETTINGS.MCP_CREATE_KEY' | translate) }}
              </button>
            </div>
            <p class="hint" data-testid="mcp-scope-hint">{{ 'SETTINGS.MCP_SCOPE_HINT' | translate }}</p>
            @if (!settings()!.mcp_enabled) {
              <p class="hint warn">{{ 'SETTINGS.MCP_ENABLE_FIRST' | translate }}</p>
            }
          </div>
        }

        @if (revealedToken()) {
          <div class="form-card token-once" data-testid="mcp-token-once">
            <p class="warn">{{ 'SETTINGS.MCP_TOKEN_ONCE' | translate }}</p>
            <code class="mono wrap">{{ revealedToken() }}</code>
            <div class="btn-row">
              <button type="button" class="btn btn-secondary" (click)="copyText(revealedToken()!)">
                {{ 'SETTINGS.MCP_COPY_TOKEN' | translate }}
              </button>
              @if (revealedConfigJson()) {
                <button type="button" class="btn btn-secondary" (click)="copyText(revealedConfigJson()!)">
                  {{ 'SETTINGS.MCP_COPY_CONFIG' | translate }}
                </button>
              }
              <button type="button" class="btn btn-secondary" (click)="clearReveal()">
                {{ 'COMMON.CLOSE' | translate }}
              </button>
            </div>
            @if (revealedConfigJson()) {
              <pre class="mono config-pre" data-testid="mcp-client-config">{{ revealedConfigJson() }}</pre>
            }
          </div>
        }

        <h3>{{ 'SETTINGS.MCP_KEYS' | translate }}</h3>
        @if (keys().length === 0) {
          <p class="hint">{{ 'SETTINGS.MCP_KEYS_EMPTY' | translate }}</p>
        } @else {
          <ul class="key-list" data-testid="mcp-key-list">
            @for (k of activeKeys(); track k.id) {
              <li data-testid="mcp-key-active">
                <div>
                  <strong>{{ k.name }}</strong>
                  <span class="hint"> · {{ k.scope }} · {{ k.token_prefix }}…</span>
                  <div class="hint">
                    {{ 'SETTINGS.MCP_LAST_USED' | translate }}:
                    {{ k.last_used_at ? (k.last_used_at | date: 'medium') : ('SETTINGS.MCP_NEVER' | translate) }}
                  </div>
                </div>
                @if (settings()!.can_manage_keys) {
                  <div class="btn-row">
                    <button type="button" class="btn btn-sm btn-secondary" (click)="rotateKey(k)">
                      {{ 'SETTINGS.MCP_ROTATE' | translate }}
                    </button>
                    <button type="button" class="btn btn-sm btn-secondary" (click)="revokeKey(k)">
                      {{ 'SETTINGS.MCP_REVOKE' | translate }}
                    </button>
                  </div>
                }
              </li>
            }
            @if (revokedKeys().length > 0) {
              <li class="revoked-heading" data-testid="mcp-revoked-heading">
                <strong>{{ 'SETTINGS.MCP_REVOKED_HEADING' | translate }}</strong>
              </li>
              @for (k of revokedKeys(); track k.id) {
                <li class="revoked" data-testid="mcp-key-revoked">
                  <div>
                    <strong>{{ k.name }}</strong>
                    <span class="hint"> · {{ k.scope }} · {{ k.token_prefix }}…</span>
                    <span class="bad"> {{ 'SETTINGS.MCP_REVOKED' | translate }}</span>
                    <div class="hint">
                      {{ 'SETTINGS.MCP_LAST_USED' | translate }}:
                      {{ k.last_used_at ? (k.last_used_at | date: 'medium') : ('SETTINGS.MCP_NEVER' | translate) }}
                    </div>
                  </div>
                </li>
              }
            }
          </ul>
        }

        <h3>{{ 'SETTINGS.MCP_ACTIVITY' | translate }}</h3>
        <button type="button" class="btn btn-sm btn-secondary" (click)="loadActivity()" [disabled]="loadingActivity()">
          {{ 'SETTINGS.MCP_REFRESH_ACTIVITY' | translate }}
        </button>
        @if (activity().length === 0) {
          <p class="hint">{{ 'SETTINGS.MCP_ACTIVITY_EMPTY' | translate }}</p>
        } @else {
          <ul class="activity-list" data-testid="mcp-activity-list">
            @for (e of activity(); track e.id) {
              <li>
                <span [class.ok]="e.success" [class.bad]="!e.success">{{ e.tool_name || '—' }}</span>
                <span class="hint"> · {{ e.created_at | date: 'short' }} · key {{ e.key_id }}</span>
                @if (e.args_summary) {
                  <div class="hint mono">{{ e.args_summary }}</div>
                }
                @if (!e.success && e.error_message) {
                  <div class="bad">{{ e.error_message }}</div>
                }
              </li>
            }
          </ul>
        }

        @if (error()) {
          <p class="field-error">{{ error() }}</p>
        }
        @if (copied()) {
          <p class="hint saved">{{ 'SETTINGS.MCP_COPIED' | translate }}</p>
        }
      }
    </div>
  `,
  styles: [
    `
      .chk {
        display: flex;
        align-items: center;
        gap: 0.5rem;
      }
      .agents-block {
        margin-top: 0.75rem;
      }
      .agents-heading {
        margin-bottom: 0.25rem;
        font-weight: 600;
      }
      .agent-list {
        margin: 0;
        padding-left: 1.25rem;
        color: var(--color-muted, #666);
        font-size: 0.9rem;
      }
      .agent-list li {
        margin: 0.15rem 0;
      }
      .form-card {
        margin: 1rem 0;
        padding: 1rem;
        border: 1px solid var(--color-border, #ddd);
        border-radius: 6px;
      }
      .form-row {
        display: flex;
        flex-wrap: wrap;
        gap: 0.75rem;
        align-items: flex-end;
      }
      .form-row label {
        display: flex;
        flex-direction: column;
        gap: 0.25rem;
      }
      .btn-row {
        display: flex;
        flex-wrap: wrap;
        gap: 0.5rem;
        margin-top: 0.5rem;
      }
      .mono {
        font-family: ui-monospace, SFMono-Regular, Menlo, Monaco, Consolas, monospace;
        font-size: 0.85rem;
      }
      .wrap {
        word-break: break-all;
      }
      .config-pre {
        margin-top: 0.75rem;
        padding: 0.75rem;
        background: var(--color-subtle, #f5f5f5);
        overflow: auto;
        max-height: 240px;
      }
      .key-list,
      .activity-list {
        list-style: none;
        padding: 0;
        margin: 0.5rem 0 1rem;
      }
      .key-list li,
      .activity-list li {
        display: flex;
        justify-content: space-between;
        gap: 1rem;
        padding: 0.75rem 0;
        border-bottom: 1px solid var(--color-border, #eee);
      }
      .key-list li.revoked {
        opacity: 0.65;
      }
      .key-list li.revoked-heading {
        display: block;
        padding: 1rem 0 0.35rem;
        border-bottom: none;
        opacity: 1;
        color: var(--color-muted, #666);
        font-size: 0.9rem;
      }
      .hint {
        color: var(--color-muted, #666);
        font-size: 0.9rem;
      }
      .warn {
        color: #8a5a00;
      }
      .ok {
        color: #0a7a32;
      }
      .bad {
        color: #b00020;
      }
      .saved {
        color: #0a7a32;
      }
      .field-error {
        color: #b00020;
      }
      .token-once {
        border-color: #c9a227;
        background: #fffbeb;
      }
    `,
  ],
})
export class McpSettingsComponent implements OnInit {
  private readonly api = inject(ApiService);

  settings = signal<McpSettings | null>(null);
  keys = signal<McpKey[]>([]);
  activity = signal<McpAuditEvent[]>([]);
  loading = signal(true);
  saving = signal(false);
  creating = signal(false);
  loadingActivity = signal(false);
  error = signal<string | null>(null);
  revealedToken = signal<string | null>(null);
  revealedConfigJson = signal<string | null>(null);
  copied = signal(false);

  /** Active keys only (already sorted). */
  activeKeys = computed(() => this.keys().filter((k) => k.active));
  /** Revoked keys only (already sorted after active). */
  revokedKeys = computed(() => this.keys().filter((k) => !k.active));

  newName = 'MCP read';
  newScope = 'mcp:read';

  ngOnInit(): void {
    this.reload();
  }

  isOwner(): boolean {
    const role = (this.api.getCurrentUser()?.role || '').toLowerCase();
    return role === 'owner';
  }

  reload(): void {
    this.loading.set(true);
    this.error.set(null);
    this.api.getMcpSettings().subscribe({
      next: (s) => {
        this.settings.set(s);
        this.loading.set(false);
        this.loadKeys();
        this.loadActivity();
      },
      error: (err) => {
        this.loading.set(false);
        this.error.set(err?.error?.detail || 'Failed to load MCP settings');
      },
    });
  }

  loadKeys(): void {
    this.api.listMcpKeys().subscribe({
      next: (rows) => this.keys.set(sortMcpKeys(rows || [])),
      error: () => this.keys.set([]),
    });
  }

  loadActivity(): void {
    this.loadingActivity.set(true);
    this.api.listMcpActivity({ limit: 40 }).subscribe({
      next: (res) => {
        this.activity.set(res.events || []);
        this.loadingActivity.set(false);
      },
      error: () => {
        this.activity.set([]);
        this.loadingActivity.set(false);
      },
    });
  }

  toggleEnabled(enabled: boolean): void {
    if (!this.settings()?.can_manage_keys) return;
    this.saving.set(true);
    this.api.updateMcpSettings({ mcp_enabled: enabled }).subscribe({
      next: (s) => {
        this.settings.set(s);
        this.saving.set(false);
      },
      error: (err) => {
        this.saving.set(false);
        this.error.set(err?.error?.detail || 'Save failed');
        this.reload();
      },
    });
  }

  toggleAdminManage(enabled: boolean): void {
    if (!this.isOwner()) return;
    this.saving.set(true);
    this.api.updateMcpSettings({ mcp_admin_may_manage_keys: enabled }).subscribe({
      next: (s) => {
        this.settings.set(s);
        this.saving.set(false);
      },
      error: (err) => {
        this.saving.set(false);
        this.error.set(err?.error?.detail || 'Save failed');
        this.reload();
      },
    });
  }

  createKey(): void {
    this.creating.set(true);
    this.error.set(null);
    this.api.createMcpKey({ name: this.newName.trim() || 'MCP key', scope: this.newScope }).subscribe({
      next: (k) => {
        this.creating.set(false);
        this.showReveal(k);
        this.loadKeys();
      },
      error: (err) => {
        this.creating.set(false);
        this.error.set(err?.error?.detail || 'Create failed');
      },
    });
  }

  rotateKey(k: McpKey): void {
    if (!confirm(`Rotate key "${k.name}"? The old secret stops working immediately.`)) return;
    this.api.rotateMcpKey(k.id).subscribe({
      next: (nk) => {
        this.showReveal(nk);
        this.loadKeys();
      },
      error: (err) => this.error.set(err?.error?.detail || 'Rotate failed'),
    });
  }

  revokeKey(k: McpKey): void {
    if (!confirm(`Revoke key "${k.name}"?`)) return;
    this.api.revokeMcpKey(k.id).subscribe({
      next: () => this.loadKeys(),
      error: (err) => this.error.set(err?.error?.detail || 'Revoke failed'),
    });
  }

  showReveal(k: McpKey): void {
    this.revealedToken.set(k.token || null);
    if (k.client_config) {
      this.revealedConfigJson.set(JSON.stringify(k.client_config, null, 2));
    } else {
      this.revealedConfigJson.set(null);
    }
  }

  clearReveal(): void {
    this.revealedToken.set(null);
    this.revealedConfigJson.set(null);
  }

  copyText(text: string): void {
    navigator.clipboard?.writeText(text).then(
      () => {
        this.copied.set(true);
        setTimeout(() => this.copied.set(false), 2000);
      },
      () => undefined,
    );
  }
}
