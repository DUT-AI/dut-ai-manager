/**
 * Formats an amount as Vietnamese Dong (e.g. 1.000.000 ₫).
 */
export const formatCurrency = (amount: number): string => {
  return new Intl.NumberFormat('vi-VN', { style: 'currency', currency: 'VND' }).format(amount);
};
