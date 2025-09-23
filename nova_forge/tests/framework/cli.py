"""
Command-line interface for the Nova Forge Test Automation Framework.

Provides CLI commands for test execution, analysis, and framework management.
"""

import asyncio
import click
import json
import sys
from pathlib import Path
from typing import List, Optional

from .core import TestFramework
from .orchestration import TestOrchestrator, ExecutionConfig, ExecutionMode
from .selectors import SelectionCriteria, SelectionStrategy
from .analytics import TestAnalytics


@click.group()
@click.option('--config', '-c', type=click.Path(exists=True), help='Configuration file path')
@click.option('--verbose', '-v', is_flag=True, help='Verbose output')
@click.pass_context
def cli(ctx, config, verbose):
    """Nova Forge Test Automation Framework CLI."""
    ctx.ensure_object(dict)
    ctx.obj['config_file'] = config
    ctx.obj['verbose'] = verbose


@cli.command()
@click.option('--suite', '-s', help='Test suite name to execute')
@click.option('--strategy', type=click.Choice(['all', 'changed', 'failed', 'smart']),
              default='smart', help='Test selection strategy')
@click.option('--max-time', type=int, help='Maximum execution time in seconds')
@click.option('--max-workers', type=int, help='Maximum number of parallel workers')
@click.option('--output-dir', type=click.Path(), help='Output directory for results')
@click.option('--tags', help='Comma-separated tags to include')
@click.option('--exclude-tags', help='Comma-separated tags to exclude')
@click.option('--mode', type=click.Choice(['sequential', 'parallel', 'adaptive']),
              default='adaptive', help='Execution mode')
@click.pass_context
def run(ctx, suite, strategy, max_time, max_workers, output_dir, tags, exclude_tags, mode):
    """Run tests with the framework."""
    async def _run():
        # Setup configuration
        config = ExecutionConfig(
            mode=ExecutionMode(mode),
            max_workers=max_workers or 4,
            timeout=300.0,
            generate_reports=True
        )

        # Setup orchestrator
        results_dir = Path(output_dir) if output_dir else Path('test_results')
        orchestrator = TestOrchestrator(config, results_dir)

        # Setup selection criteria
        include_tags = set(tags.split(',')) if tags else set()
        exclude_tags_set = set(exclude_tags.split(',')) if exclude_tags else set()

        selection_strategy = {
            'all': SelectionStrategy.ALL,
            'changed': SelectionStrategy.CHANGED_FILES,
            'failed': SelectionStrategy.FAILED_LAST_RUN,
            'smart': SelectionStrategy.SMART_SELECTION
        }[strategy]

        criteria = SelectionCriteria(
            strategy=selection_strategy,
            max_execution_time=max_time,
            include_tags=include_tags,
            exclude_tags=exclude_tags_set
        )

        # Execute tests
        click.echo(f"Executing tests with {strategy} strategy...")
        if ctx.obj['verbose']:
            click.echo(f"Configuration: {config}")
            click.echo(f"Selection criteria: {criteria}")

        results = await orchestrator.execute_test_suite(
            suite_name=suite,
            selection_criteria=criteria
        )

        # Display results
        click.echo(f"\nExecution completed:")
        click.echo(f"  Execution ID: {results['execution_id']}")
        click.echo(f"  Duration: {results['total_duration']:.2f}s")
        click.echo(f"  Tests executed: {len(results['results'])}")

        passed = sum(1 for r in results['results'] if r['status'] == 'passed')
        failed = sum(1 for r in results['results'] if r['status'] == 'failed')

        click.echo(f"  Passed: {passed}")
        click.echo(f"  Failed: {failed}")

        if failed > 0:
            click.echo("\nFailed tests:")
            for result in results['results']:
                if result['status'] == 'failed':
                    click.echo(f"  - {result['test_id']}: {result.get('error', 'Unknown error')}")

        return results

    try:
        return asyncio.run(_run())
    except Exception as e:
        click.echo(f"Error: {e}", err=True)
        sys.exit(1)


@cli.command()
@click.option('--results-file', type=click.Path(exists=True), required=True,
              help='Path to test results JSON file')
@click.option('--output-dir', type=click.Path(), help='Output directory for analysis')
@click.option('--format', type=click.Choice(['json', 'html', 'both']),
              default='both', help='Output format')
