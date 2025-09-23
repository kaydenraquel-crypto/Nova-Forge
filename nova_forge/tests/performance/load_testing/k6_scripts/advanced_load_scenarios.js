/**
 * Advanced K6 Load Testing Scenarios for Nova Forge Phase 3
 *
 * This file contains comprehensive load testing scenarios including
 * smoke tests, load tests, stress tests, spike tests, and volume tests
 * with advanced metrics collection and thresholds.
 */

import http from 'k6/http';
import { check, sleep, group } from 'k6';
import { Rate, Trend, Counter, Gauge } from 'k6/metrics';
import { htmlReport } from 'https://raw.githubusercontent.com/benc-uk/k6-reporter/main/dist/bundle.js';
import { textSummary } from 'https://jslib.k6.io/k6-summary/0.0.1/index.js';

// Custom metrics
const errorRate = new Rate('errors');
const apiResponseTime = new Trend('api_response_time');
const apiSuccessfulRequests = new Counter('api_successful_requests');
const activeUsers = new Gauge('active_users');

// Configuration
const BASE_URL = __ENV.BASE_URL || 'http://localhost:8000';
const API_KEY = __ENV.API_KEY || '';

// Test data
const testUsers = [
    { username: 'test_user1', password: 'password123' },
    { username: 'test_user2', password: 'password123' },
    { username: 'test_user3', password: 'password123' }
];

const testTasks = [
    {
        title: 'Load Test Task 1',
        description: 'Performance testing task',
        priority: 'high',
        type: 'performance'
    },
    {
        title: 'Load Test Task 2',
        description: 'Stress testing task',
        priority: 'medium',
        type: 'stress'
    }
];

// Test scenarios configuration
export const options = {
    scenarios: {
        // Smoke Test - Verify basic functionality
        smoke_test: {
            executor: 'constant-vus',
            vus: 1,
            duration: '30s',
            tags: { test_type: 'smoke' },
            env: { SCENARIO: 'smoke' }
        },

        // Load Test - Normal expected load
        load_test: {
            executor: 'ramping-vus',
            startVUs: 0,
            stages: [
                { duration: '2m', target: 10 },  // Ramp up
                { duration: '5m', target: 10 },  // Stay at 10 users
                { duration: '2m', target: 0 },   // Ramp down
            ],
            tags: { test_type: 'load' },
            env: { SCENARIO: 'load' }
        },

        // Stress Test - Above normal load
        stress_test: {
            executor: 'ramping-vus',
            startVUs: 0,
            stages: [
                { duration: '2m', target: 20 },  // Ramp up to stress level
                { duration: '5m', target: 20 },  // Stay at stress level
                { duration: '2m', target: 40 },  // Ramp up to breaking point
                { duration: '5m', target: 40 },  // Stay at breaking point
                { duration: '2m', target: 0 },   // Recovery
            ],
            tags: { test_type: 'stress' },
            env: { SCENARIO: 'stress' }
        },

        // Spike Test - Sudden load increase
        spike_test: {
            executor: 'ramping-vus',
            startVUs: 0,
            stages: [
                { duration: '1m', target: 5 },   // Normal load
                { duration: '10s', target: 50 }, // Spike
                { duration: '3m', target: 5 },   // Back to normal
                { duration: '10s', target: 0 },  // Stop
            ],
            tags: { test_type: 'spike' },
            env: { SCENARIO: 'spike' }
        },

        // Volume Test - Large amounts of data
        volume_test: {
            executor: 'constant-vus',
            vus: 5,
            duration: '10m',
            tags: { test_type: 'volume' },
            env: { SCENARIO: 'volume' }
        },

        // Soak Test - Extended duration
        soak_test: {
            executor: 'constant-vus',
            vus: 8,
            duration: '30m',
            tags: { test_type: 'soak' },
            env: { SCENARIO: 'soak' }
        }
    },

    // Performance thresholds
    thresholds: {
        // HTTP request duration thresholds
        'http_req_duration': [
            'p(50) < 500',    // 50% of requests under 500ms
            'p(95) < 2000',   // 95% of requests under 2s
            'p(99) < 5000',   // 99% of requests under 5s
        ],

        // Error rate thresholds
        'http_req_failed': [
            'rate < 0.05',    // Error rate under 5%
        ],

        // Custom metrics thresholds
        'errors': ['rate < 0.1'],
        'api_response_time': ['p(95) < 1500'],

        // Scenario-specific thresholds
        'http_req_duration{test_type:smoke}': ['p(95) < 500'],
        'http_req_duration{test_type:load}': ['p(95) < 1000'],
        'http_req_duration{test_type:stress}': ['p(95) < 3000'],
        'http_req_duration{test_type:spike}': ['p(95) < 2000'],
    },

    // Additional configuration
    userAgent: 'Nova Forge Load Test/1.0',
    insecureSkipTLSVerify: true,
    noConnectionReuse: false,

    // Cloud configuration (for k6 cloud)
    ext: {
        loadimpact: {
            projectID: 3649,
            name: 'Nova Forge Performance Test'
        }
    }
};

