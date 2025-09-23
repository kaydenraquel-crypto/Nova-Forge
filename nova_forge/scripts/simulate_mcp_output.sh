#!/usr/bin/env bash
connector=${1:-codex}
echo "Simulating MCP output for $connector" >&2
echo "Content-Length: 36\r\n\r\n{\"jsonrpc\":\"2.0\",\"result\":{\"ready\":true}}"
echo "Content-Length: 120\r\n\r\n{\"jsonrpc\":\"2.0\",\"result\":{\"summary\":\"Simulated execution\",\"artifacts\":[{\"name\":\"sim.txt\",\"type\":\"text\",\"content\":\"demo\"}]}}"