@click.pass_context
def analyze(ctx, results_file, output_dir, format):
    """Analyze test results."""
    try:
        # Load results
        with open(results_file, 'r') as f:
            data = json.load(f)

        results = data.get('results', [])
        if not results:
            click.echo("No test results found in file")
            return

        # Setup analytics
        analytics_dir = Path(output_dir) if output_dir else Path('analytics')
        analytics = TestAnalytics(analytics_dir)

        # Convert results to TestResult objects (simplified)
        from .core import TestResult, TestStatus
        from datetime import datetime

        test_results = []
        for result_data in results:
            result = TestResult(
                test_id=result_data['test_id'],
                status=TestStatus(result_data['status']),
                duration=result_data['duration'],
                start_time=datetime.fromisoformat(result_data['start_time']),
                end_time=datetime.fromisoformat(result_data['end_time']),
                output=result_data['output'],
                error=result_data.get('error')
            )
            test_results.append(result)

        # Analyze results
        analysis = analytics.analyze_execution_results(test_results)

        # Display summary
        summary = analysis['summary']
        click.echo(f"Analysis Results:")
        click.echo(f"  Total tests: {summary.total_tests}")
        click.echo(f"  Success rate: {summary.success_rate:.1f}%")
        click.echo(f"  Average duration: {summary.average_duration:.2f}s")

        # Show flaky tests
        flaky_tests = analysis.get('flakiness_analysis', {}).get('flaky_tests', [])
        if flaky_tests:
            click.echo(f"\nFlaky tests detected: {len(flaky_tests)}")
            for flaky in flaky_tests[:5]:  # Show top 5
                click.echo(f"  - {flaky['test_id']}: {flaky['flake_score']:.2f} flake score")

        # Show performance issues
        outliers = analysis.get('performance_analysis', {}).get('performance_outliers', [])
        if outliers:
            click.echo(f"\nPerformance outliers: {len(outliers)}")
            for outlier in outliers[:3]:  # Show top 3
                click.echo(f"  - {outlier['test_id']}: {outlier['duration']:.2f}s")

        # Save analysis
        if format in ['json', 'both']:
            analytics.save_analysis(analysis)
            click.echo(f"\nAnalysis saved to {analytics.storage_path}")

        if format in ['html', 'both']:
            # Generate HTML report (basic)
            html_file = analytics_dir / "analysis_report.html"
            with open(html_file, 'w') as f:
                f.write("<html><body><h1>Test Analysis Report</h1></body></html>")
            click.echo(f"HTML report saved to {html_file}")

    except Exception as e:
        click.echo(f"Error analyzing results: {e}", err=True)
        sys.exit(1)


@cli.command()
@click.option('--directory', '-d', type=click.Path(exists=True), multiple=True,
              help='Test directories to discover (can specify multiple)')
@click.option('--output', '-o', type=click.Path(), help='Output file for discovered tests')
@click.pass_context
def discover(ctx, directory, output):
    """Discover tests in directories."""
    try:
        # Setup framework
        framework = TestFramework()

        # Discover tests
        test_dirs = [Path(d) for d in directory] if directory else [Path('tests')]
        total_tests = 0

        for test_dir in test_dirs:
            if not test_dir.exists():
                click.echo(f"Warning: Directory {test_dir} does not exist")
                continue

            click.echo(f"Discovering tests in {test_dir}...")
            count = framework.manager.discover_tests(test_dir)
            total_tests += count
            click.echo(f"  Found {count} tests")

        click.echo(f"\nTotal tests discovered: {total_tests}")

        # Get statistics
        stats = framework.get_test_statistics()
        click.echo(f"Tests by type: {stats['tests_by_type']}")
        click.echo(f"Tests by priority: {stats['tests_by_priority']}")

        # Save discovered tests info
        if output:
            output_file = Path(output)
            with open(output_file, 'w') as f:
                json.dump(stats, f, indent=2, default=str)
            click.echo(f"Discovery results saved to {output_file}")

    except Exception as e:
        click.echo(f"Error discovering tests: {e}", err=True)
        sys.exit(1)


@cli.command()
@click.option('--test-dirs', type=click.Path(exists=True), multiple=True,
              help='Test directories to analyze')
@click.option('--output-dir', type=click.Path(), help='Output directory for generated tests')
@click.option('--types', type=click.Choice(['unit', 'api', 'property']), multiple=True,
              default=['unit'], help='Types of tests to generate')
@click.pass_context
def generate(ctx, test_dirs, output_dir, types):
    """Generate tests using AI analysis."""
    try:
        from .generators import AITestGenerator

        generator = AITestGenerator()
        output_path = Path(output_dir) if output_dir else Path('generated_tests')
        output_path.mkdir(exist_ok=True)

        total_generated = 0

        for test_dir in test_dirs or [Path('src')]:
            if not test_dir.exists():
                click.echo(f"Warning: Directory {test_dir} does not exist")
                continue

            click.echo(f"Analyzing code in {test_dir}...")

            # Find Python files
            python_files = list(test_dir.rglob("*.py"))
            click.echo(f"Found {len(python_files)} Python files")

            for py_file in python_files:
                try:
                    generated = generator.analyze_and_generate(py_file)

                    for test_type, tests in generated.items():
                        if test_type.replace('_tests', '') in types and tests:
                            # Save generated tests
                            output_file = output_path / f"generated_{test_type}_{py_file.stem}.py"
                            with open(output_file, 'w') as f:
                                f.write(f'"""\nGenerated {test_type} for {py_file.name}\n"""\n\n')
                                f.write('\n\n'.join(tests))

                            click.echo(f"Generated {len(tests)} {test_type} for {py_file.name}")
                            total_generated += len(tests)

                except Exception as e:
                    if ctx.obj['verbose']:
                        click.echo(f"Error analyzing {py_file}: {e}")

        click.echo(f"\nTotal tests generated: {total_generated}")
        click.echo(f"Generated tests saved to {output_path}")

    except Exception as e:
        click.echo(f"Error generating tests: {e}", err=True)
        sys.exit(1)


