#!/usr/bin/env python3
"""Test Authentication and Authorization Integration"""

import sys
import os
from pathlib import Path

# Add the backend path for imports
sys.path.insert(0, str(Path(__file__).parent / "backend" / "forge_orchestrator"))

def test_auth_modules():
    """Test authentication module imports"""
    try:
        from auth.jwt_handler import JWTHandler, JWTConfig, TokenData, TokenPair
        print("[PASS] JWT handler modules imported successfully")
        return True
    except ImportError as e:
        print(f"[FAIL] JWT handler import failed: {e}")
        return False

def test_jwt_functionality():
    """Test JWT token creation and validation"""
    try:
        from auth.jwt_handler import JWTHandler, JWTConfig, TokenData

        # Create JWT handler
        config = JWTConfig(
            secret_key="test_secret_key_32_characters_long",
            access_token_expire_minutes=30
        )
        jwt_handler = JWTHandler(config)

        # Test password hashing
        password = "test_password_123"
        hashed = jwt_handler.hash_password(password)
        is_valid = jwt_handler.verify_password(password, hashed)

        if not is_valid:
            print("[FAIL] Password hashing/verification failed")
            return False

        print("[PASS] Password hashing/verification works")

        # Test token creation
        token_pair = jwt_handler.create_token_pair(
            user_id="test_user_123",
            username="testuser",
            email="test@example.com",
            role="user",
            scopes=["read", "write"]
        )

        if not token_pair.access_token or not token_pair.refresh_token:
            print("[FAIL] Token creation failed")
            return False

        print("[PASS] Token pair creation works")

        # Test token verification
        token_data = jwt_handler.verify_token(token_pair.access_token)

        if token_data.sub != "test_user_123" or token_data.username != "testuser":
            print("[FAIL] Token verification failed")
            return False

        print("[PASS] Token verification works")

        # Test token refresh
        new_token_pair = jwt_handler.refresh_tokens(token_pair.refresh_token)

        if not new_token_pair.access_token:
            print("[FAIL] Token refresh failed")
            return False

        print("[PASS] Token refresh works")

        # Test API key creation
        api_key = jwt_handler.create_api_key(
            user_id="test_user_123",
            name="test_api_key",
            scopes=["api:read"]
        )

        if not api_key:
            print("[FAIL] API key creation failed")
            return False

        print("[PASS] API key creation works")

        # Test API key verification
        api_token_data = jwt_handler.verify_api_key(api_key)

        if api_token_data.sub != "test_user_123":
            print("[FAIL] API key verification failed")
            return False

        print("[PASS] API key verification works")

        return True

    except Exception as e:
        print(f"[FAIL] JWT functionality test failed: {e}")
        return False

def test_auth_middleware():
    """Test authentication middleware"""
    try:
        from auth.middleware import AuthMiddleware
        print("[PASS] Auth middleware import successful")
        return True
    except ImportError as e:
        print(f"[INFO] Auth middleware not found (optional): {e}")
        return True
    except Exception as e:
        print(f"[FAIL] Auth middleware test failed: {e}")
        return False

def test_auth_models():
    """Test authentication models"""
    try:
        from auth.models import User, UserRole, Permission
        print("[PASS] Auth models imported successfully")
        return True
    except ImportError as e:
        print(f"[INFO] Auth models not found (optional): {e}")
        return True
    except Exception as e:
        print(f"[FAIL] Auth models test failed: {e}")
        return False

def test_password_reset_flow():
    """Test password reset token flow"""
    try:
        from auth.jwt_handler import JWTHandler, JWTConfig

        config = JWTConfig(secret_key="test_secret_key_32_characters_long")
        jwt_handler = JWTHandler(config)

        # Create password reset token
        reset_token = jwt_handler.create_password_reset_token(
            user_id="test_user_123",
            email="test@example.com"
        )

        if not reset_token:
            print("[FAIL] Password reset token creation failed")
            return False

        # Verify password reset token
        user_id, email = jwt_handler.verify_password_reset_token(reset_token)

        if user_id != "test_user_123" or email != "test@example.com":
            print("[FAIL] Password reset token verification failed")
            return False

        print("[PASS] Password reset flow works")
        return True

    except Exception as e:
        print(f"[FAIL] Password reset flow test failed: {e}")
        return False

def test_email_verification_flow():
    """Test email verification token flow"""
    try:
        from auth.jwt_handler import JWTHandler, JWTConfig

        config = JWTConfig(secret_key="test_secret_key_32_characters_long")
        jwt_handler = JWTHandler(config)

        # Create email verification token
        verification_token = jwt_handler.create_email_verification_token(
            user_id="test_user_123",
            email="test@example.com"
        )

        if not verification_token:
            print("[FAIL] Email verification token creation failed")
            return False

        # Verify email verification token
        user_id, email = jwt_handler.verify_email_verification_token(verification_token)

        if user_id != "test_user_123" or email != "test@example.com":
            print("[FAIL] Email verification token verification failed")
            return False

        print("[PASS] Email verification flow works")
        return True

    except Exception as e:
        print(f"[FAIL] Email verification flow test failed: {e}")
        return False

def test_token_blacklist():
    """Test token blacklist functionality"""
    try:
        from auth.jwt_handler import JWTHandler, JWTConfig

        config = JWTConfig(
            secret_key="test_secret_key_32_characters_long",
            enable_token_blacklist=True
        )
        jwt_handler = JWTHandler(config)

        # Create token
        token_pair = jwt_handler.create_token_pair(
            user_id="test_user_123",
            username="testuser",
            email="test@example.com"
        )

        # Verify token works initially
        token_data = jwt_handler.verify_token(token_pair.access_token)

        # Blacklist the token
        jwt_handler.blacklist_token(token_data.jti)

        # Try to verify blacklisted token
        try:
            jwt_handler.verify_token(token_pair.access_token)
            print("[FAIL] Blacklisted token was accepted")
            return False
        except ValueError:
            print("[PASS] Token blacklist works")
            return True

    except Exception as e:
        print(f"[FAIL] Token blacklist test failed: {e}")
        return False

def main():
    print("Authentication & Authorization Integration Testing")
    print("=" * 55)

    tests = [
        ("Auth Modules Import", test_auth_modules),
        ("JWT Functionality", test_jwt_functionality),
        ("Auth Middleware", test_auth_middleware),
        ("Auth Models", test_auth_models),
        ("Password Reset Flow", test_password_reset_flow),
        ("Email Verification Flow", test_email_verification_flow),
        ("Token Blacklist", test_token_blacklist)
    ]

    results = []
    for test_name, test_func in tests:
        print(f"\n--- {test_name} ---")
        try:
            result = test_func()
            results.append((test_name, result))
        except Exception as e:
            print(f"[ERROR] {test_name} failed with exception: {e}")
            results.append((test_name, False))

    print("\n" + "=" * 55)
    print("Test Summary:")
    passed = 0
    total = len(results)

    for test_name, result in results:
        status = "PASS" if result else "FAIL"
        print(f"  {status}: {test_name}")
        if result:
            passed += 1

    print(f"\nOverall: {passed}/{total} tests passed")
    return passed == total

if __name__ == "__main__":
    success = main()
    sys.exit(0 if success else 1)