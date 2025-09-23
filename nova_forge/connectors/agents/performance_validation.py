#!/usr/bin/env python3
"""
Quick Performance Validation for Agent Connectors

Validates that all connectors meet the <50ms latency requirement
with basic mocked operations.
"""

import asyncio
import time
import statistics
from typing import Dict, List, Tuple
from unittest.mock import AsyncMock, patch

from connectors.base.connector import BaseConnector, ConnectorConfig, Message, MessageType


async def measure_latency(connector: BaseConnector, iterations: int = 10) -> List[float]:
    """Measure connector latency with mock responses"""
    latencies = []

    with patch.object(connector, 'mcp_client') as mock_client:
        # Mock fast response
        mock_client.send_message = AsyncMock(return_value={"status": "ok", "data": "test"})

        for i in range(iterations):
            message = Message(
                type=MessageType.REQUEST,
                content={"action": "ping", "id": i}
            )

            start_time = time.perf_counter()
            try:
                await connector.send_message(message, timeout=5.0, wait_response=True)
                elapsed = (time.perf_counter() - start_time) * 1000  # Convert to ms
                latencies.append(elapsed)
            except Exception as e:
                print(f"Warning: Request {i} failed: {e}")

            # Small delay to prevent overwhelming
            await asyncio.sleep(0.001)

    return latencies


async def validate_connector_performance(connector_class, name: str) -> Dict[str, any]:
    """Validate performance for a single connector"""
    print(f"Testing {name}...")

    # Create test configuration
    config = ConnectorConfig(
        name=f"{name}_test",
        agent_type=name.lower(),
        mcp_endpoint=f"mock://localhost:3000/{name.lower()}",
        max_connections=5,
        min_connections=2,
        connection_timeout=5.0
    )

    # Initialize connector
    connector = connector_class(config)

    # Measure latencies
    latencies = await measure_latency(connector, iterations=20)

    if not latencies:
        return {
            "name": name,
            "status": "FAILED",
            "error": "No successful measurements",
            "avg_latency_ms": 0,
            "meets_requirement": False
        }

    # Calculate metrics
    avg_latency = statistics.mean(latencies)
    p50_latency = statistics.median(latencies)
    p99_latency = sorted(latencies)[int(len(latencies) * 0.99)] if len(latencies) > 1 else latencies[0]
    max_latency = max(latencies)
    min_latency = min(latencies)

    # Check 50ms requirement
    meets_requirement = avg_latency < 50.0

    result = {
        "name": name,
        "status": "PASS" if meets_requirement else "FAIL",
        "avg_latency_ms": round(avg_latency, 2),
        "p50_latency_ms": round(p50_latency, 2),
        "p99_latency_ms": round(p99_latency, 2),
        "max_latency_ms": round(max_latency, 2),
        "min_latency_ms": round(min_latency, 2),
        "meets_requirement": meets_requirement,
        "sample_count": len(latencies)
    }

    status = "✓" if meets_requirement else "✗"
    print(f"  {status} {name}: {avg_latency:.2f}ms avg (p99: {p99_latency:.2f}ms)")

    return result


async def main():
    """Run performance validation for all connectors"""
    print("=" * 60)
    print("NOVA FORGE CONNECTOR PERFORMANCE VALIDATION")
    print("Target: <50ms average latency")
    print("=" * 60)

    # Import connectors
    from connectors.agents.claude_connector import ClaudeConnector
    from connectors.agents.codex_connector import CodexConnector
    from connectors.agents.gemini_connector import GeminiConnector
    from connectors.agents.cursor_connector import CursorConnector
    from connectors.agents.aider_connector import AiderConnector

    connectors = [
        (ClaudeConnector, "Claude"),
        (CodexConnector, "Codex"),
        (GeminiConnector, "Gemini"),
        (CursorConnector, "Cursor"),
        (AiderConnector, "Aider")
    ]

    results = []

    # Test each connector
    for connector_class, name in connectors:
        try:
            result = await validate_connector_performance(connector_class, name)
            results.append(result)
        except Exception as e:
            print(f"  ✗ {name}: ERROR - {e}")
            results.append({
                "name": name,
                "status": "ERROR",
                "error": str(e),
                "meets_requirement": False
            })

    print("\n" + "=" * 60)
    print("PERFORMANCE VALIDATION SUMMARY")
    print("=" * 60)

    passed = 0
    failed = 0

    for result in results:
        status = result["status"]
        name = result["name"]

        if status == "PASS":
            passed += 1
            avg = result["avg_latency_ms"]
            print(f"✓ {name:8}: {avg:6.2f}ms - MEETS REQUIREMENT")
        elif status == "FAIL":
            failed += 1
            avg = result["avg_latency_ms"]
            print(f"✗ {name:8}: {avg:6.2f}ms - EXCEEDS 50ms LIMIT")
        else:
            failed += 1
            error = result.get("error", "Unknown error")
            print(f"✗ {name:8}: ERROR - {error}")

    print("-" * 60)
    total = passed + failed
    print(f"Total: {total} connectors tested")
    print(f"Passed: {passed} ({passed/total*100:.1f}%)")
    print(f"Failed: {failed} ({failed/total*100:.1f}%)")

    if passed == total:
        print("\n🎉 ALL CONNECTORS MEET <50ms LATENCY REQUIREMENT!")
        return True
    else:
        print(f"\n⚠️  {failed} CONNECTOR(S) NEED PERFORMANCE OPTIMIZATION")
        return False


if __name__ == "__main__":
    success = asyncio.run(main())
    exit(0 if success else 1)