@cli.command()
@click.pass_context
def health(ctx):
    """Check framework health status."""
    async def _health():
        try:
            orchestrator = TestOrchestrator()
            health_status = await orchestrator.run_health_check()

            click.echo(f"Framework Status: {health_status['status']}")
            click.echo(f"Timestamp: {health_status['timestamp']}")

            # Show component status
            components = health_status.get('components', {})
            click.echo("\nComponent Status:")
            for component, status in components.items():
                click.echo(f"  {component}: {status}")

            # Show statistics
            stats = health_status.get('statistics', {})
            if stats:
                click.echo("\nStatistics:")
                for key, value in stats.items():
                    click.echo(f"  {key}: {value}")

            if health_status['status'] != 'healthy':
                sys.exit(1)

        except Exception as e:
            click.echo(f"Health check failed: {e}", err=True)
            sys.exit(1)

    asyncio.run(_health())


@cli.command()
@click.option('--results-dir', type=click.Path(exists=True),
              help='Directory containing test results')
@click.option('--days', type=int, default=30, help='Number of days of history to analyze')
@click.option('--output', type=click.Path(), help='Output file for trends report')
@click.pass_context
def trends(ctx, results_dir, days, output):
    """Analyze test execution trends."""
    try:
        analytics_dir = Path(results_dir) if results_dir else Path('test_results/analytics')
        analytics = TestAnalytics(analytics_dir)

        # Load historical data
        historical_data = analytics.load_historical_data(days=days)

        if not historical_data:
            click.echo(f"No historical data found in {analytics_dir}")
            return

        click.echo(f"Analyzing {len(historical_data)} historical analyses...")

        # Simple trend analysis
        success_rates = []
        durations = []

        for data in historical_data:
            summary = data.get('summary', {})
            if isinstance(summary, dict):
                success_rate = summary.get('success_rate', 0)
                avg_duration = summary.get('average_duration', 0)
                success_rates.append(success_rate)
                durations.append(avg_duration)

        if success_rates:
            avg_success_rate = sum(success_rates) / len(success_rates)
            recent_success_rate = success_rates[-5:] if len(success_rates) >= 5 else success_rates
            recent_avg = sum(recent_success_rate) / len(recent_success_rate)

            click.echo(f"\nSuccess Rate Trends:")
            click.echo(f"  Overall average: {avg_success_rate:.1f}%")
            click.echo(f"  Recent average: {recent_avg:.1f}%")
            click.echo(f"  Trend: {'improving' if recent_avg > avg_success_rate else 'declining'}")

        if durations:
            avg_duration = sum(durations) / len(durations)
            recent_durations = durations[-5:] if len(durations) >= 5 else durations
            recent_avg_duration = sum(recent_durations) / len(recent_durations)

            click.echo(f"\nDuration Trends:")
            click.echo(f"  Overall average: {avg_duration:.2f}s")
            click.echo(f"  Recent average: {recent_avg_duration:.2f}s")
            click.echo(f"  Trend: {'slower' if recent_avg_duration > avg_duration else 'faster'}")

        # Save trends report
        if output:
            trends_report = {
                'analysis_date': datetime.now().isoformat(),
                'days_analyzed': days,
                'data_points': len(historical_data),
                'success_rate_trend': {
                    'overall_average': avg_success_rate if success_rates else 0,
                    'recent_average': recent_avg if success_rates else 0,
                    'trend_direction': 'improving' if success_rates and recent_avg > avg_success_rate else 'declining'
                },
                'duration_trend': {
                    'overall_average': avg_duration if durations else 0,
                    'recent_average': recent_avg_duration if durations else 0,
                    'trend_direction': 'slower' if durations and recent_avg_duration > avg_duration else 'faster'
                }
            }

            with open(output, 'w') as f:
                json.dump(trends_report, f, indent=2)
            click.echo(f"\nTrends report saved to {output}")

    except Exception as e:
        click.echo(f"Error analyzing trends: {e}", err=True)
        sys.exit(1)


if __name__ == '__main__':
    cli()