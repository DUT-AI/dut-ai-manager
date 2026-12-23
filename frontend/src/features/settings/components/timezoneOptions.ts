export interface TimezoneOption {
    value: string;
    label: string;
}

const DEFAULT_TIMEZONE = 'Asia/Ho_Chi_Minh';

function getUtcOffsetInfo(timeZone: string): { label: string; minutes: number } {
    const parts = new Intl.DateTimeFormat('en-US', {
        timeZone,
        timeZoneName: 'shortOffset',
    }).formatToParts(new Date());
    const raw = parts.find((p) => p.type === 'timeZoneName')?.value ?? 'GMT';
    const label = raw.replace('GMT', 'UTC');
    const match = raw.match(/GMT([+-])(\d{1,2})(?::(\d{2}))?/);
    if (!match) {
        return { label: 'UTC', minutes: 0 };
    }
    const sign = match[1] === '-' ? -1 : 1;
    const hours = Number(match[2]);
    const mins = Number(match[3] ?? '0');
    return { label, minutes: sign * (hours * 60 + mins) };
}

function buildAllTimezoneOptions(): TimezoneOption[] {
    const allZones = Array.from(
        new Set([DEFAULT_TIMEZONE, ...Intl.supportedValuesOf('timeZone'), 'UTC'])
    );

    return allZones
        .map((value) => {
            const offset = getUtcOffsetInfo(value);
            return {
                value,
                offsetMinutes: offset.minutes,
                label: `(${offset.label}) ${value}`,
            };
        })
        .sort((a, b) => {
            if (a.value === DEFAULT_TIMEZONE) return -1;
            if (b.value === DEFAULT_TIMEZONE) return 1;
            if (a.offsetMinutes !== b.offsetMinutes) {
                return a.offsetMinutes - b.offsetMinutes;
            }
            return a.value.localeCompare(b.value);
        })
        .map(({ value, label }) => ({ value, label }));
}

const CACHED_TIMEZONE_OPTIONS: TimezoneOption[] = buildAllTimezoneOptions();

export function getTimezoneOptions(currentTimezone?: string): TimezoneOption[] {
    if (
        currentTimezone &&
        !CACHED_TIMEZONE_OPTIONS.some((opt) => opt.value === currentTimezone)
    ) {
        const offset = getUtcOffsetInfo(currentTimezone);
        return [
            {
                value: currentTimezone,
                label: `(${offset.label}) ${currentTimezone}`,
            },
            ...CACHED_TIMEZONE_OPTIONS,
        ];
    }

    return CACHED_TIMEZONE_OPTIONS;
}
