import { FullConfig } from '@playwright/test';
import axios from 'axios';

async function globalTeardown(config: FullConfig) {
  console.log('🧹 Starting Nova Forge E2E Test Suite Global Teardown');

  const apiURL = config.projects[0].use.apiURL || 'http://localhost:8000';

  try {
    // Cleanup test data
    await cleanupTestEnvironment(apiURL);

    // Generate final test report
    await generateTestReport();

    console.log('✅ Global teardown completed successfully');

  } catch (error) {
    console.error('❌ Error during global teardown:', error);
    // Don't throw error to avoid masking test failures
  }
}

async function cleanupTestEnvironment(apiURL: string) {
  console.log('🧹 Cleaning up test environment...');

  try {
    // Remove test data
    await axios.delete(`${apiURL}/test/cleanup`, {
      data: { environment: 'e2e-testing' }
    });

    // Reset database state
    await axios.post(`${apiURL}/test/reset`);

    console.log('✅ Test environment cleanup completed');

  } catch (error) {
    console.error('❌ Failed to cleanup test environment:', error);
    // Continue with teardown even if cleanup fails
  }
}

async function generateTestReport() {
  console.log('📊 Generating final test report...');

  try {
    const fs = require('fs');
    const path = require('path');

    const reportData = {
      testSuite: 'Nova Forge E2E Tests',
      timestamp: new Date().toISOString(),
      environment: 'e2e-testing',
      status: 'completed',
      summary: {
        totalTests: 0,
        passed: 0,
        failed: 0,
        skipped: 0,
        duration: 0
      }
    };

    // Try to read Playwright results if available
    const resultsPath = path.join(__dirname, 'reports', 'results.json');
    if (fs.existsSync(resultsPath)) {
      const results = JSON.parse(fs.readFileSync(resultsPath, 'utf8'));

      if (results.suites) {
        const stats = results.suites.reduce((acc: any, suite: any) => {
          suite.specs?.forEach((spec: any) => {
            spec.tests?.forEach((test: any) => {
              acc.totalTests++;
              if (test.outcome === 'expected') acc.passed++;
              else if (test.outcome === 'unexpected') acc.failed++;
              else acc.skipped++;
            });
          });
          return acc;
        }, { totalTests: 0, passed: 0, failed: 0, skipped: 0 });

        reportData.summary = {
          ...stats,
          duration: results.stats?.duration || 0
        };
      }
    }

    // Write summary report
    const summaryPath = path.join(__dirname, 'reports', 'summary.json');
    fs.mkdirSync(path.dirname(summaryPath), { recursive: true });
    fs.writeFileSync(summaryPath, JSON.stringify(reportData, null, 2));

    console.log('✅ Test report generated:', summaryPath);

  } catch (error) {
    console.error('❌ Failed to generate test report:', error);
  }
}

export default globalTeardown;