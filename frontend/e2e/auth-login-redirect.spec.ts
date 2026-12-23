import { test, expect } from '@playwright/test';
import { MOCK_TOKENS, MOCK_USER, mockAllApiCallsEmpty } from './helpers';

test.describe('Auth Login Redirect & Session Verification', () => {
    test('navigates to /dashboard after login when /auth/me succeeds', async ({ page }) => {
        let authenticated = false;
        let capacityCallsWhileUnauthenticated = 0;

        await mockAllApiCallsEmpty(page);

        await page.route('**/api/v1/meetings/capacity/forecast', async (route) => {
            if (!authenticated) {
                capacityCallsWhileUnauthenticated += 1;
            }
            await route.fulfill({
                status: authenticated ? 200 : 401,
                contentType: 'application/json',
                body: JSON.stringify(
                    authenticated
                        ? {
                              is_success: true,
                              status_code: 200,
                              data: {
                                  current_count: 1,
                                  incoming_count: 0,
                                  outgoing_count: 0,
                                  future_count: 1,
                                  status: 'safe',
                                  max_capacity: 31,
                              },
                          }
                        : { is_success: false, status_code: 401, message: 'Not token', data: null }
                ),
            });
        });

        await page.route('**/api/v1/auth/me', async (route) => {
            if (!authenticated) {
                await route.fulfill({
                    status: 401,
                    contentType: 'application/json',
                    body: JSON.stringify({ is_success: false, status_code: 401, message: 'Not token', data: null }),
                });
                return;
            }
            await route.fulfill({
                status: 200,
                contentType: 'application/json',
                body: JSON.stringify({ is_success: true, status_code: 200, message: 'OK', data: MOCK_USER }),
            });
        });

        await page.route('**/api/v1/auth/login', async (route) => {
            authenticated = true;
            await route.fulfill({
                status: 200,
                contentType: 'application/json',
                body: JSON.stringify({
                    is_success: true,
                    status_code: 200,
                    message: 'Đăng nhập thành công',
                    data: MOCK_TOKENS,
                }),
            });
        });

        await page.goto('/login');
        await page.locator('input[placeholder="Email"]').fill('admin@test.com');
        await page.locator('input[placeholder="Password"]').fill('secret123');

        expect(capacityCallsWhileUnauthenticated).toBe(0);

        await page.getByRole('button', { name: /sign in/i }).click();

        await expect(page).toHaveURL(/\/dashboard/, { timeout: 8000 });
        await expect(page.locator('.ant-message-notice')).toContainText('Login successful!');
    });

    test('does not show fake success toast and stays on /login when /auth/me fails after login', async ({ page }) => {
        await page.route('**/api/v1/auth/me', async (route) => {
            await route.fulfill({
                status: 401,
                contentType: 'application/json',
                body: JSON.stringify({ is_success: false, status_code: 401, message: 'Not token', data: null }),
            });
        });

        await page.route('**/api/v1/auth/login', async (route) => {
            await route.fulfill({
                status: 200,
                contentType: 'application/json',
                body: JSON.stringify({
                    is_success: true,
                    status_code: 200,
                    message: 'Đăng nhập thành công',
                    data: MOCK_TOKENS,
                }),
            });
        });

        await page.goto('/login');
        await page.locator('input[placeholder="Email"]').fill('admin@test.com');
        await page.locator('input[placeholder="Password"]').fill('secret123');
        await page.getByRole('button', { name: /sign in/i }).click();

        const notice = page.locator('.ant-message-notice');
        await expect(notice).toBeVisible({ timeout: 5000 });
        await expect(notice).not.toContainText('Login successful!');
        await expect(notice).toContainText('không thể xác minh phiên');
        await expect(page).toHaveURL(/\/login/);
    });
});