// Setup function - runs once before all scenarios
export function setup() {
    console.log('Setting up load test environment...');

    // Verify API is accessible
    const healthCheck = http.get(`${BASE_URL}/api/health`);

    if (healthCheck.status !== 200) {
        console.error(`Health check failed: ${healthCheck.status}`);
        throw new Error('API is not accessible');
    }

    console.log('API health check passed');

    // Return setup data for use in scenarios
    return {
        baseUrl: BASE_URL,
        setupTime: new Date().toISOString(),
        healthCheckStatus: healthCheck.status
    };
}

// Main test function
export default function(data) {
    const scenario = __ENV.SCENARIO || 'load';

    // Update active users metric
    activeUsers.add(1);

    group('Nova Forge Load Test', function() {
        switch(scenario) {
            case 'smoke':
                smokTestScenario(data);
                break;
            case 'load':
                loadTestScenario(data);
                break;
            case 'stress':
                stressTestScenario(data);
                break;
            case 'spike':
                spikeTestScenario(data);
                break;
            case 'volume':
                volumeTestScenario(data);
                break;
            case 'soak':
                soakTestScenario(data);
                break;
            default:
                loadTestScenario(data);
        }
    });

    // Think time between iterations
    sleep(1);
}

// Smoke test scenario - Basic functionality verification
function smokTestScenario(data) {
    group('Smoke Test - Basic API Functionality', function() {
        // Health check
        const healthRes = http.get(`${BASE_URL}/api/health`);
        check(healthRes, {
            'health check status is 200': (r) => r.status === 200,
            'health check response time < 200ms': (r) => r.timings.duration < 200,
        });

        // API version check
        const versionRes = http.get(`${BASE_URL}/api/version`);
        check(versionRes, {
            'version endpoint accessible': (r) => r.status === 200,
        });

        // Metrics endpoint
        const metricsRes = http.get(`${BASE_URL}/api/metrics`);
        check(metricsRes, {
            'metrics endpoint accessible': (r) => r.status === 200,
        });
    });
}

// Load test scenario - Normal expected load
function loadTestScenario(data) {
    group('Load Test - Normal Operations', function() {
        // Authentication
        const authToken = authenticateUser();

        if (authToken) {
            // Get tasks
            getTasks(authToken);

            // Create task
            createTask(authToken);

            // Update task
            updateTask(authToken);

            // Get agents
            getAgents(authToken);

            // Workflow operations
            workflowOperations(authToken);
        }
    });
}

// Stress test scenario - Above normal load
function stressTestScenario(data) {
    group('Stress Test - High Load Operations', function() {
        // Rapid authentication attempts
        const authToken = authenticateUser();

        if (authToken) {
            // Multiple concurrent operations
            group('Concurrent Operations', function() {
                // Batch operations
                for (let i = 0; i < 5; i++) {
                    createTask(authToken);
                    getTasks(authToken);
                }

                // Large data operations
                getLargeDataset(authToken);

                // Complex queries
                complexQueries(authToken);
            });
        }
    });
}

// Spike test scenario - Sudden load increase
function spikeTestScenario(data) {
    group('Spike Test - Sudden Load Increase', function() {
        // Simulate sudden user activity
        const authToken = authenticateUser();

        if (authToken) {
            // Rapid successive requests
            for (let i = 0; i < 10; i++) {
                getTasks(authToken);
                sleep(0.1); // Minimal delay
            }
        }
    });
}

// Volume test scenario - Large amounts of data
function volumeTestScenario(data) {
    group('Volume Test - Large Data Operations', function() {
        const authToken = authenticateUser();

        if (authToken) {
            // Create large number of tasks
            for (let i = 0; i < 20; i++) {
                createLargeTask(authToken, i);
            }

            // Bulk operations
            bulkOperations(authToken);

            // Large dataset retrieval
            getLargeDataset(authToken);
        }
    });
}

