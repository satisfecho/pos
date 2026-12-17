import { ChangeDetectionStrategy, Component, OnInit, inject, signal } from '@angular/core';
import { CommonModule } from '@angular/common';
import { FormsModule } from '@angular/forms';
import { TranslatePipe, TranslateDirective } from '@ngx-translate/core';
import {
  ApiService,
  ServiceRunFlow,
  ServiceRunSettings,
  ServiceRunStepDef,
} from '../services/api.service';
import { ApiErrorMessageService } from '../services/api-error-message.service';

@Component({
  selector: 'app-service-run-settings',
  standalone: true,
  imports: [CommonModule, FormsModule, TranslatePipe, TranslateDirective],
  changeDetection: ChangeDetectionStrategy.OnPush,
  template: `
    <div class="section" data-testid="settings-service-run-section">
      <div class="section-header">
        <h2>{{ 'SETTINGS.SERVICE_RUN_TITLE' | translate }}</h2>
        <p>{{ 'SETTINGS.SERVICE_RUN_SUBTITLE' | translate }}</p>
      </div>

      @if (loading()) {
        <p class="hint">{{ 'COMMON.LOADING' | translate }}</p>
      } @else {
        <label class="check-row">
          <input
            type="checkbox"
            [(ngModel)]="enabled"
            name="service_run_enabled"
            (ngModelChange)="settingsDirty.set(true)"
          />
          <span>{{ 'SETTINGS.SERVICE_RUN_ENABLED' | translate }}</span>
        </label>
        <p class="hint">{{ 'SETTINGS.SERVICE_RUN_ENABLED_HINT' | translate }}</p>

        <div class="defaults-row">
          <label>
            <span>{{ 'SETTINGS.SERVICE_RUN_DEFAULT_FLOW' | translate }}</span>
            <select
              [(ngModel)]="defaultFlowId"
              name="service_run_default_flow_id"
              (ngModelChange)="settingsDirty.set(true)"
            >
              <option [ngValue]="null">{{ 'COMMON.NONE' | translate }}</option>
              @for (f of flows(); track f.id) {
                <option [ngValue]="f.id">{{ f.name }}</option>
              }
            </select>
          </label>
          <button
            type="button"
            class="btn btn-primary"
            data-testid="settings-service-run-save"
            [disabled]="!settingsDirty() || savingSettings()"
            (click)="saveSettings()"
          >
            {{ savingSettings() ? ('COMMON.SAVING' | translate) : ('COMMON.SAVE' | translate) }}
          </button>
        </div>
        @if (settingsMessage()) {
          <p class="hint">{{ settingsMessage() }}</p>
        }

        <div class="flows-block">
          <div class="flows-header">
            <h3>{{ 'SETTINGS.SERVICE_RUN_FLOWS' | translate }}</h3>
            <button
              type="button"
              class="btn btn-secondary btn-sm"
              data-testid="settings-service-run-add-flow"
              (click)="addFlow()"
              [disabled]="savingFlow()"
            >
              {{ 'SETTINGS.SERVICE_RUN_ADD_FLOW' | translate }}
            </button>
          </div>

          @if (flows().length === 0) {
            <p class="hint">{{ 'SETTINGS.SERVICE_RUN_NO_FLOWS' | translate }}</p>
          }

          @for (flow of flows(); track flow.id) {
            <div class="flow-card" [attr.data-testid]="'settings-service-run-flow-' + flow.id">
              <div class="flow-card-header">
                <input
                  type="text"
                  class="flow-name"
                  [(ngModel)]="flow.name"
                  [name]="'flow_name_' + flow.id"
                  (ngModelChange)="markFlowDirty(flow.id)"
                />
                <label class="check-row inline">
                  <input
                    type="checkbox"
                    [(ngModel)]="flow.enabled"
                    [name]="'flow_enabled_' + flow.id"
                    (ngModelChange)="markFlowDirty(flow.id)"
                  />
                  <span>{{ 'SETTINGS.SERVICE_RUN_FLOW_ENABLED' | translate }}</span>
                </label>
                <button
                  type="button"
                  class="btn btn-secondary btn-sm"
                  (click)="saveFlowMeta(flow)"
                  [disabled]="!isFlowDirty(flow.id) || savingFlow()"
                >
                  {{ 'COMMON.SAVE' | translate }}
                </button>
                <button
                  type="button"
                  class="btn btn-ghost btn-sm"
                  (click)="selectFlow(flow)"
                  [attr.data-testid]="'settings-service-run-edit-steps-' + flow.id"
                >
                  {{ 'SETTINGS.SERVICE_RUN_EDIT_STEPS' | translate }}
                </button>
                <button
                  type="button"
                  class="btn btn-ghost btn-sm danger"
                  (click)="deleteFlow(flow)"
                  [disabled]="savingFlow()"
                >
                  {{ 'COMMON.DELETE' | translate }}
                </button>
              </div>
              <p class="hint">
                {{
                  'SETTINGS.SERVICE_RUN_STEP_COUNT'
                    | translate: { count: (flow.steps || []).length }
                }}
              </p>
            </div>
          }
        </div>

        @if (editingFlow(); as flow) {
          <div class="steps-editor" data-testid="settings-service-run-steps-editor">
            <h3>{{ 'SETTINGS.SERVICE_RUN_STEPS_FOR' | translate: { name: flow.name } }}</h3>
            <p class="hint">{{ 'SETTINGS.SERVICE_RUN_STEPS_HINT' | translate }}</p>
            @for (step of editSteps(); track $index) {
              <div class="step-row" [attr.data-testid]="'settings-service-run-step-' + $index">
                <div class="step-row-grid">
                  <label>
                    <span>{{ 'SETTINGS.SERVICE_RUN_STEP_KEY' | translate }}</span>
                    <input type="text" [(ngModel)]="step.step_key" [name]="'sk_' + $index" />
                  </label>
                  <label>
                    <span>{{ 'SETTINGS.SERVICE_RUN_STEP_TITLE' | translate }}</span>
                    <input type="text" [(ngModel)]="step.title" [name]="'st_' + $index" />
                  </label>
                  <label class="check-row inline">
                    <input type="checkbox" [(ngModel)]="step.optional" [name]="'so_' + $index" />
                    <span>{{ 'SETTINGS.SERVICE_RUN_STEP_OPTIONAL' | translate }}</span>
                  </label>
                  <label class="check-row inline">
                    <input type="checkbox" [(ngModel)]="step.enabled" [name]="'se_' + $index" />
                    <span>{{ 'SETTINGS.SERVICE_RUN_STEP_ENABLED' | translate }}</span>
                  </label>
                </div>
                <label class="full">
                  <span>{{ 'SETTINGS.SERVICE_RUN_STEP_INSTRUCTION' | translate }}</span>
                  <textarea [(ngModel)]="step.instruction" [name]="'si_' + $index" rows="2"></textarea>
                </label>
                <label class="full">
                  <span>{{ 'SETTINGS.SERVICE_RUN_STEP_REMINDERS' | translate }}</span>
                  <input
                    type="text"
                    [ngModel]="remindersText(step)"
                    (ngModelChange)="setRemindersText(step, $event)"
                    [name]="'sr_' + $index"
                    [placeholder]="'SETTINGS.SERVICE_RUN_STEP_REMINDERS_HINT' | translate"
                  />
                </label>
                <button type="button" class="btn btn-ghost btn-sm" (click)="removeStep($index)">
                  {{ 'SETTINGS.SERVICE_RUN_REMOVE_STEP' | translate }}
                </button>
              </div>
            }
            <div class="steps-actions">
              <button type="button" class="btn btn-secondary btn-sm" (click)="addStep()">
                {{ 'SETTINGS.SERVICE_RUN_ADD_STEP' | translate }}
              </button>
              <button
                type="button"
                class="btn btn-primary"
                data-testid="settings-service-run-save-steps"
                [disabled]="savingSteps()"
                (click)="saveSteps()"
              >
                {{ savingSteps() ? ('COMMON.SAVING' | translate) : ('SETTINGS.SERVICE_RUN_SAVE_STEPS' | translate) }}
              </button>
              <button type="button" class="btn btn-ghost btn-sm" (click)="editingFlow.set(null)">
                {{ 'COMMON.CANCEL' | translate }}
              </button>
            </div>
          </div>
        }

        @if (error()) {
          <p class="error" role="alert">{{ error() }}</p>
        }
      }
    </div>
  `,
  styles: `
    .section {
      display: flex;
      flex-direction: column;
      gap: 0.85rem;
      max-width: 52rem;
    }
    .section-header h2 {
      margin: 0 0 0.25rem;
    }
    .section-header p,
    .hint {
      margin: 0;
      color: var(--color-text-muted, #6b7280);
      font-size: 0.9rem;
    }
    .check-row {
      display: flex;
      align-items: center;
      gap: 0.5rem;
      font-weight: 600;
    }
    .check-row.inline {
      font-weight: 500;
      font-size: 0.85rem;
    }
    .defaults-row {
      display: flex;
      flex-wrap: wrap;
      gap: 0.75rem;
      align-items: end;
    }
    .defaults-row label {
      display: flex;
      flex-direction: column;
      gap: 0.25rem;
      font-size: 0.85rem;
    }
    .defaults-row select,
    .flow-name,
    .step-row input,
    .step-row textarea {
      border: 1px solid var(--color-border, #d1d5db);
      border-radius: 0.4rem;
      padding: 0.4rem 0.5rem;
      font: inherit;
    }
    .flows-header {
      display: flex;
      justify-content: space-between;
      align-items: center;
      gap: 0.5rem;
    }
    .flows-header h3,
    .steps-editor h3 {
      margin: 0;
    }
    .flow-card {
      border: 1px solid var(--color-border, #e5e7eb);
      border-radius: 0.6rem;
      padding: 0.65rem 0.75rem;
      background: var(--color-surface, #fff);
      margin-top: 0.5rem;
    }
    .flow-card-header {
      display: flex;
      flex-wrap: wrap;
      gap: 0.5rem;
      align-items: center;
    }
    .flow-name {
      min-width: 10rem;
      flex: 1 1 10rem;
      font-weight: 600;
    }
    .danger {
      color: #991b1b;
    }
    .steps-editor {
      margin-top: 0.75rem;
      padding: 0.75rem;
      border: 1px solid var(--color-border, #d1d5db);
      border-radius: 0.65rem;
      background: var(--color-subtle, #f9fafb);
      display: flex;
      flex-direction: column;
      gap: 0.65rem;
    }
    .step-row {
      display: flex;
      flex-direction: column;
      gap: 0.4rem;
      padding: 0.55rem;
      border: 1px solid var(--color-border, #e5e7eb);
      border-radius: 0.5rem;
      background: #fff;
    }
    .step-row-grid {
      display: grid;
      grid-template-columns: repeat(auto-fit, minmax(9rem, 1fr));
      gap: 0.45rem;
      align-items: end;
    }
    .step-row label,
    .step-row label.full {
      display: flex;
      flex-direction: column;
      gap: 0.2rem;
      font-size: 0.8rem;
    }
    .steps-actions {
      display: flex;
      flex-wrap: wrap;
      gap: 0.45rem;
    }
    .error {
      color: #991b1b;
      margin: 0;
    }
  `,
})
export class ServiceRunSettingsComponent implements OnInit {
  private api = inject(ApiService);
  private apiErr = inject(ApiErrorMessageService);

