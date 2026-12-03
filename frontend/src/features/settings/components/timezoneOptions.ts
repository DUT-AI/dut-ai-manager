export interface TimezoneOption {
    value: string;
    label: string;
}

const COMMON_TIMEZONES: ReadonlyArray<{ value: string; city: string }> = [
    { value: 'Asia/Ho_Chi_Minh', city: 'Hồ Chí Minh / Hà Nội (Việt Nam)' },
    { value: 'Asia/Bangkok', city: 'Bangkok (Thái Lan)' },
    { value: 'Asia/Singapore', city: 'Singapore' },
    { value: 'Asia/Tokyo', city: 'Tokyo (Nhật Bản)' },
    { value: 'Asia/Seoul', city: 'Seoul (Hàn Quốc)' },
    { value: 'Asia/Shanghai', city: 'Bắc Kinh / Thượng Hải (Trung Quốc)' },
    { value: 'Asia/Taipei', city: 'Đài Bắc (Đài Loan)' },
    { value: 'Australia/Sydney', city: 'Sydney (Úc)' },
    { value: 'Europe/London', city: 'London (Anh)' },
    { value: 'Europe/Paris', city: 'Paris (Pháp)' },
    { value: 'Europe/Berlin', city: 'Berlin (Đức)' },
    { value: 'America/New_York', city: 'New York (Mỹ - ET)' },
    { value: 'America/Chicago', city: 'Chicago (Mỹ - CT)' },
    { value: 'America/Los_Angeles', city: 'Los Angeles (Mỹ - PT)' },
    { value: 'UTC', city: 'UTC (Giờ phối hợp quốc tế)' },
];

function getUtcOffsetLabel(timeZone: string): string {
    try {
        const parts = new Intl.DateTimeFormat('en-US', {
            timeZone,
            timeZoneName: 'shortOffset',
        }).formatToParts(new Date());
        const offsetPart = parts.find((p) => p.type === 'timeZoneName')?.value ?? 'GMT';
        return offsetPart.replace('GMT', 'UTC');
    } catch {
        return 'UTC';
    }
}

export function getTimezoneOptions(currentTimezone?: string): TimezoneOption[] {
    const options: TimezoneOption[] = COMMON_TIMEZONES.map(({ value, city }) => ({
        value,
        label: `(${getUtcOffsetLabel(value)}) ${city} — ${value}`,
    }));

    if (currentTimezone && !options.some((opt) => opt.value === currentTimezone)) {
        options.unshift({
            value: currentTimezone,
            label: `(${getUtcOffsetLabel(currentTimezone)}) ${currentTimezone}`,
        });
    }

    return options;
}
