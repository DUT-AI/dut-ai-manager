export const getErrorMessage = (error: unknown, fallback: string): string => {
  if (typeof error === 'object' && error !== null && 'response' in error) {
    const res = (error as { response?: { data?: { message?: unknown } } }).response;
    if (typeof res?.data?.message === 'string' && res.data.message) {
      return res.data.message;
    }
  }
  return fallback;
};