  loading = signal(true);
  flows = signal<ServiceRunFlow[]>([]);
  enabled = false;
  defaultFlowId: number | null = null;
  settingsDirty = signal(false);
  savingSettings = signal(false);
  settingsMessage = signal('');
  savingFlow = signal(false);
  savingSteps = signal(false);
  editingFlow = signal<ServiceRunFlow | null>(null);
  editSteps = signal<ServiceRunStepDef[]>([]);
  dirtyFlowIds = signal<Set<number>>(new Set());
  error = signal('');

  ngOnInit(): void {
    this.reload();
  }

  reload(): void {
    this.loading.set(true);
    this.error.set('');
    this.api.getServiceRunSettings().subscribe({
      next: (s) => {
        this.applySettings(s);
        this.loading.set(false);
      },
      error: (err: unknown) => {
        this.loading.set(false);
        this.error.set(this.apiErr.fromHttpError(err as { error?: unknown; status?: number }, 'COMMON.API_REQUEST_FAILED'));
      },
    });
  }

  private applySettings(s: ServiceRunSettings): void {
    this.enabled = !!s.service_run_enabled;
    this.defaultFlowId = s.service_run_default_flow_id;
    this.flows.set(s.flows || []);
    this.settingsDirty.set(false);
    const editing = this.editingFlow();
    if (editing) {
      const fresh = (s.flows || []).find((f) => f.id === editing.id);
      if (fresh) {
        this.editingFlow.set(fresh);
        this.editSteps.set(this.cloneSteps(fresh.steps || []));
      }
    }
  }

