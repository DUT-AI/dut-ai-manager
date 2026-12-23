import { expect, test, type Page } from '@playwright/test';
import { mockAuthenticatedUser, mockUnauthenticated } from './helpers';

const EFFECT_MODE_STORAGE_KEY = 'dutai_seasonal_effect_mode';
const LEGACY_SNOW_MODE_STORAGE_KEY = 'dutai_christmas_snow_mode';

const CHRISTMAS_DATES = {
    countdown: new Date('2026-12-23T10:00:00+07:00'),
    eve: new Date('2026-12-24T10:00:00+07:00'),
    day: new Date('2026-12-25T10:00:00+07:00'),
    yearEnd: new Date('2026-12-28T10:00:00+07:00'),
    outOfSeason: new Date('2026-06-15T10:00:00+07:00'),
} as const;

interface DashboardOverviewMock {
    violations: never[];
    unsubmitted_homeworks: never[];
    permission_requests: never[];
    bonus_points: never[];
    meetings: never[];
}

const EMPTY_OVERVIEW: DashboardOverviewMock = {
    violations: [],
    unsubmitted_homeworks: [],
    permission_requests: [],
    bonus_points: [],
    meetings: [],
};

const PARTICIPATION_MOCK = {
    total_hours: 12.5,
    total_sessions: 5,
    longest_streak: 3,
    on_time_rate: 1,
    attended: 5,
    total: 5,
    rate: 100,
};

async function mockDashboardApis(page: Page): Promise<void> {
    // ReactQueryDevtools renders a dev-only floating button directly over FloatingChatButton.
    await page.addInitScript(() => {
        const hideDevtools = () => {
            if (document.getElementById('e2e-hide-rq-devtools')) {
                return;
            }
            const style = document.createElement('style');
            style.id = 'e2e-hide-rq-devtools';
            style.textContent =
                '.tsqd-parent-container { display: none !important; pointer-events: none !important; }';
            document.head.appendChild(style);
        };
        if (document.head) {
            hideDevtools();
        } else {
            document.addEventListener('DOMContentLoaded', hideDevtools, { once: true });
        }
    });

    // Stub workspace waffle custom element at 40x40 to mirror production Header width.
    await page.route('https://workspace.dutai.io.vn/**', async (route) => {
        await route.fulfill({
            status: 200,
            contentType: 'application/javascript',
            body: `
if (!customElements.get('dutai-waffle')) {
  class DutaiWaffleStub extends HTMLElement {
    constructor() {
      super();
      const shadow = this.attachShadow({ mode: 'open' });
      shadow.innerHTML = '<button class="waffle-btn" type="button" aria-label="Workspace Apps" style="width:40px;height:40px;display:inline-flex;align-items:center;justify-content:center;"></button>';
    }
  }
  customElements.define('dutai-waffle', DutaiWaffleStub);
}
            `.trim(),
        });
    });

    // Catch-all registered first (Playwright evaluates routes in LIFO order).
    await page.route('**/api/v1/**', async (route) => {
        await route.fulfill({
            status: 200,
            contentType: 'application/json',
            body: JSON.stringify({
                is_success: true,
                status_code: 200,
                message: 'OK',
                data: [],
            }),
        });
    });

    await page.route('**/api/v1/meetings/capacity/forecast*', async (route) => {
        await route.fulfill({
            status: 200,
            contentType: 'application/json',
            body: JSON.stringify({
                is_success: true,
                status_code: 200,
                message: 'OK',
                data: {
                    current_count: 4,
                    incoming_count: 0,
                    outgoing_count: 0,
                    future_count: 4,
                    status: 'safe',
                    max_capacity: 20,
                },
            }),
        });
    });

    await page.route('**/api/v1/notifications/unread-count*', async (route) => {
        await route.fulfill({
            status: 200,
            contentType: 'application/json',
            body: JSON.stringify({
                is_success: true,
                status_code: 200,
                message: 'OK',
                data: { unread_count: 2 },
            }),
        });
    });

    await page.route('**/api/v1/reports/dashboard-overview*', async (route) => {
        await route.fulfill({
            status: 200,
            contentType: 'application/json',
            body: JSON.stringify({
                is_success: true,
                status_code: 200,
                message: 'OK',
                data: EMPTY_OVERVIEW,
            }),
        });
    });

    await page.route('**/api/v1/reports/users/*/participation*', async (route) => {
        await route.fulfill({
            status: 200,
            contentType: 'application/json',
            body: JSON.stringify({
                is_success: true,
                status_code: 200,
                message: 'OK',
                data: PARTICIPATION_MOCK,
            }),
        });
    });

    await page.route('**/api/v1/reports/participation-analysis*', async (route) => {
        await route.fulfill({
            status: 200,
            contentType: 'application/json',
            body: JSON.stringify({
                is_success: true,
                status_code: 200,
                message: 'OK',
                data: PARTICIPATION_MOCK,
            }),
        });
    });
}

