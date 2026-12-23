export type ViolationEntryType = 'CHARGE' | 'WAIVER';

export const VIOLATION_ENTRY_TYPE_LABELS: Record<ViolationEntryType, string> = {
    CHARGE: 'Ghi nhận phạt',
    WAIVER: 'Gỡ phạt',
};

export const VIOLATION_ENTRY_TYPE_COLORS: Record<ViolationEntryType, string> = {
    CHARGE: 'red',
    WAIVER: 'green',
};

export function getViolationEntryTypeLabel(entryType: string): string {
    return VIOLATION_ENTRY_TYPE_LABELS[entryType as ViolationEntryType] ?? entryType;
}

export function getViolationEntryTypeColor(entryType: string): string {
    return VIOLATION_ENTRY_TYPE_COLORS[entryType as ViolationEntryType] ?? 'default';
}
