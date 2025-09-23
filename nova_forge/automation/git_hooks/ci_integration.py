#!/usr/bin/env python3
"""
Nova Forge CI/CD Integration Scripts

Provides integration scripts for various CI/CD systems to run
automated code review as part of the build pipeline.
"""

import os
import sys
import json
import asyncio
import subprocess
from pathlib import Path
from typing import Dict, Any, List, Optional
from datetime import datetime

# Add the automation directory to the Python path
AUTOMATION_DIR = Path(__file__).parent.parent
sys.path.insert(0, str(AUTOMATION_DIR))

try:
    from code_review.review_engine import ReviewEngine, ReviewSeverity
    from quality_gates.gate_controller import QualityGateController
    from code_review.review_reporter import ReviewReporter
except ImportError as e:
    print(f"Error importing Nova Forge modules: {e}")
    sys.exit(1)


class CIIntegration:
    """Base class for CI/CD system integration."""

    def __init__(self, config_path: Optional[str] = None):
        self.config_path = config_path or (AUTOMATION_DIR / "quality_gates" / "gate_policies.yaml")
        self.review_engine = ReviewEngine(str(self.config_path) if Path(self.config_path).exists() else None)
        self.gate_controller = QualityGateController(str(self.config_path) if Path(self.config_path).exists() else None)
        self.reporter = ReviewReporter()

    async def run_full_review(self, workspace_path: str, output_dir: str = None) -> Dict[str, Any]:
        """Run full code review on the workspace."""
        try:
            # Review the entire workspace
            report = await self.review_engine.review_changes(workspace_path)

            # Apply quality gates
            gate_results, overall_passed = self.gate_controller.evaluate_gates(report)

            # Generate results
            result = {
                "timestamp": datetime.utcnow().isoformat(),
                "workspace": workspace_path,
                "passed": overall_passed,
                "report": report,
                "gate_results": gate_results,
                "summary": {
                    "files_analyzed": len(report.files_analyzed),
                    "total_findings": len(report.findings),
                    "quality_score": report.quality_score,
                    "gates_passed": len([r for r in gate_results if r.status.value == "passed"]),
                    "gates_failed": len([r for r in gate_results if r.status.value == "failed"])
                }
            }

            # Export reports if output directory specified
            if output_dir:
                output_path = Path(output_dir)
                output_path.mkdir(parents=True, exist_ok=True)

                # Export JSON report
                json_path = output_path / "code_review_report.json"
                self.review_engine.export_report(report, str(json_path), "json")

                # Export HTML report
                html_path = output_path / "code_review_report.html"
                self.review_engine.export_report(report, str(html_path), "html")

                # Export JUnit XML for CI systems
                junit_path = output_path / "code_review_junit.xml"
                self._export_junit_xml(gate_results, junit_path)

                result["output_files"] = {
                    "json_report": str(json_path),
                    "html_report": str(html_path),
                    "junit_xml": str(junit_path)
                }

            return result

        except Exception as e:
            return {
                "timestamp": datetime.utcnow().isoformat(),
                "workspace": workspace_path,
                "passed": False,
                "error": str(e),
                "summary": {"error": True}
            }

    def _export_junit_xml(self, gate_results: List, output_path: Path) -> None:
        """Export gate results as JUnit XML for CI integration."""
        from xml.etree.ElementTree import Element, SubElement, ElementTree

        # Create root testsuite element
        testsuite = Element("testsuite")
        testsuite.set("name", "Nova Forge Quality Gates")
        testsuite.set("tests", str(len(gate_results)))

        failed_count = len([r for r in gate_results if r.status.value == "failed"])
        testsuite.set("failures", str(failed_count))
        testsuite.set("errors", "0")
        testsuite.set("time", "0")

        # Add testcase for each gate
        for gate_result in gate_results:
            testcase = SubElement(testsuite, "testcase")
            testcase.set("classname", "QualityGates")
            testcase.set("name", gate_result.gate_name)
            testcase.set("time", "0")

            if gate_result.status.value == "failed":
                failure = SubElement(testcase, "failure")
                failure.set("message", gate_result.message)
                failure.text = gate_result.details or gate_result.message

        # Write XML file
        tree = ElementTree(testsuite)
        tree.write(output_path, encoding="utf-8", xml_declaration=True)

    def get_changed_files_for_ci(self) -> List[str]:
        """Get changed files for CI environment."""
        changed_files = []

        # Try different CI environment methods
        try:
            # GitHub Actions
            if os.environ.get('GITHUB_ACTIONS'):
                changed_files = self._get_github_changed_files()

            # GitLab CI
            elif os.environ.get('GITLAB_CI'):
                changed_files = self._get_gitlab_changed_files()

            # Jenkins
            elif os.environ.get('JENKINS_URL'):
                changed_files = self._get_jenkins_changed_files()

            # Azure DevOps
            elif os.environ.get('AZURE_HTTP_USER_AGENT'):
                changed_files = self._get_azure_changed_files()

            # Generic git approach
            else:
                changed_files = self._get_git_changed_files()

        except Exception as e:
            print(f"Warning: Could not determine changed files: {e}")
            changed_files = []

        return changed_files

    def _get_github_changed_files(self) -> List[str]:
        """Get changed files for GitHub Actions."""
        if os.environ.get('GITHUB_EVENT_NAME') == 'pull_request':
            base_sha = os.environ.get('GITHUB_BASE_REF', 'main')
            head_sha = os.environ.get('GITHUB_HEAD_REF', 'HEAD')
        else:
            # Push event
            base_sha = os.environ.get('GITHUB_EVENT_BEFORE', 'HEAD~1')
            head_sha = 'HEAD'

        return self._git_diff_files(base_sha, head_sha)

    def _get_gitlab_changed_files(self) -> List[str]:
        """Get changed files for GitLab CI."""
        if os.environ.get('CI_MERGE_REQUEST_ID'):
            # Merge request
            base_sha = os.environ.get('CI_MERGE_REQUEST_TARGET_BRANCH_SHA', 'main')
            head_sha = os.environ.get('CI_COMMIT_SHA', 'HEAD')
        else:
            # Push
            base_sha = os.environ.get('CI_COMMIT_BEFORE_SHA', 'HEAD~1')
            head_sha = os.environ.get('CI_COMMIT_SHA', 'HEAD')

        return self._git_diff_files(base_sha, head_sha)

    def _get_jenkins_changed_files(self) -> List[str]:
        """Get changed files for Jenkins."""
        # Jenkins change sets
        change_id = os.environ.get('CHANGE_ID')
        if change_id:
            # Pull request
            base_sha = os.environ.get('CHANGE_TARGET', 'main')
            head_sha = 'HEAD'
        else:
            # Regular build
            base_sha = 'HEAD~1'
            head_sha = 'HEAD'

        return self._git_diff_files(base_sha, head_sha)

    def _get_azure_changed_files(self) -> List[str]:
        """Get changed files for Azure DevOps."""
        if os.environ.get('SYSTEM_PULLREQUEST_PULLREQUESTID'):
            # Pull request
            base_sha = os.environ.get('SYSTEM_PULLREQUEST_TARGETBRANCH', 'main')
            head_sha = os.environ.get('BUILD_SOURCEVERSION', 'HEAD')
        else:
            # Push
            base_sha = 'HEAD~1'
            head_sha = os.environ.get('BUILD_SOURCEVERSION', 'HEAD')

        return self._git_diff_files(base_sha, head_sha)

    def _get_git_changed_files(self) -> List[str]:
        """Generic git approach to get changed files."""
        return self._git_diff_files('HEAD~1', 'HEAD')

    def _git_diff_files(self, base_ref: str, head_ref: str) -> List[str]:
        """Get changed files between two git refs."""
        try:
            result = subprocess.run(
                ["git", "diff", "--name-only", f"{base_ref}..{head_ref}"],
                capture_output=True,
                text=True,
                check=True
            )

            files = result.stdout.strip().split('\n') if result.stdout.strip() else []

            # Filter for Python files and existing files
            python_files = []
            for file_path in files:
                if file_path.endswith('.py') and os.path.exists(file_path):
                    python_files.append(file_path)

            return python_files

        except subprocess.CalledProcessError:
            return []