// Soak test scenario - Extended duration testing
function soakTestScenario(data) {
    group('Soak Test - Extended Operations', function() {
        const authToken = authenticateUser();

        if (authToken) {
            // Steady operations over time
            getTasks(authToken);
            createTask(authToken);
            getAgents(authToken);

            // Memory leak detection through repeated operations
            for (let i = 0; i < 3; i++) {
                complexQueries(authToken);
                sleep(2);
            }
        }
    });
}

// Helper functions for API operations

function authenticateUser() {
    const user = testUsers[Math.floor(Math.random() * testUsers.length)];

    const loginResponse = http.post(`${BASE_URL}/api/auth/login`,
        JSON.stringify(user),
        {
            headers: {
                'Content-Type': 'application/json',
            },
        }
    );

    const success = check(loginResponse, {
        'login successful': (r) => r.status === 200,
        'login response time acceptable': (r) => r.timings.duration < 1000,
    });

    errorRate.add(!success);
    apiResponseTime.add(loginResponse.timings.duration);

    if (success) {
        apiSuccessfulRequests.add(1);
        return loginResponse.json('token');
    }

    return null;
}

function getTasks(authToken) {
    const response = http.get(`${BASE_URL}/api/tasks`, {
        headers: {
            'Authorization': `Bearer ${authToken}`,
            'Content-Type': 'application/json',
        },
    });

    const success = check(response, {
        'get tasks successful': (r) => r.status === 200,
        'get tasks response time acceptable': (r) => r.timings.duration < 2000,
        'get tasks returns array': (r) => Array.isArray(r.json()),
    });

    errorRate.add(!success);
    apiResponseTime.add(response.timings.duration);

    if (success) {
        apiSuccessfulRequests.add(1);
    }

    return response;
}

function createTask(authToken) {
    const task = testTasks[Math.floor(Math.random() * testTasks.length)];

    const response = http.post(`${BASE_URL}/api/tasks`,
        JSON.stringify({
            ...task,
            id: `load-test-task-${Date.now()}-${Math.random()}`
        }),
        {
            headers: {
                'Authorization': `Bearer ${authToken}`,
                'Content-Type': 'application/json',
            },
        }
    );

    const success = check(response, {
        'create task successful': (r) => r.status === 201,
        'create task response time acceptable': (r) => r.timings.duration < 3000,
        'create task returns task id': (r) => r.json('id') !== undefined,
    });

    errorRate.add(!success);
    apiResponseTime.add(response.timings.duration);

    if (success) {
        apiSuccessfulRequests.add(1);
        return response.json('id');
    }

    return null;
}

function updateTask(authToken) {
    // First, get existing tasks to update one
    const tasksResponse = getTasks(authToken);

    if (tasksResponse.status === 200) {
        const tasks = tasksResponse.json();

        if (tasks.length > 0) {
            const taskToUpdate = tasks[0];

            const response = http.put(`${BASE_URL}/api/tasks/${taskToUpdate.id}`,
                JSON.stringify({
                    ...taskToUpdate,
                    status: 'in_progress',
                    updated_at: new Date().toISOString()
                }),
                {
                    headers: {
                        'Authorization': `Bearer ${authToken}`,
                        'Content-Type': 'application/json',
                    },
                }
            );

            const success = check(response, {
                'update task successful': (r) => r.status === 200,
                'update task response time acceptable': (r) => r.timings.duration < 2000,
            });

            errorRate.add(!success);
            apiResponseTime.add(response.timings.duration);

            if (success) {
                apiSuccessfulRequests.add(1);
            }
        }
    }
}

function getAgents(authToken) {
    const response = http.get(`${BASE_URL}/api/agents`, {
        headers: {
            'Authorization': `Bearer ${authToken}`,
            'Content-Type': 'application/json',
        },
    });

    const success = check(response, {
        'get agents successful': (r) => r.status === 200,
        'get agents response time acceptable': (r) => r.timings.duration < 2000,
    });

    errorRate.add(!success);
    apiResponseTime.add(response.timings.duration);

    if (success) {
        apiSuccessfulRequests.add(1);
    }

    return response;
}

function workflowOperations(authToken) {
    group('Workflow Operations', function() {
        // Get workflows
        const workflowsResponse = http.get(`${BASE_URL}/api/workflows`, {
            headers: {
                'Authorization': `Bearer ${authToken}`,
                'Content-Type': 'application/json',
            },
        });

        check(workflowsResponse, {
            'get workflows successful': (r) => r.status === 200,
        });

        // Create workflow
        const workflowData = {
            name: `Load Test Workflow ${Date.now()}`,
            description: 'Performance testing workflow',
            steps: [
                { name: 'step1', type: 'task', config: {} },
                { name: 'step2', type: 'task', config: {} }
            ]
        };

        const createResponse = http.post(`${BASE_URL}/api/workflows`,
            JSON.stringify(workflowData),
            {
                headers: {
                    'Authorization': `Bearer ${authToken}`,
                    'Content-Type': 'application/json',
                },
            }
        );

        check(createResponse, {
            'create workflow successful': (r) => r.status === 201,
        });
    });
}

