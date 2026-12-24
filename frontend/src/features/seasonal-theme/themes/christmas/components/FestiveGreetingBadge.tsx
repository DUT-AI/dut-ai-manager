import { useSeasonalTheme } from '../../../context/seasonalThemeContextState';

/**
 * Compact festive pill badge displayed beside the HomePage greeting
 * during the Christmas season.
 */
export function FestiveGreetingBadge() {
  const { calendarDate } = useSeasonalTheme();

  return (
    <span className="inline-flex items-center gap-1 px-2.5 py-0.5 rounded-full text-xs font-medium bg-rose-50 text-rose-700 border border-rose-200">
      <span aria-hidden="true">🎄</span>
      <span>Mùa lễ {calendarDate.year}</span>
    </span>
  );
}
