import { useCallback, useMemo } from 'react';
import { useSearchParams } from 'react-router-dom';

export type LedgerViewMode = 'list' | 'summary';

export interface UseViewModeOptions {
  paramName?: string;
  defaultMode?: LedgerViewMode;
}

export interface UseViewModeReturn {
  viewMode: LedgerViewMode;
  setViewMode: (mode: LedgerViewMode) => void;
  isSummary: boolean;
}

/**
 * Custom hook to handle a page's view mode ("Danh sách" | "Tổng hợp")
 * synchronized with URL search params (default param: ?view=summary).
 * - Invalid values in the URL fall back to defaultMode.
 * - defaultMode is never written to the URL, keeping existing links clean
 *   (e.g. /dashboard/bonus-points is the list view).
 * - Uses the functional updater + `replace: true` so it coexists with the
 *   page/pageSize params managed by useTablePagination.
 */
export const useViewMode = (
  options: UseViewModeOptions = {}
): UseViewModeReturn => {
  const { paramName = 'view', defaultMode = 'list' } = options;

  const [searchParams, setSearchParams] = useSearchParams();

  const viewMode = useMemo<LedgerViewMode>(() => {
    const raw = searchParams.get(paramName);
    return raw === 'list' || raw === 'summary' ? raw : defaultMode;
  }, [searchParams, paramName, defaultMode]);

  const setViewMode = useCallback(
    (mode: LedgerViewMode) => {
      setSearchParams(
        (prev) => {
          const next = new URLSearchParams(prev);
          if (mode === defaultMode) {
            next.delete(paramName); // keep default URLs clean
          } else {
            next.set(paramName, mode);
          }
          return next;
        },
        { replace: true }
      );
    },
    [setSearchParams, paramName, defaultMode]
  );

  return {
    viewMode,
    setViewMode,
    isSummary: viewMode === 'summary',
  };
};
