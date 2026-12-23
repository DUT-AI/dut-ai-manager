/**
 * Compact festive greeting pill rendered under the LoginPage subtitle
 * when the Christmas theme is active.
 */
export function LoginChristmasBadge() {
  return (
    <div className="mt-3 flex justify-center">
      <span className="inline-flex items-center gap-1.5 px-3 py-1 rounded-full text-xs font-medium bg-rose-50 text-rose-700 border border-rose-200">
        <span aria-hidden="true">🎄</span>
        <span>Merry Christmas · DUT AI Club</span>
      </span>
    </div>
  );
}
