#!/usr/bin/env node
import process from "node:process";

const API_BASE = process.env.NEXT_PUBLIC_FORGE_API_URL ?? "http://localhost:8100";
const [, , connector] = process.argv;

if (!connector) {
  console.error("Usage: validate_mcp.mjs <connector>");
  process.exit(1);
}

const run = async () => {
  try {
    console.log(`Listing runs for ${connector}...`);
    const res = await fetch(`${API_BASE}/connectors/${connector}/runs`);
    if (!res.ok) {
      console.error(`Failed: ${res.status}`);
      process.exit(1);
    }
    const data = await res.json();
    console.log(JSON.stringify(data, null, 2));
  } catch (err) {
    console.error(err);
    process.exit(1);
  }
};

run();