async function setupAuthenticatedDashboard(page: Page, date: Date): Promise<void> {
    await page.clock.setFixedTime(date);
    await mockDashboardApis(page);
    await mockAuthenticatedUser(page);
}

async function setupUnauthenticatedLogin(page: Page, date: Date): Promise<void> {
    await page.clock.setFixedTime(date);
    await mockDashboardApis(page);
    await mockUnauthenticated(page);
}

test.describe('Christmas UI theme (074-christmas-ui-theme)', () => {
    test('US1: renders Christmas favicon and robot logo on /login and /dashboard during season', async ({
        page,
    }) => {
        await setupUnauthenticatedLogin(page, CHRISTMAS_DATES.countdown);
        await page.goto('/login');

        const loginIconHref = await page.locator('link[rel="icon"]').getAttribute('href');
        expect(loginIconHref).toBe('/logo-christmas.svg');
        await expect(
            page.locator('[aria-label="DUT AI Manager Christmas Logo"]').first(),
        ).toBeVisible();

        await mockAuthenticatedUser(page);
        await page.goto('/dashboard');

        const dashboardIconHref = await page.locator('link[rel="icon"]').getAttribute('href');
        expect(dashboardIconHref).toBe('/logo-christmas.svg');
        await expect(
            page.locator('header [aria-label="DUT AI Manager Christmas Logo"]'),
        ).toBeVisible();
    });

    test('US2: cycles snowfall modes full -> header -> off -> full with persistence and pointer pass-through', async ({
        page,
    }) => {
        await setupAuthenticatedDashboard(page, CHRISTMAS_DATES.countdown);
        await page.goto('/dashboard');

        const toggle = page.getByTestId('snow-mode-toggle');
        const fullCanvas = page.locator('canvas.fixed');
        const headerCanvas = page.locator('header canvas.absolute');

        await expect(toggle).toBeVisible();
        await expect(fullCanvas).toBeVisible();
        await expect(fullCanvas).toHaveCSS('pointer-events', 'none');
        await expect(headerCanvas).toHaveCount(0);

        // Verify full-page snowfall canvas never blocks clicks on interactive dashboard controls.
        await expect(page.getByText('Tháng 12/2026').first()).toBeVisible();
        const prevMonthButton = page.getByRole('button', { name: 'Tháng trước' });
        await expect(prevMonthButton).toBeVisible();
        await prevMonthButton.click();
        await expect(page.getByText('Tháng 11/2026').first()).toBeVisible();

        // Click 1: full -> header
        await toggle.click();
        await expect.poll(() =>
            page.evaluate((key) => window.localStorage.getItem(key), EFFECT_MODE_STORAGE_KEY),
        ).toBe('header');
        await expect(headerCanvas).toBeVisible();
        await expect(fullCanvas).toHaveCount(0);

        // Click 2: header -> off
        await toggle.click();
        await expect.poll(() =>
            page.evaluate((key) => window.localStorage.getItem(key), EFFECT_MODE_STORAGE_KEY),
        ).toBe('off');
        await expect(page.locator('canvas')).toHaveCount(0);

        // Persists across reload
        await page.reload();
        await expect(page.getByTestId('snow-mode-toggle')).toHaveAttribute('aria-pressed', 'false');
        await expect(page.locator('canvas')).toHaveCount(0);

        // Click 3: off -> full
        await page.getByTestId('snow-mode-toggle').click();
        await expect.poll(() =>
            page.evaluate((key) => window.localStorage.getItem(key), EFFECT_MODE_STORAGE_KEY),
        ).toBe('full');
        await expect(fullCanvas).toBeVisible();
    });

    test('US2: reads legacy dutai_christmas_snow_mode fallback and migrates writes to dutai_seasonal_effect_mode', async ({
        page,
    }) => {
        await page.addInitScript(
            ({ legacyKey, primaryKey }) => {
                if (window.localStorage.getItem(primaryKey) === null) {
                    window.localStorage.setItem(legacyKey, 'header');
                }
            },
            {
                legacyKey: LEGACY_SNOW_MODE_STORAGE_KEY,
                primaryKey: EFFECT_MODE_STORAGE_KEY,
            },
        );
        await setupAuthenticatedDashboard(page, CHRISTMAS_DATES.countdown);
        await page.goto('/dashboard');

        const toggle = page.getByTestId('snow-mode-toggle');
        const fullCanvas = page.locator('canvas.fixed');
        const headerCanvas = page.locator('header canvas.absolute');

        await expect(toggle).toBeVisible();
        await expect(toggle).toHaveAttribute('aria-label', /Chỉ trong thanh tiêu đề/);
        await expect(headerCanvas).toBeVisible();
        await expect(fullCanvas).toHaveCount(0);
        expect(
            await page.evaluate((key) => window.localStorage.getItem(key), EFFECT_MODE_STORAGE_KEY),
        ).toBeNull();

        // Clicking once cycles header -> off and writes to the new neutral key.
        await toggle.click();
        await expect.poll(() =>
            page.evaluate((key) => window.localStorage.getItem(key), EFFECT_MODE_STORAGE_KEY),
        ).toBe('off');
        await expect(toggle).toHaveAttribute('aria-pressed', 'false');
        await expect(page.locator('canvas')).toHaveCount(0);
    });

    test('US2: defaults snowfall to off when prefers-reduced-motion is reduce', async ({
        browser,
    }) => {
        const context = await browser.newContext({ reducedMotion: 'reduce' });
        const page = await context.newPage();

        try {
            await setupAuthenticatedDashboard(page, CHRISTMAS_DATES.countdown);
            await page.goto('/dashboard');

            const toggle = page.getByTestId('snow-mode-toggle');
            await expect(toggle).toBeVisible();
            await expect(toggle).toHaveAttribute('aria-pressed', 'false');
            await expect(page.locator('canvas')).toHaveCount(0);
            await expect(page.locator('.seasonal-sleigh-fly')).toBeHidden();
        } finally {
            await context.close();
        }
    });

    const countdownCases: Array<{ label: string; date: Date; expected: string }> = [
        { label: '23/12 countdown', date: CHRISTMAS_DATES.countdown, expected: 'Còn 2 ngày tới Noel' },
        { label: '24/12 Christmas Eve', date: CHRISTMAS_DATES.eve, expected: 'Đêm Giáng sinh an lành' },
        { label: '25/12 Christmas Day', date: CHRISTMAS_DATES.day, expected: 'Chúc mừng Giáng sinh!' },
        { label: '28/12 Year End', date: CHRISTMAS_DATES.yearEnd, expected: 'Chúc mừng năm mới!' },
    ];

    for (const tc of countdownCases) {
        test(`US3: displays "${tc.expected}" for ${tc.label} (UTC+7)`, async ({ page }) => {
            await setupAuthenticatedDashboard(page, tc.date);
            await page.goto('/dashboard');

            await expect(page.getByTestId('winter-cabin-diorama')).toBeVisible();
            await expect(page.getByTestId('christmas-countdown-label')).toContainText(tc.expected);
        });
    }

    test('US4: renders corner characters, cycles snowman wishes, hides bubble on chat open, and decorates /login', async ({
        page,
    }) => {
        await page.setViewportSize({ width: 1280, height: 720 });
        await setupAuthenticatedDashboard(page, CHRISTMAS_DATES.countdown);
        await page.goto('/dashboard');

        await expect(page.getByTestId('winter-cabin-diorama')).toBeVisible();

        const snowmanButton = page.getByTestId('snowman-widget-button');
        const wishBubble = page.getByTestId('snowman-wish-bubble');
        await expect(snowmanButton).toBeVisible();
        await expect(wishBubble).toHaveCount(0);

        // First click reveals a non-empty festive wish.
        await snowmanButton.click();
        await expect(wishBubble).toBeVisible();
        const firstWish = (await wishBubble.textContent())?.trim() ?? '';
        expect(firstWish.length).toBeGreaterThan(0);

        // Second click advances to a different wish.
        await snowmanButton.click();
        const secondWish = (await wishBubble.textContent())?.trim() ?? '';
        expect(secondWish.length).toBeGreaterThan(0);
        expect(secondWish).not.toBe(firstWish);

        // Opening the chat popover automatically dismisses the wish bubble and disables snowman clicks.
        await page.getByRole('button', { name: 'Mở trợ lý ảo' }).click();
        await expect(wishBubble).toHaveCount(0);
        await expect(snowmanButton).toBeDisabled();
        await snowmanButton.click({ force: true });
        await page.getByRole('button', { name: 'Đóng cửa sổ trò chuyện' }).click();
        await expect(snowmanButton).toBeEnabled();
        await expect(wishBubble).toHaveCount(0);

        // Verify desktop wreath and winter corner scene on /login.
        await mockUnauthenticated(page);
        await page.goto('/login');
        await expect(page.locator('svg[viewBox="0 0 80 80"]')).toBeVisible();
        await expect(page.locator('svg[viewBox="0 0 560 220"]')).toBeVisible();
    });

    test('US5: reverts cleanly to original UI and favicon outside Christmas window', async ({
        page,
    }) => {
        await setupAuthenticatedDashboard(page, CHRISTMAS_DATES.outOfSeason);
        await page.goto('/dashboard');

        await expect(page).toHaveURL(/\/dashboard\/?$/);
        await expect(page.getByText('ONLINE')).toBeVisible();
        await expect(page.locator('link[rel="icon"]')).toHaveAttribute('href', '/logo.jpg');
        await expect(page.getByTestId('snow-mode-toggle')).toHaveCount(0);
        await expect(page.getByTestId('winter-cabin-diorama')).toHaveCount(0);
        await expect(page.getByTestId('snowman-widget-button')).toHaveCount(0);
        await expect(page.locator('canvas')).toHaveCount(0);
    });

    test('US1: loads zero lazy Christmas bundle/CSS assets and keeps defaults off-season (2026-06-15)', async ({
        page,
    }) => {
        const forbiddenChristmasRequests: string[] = [];
        page.on('request', (request) => {
            const { pathname } = new URL(request.url());
            // In Vite dev mode, the eager-safe descriptor metadata modules are served individually.
            const isEagerDescriptorFile =
                /^\/src\/features\/seasonal-theme\/themes\/christmas\/(descriptor|calendar|constants)\.ts$/.test(
                    pathname,
                );
            const isLazyChristmasAsset =
                (/\/themes\/christmas\//.test(pathname) && !isEagerDescriptorFile) ||
                /christmas\.css$/.test(pathname) ||
                /\/assets\/bundle-.*\.(js|css)$/.test(pathname);
            if (isLazyChristmasAsset) {
                forbiddenChristmasRequests.push(request.url());
            }
        });

        await page.clock.install({ time: CHRISTMAS_DATES.outOfSeason });
        await mockDashboardApis(page);
        await mockUnauthenticated(page);

        await page.goto('/login');
        await expect(page).toHaveURL(/\/login\/?$/);
        await expect(page.locator('link[rel="icon"]')).toHaveAttribute('href', '/logo.jpg');
        await expect(page.getByTestId('winter-cabin-diorama')).toHaveCount(0);
        await expect(page.getByTestId('snow-mode-toggle')).toHaveCount(0);
        await expect(page.getByTestId('snowfall-canvas')).toHaveCount(0);
        await expect(page.getByTestId('snowman-widget-button')).toHaveCount(0);
        await expect(page.getByText('Merry Christmas · DUT AI Club')).toHaveCount(0);
        await expect(page.locator('canvas')).toHaveCount(0);

        await mockAuthenticatedUser(page);
        await page.goto('/dashboard');
        await expect(page).toHaveURL(/\/dashboard\/?$/);
        await expect(page.getByText('Trạng thái')).toBeVisible();
        await expect(page.getByText('ONLINE')).toBeVisible();
        await expect(page.locator('link[rel="icon"]')).toHaveAttribute('href', '/logo.jpg');
        await expect(page.getByTestId('winter-cabin-diorama')).toHaveCount(0);
        await expect(page.getByTestId('snow-mode-toggle')).toHaveCount(0);
        await expect(page.getByTestId('snowfall-canvas')).toHaveCount(0);
        await expect(page.getByTestId('snowman-widget-button')).toHaveCount(0);
        await expect(page.getByText('Merry Christmas · DUT AI Club')).toHaveCount(0);
        await expect(page.locator('canvas')).toHaveCount(0);

        expect(forbiddenChristmasRequests).toEqual([]);
    });

    test('US5: exempts /dashboard/robot route from all Christmas decorations', async ({
        page,
    }) => {
        await setupAuthenticatedDashboard(page, CHRISTMAS_DATES.countdown);
        await page.goto('/dashboard/robot');

        await expect(page).toHaveURL(/\/dashboard\/robot/);
        await expect(page.getByRole('heading', { name: 'HR Robot' })).toBeVisible();
        await expect(page.locator('canvas')).toHaveCount(0);
        await expect(page.getByTestId('snow-mode-toggle')).toHaveCount(0);
        await expect(page.getByTestId('snowman-widget-button')).toHaveCount(0);
        await expect(page.getByTestId('winter-cabin-diorama')).toHaveCount(0);
    });

    const viewports = [
        { width: 375, height: 812 },
        { width: 768, height: 1024 },
        { width: 1280, height: 720 },
    ] as const;

    for (const viewport of viewports) {
        test(`Responsive: avoids horizontal overflow at ${viewport.width}x${viewport.height}`, async ({
            page,
        }) => {
            await page.setViewportSize(viewport);
            await setupUnauthenticatedLogin(page, CHRISTMAS_DATES.countdown);
            await page.goto('/login');

            const loginOverflow = await page.evaluate(
                () => document.documentElement.scrollWidth <= window.innerWidth,
            );
            expect(loginOverflow).toBe(true);

            await mockAuthenticatedUser(page);
            await page.goto('/dashboard');
            await expect(page.getByTestId('snow-mode-toggle')).toBeVisible();

            const dashboardOverflow = await page.evaluate(
                () => document.documentElement.scrollWidth <= window.innerWidth,
            );
            expect(dashboardOverflow).toBe(true);

            // On mobile (375x812), verify header title doesn't overlap controls and drawer shows diorama.
            if (viewport.width === 375) {
                const titleBox = await page.getByText('DUT AI MANAGER').boundingBox();
                const toggleBox = await page.getByTestId('snow-mode-toggle').boundingBox();
                expect(titleBox).not.toBeNull();
                expect(toggleBox).not.toBeNull();
                expect(titleBox!.x + titleBox!.width).toBeLessThanOrEqual(toggleBox!.x);

                const menuButton = page.locator('header button:has(.anticon-menu)');
                await expect(menuButton).toBeVisible();
                await menuButton.click();
                await expect(
                    page.locator('.ant-drawer [data-testid="winter-cabin-diorama"]'),
                ).toBeVisible();
            }
        });
    }
});
