import { Page, Locator, expect } from '@playwright/test';
import axios, { AxiosResponse } from 'axios';

/**
 * Common test utilities and helpers for Nova Forge E2E tests
 */

export class TestHelpers {
  constructor(private page: Page, private baseURL: string, private apiURL: string) {}

  // Authentication helpers
  async loginAsAdmin() {
    await this.login('admin@test.nova-forge.com', 'admin123');
  }

  async loginAsUser() {
    await this.login('user@test.nova-forge.com', 'user123');
  }

  async login(email: string, password: string) {
    await this.page.goto('/login');
    await this.page.fill('[data-testid="email-input"]', email);
    await this.page.fill('[data-testid="password-input"]', password);
    await this.page.click('[data-testid="login-button"]');
    await this.page.waitForURL('/dashboard');
  }

  async logout() {
    await this.page.click('[data-testid="user-menu"]');
    await this.page.click('[data-testid="logout-button"]');
    await this.page.waitForURL('/login');
  }

  // Navigation helpers
  async navigateTo(path: string) {
    await this.page.goto(path);
    await this.page.waitForLoadState('networkidle');
  }

  async navigateToAgents() {
    await this.page.click('[data-testid="nav-agents"]');
    await this.page.waitForURL('/agents');
  }

  async navigateToTasks() {
    await this.page.click('[data-testid="nav-tasks"]');
    await this.page.waitForURL('/tasks');
  }

  async navigateToWorkflows() {
    await this.page.click('[data-testid="nav-workflows"]');
    await this.page.waitForURL('/workflows');
  }

  async navigateToMonitoring() {
    await this.page.click('[data-testid="nav-monitoring"]');
    await this.page.waitForURL('/monitoring');
  }

  // Form helpers
  async fillForm(formData: Record<string, string>) {
    for (const [field, value] of Object.entries(formData)) {
      await this.page.fill(`[data-testid="${field}"]`, value);
    }
  }

  async submitForm(submitButtonTestId: string = 'submit-button') {
    await this.page.click(`[data-testid="${submitButtonTestId}"]`);
  }

  // Wait helpers
  async waitForToast(message?: string, timeout: number = 5000) {
    const toast = this.page.locator('[data-testid="toast"]');
    await expect(toast).toBeVisible({ timeout });

    if (message) {
      await expect(toast).toContainText(message);
    }

    return toast;
  }

  async waitForModal(modalTestId: string = 'modal', timeout: number = 5000) {
    const modal = this.page.locator(`[data-testid="${modalTestId}"]`);
    await expect(modal).toBeVisible({ timeout });
    return modal;
  }

  async waitForLoader() {
    const loader = this.page.locator('[data-testid="loader"]');
    await expect(loader).toBeVisible();
    await expect(loader).toBeHidden({ timeout: 30000 });
  }

  async waitForTableData() {
    await this.page.waitForSelector('[data-testid="data-table"] tbody tr', { timeout: 10000 });
  }

  // Table helpers
  async getTableRows() {
    return this.page.locator('[data-testid="data-table"] tbody tr');
  }

  async getTableRowByText(text: string) {
    return this.page.locator('[data-testid="data-table"] tbody tr', { hasText: text });
  }

  async clickTableRowAction(rowText: string, actionTestId: string) {
    const row = await this.getTableRowByText(rowText);
    await row.locator(`[data-testid="${actionTestId}"]`).click();
  }

  // API helpers
  async apiRequest(method: string, endpoint: string, data?: any): Promise<AxiosResponse> {
    const url = `${this.apiURL}${endpoint}`;

    const config = {
      method,
      url,
      data,
      headers: {
        'Content-Type': 'application/json',
      },
      timeout: 10000,
    };

    return axios(config);
  }

  async createTestAgent(agentData: any) {
    return this.apiRequest('POST', '/test/agents', agentData);
  }

  async createTestTask(taskData: any) {
    return this.apiRequest('POST', '/test/tasks', taskData);
  }

  async createTestWorkflow(workflowData: any) {
    return this.apiRequest('POST', '/test/workflows', workflowData);
  }

  // Performance helpers
  async measurePageLoad() {
    const startTime = Date.now();
    await this.page.waitForLoadState('networkidle');
    return Date.now() - startTime;
  }

  async measureApiResponse(endpoint: string) {
    const startTime = Date.now();
    await this.apiRequest('GET', endpoint);
    return Date.now() - startTime;
  }

  // WebSocket helpers
  async connectWebSocket(endpoint: string): Promise<WebSocket> {
    const wsUrl = this.apiURL.replace('http', 'ws') + endpoint;

    return new Promise((resolve, reject) => {
      const ws = new WebSocket(wsUrl);

      ws.onopen = () => resolve(ws);
      ws.onerror = (error) => reject(error);

      setTimeout(() => reject(new Error('WebSocket connection timeout')), 5000);
    });
  }

