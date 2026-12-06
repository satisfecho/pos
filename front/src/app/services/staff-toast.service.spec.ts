import { TestBed } from '@angular/core/testing';
import { TranslateService } from '@ngx-translate/core';
import { StaffToastService } from './staff-toast.service';

describe('StaffToastService', () => {
  let service: StaffToastService;

  beforeEach(() => {
    TestBed.configureTestingModule({
      providers: [
        StaffToastService,
        {
          provide: TranslateService,
          useValue: { instant: (key: string) => (key === 'COMMON.ERROR' ? 'Error' : key) },
        },
      ],
    });
    service = TestBed.inject(StaffToastService);
  });

  afterEach(() => {
    service.dismiss();
  });

  it('shows replace-in-place success toast', () => {
    service.success('Removed from waitlist');
    expect(service.toast()?.message).toBe('Removed from waitlist');
    expect(service.toast()?.type).toBe('success');
    service.error('Could not remove guest');
    expect(service.toast()?.type).toBe('error');
    expect(service.toast()?.message).toBe('Could not remove guest');
  });

  it('rejects JSON dumps and truncates long copy', () => {
    service.error('{"detail":"very long api dump"}');
    expect(service.toast()?.message).toBe('Error');
    const long = 'x'.repeat(200);
    service.success(long);
    expect(service.toast()?.message?.length).toBeLessThanOrEqual(160);
    expect(service.toast()?.message?.endsWith('…')).toBe(true);
  });
});
