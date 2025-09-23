#!/bin/bash

# Nova Forge Credential Removal Automation Script
# Security Engineering Agent - Critical Security Fixes Phase 3 Prep
# This script automates the detection and removal of hardcoded credentials

set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PROJECT_ROOT="$(cd "$SCRIPT_DIR/../.." && pwd)"
TEMP_DIR="$(mktemp -d)"
REPORT_FILE="$PROJECT_ROOT/security/reports/credential_scan_$(date +%Y%m%d_%H%M%S).json"

# Colors for output
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
BLUE='\033[0;34m'
NC='\033[0m' # No Color

# Logging functions
log_info() {
    echo -e "${BLUE}[INFO]${NC} $1" >&2
}

log_warn() {
    echo -e "${YELLOW}[WARN]${NC} $1" >&2
}

log_error() {
    echo -e "${RED}[ERROR]${NC} $1" >&2
}

log_success() {
    echo -e "${GREEN}[SUCCESS]${NC} $1" >&2
}

# Cleanup function
cleanup() {
    rm -rf "$TEMP_DIR"
}
trap cleanup EXIT

# Create reports directory if it doesn't exist
mkdir -p "$(dirname "$REPORT_FILE")"

# Initialize report
cat > "$REPORT_FILE" << EOF
{
  "scan_timestamp": "$(date -u +%Y-%m-%dT%H:%M:%SZ)",
  "project_root": "$PROJECT_ROOT",
  "scan_type": "credential_removal",
  "findings": [],
  "statistics": {
    "files_scanned": 0,
    "credentials_found": 0,
    "high_risk": 0,
    "medium_risk": 0,
    "low_risk": 0
  }
}
EOF

# Credential patterns to detect
declare -A PATTERNS=(
    ["password"]='(password|passwd|pwd)\s*[:=]\s*["\047][^"\047\s]{8,}["\047]'
    ["api_key"]='(api_key|apikey|api-key)\s*[:=]\s*["\047][^"\047\s]{16,}["\047]'
    ["secret"]='(secret|secret_key)\s*[:=]\s*["\047][^"\047\s]{16,}["\047]'
    ["token"]='(token|access_token|auth_token)\s*[:=]\s*["\047][^"\047\s]{16,}["\047]'
    ["credential"]='(credential|cred)\s*[:=]\s*["\047][^"\047\s]{8,}["\047]'
    ["connection_string"]='(connection_string|conn_str|database_url)\s*[:=]\s*["\047][^"\047\s]{20,}["\047]'
)

# Files and directories to exclude from scanning
EXCLUDE_PATTERNS=(
    ".git"
    ".venv"
    "node_modules"
    "*.log"
    "*.pyc"
    "__pycache__"
    ".next"
    "dist"
    "build"
    "target"
    "vendor"
    "*.min.js"
    "*.map"
    "*.woff*"
    "*.ttf"
    "*.eot"
    "*.svg"
    "*.png"
    "*.jpg"
    "*.jpeg"
    "*.gif"
    "*.ico"
)

# Build find command with exclusions
build_find_command() {
    local cmd="find '$PROJECT_ROOT' -type f"

    # Add exclusions
    for pattern in "${EXCLUDE_PATTERNS[@]}"; do
        if [[ "$pattern" == *"*"* ]]; then
            cmd="$cmd -not -name '$pattern'"
        else
            cmd="$cmd -not -path '*/$pattern/*' -not -name '$pattern'"
        fi
    done

    echo "$cmd"
}