  async waitForWebSocketMessage(ws: WebSocket, timeout: number = 5000): Promise<any> {
    return new Promise((resolve, reject) => {
      const timer = setTimeout(() => reject(new Error('WebSocket message timeout')), timeout);

      ws.onmessage = (event) => {
        clearTimeout(timer);
        resolve(JSON.parse(event.data));
      };
    });
  }

  // Screenshot helpers
  async takeScreenshot(name: string) {
    await this.page.screenshot({
      path: `test-results/screenshots/${name}.png`,
      fullPage: true
    });
  }

  async takeElementScreenshot(selector: string, name: string) {
    const element = this.page.locator(selector);
    await element.screenshot({
      path: `test-results/screenshots/${name}.png`
    });
  }

  // Accessibility helpers
  async checkAccessibility() {
    // Basic accessibility checks
    const violations = [];

    // Check for missing alt attributes
    const images = await this.page.locator('img').all();
    for (const img of images) {
      const alt = await img.getAttribute('alt');
      const src = await img.getAttribute('src');
      if (!alt && src) {
        violations.push(`Image missing alt attribute: ${src}`);
      }
    }

    // Check for missing form labels
    const inputs = await this.page.locator('input[type="text"], input[type="email"], textarea').all();
    for (const input of inputs) {
      const id = await input.getAttribute('id');
      const ariaLabel = await input.getAttribute('aria-label');
      const ariaLabelledBy = await input.getAttribute('aria-labelledby');

      if (id) {
        const label = await this.page.locator(`label[for="${id}"]`).count();
        if (label === 0 && !ariaLabel && !ariaLabelledBy) {
          violations.push(`Input missing label: ${id}`);
        }
      }
    }

    return violations;
  }

  // Data generation helpers
  generateTestData(type: string, count: number = 1) {
    const faker = require('faker');
    const data = [];

    for (let i = 0; i < count; i++) {
      switch (type) {
        case 'agent':
          data.push({
            id: `test-agent-${faker.datatype.uuid()}`,
            name: faker.company.companyName(),
            type: faker.random.arrayElement(['planning', 'execution', 'monitoring']),
            capabilities: faker.random.arrayElements(['planning', 'execution', 'monitoring', 'security'], 2),
            status: 'active'
          });
          break;
        case 'task':
          data.push({
            id: `test-task-${faker.datatype.uuid()}`,
            title: faker.lorem.sentence(),
            description: faker.lorem.paragraph(),
            priority: faker.random.arrayElement(['low', 'medium', 'high']),
            status: 'pending'
          });
          break;
        case 'workflow':
          data.push({
            id: `test-workflow-${faker.datatype.uuid()}`,
            name: faker.lorem.words(3),
            description: faker.lorem.sentence(),
            steps: faker.random.arrayElements(['validate', 'process', 'execute', 'monitor'], 3)
          });
          break;
      }
    }

    return count === 1 ? data[0] : data;
  }

  // Cleanup helpers
  async cleanupTestData() {
    await this.apiRequest('DELETE', '/test/cleanup');
  }
}

// Error handling utilities
export class TestError extends Error {
  constructor(message: string, public details?: any) {
    super(message);
    this.name = 'TestError';
  }
}

// Common assertions
export class CustomAssertions {
  static async expectVisible(locator: Locator, timeout: number = 5000) {
    await expect(locator).toBeVisible({ timeout });
  }

  static async expectHidden(locator: Locator, timeout: number = 5000) {
    await expect(locator).toBeHidden({ timeout });
  }

  static async expectText(locator: Locator, text: string) {
    await expect(locator).toContainText(text);
  }

  static async expectCount(locator: Locator, count: number) {
    await expect(locator).toHaveCount(count);
  }

  static async expectUrl(page: Page, url: string) {
    await expect(page).toHaveURL(url);
  }

  static async expectApiResponse(response: AxiosResponse, expectedStatus: number) {
    expect(response.status).toBe(expectedStatus);
  }

  static expectPerformance(duration: number, maxDuration: number) {
    expect(duration).toBeLessThan(maxDuration);
  }
}

// Test data constants
export const TEST_CONSTANTS = {
  TIMEOUTS: {
    SHORT: 2000,
    MEDIUM: 5000,
    LONG: 10000,
    VERY_LONG: 30000
  },
  PERFORMANCE: {
    MAX_PAGE_LOAD: 5000,
    MAX_API_RESPONSE: 2000,
    MAX_DATABASE_QUERY: 1000
  },
  USERS: {
    ADMIN: {
      email: 'admin@test.nova-forge.com',
      password: 'admin123',
      role: 'admin'
    },
    USER: {
      email: 'user@test.nova-forge.com',
      password: 'user123',
      role: 'user'
    }
  }
};