  private cloneSteps(steps: ServiceRunStepDef[]): ServiceRunStepDef[] {
    return steps.map((s) => ({
      ...s,
      reminders: [...(s.reminders || [])],
    }));
  }

  saveSettings(): void {
    this.savingSettings.set(true);
    this.settingsMessage.set('');
    this.error.set('');
    this.api
      .updateServiceRunSettings({
        service_run_enabled: this.enabled,
        service_run_default_flow_id: this.defaultFlowId,
      })
      .subscribe({
        next: (s) => {
          this.savingSettings.set(false);
          this.applySettings(s);
          this.settingsMessage.set('OK');
        },
        error: (err: unknown) => {
          this.savingSettings.set(false);
          this.error.set(this.apiErr.fromHttpError(err as { error?: unknown; status?: number }, 'COMMON.API_REQUEST_FAILED'));
        },
      });
  }

  markFlowDirty(id: number): void {
    const next = new Set(this.dirtyFlowIds());
    next.add(id);
    this.dirtyFlowIds.set(next);
  }

  isFlowDirty(id: number): boolean {
    return this.dirtyFlowIds().has(id);
  }

  addFlow(): void {
    this.savingFlow.set(true);
    this.error.set('');
    this.api.createServiceRunFlow({ name: 'New flow', enabled: true }).subscribe({
      next: () => {
        this.savingFlow.set(false);
        this.reload();
      },
      error: (err: unknown) => {
        this.savingFlow.set(false);
        this.error.set(this.apiErr.fromHttpError(err as { error?: unknown; status?: number }, 'COMMON.API_REQUEST_FAILED'));
      },
    });
  }

