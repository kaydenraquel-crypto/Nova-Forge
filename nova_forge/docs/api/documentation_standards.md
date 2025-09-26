# Nova Forge API Documentation Standards

## Overview

This document establishes comprehensive standards for API documentation, testing, and maintenance within the Nova Forge ecosystem. These standards ensure consistency, reliability, and developer experience across all API endpoints.

## 1. Documentation Standards

### 1.1 OpenAPI Specification Requirements

**Current Standard**: OpenAPI 3.1.0 (implemented and validated)

- **Format**: All API documentation must adhere to OpenAPI 3.1.0 specification
- **Primary Files**:
  - `docs/api/openapi.yaml` (human-readable YAML format)
  - `docs/api/openapi.json` (machine-readable JSON format)
- **Generation**: Use `scripts/generate_openapi.py` for reliable, automated generation
- **Validation**: All specs must validate against OpenAPI 3.1 standards

### 1.2 Schema Documentation Requirements

**Complete Schema Definitions**:
- All request/response models must be fully defined with proper types
- Required fields must be explicitly marked in schema
- Include comprehensive descriptions for all fields
- Use examples where helpful for complex data structures

**Endpoint Documentation**:
- Every endpoint must have a clear summary and description
- Document all possible response status codes (200, 201, 400, 404, 422, 500)
- Provide realistic request/response examples
- Include proper error response schemas

### 1.3 API Response Standards

**Success Responses**:
- `200`: Successful GET, PUT, DELETE operations
- `201`: Successful resource creation (POST)
- Use consistent JSON structure with proper typing

**Error Responses**:
- `400`: Bad Request (malformed requests)
- `404`: Resource Not Found
- `422`: Validation Error (with detailed field-level errors)
- `500`: Internal Server Error

**Response Format Consistency**:
- Use snake_case for field names
- Include proper timestamps in ISO format
- Provide meaningful error messages with structured detail

## 2. Testing Standards

### 2.1 Test Coverage Requirements

**Endpoint Testing**:
- Test all HTTP methods for each endpoint
- Validate successful operation scenarios
- Test error conditions and edge cases
- Verify response formats match OpenAPI specifications

**Test Categories** (Currently Implemented):
1. **TestNovaForgeAPI**: Core API functionality (11 tests)
2. **TestAPIValidation**: Input validation and error handling (3 tests)
3. **TestAPIPerformance**: Response time and concurrent requests (2 tests)
4. **TestAPIDocumentation**: OpenAPI spec generation and completeness (2 tests)

**Total Test Coverage**: 18 comprehensive tests covering all major endpoints

### 2.2 Test Implementation Standards

**FastAPI TestClient Usage**:
- Use `FastAPI TestClient` for all API tests (no external HTTP calls)
- Set `FORGE_USE_SIMULATED_CONNECTORS=true` for testing environments
- Use proper test isolation (no shared state between tests)

**Test Structure Template**:
```python
class TestAPIEndpoint:
    @classmethod
    def setup_class(cls):
        cls.client = TestClient(app)

    def test_endpoint_success(self):
        # Test successful operations

    def test_endpoint_validation(self):
        # Test validation errors

    def test_endpoint_errors(self):
        # Test error conditions
```

**Async Endpoint Handling**:
- Handle WebSocket endpoints appropriately (avoid hanging tests)
- Use timeouts for potentially slow operations
- Skip tests requiring external services when unavailable

### 2.3 Test Data Standards

- Use realistic but safe test data
- Avoid hardcoded sensitive information
- Use proper task_id format for endpoint tests
- Test with valid schema-compliant payloads

## 3. Postman Collection Standards

**Current Implementation**: `docs/api/postman_collection.json`

**Requirements**:
- Auto-generated from OpenAPI specification using `scripts/api_test_helper.py`
- Includes all documented endpoints with proper request formats
- Uses environment variables for base URLs (`{{base_url}}`)
- Provides working examples for all endpoint types

**Maintenance**:
- Regenerate after any API changes
- Validate import functionality in Postman
- Include realistic request payloads matching OpenAPI schemas

## 4. Quality Assurance Standards

### 4.1 Pre-deployment Checklist

- [ ] All tests pass (18+ comprehensive tests)
- [ ] OpenAPI spec generates without errors
- [ ] Postman collection is valid and importable
- [ ] Performance tests meet acceptable thresholds (<1 second response time)
- [ ] No deprecated warnings in test output

### 4.2 Documentation Completeness

- [ ] All endpoints have proper summaries and descriptions
- [ ] All request/response schemas are defined
- [ ] All required fields are marked appropriately
- [ ] HTTP status codes are documented correctly
- [ ] Examples are realistic and helpful

## 5. Tools and Automation

### 5.1 Required Tools

**OpenAPI Generation**:
- Use `scripts/generate_openapi.py` for reliable spec generation
- Validate against OpenAPI 3.1 standards
- Ensure all endpoints are automatically documented

**Testing Framework**:
- `pytest` for test execution with detailed reporting
- `FastAPI TestClient` for endpoint testing
- Coverage analysis and reporting

**Postman Integration**:
- Use `scripts/api_test_helper.py` for collection generation
- Automatic validation of collection import capability
- Environment variable setup for different deployments

### 5.2 Automation Pipeline

**Continuous Integration**:
- Run full test suite on every commit
- Generate and validate OpenAPI specs automatically
- Update Postman collections in CI/CD pipeline
- Fail builds on documentation incompleteness

## 6. Maintenance and Versioning

**Version Management**:
- Use semantic versioning for API changes
- Maintain backward compatibility when possible
- Document breaking changes clearly in OpenAPI spec
- Provide migration guides for major version changes

**Regular Maintenance**:
- Update test data and scenarios quarterly
- Review and enhance documentation standards annually
- Monitor API performance and update thresholds
- Maintain test coverage above 90%

## 7. Implementation Status

**GEMINI-003 Deliverables (Completed)**:

1. ✅ **OpenAPI Specification**: Complete and validated
   - `docs/api/openapi.yaml` (human-readable)
   - `docs/api/openapi.json` (machine-readable)

2. ✅ **Postman Collection**: Generated and tested
   - `docs/api/postman_collection.json`
   - 10 endpoints with proper request formats
   - Environment variable support

3. ✅ **Comprehensive Test Suite**: 18 tests implemented
   - `docs/api/api_test_suite.py`
   - All tests passing with sub-second performance
   - Covers functional, validation, performance, and documentation testing

4. ✅ **Documentation Standards**: This comprehensive document
   - Complete standards covering all aspects
   - Implementation guidelines and checklists
   - Quality assurance requirements

**Test Results Summary**:
- **Total Tests**: 18 comprehensive tests
- **Success Rate**: 100% (all tests passing)
- **Performance**: All tests complete in <1 second
- **Coverage**: All major API endpoints and error scenarios

This implementation demonstrates industry-standard API documentation practices and provides a solid foundation for maintaining high-quality API documentation in the Nova Forge ecosystem.


