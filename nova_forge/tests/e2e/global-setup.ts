import { FullConfig, chromium } from '@playwright/test';
import axios from 'axios';

async function globalSetup(config: FullConfig) {
  console.log('🚀 Starting Nova Forge E2E Test Suite Global Setup');

  const baseURL = config.projects[0].use.baseURL || 'http://localhost:3000';
  const apiURL = config.projects[0].use.apiURL || 'http://localhost:8000';

  // Wait for services to be ready
  await waitForService(apiURL, 'Backend API');
  await waitForService(baseURL, 'Frontend UI');

  // Setup test data and authentication
  await setupTestEnvironment(apiURL);

  console.log('✅ Global setup completed successfully');
}

async function waitForService(url: string, serviceName: string, maxAttempts = 30) {
  console.log(`⏳ Waiting for ${serviceName} at ${url}...`);

  for (let attempt = 1; attempt <= maxAttempts; attempt++) {
    try {
      const response = await axios.get(`${url}/health`, { timeout: 5000 });
      if (response.status === 200) {
        console.log(`✅ ${serviceName} is ready`);
        return;
      }
    } catch (error) {
      console.log(`⏳ Attempt ${attempt}/${maxAttempts}: ${serviceName} not ready yet...`);
      await new Promise(resolve => setTimeout(resolve, 2000));
    }
  }

  throw new Error(`❌ ${serviceName} failed to start after ${maxAttempts} attempts`);
}

async function setupTestEnvironment(apiURL: string) {
  console.log('🛠️  Setting up test environment...');

  try {
    // Initialize database with test data
    await axios.post(`${apiURL}/test/setup`, {
      environment: 'e2e-testing',
      resetData: true
    });

    // Create test users and agents
    const testUsers = [
      {
        id: 'test-admin-user',
        email: 'admin@test.nova-forge.com',
        role: 'admin',
        capabilities: ['admin', 'orchestration', 'monitoring']
      },
      {
        id: 'test-regular-user',
        email: 'user@test.nova-forge.com',
        role: 'user',
        capabilities: ['task_assignment', 'basic_monitoring']
      }
    ];

    for (const user of testUsers) {
      await axios.post(`${apiURL}/test/users`, user);
    }

    // Create test agents
    const testAgents = [
      {
        id: 'test-planning-agent',
        name: 'Test Planning Agent',
        type: 'planning',
        capabilities: ['planning', 'strategy', 'coordination'],
        status: 'active'
      },
      {
        id: 'test-execution-agent',
        name: 'Test Execution Agent',
        type: 'execution',
        capabilities: ['execution', 'monitoring', 'reporting'],
        status: 'active'
      },
      {
        id: 'test-security-agent',
        name: 'Test Security Agent',
        type: 'security',
        capabilities: ['security_scanning', 'compliance', 'audit'],
        status: 'active'
      }
    ];

    for (const agent of testAgents) {
      await axios.post(`${apiURL}/test/agents`, agent);
    }

    // Create test workflows
    const testWorkflows = [
      {
        id: 'test-onboarding-workflow',
        name: 'Agent Onboarding Test Workflow',
        steps: ['validate', 'register', 'configure', 'activate'],
        triggers: ['manual', 'api']
      },
      {
        id: 'test-task-workflow',
        name: 'Task Assignment Test Workflow',
        steps: ['create', 'assign', 'execute', 'monitor', 'complete'],
        triggers: ['manual', 'scheduled', 'event']
      }
    ];

    for (const workflow of testWorkflows) {
      await axios.post(`${apiURL}/test/workflows`, workflow);
    }

    console.log('✅ Test environment setup completed');

  } catch (error) {
    console.error('❌ Failed to setup test environment:', error);
    throw error;
  }
}

export default globalSetup;