# IMMEDIATE SECURITY FIXES REQUIRED

## 🚨 CRITICAL - Execute Today

### File-by-File Remediation

#### 1. automation/tests/validation_suite.py:660
**BEFORE:**
```python
password = "hardcoded_password_123"
```
**FIX:**
```python
password = os.environ.get("TEST_PASSWORD", "test_password_placeholder")
```

#### 2. automation/tests/validation_suite.py:685-686
**BEFORE:**
```python
api_key = "sk-1234567890abcdef"
password = "secret123"
```
**FIX:**
```python
api_key = os.environ.get("TEST_API_KEY", "test_api_key_placeholder")
password = os.environ.get("TEST_PASSWORD", "test_password_placeholder")
```

#### 3. automation/tests/test_review_engine.py:173-174
**BEFORE:**
```python
password = "secret123"
api_key = "hardcoded_api_key"
```
**FIX:**
```python
password = os.environ.get("TEST_PASSWORD", "test_password_placeholder")
api_key = os.environ.get("TEST_API_KEY", "test_api_key_placeholder")
```

#### 4. backend/forge_orchestrator/auth/routes.py:766
**BEFORE:**
```python
secret = "DEMO_2FA_SECRET" # Placeholder - replace with a securely fetched secret in production
```
**FIX:**
```python
secret = os.environ.get("TOTP_SECRET")
if not secret:
    raise ValueError("TOTP_SECRET environment variable must be set")
```

#### 5. automation/integration_testing/fixtures/test_environment_setup.py:79
**BEFORE:**
```python
password: str = "test_password"
```
**FIX:**
```python
password: str = os.environ.get("TEST_DB_PASSWORD", "test_password_placeholder")
```

### Environment Variables to Set

Create `.env.example` file:
```bash
# Test Environment Variables
TEST_PASSWORD=your_test_password_here
TEST_API_KEY=your_test_api_key_here
TEST_DB_PASSWORD=your_test_db_password_here
TOTP_SECRET=your_totp_secret_here

# Production Environment Variables
DB_PASSWORD=your_production_db_password
REDIS_PASSWORD=your_redis_password
JWT_SECRET_KEY=your_jwt_secret_key
JWT_REFRESH_SECRET_KEY=your_jwt_refresh_secret
```

### Quick Fix Commands

```bash
# 1. Replace hardcoded passwords in test files
sed -i 's/password = "hardcoded_password_123"/password = os.environ.get("TEST_PASSWORD", "test_password_placeholder")/g' automation/tests/validation_suite.py
sed -i 's/api_key = "sk-1234567890abcdef"/api_key = os.environ.get("TEST_API_KEY", "test_api_key_placeholder")/g' automation/tests/validation_suite.py
sed -i 's/password = "secret123"/password = os.environ.get("TEST_PASSWORD", "test_password_placeholder")/g' automation/tests/validation_suite.py

# 2. Fix test_review_engine.py
sed -i 's/password = "secret123"/password = os.environ.get("TEST_PASSWORD", "test_password_placeholder")/g' automation/tests/test_review_engine.py
sed -i 's/api_key = "hardcoded_api_key"/api_key = os.environ.get("TEST_API_KEY", "test_api_key_placeholder")/g' automation/tests/test_review_engine.py

# 3. Add os import where needed
echo "import os" | cat - automation/tests/validation_suite.py > temp && mv temp automation/tests/validation_suite.py
echo "import os" | cat - automation/tests/test_review_engine.py > temp && mv temp automation/tests/test_review_engine.py
```

## COMPLETION CHECKLIST

- [ ] Remove all hardcoded credentials from test files
- [ ] Replace with environment variable lookups
- [ ] Create .env.example file
- [ ] Update CI/CD to use proper secrets
- [ ] Verify tests still pass with environment variables
- [ ] Update documentation about environment setup

## POST-FIX VERIFICATION

```bash
# Run this to verify no hardcoded secrets remain
grep -r "password.*=.*[\"'].*[\"']" --include="*.py" . | grep -v "placeholder\|environ\|getenv"
grep -r "api_key.*=.*[\"'].*[\"']" --include="*.py" . | grep -v "placeholder\|environ\|getenv"
grep -r "secret.*=.*[\"'].*[\"']" --include="*.py" . | grep -v "placeholder\|environ\|getenv"
```

Expected result: Only test fixtures and pattern matching code should appear.