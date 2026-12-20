export const getBonusEntryTypeLabel = (entryType: string): string => {
    switch (entryType) {
        case 'AWARD':
            return 'Cộng điểm';
        case 'REVERSAL':
            return 'Hoàn tác';
        default:
            return entryType;
    }
};

export const getBonusEntryTypeColor = (entryType: string): string => {
    switch (entryType) {
        case 'AWARD':
            return 'green';
        case 'REVERSAL':
            return 'red';
        default:
            return 'default';
    }
};
