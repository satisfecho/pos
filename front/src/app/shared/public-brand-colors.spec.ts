import {
  PUBLIC_ON_DARK_INK,
  PUBLIC_ON_LIGHT_INK,
  isDarkWash,
  pickContrastingForeground,
  pickContrastingMutedForeground,
} from './public-brand-colors';

describe('public-brand-colors contrast', () => {
  it('picks dark ink on light washes and light ink on dark washes', () => {
    expect(pickContrastingForeground('#ffffff')).toBe(PUBLIC_ON_LIGHT_INK);
    expect(pickContrastingForeground('#F5F5F4')).toBe(PUBLIC_ON_LIGHT_INK);
    expect(pickContrastingForeground('#0B1F4D')).toBe(PUBLIC_ON_DARK_INK);
    expect(pickContrastingForeground('#1e3a8a')).toBe(PUBLIC_ON_DARK_INK);
  });

  it('marks navy-like washes as dark', () => {
    expect(isDarkWash('#0B1F4D')).toBe(true);
    expect(isDarkWash('#ffffff')).toBe(false);
  });

  it('returns muted ink that matches the light/dark choice', () => {
    expect(pickContrastingMutedForeground('#0B1F4D')).toContain('255, 255, 255');
    expect(pickContrastingMutedForeground('#ffffff')).toContain('28, 25, 23');
  });
});