  saveFlowMeta(flow: ServiceRunFlow): void {
    this.savingFlow.set(true);
    this.error.set('');
    this.api
      .updateServiceRunFlow(flow.id, {
        name: flow.name,
        enabled: flow.enabled,
        sort_order: flow.sort_order,
      })
      .subscribe({
        next: () => {
          this.savingFlow.set(false);
          const next = new Set(this.dirtyFlowIds());
          next.delete(flow.id);
          this.dirtyFlowIds.set(next);
          this.reload();
        },
        error: (err: unknown) => {
          this.savingFlow.set(false);
          this.error.set(this.apiErr.fromHttpError(err as { error?: unknown; status?: number }, 'COMMON.API_REQUEST_FAILED'));
        },
      });
  }

  deleteFlow(flow: ServiceRunFlow): void {
    if (!confirm(`Delete flow "${flow.name}"?`)) return;
    this.savingFlow.set(true);
    this.error.set('');
    this.api.deleteServiceRunFlow(flow.id).subscribe({
      next: () => {
        this.savingFlow.set(false);
        if (this.editingFlow()?.id === flow.id) {
          this.editingFlow.set(null);
          this.editSteps.set([]);
        }
        this.reload();
      },
      error: (err: unknown) => {
        this.savingFlow.set(false);
        this.error.set(this.apiErr.fromHttpError(err as { error?: unknown; status?: number }, 'COMMON.API_REQUEST_FAILED'));
      },
    });
  }

  selectFlow(flow: ServiceRunFlow): void {
    this.editingFlow.set(flow);
    this.editSteps.set(this.cloneSteps(flow.steps || []));
  }

  addStep(): void {
    const steps = [...this.editSteps()];
    steps.push({
      step_key: `step_${steps.length + 1}`,
      title: 'New step',
      instruction: '',
      reminders: [],
      optional: false,
      enabled: true,
      sort_order: (steps.length + 1) * 10,
      trigger_hint: null,
    });
    this.editSteps.set(steps);
  }

  removeStep(index: number): void {
    const steps = [...this.editSteps()];
    steps.splice(index, 1);
    this.editSteps.set(steps);
  }

  remindersText(step: ServiceRunStepDef): string {
    return (step.reminders || []).join(', ');
  }

  setRemindersText(step: ServiceRunStepDef, value: string): void {
    step.reminders = value
      .split(',')
      .map((s) => s.trim())
      .filter(Boolean);
  }

  saveSteps(): void {
    const flow = this.editingFlow();
    if (!flow) return;
    this.savingSteps.set(true);
    this.error.set('');
    const payload = this.editSteps().map((s, idx) => ({
      step_key: s.step_key,
      title: s.title,
      instruction: s.instruction || '',
      reminders: s.reminders || [],
      optional: !!s.optional,
      enabled: s.enabled !== false,
      sort_order: s.sort_order ?? (idx + 1) * 10,
      trigger_hint: s.trigger_hint || null,
    }));
    this.api.replaceServiceRunSteps(flow.id, payload).subscribe({
      next: (updated) => {
        this.savingSteps.set(false);
        this.editingFlow.set(updated);
        this.editSteps.set(this.cloneSteps(updated.steps || []));
        this.reload();
      },
      error: (err: unknown) => {
        this.savingSteps.set(false);
        this.error.set(this.apiErr.fromHttpError(err as { error?: unknown; status?: number }, 'COMMON.API_REQUEST_FAILED'));
      },
    });
  }
}