function createLargeTask(authToken, index) {
    const largeTaskData = {
        title: `Large Load Test Task ${index}`,
        description: 'A' + 'b'.repeat(1000), // Large description
        priority: 'medium',
        type: 'volume_test',
        metadata: {
            large_field: 'x'.repeat(500),
            test_data: Array(100).fill(0).map((_, i) => ({ index: i, value: `data_${i}` }))
        }
    };

    const response = http.post(`${BASE_URL}/api/tasks`,
        JSON.stringify(largeTaskData),
        {
            headers: {
                'Authorization': `Bearer ${authToken}`,
                'Content-Type': 'application/json',
            },
        }
    );

    check(response, {
        'create large task successful': (r) => r.status === 201,
        'create large task response time acceptable': (r) => r.timings.duration < 5000,
    });
}

function bulkOperations(authToken) {
    group('Bulk Operations', function() {
        // Bulk task creation
        const bulkTasks = Array(10).fill(0).map((_, i) => ({
            title: `Bulk Task ${i}`,
            description: `Bulk operation task ${i}`,
            priority: 'low',
            type: 'bulk_test'
        }));

        const response = http.post(`${BASE_URL}/api/tasks/bulk`,
            JSON.stringify({ tasks: bulkTasks }),
            {
                headers: {
                    'Authorization': `Bearer ${authToken}`,
                    'Content-Type': 'application/json',
                },
            }
        );

        check(response, {
            'bulk operations successful': (r) => r.status === 201,
            'bulk operations response time acceptable': (r) => r.timings.duration < 10000,
        });
    });
}

function getLargeDataset(authToken) {
    const response = http.get(`${BASE_URL}/api/tasks?limit=1000&include_metadata=true`, {
        headers: {
            'Authorization': `Bearer ${authToken}`,
            'Content-Type': 'application/json',
        },
    });

    const success = check(response, {
        'get large dataset successful': (r) => r.status === 200,
        'get large dataset response time acceptable': (r) => r.timings.duration < 10000,
        'large dataset response size reasonable': (r) => r.body.length > 1000,
    });

    errorRate.add(!success);
    apiResponseTime.add(response.timings.duration);

    if (success) {
        apiSuccessfulRequests.add(1);
    }
}

function complexQueries(authToken) {
    group('Complex Queries', function() {
        // Complex filtering
        const filterResponse = http.get(
            `${BASE_URL}/api/tasks?priority=high&status=active&type=performance&sort=created_at&order=desc&limit=50`,
            {
                headers: {
                    'Authorization': `Bearer ${authToken}`,
                    'Content-Type': 'application/json',
                },
            }
        );

        check(filterResponse, {
            'complex filter query successful': (r) => r.status === 200,
        });

        // Search query
        const searchResponse = http.get(
            `${BASE_URL}/api/search?q=performance&type=tasks&advanced=true`,
            {
                headers: {
                    'Authorization': `Bearer ${authToken}`,
                    'Content-Type': 'application/json',
                },
            }
        );

        check(searchResponse, {
            'search query successful': (r) => r.status === 200,
        });

        // Analytics query
        const analyticsResponse = http.get(
            `${BASE_URL}/api/analytics/tasks?group_by=priority&date_range=30d&metrics=count,avg_duration`,
            {
                headers: {
                    'Authorization': `Bearer ${authToken}`,
                    'Content-Type': 'application/json',
                },
            }
        );

        check(analyticsResponse, {
            'analytics query successful': (r) => r.status === 200,
        });
    });
}

// Teardown function - runs once after all scenarios
export function teardown(data) {
    console.log('Tearing down load test environment...');
    console.log(`Test completed at: ${new Date().toISOString()}`);
    console.log(`Setup data: ${JSON.stringify(data)}`);
}

// Custom summary handler
export function handleSummary(data) {
    return {
        'stdout': textSummary(data, { indent: ' ', enableColors: true }),
        'summary.html': htmlReport(data),
        'summary.json': JSON.stringify(data, null, 2),
    };
}

// WebSocket test for real-time features
export function websocketTest() {
    group('WebSocket Load Test', function() {
        // This would test real-time features if WebSocket support is available
        console.log('WebSocket testing would be implemented here for real-time features');
    });
}