# Scan for credentials
scan_credentials() {
    log_info "Starting credential scan..."

    local files_scanned=0
    local credentials_found=0

    # Get list of files to scan
    eval "$(build_find_command)" > "$TEMP_DIR/files_to_scan.txt"

    while IFS= read -r file; do
        # Skip binary files
        if file "$file" | grep -q "binary"; then
            continue
        fi

        files_scanned=$((files_scanned + 1))

        # Check each pattern
        for pattern_name in "${!PATTERNS[@]}"; do
            local pattern="${PATTERNS[$pattern_name]}"

            # Use ripgrep for better performance if available, otherwise grep
            if command -v rg >/dev/null 2>&1; then
                matches=$(rg -n -i -o "$pattern" "$file" 2>/dev/null || true)
            else
                matches=$(grep -n -i -o -E "$pattern" "$file" 2>/dev/null || true)
            fi

            if [[ -n "$matches" ]]; then
                credentials_found=$((credentials_found + 1))

                # Determine risk level
                local risk_level="medium"
                case "$pattern_name" in
                    "password"|"secret"|"api_key")
                        risk_level="high"
                        ;;
                    "token"|"credential")
                        risk_level="medium"
                        ;;
                    *)
                        risk_level="low"
                        ;;
                esac

                # Extract line numbers and content
                while IFS= read -r match_line; do
                    if [[ -n "$match_line" ]]; then
                        local line_num=$(echo "$match_line" | cut -d: -f1)
                        local content=$(echo "$match_line" | cut -d: -f2-)

                        # Add to report
                        add_finding "$file" "$line_num" "$pattern_name" "$content" "$risk_level"

                        log_warn "Found $pattern_name in $file:$line_num"
                    fi
                done <<< "$matches"
            fi
        done

        # Progress indicator
        if ((files_scanned % 100 == 0)); then
            log_info "Scanned $files_scanned files..."
        fi

    done < "$TEMP_DIR/files_to_scan.txt"

    # Update statistics in report
    update_statistics "$files_scanned" "$credentials_found"

    log_info "Scan completed. Files scanned: $files_scanned, Credentials found: $credentials_found"
}

# Add finding to report
add_finding() {
    local file="$1"
    local line_num="$2"
    local pattern_type="$3"
    local content="$4"
    local risk_level="$5"

    # Make file path relative to project root
    local relative_path="${file#$PROJECT_ROOT/}"

    # Sanitize content for JSON (truncate and escape)
    local sanitized_content=$(echo "$content" | head -c 200 | sed 's/\\/\\\\/g' | sed 's/"/\\"/g')

    # Create temporary file with new finding
    cat > "$TEMP_DIR/new_finding.json" << EOF
{
  "file": "$relative_path",
  "line_number": $line_num,
  "pattern_type": "$pattern_type",
  "content": "$sanitized_content",
  "risk_level": "$risk_level",
  "recommendation": "$(get_recommendation "$pattern_type")"
}
EOF

    # Add to findings array in report
    jq ".findings += [$(cat "$TEMP_DIR/new_finding.json")]" "$REPORT_FILE" > "$TEMP_DIR/updated_report.json"
    mv "$TEMP_DIR/updated_report.json" "$REPORT_FILE"
}

# Get recommendation for pattern type
get_recommendation() {
    local pattern_type="$1"

    case "$pattern_type" in
        "password")
            echo "Replace with environment variable using os.environ.get() or similar"
            ;;
        "api_key")
            echo "Store in environment variables or secure secret management system"
            ;;
        "secret")
            echo "Use HashiCorp Vault or Kubernetes secrets for secure storage"
            ;;
        "token")
            echo "Implement secure token management with proper rotation"
            ;;
        "credential")
            echo "Use secure credential storage and retrieval mechanisms"
            ;;
        "connection_string")
            echo "Split into components and use environment variables or secret management"
            ;;
        *)
            echo "Review and implement secure storage mechanism"
            ;;
    esac
}

# Update statistics in report
update_statistics() {
    local files_scanned="$1"
    local credentials_found="$2"

    # Count risk levels
    local high_risk=$(jq '[.findings[] | select(.risk_level == "high")] | length' "$REPORT_FILE")
    local medium_risk=$(jq '[.findings[] | select(.risk_level == "medium")] | length' "$REPORT_FILE")
    local low_risk=$(jq '[.findings[] | select(.risk_level == "low")] | length' "$REPORT_FILE")

    # Update statistics
    jq ".statistics.files_scanned = $files_scanned |
        .statistics.credentials_found = $credentials_found |
        .statistics.high_risk = $high_risk |
        .statistics.medium_risk = $medium_risk |
        .statistics.low_risk = $low_risk" "$REPORT_FILE" > "$TEMP_DIR/updated_report.json"
    mv "$TEMP_DIR/updated_report.json" "$REPORT_FILE"
}

