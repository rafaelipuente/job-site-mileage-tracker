import { defineConfig, devices } from "@playwright/test";

export default defineConfig({
  testDir: "./e2e",
  fullyParallel: true,
  forbidOnly: !!process.env.CI,
  retries: process.env.CI ? 2 : 0,
  workers: process.env.CI ? 1 : undefined,
  reporter: "html",
  outputDir: "./e2e/artifacts",
  
  use: {
    baseURL: "http://localhost:4173",
    trace: "on-first-retry",
  },

  projects: [
    {
      name: "iPhone SE",
      use: {
        ...devices["iPhone SE"],
        browserName: "webkit",
      },
    },
    {
      name: "iPhone 12",
      use: {
        ...devices["iPhone 12"],
        browserName: "webkit",
      },
    },
    {
      name: "iPhone 12 Pro Max",
      use: {
        ...devices["iPhone 12 Pro Max"],
        browserName: "webkit",
      },
    },
    {
      name: "iPhone 13",
      use: {
        ...devices["iPhone 13"],
        browserName: "webkit",
      },
    },
    {
      name: "iPhone 14",
      use: {
        ...devices["iPhone 14"],
        browserName: "webkit",
      },
    },
  ],

  webServer: {
    command: "npm run preview -- --port 4173",
    url: "http://localhost:4173",
    reuseExistingServer: !process.env.CI,
    timeout: 30 * 1000,
  },
});
