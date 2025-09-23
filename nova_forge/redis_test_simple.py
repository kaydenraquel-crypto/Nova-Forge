#!/usr/bin/env python3
"""Test Redis connectivity and pub/sub functionality"""

import json
import time
import uuid
import sys

try:
    import redis
    print("Redis library available")
except ImportError:
    print("Redis library not installed")
    sys.exit(1)

def test_redis_connection():
    """Test basic Redis connection"""
    try:
        r = redis.Redis(host='localhost', port=6379, db=0, decode_responses=True)
        r.ping()
        print("[PASS] Redis connection successful")
        return r
    except redis.ConnectionError:
        print("[FAIL] Redis connection failed - Redis server not running")
        return None
    except Exception as e:
        print(f"[FAIL] Redis connection error: {e}")
        return None

def test_redis_operations(r):
    """Test basic Redis operations"""
    try:
        test_key = f"integration_test_{uuid.uuid4()}"
        test_value = "integration_test_value"

        # Set and get
        r.set(test_key, test_value)
        retrieved_value = r.get(test_key)

        if retrieved_value == test_value:
            print("[PASS] Redis set/get operations successful")
            r.delete(test_key)  # Clean up
            return True
        else:
            print("[FAIL] Redis set/get operations failed")
            return False
    except Exception as e:
        print(f"[FAIL] Redis operations error: {e}")
        return False

def test_redis_pubsub(r):
    """Test Redis pub/sub functionality"""
    try:
        channel = f"test_channel_{uuid.uuid4()}"
        test_message = json.dumps({"type": "test", "data": "integration_test"})

        # Subscribe to channel
        pubsub = r.pubsub()
        pubsub.subscribe(channel)

        # Wait for subscription confirmation
        time.sleep(0.1)

        # Publish message
        r.publish(channel, test_message)

        # Check for message
        message_received = False
        for attempt in range(10):
            message = pubsub.get_message(timeout=0.5)
            if message and message['type'] == 'message':
                try:
                    received_data = json.loads(message['data'])
                    if received_data.get('type') == 'test':
                        message_received = True
                        break
                except json.JSONDecodeError:
                    pass

        pubsub.close()

        if message_received:
            print("[PASS] Redis pub/sub messaging successful")
            return True
        else:
            print("[FAIL] Redis pub/sub messaging failed - no message received")
            return False

    except Exception as e:
        print(f"[FAIL] Redis pub/sub error: {e}")
        return False

def main():
    print("Redis Integration Testing")
    print("=" * 30)

    # Test connection
    r = test_redis_connection()
    if not r:
        print("\nSkipping other tests due to connection failure")
        return False

    # Test operations
    ops_success = test_redis_operations(r)

    # Test pub/sub
    pubsub_success = test_redis_pubsub(r)

    print("\nSummary:")
    print(f"Connection: {'PASS' if r else 'FAIL'}")
    print(f"Operations: {'PASS' if ops_success else 'FAIL'}")
    print(f"Pub/Sub: {'PASS' if pubsub_success else 'FAIL'}")

    return all([r, ops_success, pubsub_success])

if __name__ == "__main__":
    success = main()
    sys.exit(0 if success else 1)