# Generate remediation script
generate_remediation_script() {
    local remediation_script="$PROJECT_ROOT/security/automation/auto_remediation.sh"

    log_info "Generating remediation script..."

    cat > "$remediation_script" << 'EOF'
#!/bin/bash

# Auto-generated remediation script for credential removal
# WARNING: Review all changes before applying in production

set -euo pipefail

PROJECT_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"

# Function to backup file before modification
backup_file() {
    local file="$1"
    cp "$file" "$file.bak.$(date +%Y%m%d_%H%M%S)"
}

# Function to replace hardcoded credentials with environment variables
replace_credential() {
    local file="$1"
    local line_num="$2"
    local pattern_type="$3"

    backup_file "$file"

    case "$pattern_type" in
        "password")
            sed -i "${line_num}s/password\s*=\s*[\"'][^\"']*[\"']/password = os.environ.get('PASSWORD', 'default_password_placeholder')/g" "$file"
            ;;
        "api_key")
            sed -i "${line_num}s/api_key\s*=\s*[\"'][^\"']*[\"']/api_key = os.environ.get('API_KEY', 'default_api_key_placeholder')/g" "$file"
            ;;
        "secret")
            sed -i "${line_num}s/secret\s*=\s*[\"'][^\"']*[\"']/secret = os.environ.get('SECRET', 'default_secret_placeholder')/g" "$file"
            ;;
        "token")
            sed -i "${line_num}s/token\s*=\s*[\"'][^\"']*[\"']/token = os.environ.get('TOKEN', 'default_token_placeholder')/g" "$file"
            ;;
    esac
}

echo "Remediation script generated but not executed."
echo "Review the findings in the report and apply changes manually or modify this script as needed."
EOF

    chmod +x "$remediation_script"
    log_success "Remediation script generated: $remediation_script"
}

# Generate summary report
generate_summary() {
    local summary_file="$PROJECT_ROOT/security/reports/credential_scan_summary.txt"

    log_info "Generating summary report..."

    local total_findings=$(jq '.statistics.credentials_found' "$REPORT_FILE")
    local high_risk=$(jq '.statistics.high_risk' "$REPORT_FILE")
    local medium_risk=$(jq '.statistics.medium_risk' "$REPORT_FILE")
    local low_risk=$(jq '.statistics.low_risk' "$REPORT_FILE")
    local files_scanned=$(jq '.statistics.files_scanned' "$REPORT_FILE")

    cat > "$summary_file" << EOF
Nova Forge Credential Scan Summary
==================================
Scan Date: $(date)
Project Root: $PROJECT_ROOT

Statistics:
-----------
Files Scanned: $files_scanned
Total Credentials Found: $total_findings
High Risk: $high_risk
Medium Risk: $medium_risk
Low Risk: $low_risk

High Priority Files:
-------------------
EOF

    # Add high-risk findings to summary
    jq -r '.findings[] | select(.risk_level == "high") | "\(.file):\(.line_number) - \(.pattern_type)"' "$REPORT_FILE" >> "$summary_file"

    if [[ "$total_findings" -eq 0 ]]; then
        log_success "No hardcoded credentials found!"
    else
        log_warn "$total_findings hardcoded credentials found. See detailed report: $REPORT_FILE"
    fi

    log_success "Summary report generated: $summary_file"
}

# Main execution
main() {
    log_info "Nova Forge Credential Removal Automation Starting..."
    log_info "Project Root: $PROJECT_ROOT"
    log_info "Report will be saved to: $REPORT_FILE"

    # Check dependencies
    if ! command -v jq >/dev/null 2>&1; then
        log_error "jq is required but not installed. Please install jq and try again."
        exit 1
    fi

    # Run the scan
    scan_credentials

    # Generate artifacts
    generate_remediation_script
    generate_summary

    log_success "Credential removal automation completed!"
    log_info "Review the report at: $REPORT_FILE"
}

# Run if executed directly
if [[ "${BASH_SOURCE[0]}" == "${0}" ]]; then
    main "$@"
fi