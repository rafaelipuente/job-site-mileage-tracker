import { test, expect } from "@playwright/test";

test.use({
  viewport: { width: 393, height: 852 },
});

test.describe("Liquid Glass UI Screenshots - iPhone 16 Pro (393x852)", () => {
  test("login page", async ({ page }) => {
    await page.goto("/login");
    await expect(page.getByText("Mileage Tracker")).toBeVisible();
    await expect(page.locator("form")).toBeVisible();
    
    await page.screenshot({
      path: "/opt/cursor/artifacts/screenshot-login.png",
      fullPage: false,
    });
  });

  test("signup page", async ({ page }) => {
    await page.goto("/signup");
    await expect(page.getByRole("heading", { name: "Create Account" })).toBeVisible();
    
    await page.screenshot({
      path: "/opt/cursor/artifacts/screenshot-signup.png",
      fullPage: false,
    });
  });

  test("home page idle state", async ({ page, context }) => {
    await page.route("**/v1/days/today", async (route) => {
      await route.fulfill({
        status: 200,
        contentType: "application/json",
        body: JSON.stringify({
          id: "test-id",
          date: new Date().toISOString().split("T")[0],
          stops: [{
            id: "stop-1",
            workday_id: "test-id",
            seq: 1,
            arrived_at: new Date(Date.now() - 2 * 60 * 60 * 1000).toISOString(),
            left_at: new Date(Date.now() - 1 * 60 * 60 * 1000).toISOString(),
            lat: 40.7128,
            lng: -74.0060,
            accuracy_m: 10,
            address: "123 Main Street, New York, NY",
            source: "manual",
          }],
          legs: [],
          saved_locations: [],
          active_stop: null,
          total_on_site_minutes: 60,
          total_miles: "12.5",
        }),
      });
    });

    await page.route("**/v1/auth/me", async (route) => {
      await route.fulfill({
        status: 200,
        contentType: "application/json",
        body: JSON.stringify({
          id: "user-123",
          email: "test@example.com",
          name: "Test User",
          created_at: new Date().toISOString(),
        }),
      });
    });

    await page.addInitScript(() => {
      window.localStorage.setItem("access_token", "fake-token-for-testing");
    });

    await page.goto("/");
    await expect(page.getByRole("button", { name: "Start" })).toBeVisible();

    await page.screenshot({
      path: "/opt/cursor/artifacts/screenshot-home-idle.png",
      fullPage: false,
    });
  });

  test("home page active state", async ({ page, context }) => {
    await context.addCookies([{
      name: 'access_token',
      value: 'fake-token',
      domain: 'localhost',
      path: '/',
    }]);

    const arrivedAt = new Date(Date.now() - 15 * 60 * 1000).toISOString();
    
    await page.route("**/v1/days/today", async (route) => {
      await route.fulfill({
        status: 200,
        contentType: "application/json",
        body: JSON.stringify({
          id: "test-id",
          date: new Date().toISOString().split("T")[0],
          stops: [{
            id: "stop-1",
            workday_id: "test-id",
            seq: 1,
            arrived_at: arrivedAt,
            left_at: null,
            lat: 40.7128,
            lng: -74.0060,
            accuracy_m: 10,
            address: "123 Main Street, New York, NY",
            source: "manual",
          }],
          legs: [],
          saved_locations: [],
          active_stop: {
            id: "stop-1",
            workday_id: "test-id",
            seq: 1,
            arrived_at: arrivedAt,
            left_at: null,
            lat: 40.7128,
            lng: -74.0060,
            accuracy_m: 10,
            address: "123 Main Street, New York, NY",
            source: "manual",
          },
          total_on_site_minutes: 15,
          total_miles: "0.0",
        }),
      });
    });

    await page.route("**/v1/auth/me", async (route) => {
      await route.fulfill({
        status: 200,
        contentType: "application/json",
        body: JSON.stringify({
          id: "user-123",
          email: "test@example.com",
          name: "Test User",
          created_at: new Date().toISOString(),
        }),
      });
    });

    await page.addInitScript(() => {
      window.localStorage.setItem("access_token", "fake-token-for-testing");
    });

    await page.goto("/");
    await expect(page.getByText("Stop")).toBeVisible();

    await page.screenshot({
      path: "/opt/cursor/artifacts/screenshot-home-active.png",
      fullPage: false,
    });
  });

  test("today page with stops", async ({ page, context }) => {
    await context.addCookies([{
      name: 'access_token',
      value: 'fake-token',
      domain: 'localhost',
      path: '/',
    }]);

    const stop1Time = new Date(Date.now() - 3 * 60 * 60 * 1000);
    const stop2Time = new Date(Date.now() - 2 * 60 * 60 * 1000);
    
    await page.route("**/v1/days/today", async (route) => {
      await route.fulfill({
        status: 200,
        contentType: "application/json",
        body: JSON.stringify({
          id: "test-id",
          date: new Date().toISOString().split("T")[0],
          stops: [
            {
              id: "stop-1",
              workday_id: "test-id",
              seq: 1,
              arrived_at: stop1Time.toISOString(),
              left_at: new Date(stop1Time.getTime() + 45 * 60 * 1000).toISOString(),
              lat: 40.7128,
              lng: -74.0060,
              accuracy_m: 10,
              address: "123 Main Street, New York, NY",
              source: "manual",
            },
            {
              id: "stop-2",
              workday_id: "test-id",
              seq: 2,
              arrived_at: stop2Time.toISOString(),
              left_at: null,
              lat: 40.7580,
              lng: -73.9855,
              accuracy_m: 8,
              address: "456 Broadway, Manhattan, NY",
              source: "auto_dwell",
            },
          ],
          legs: [
            {
              id: "leg-1",
              workday_id: "test-id",
              from_stop_id: "stop-1",
              to_stop_id: "stop-2",
              miles: "3.2",
              method: "routing",
              drove_via: [],
            },
          ],
          saved_locations: [],
          active_stop: {
            id: "stop-2",
            workday_id: "test-id",
            seq: 2,
            arrived_at: stop2Time.toISOString(),
            left_at: null,
            lat: 40.7580,
            lng: -73.9855,
            accuracy_m: 8,
            address: "456 Broadway, Manhattan, NY",
            source: "auto_dwell",
          },
          total_on_site_minutes: 105,
          total_miles: "3.2",
        }),
      });
    });

    await page.route("**/v1/auth/me", async (route) => {
      await route.fulfill({
        status: 200,
        contentType: "application/json",
        body: JSON.stringify({
          id: "user-123",
          email: "test@example.com",
          name: "Test User",
          created_at: new Date().toISOString(),
        }),
      });
    });

    await page.addInitScript(() => {
      window.localStorage.setItem("access_token", "fake-token-for-testing");
    });

    await page.goto("/today");
    await expect(page.getByText("Today")).toBeVisible();

    await page.screenshot({
      path: "/opt/cursor/artifacts/screenshot-today.png",
      fullPage: false,
    });
  });

  test("settings page", async ({ page, context }) => {
    await context.addCookies([{
      name: 'access_token',
      value: 'fake-token',
      domain: 'localhost',
      path: '/',
    }]);

    await page.route("**/v1/auth/me", async (route) => {
      await route.fulfill({
        status: 200,
        contentType: "application/json",
        body: JSON.stringify({
          id: "user-123",
          email: "test@example.com",
          name: "Test User",
          created_at: new Date().toISOString(),
        }),
      });
    });

    await page.route("**/v1/days/today", async (route) => {
      await route.fulfill({
        status: 200,
        contentType: "application/json",
        body: JSON.stringify({
          id: "test-id",
          date: new Date().toISOString().split("T")[0],
          stops: [],
          legs: [],
          saved_locations: [],
          active_stop: null,
          total_on_site_minutes: 0,
          total_miles: "0.0",
        }),
      });
    });

    await page.addInitScript(() => {
      window.localStorage.setItem("access_token", "fake-token-for-testing");
    });

    await page.goto("/settings");
    await expect(page.getByRole("heading", { name: "Settings" })).toBeVisible();
    await expect(page.getByText("test@example.com")).toBeVisible();

    await page.screenshot({
      path: "/opt/cursor/artifacts/screenshot-settings.png",
      fullPage: false,
    });
  });
});