async def main():
    """Main CI integration function."""
    import argparse

    parser = argparse.ArgumentParser(description="Nova Forge CI/CD Integration")
    parser.add_argument("--workspace", default=".", help="Workspace path to analyze")
    parser.add_argument("--output-dir", help="Output directory for reports")
    parser.add_argument("--config", help="Configuration file path")
    parser.add_argument("--changed-only", action="store_true",
                       help="Only analyze changed files")
    parser.add_argument("--fail-on-error", action="store_true", default=True,
                       help="Exit with error code if quality gates fail")
    parser.add_argument("--verbose", "-v", action="store_true",
                       help="Enable verbose output")

    args = parser.parse_args()

    # Setup logging
    import logging
    logging.basicConfig(
        level=logging.DEBUG if args.verbose else logging.INFO,
        format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
    )

    # Initialize CI integration
    ci = CIIntegration(args.config)

    print("Nova Forge CI/CD Integration")
    print("=" * 40)

    try:
        if args.changed_only:
            # Analyze only changed files
            changed_files = ci.get_changed_files_for_ci()
            if not changed_files:
                print("No Python files changed - skipping review")
                sys.exit(0)

            print(f"Analyzing {len(changed_files)} changed Python files")

            # Review changed files
            report = await ci.review_engine.review_changes(
                args.workspace,
                changed_files=changed_files
            )
        else:
            # Full workspace review
            print(f"Running full review on workspace: {args.workspace}")
            result = await ci.run_full_review(args.workspace, args.output_dir)

            if "error" in result:
                print(f"❌ Review failed: {result['error']}")
                sys.exit(1)

            report = result["report"]

        # Apply quality gates
        gate_results, overall_passed = ci.gate_controller.evaluate_gates(report)

        # Display results
        print("\nReview Results:")
        print("-" * 20)
        print(f"Files analyzed: {len(report.files_analyzed)}")
        print(f"Total findings: {len(report.findings)}")
        print(f"Quality score: {report.quality_score:.3f}")

        # Show gate results
        print(f"\nQuality Gates:")
        print("-" * 20)
        for gate_result in gate_results:
            status_icon = "✅" if gate_result.status.value == "passed" else "❌"
            print(f"{status_icon} {gate_result.gate_name}: {gate_result.message}")

        # Show critical findings
        critical_findings = [
            f for f in report.findings
            if f.severity in [ReviewSeverity.CRITICAL, ReviewSeverity.HIGH]
        ]

        if critical_findings:
            print(f"\nCritical Issues ({len(critical_findings)}):")
            print("-" * 20)
            for finding in critical_findings[:10]:  # Show first 10
                print(f"📍 {finding.file_path}:{finding.line_number}")
                print(f"   {finding.severity.value}: {finding.message}")

        # Export reports if output directory specified
        if args.output_dir:
            output_path = Path(args.output_dir)
            output_path.mkdir(parents=True, exist_ok=True)

            # Export reports
            json_path = output_path / "code_review_report.json"
            ci.review_engine.export_report(report, str(json_path), "json")

            html_path = output_path / "code_review_report.html"
            ci.review_engine.export_report(report, str(html_path), "html")

            junit_path = output_path / "code_review_junit.xml"
            ci._export_junit_xml(gate_results, junit_path)

            print(f"\nReports exported to: {output_path}")

        # Final result
        if overall_passed:
            print("\n✅ All quality gates passed!")
            sys.exit(0)
        else:
            print("\n❌ Quality gates failed!")
            if args.fail_on_error:
                sys.exit(1)
            else:
                print("Continuing due to --no-fail-on-error")
                sys.exit(0)

    except Exception as e:
        print(f"❌ CI integration failed: {e}")
        import traceback
        if args.verbose:
            traceback.print_exc()
        sys.exit(1)


if __name__ == "__main__":
    asyncio.run(main())