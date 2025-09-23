"""
Nova Forge API Documentation Generator

Automatically generates comprehensive API documentation from OpenAPI specs,
code analysis, and live service endpoints.
"""

import asyncio
import logging
import sys
from pathlib import Path
from typing import Any, Dict, List, Optional

from .generators.openapi_generator import OpenAPIGenerator
from .generators.code_example_generator import CodeExampleGenerator
from .analyzers.service_analyzer import ServiceAnalyzer
from .publishers.multi_format_publisher import MultiFormatPublisher
from .config.documentation_config import DocumentationConfig


class NovaForgeDocumentationGenerator:
    """
    Main documentation generator for Nova Forge.

    Orchestrates the complete documentation generation pipeline:
    - Service discovery and analysis
    - OpenAPI specification collection
    - Code example generation with live testing
    - Multi-format publishing (HTML, PDF, Markdown)
    - Template-based customization
    """

    def __init__(self, config_path: Optional[Path] = None):
        self.config = DocumentationConfig(config_path)
        self.logger = self._setup_logging()

        # Initialize components
        self.service_analyzer = ServiceAnalyzer(self.config)
        self.openapi_generator = OpenAPIGenerator(self.config)
        self.code_example_generator = CodeExampleGenerator(self.config)
        self.publisher = MultiFormatPublisher(self.config)

    def _setup_logging(self) -> logging.Logger:
        """Setup logging configuration."""
        logging.basicConfig(
            level=getattr(logging, self.config.log_level),
            format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
            handlers=[
                logging.StreamHandler(sys.stdout),
                logging.FileHandler(self.config.output_dir / 'documentation_generator.log')
            ]
        )
        return logging.getLogger(__name__)

    async def analyze_services(self) -> Dict[str, Any]:
        """Analyze all Nova Forge services and collect API metadata."""
        self.logger.info("Analyzing Nova Forge services...")

        try:
            service_metadata = await self.service_analyzer.analyze_all_services()
            self.logger.info(f"Analyzed {len(service_metadata)} services")
            return service_metadata
        except Exception as e:
            self.logger.error(f"Service analysis failed: {e}")
            raise

    async def generate_openapi_docs(self, service_metadata: Dict[str, Any]) -> Dict[str, Any]:
        """Generate OpenAPI documentation for all services."""
        self.logger.info("Generating OpenAPI documentation...")

        try:
            openapi_docs = await self.openapi_generator.generate_documentation(service_metadata)
            self.logger.info(f"Generated OpenAPI docs for {len(openapi_docs)} services")
            return openapi_docs
        except Exception as e:
            self.logger.error(f"OpenAPI documentation generation failed: {e}")
            raise

    async def generate_code_examples(self, openapi_docs: Dict[str, Any]) -> Dict[str, Any]:
        """Generate and test code examples for all APIs."""
        self.logger.info("Generating code examples...")

        try:
            code_examples = await self.code_example_generator.generate_examples(openapi_docs)
            self.logger.info(f"Generated code examples for {len(code_examples)} services")
            return code_examples
        except Exception as e:
            self.logger.error(f"Code example generation failed: {e}")
            raise

    async def publish_documentation(self, docs_data: Dict[str, Any]) -> Dict[str, str]:
        """Publish documentation in multiple formats."""
        self.logger.info("Publishing documentation...")

        try:
            published_docs = await self.publisher.publish_all_formats(docs_data)
            self.logger.info(f"Published documentation in {len(published_docs)} formats")
            return published_docs
        except Exception as e:
            self.logger.error(f"Documentation publishing failed: {e}")
            raise

    async def generate_full_documentation(self) -> Dict[str, Any]:
        """Generate complete Nova Forge documentation suite."""
        self.logger.info("Starting Nova Forge documentation generation...")

        start_time = asyncio.get_event_loop().time()
        results = {
            'execution_metadata': {
                'start_time': start_time,
                'config': self.config.to_dict()
            }
        }

        try:
            # Step 1: Analyze services
            service_metadata = await self.analyze_services()
            results['service_analysis'] = {
                'services_analyzed': len(service_metadata),
                'metadata': service_metadata
            }

            # Step 2: Generate OpenAPI documentation
            openapi_docs = await self.generate_openapi_docs(service_metadata)
            results['openapi_generation'] = {
                'docs_generated': len(openapi_docs),
                'documentation': openapi_docs
            }

            # Step 3: Generate code examples
            code_examples = await self.generate_code_examples(openapi_docs)
            results['code_examples'] = {
                'examples_generated': len(code_examples),
                'examples': code_examples
            }

            # Step 4: Combine all documentation data
            comprehensive_docs = {
                'services': service_metadata,
                'openapi': openapi_docs,
                'examples': code_examples,
                'metadata': results['execution_metadata']
            }

            # Step 5: Publish in multiple formats
            published_docs = await self.publish_documentation(comprehensive_docs)
            results['publication'] = {
                'formats_published': len(published_docs),
                'output_files': published_docs
            }

            # Calculate execution summary
            end_time = asyncio.get_event_loop().time()
            results['execution_metadata']['end_time'] = end_time
            results['execution_metadata']['duration_seconds'] = end_time - start_time

            results['success'] = True
            results['summary'] = {
                'total_services': len(service_metadata),
                'total_apis_documented': sum(len(svc.get('endpoints', [])) for svc in service_metadata.values()),
                'total_code_examples': sum(len(ex.get('examples', [])) for ex in code_examples.values()),
                'output_formats': list(published_docs.keys()),
                'execution_time_seconds': end_time - start_time
            }

        except Exception as e:
            self.logger.error(f"Documentation generation failed: {e}")
            results['error'] = str(e)
            results['success'] = False

        self.logger.info(f"Documentation generation completed. Success: {results.get('success', False)}")
        return results

    def get_generation_status(self) -> Dict[str, Any]:
        """Get current status of documentation generation."""
        return {
            'config': self.config.to_dict(),
            'components_status': {
                'service_analyzer': self.service_analyzer.get_status(),
                'openapi_generator': self.openapi_generator.get_status(),
                'code_example_generator': self.code_example_generator.get_status(),
                'publisher': self.publisher.get_status()
            }
        }


async def main():
    """Main entry point for documentation generation."""
    print("Nova Forge API Documentation Generator")
    print("=" * 50)

    # Create documentation generator
    generator = NovaForgeDocumentationGenerator()

    try:
        # Generate complete documentation
        results = await generator.generate_full_documentation()

        # Print summary
        print("\nDocumentation Generation Summary:")
        print(f"Success: {results.get('success', False)}")
        print(f"Duration: {results.get('summary', {}).get('execution_time_seconds', 0):.1f} seconds")
        print(f"Services Documented: {results.get('summary', {}).get('total_services', 0)}")
        print(f"APIs Documented: {results.get('summary', {}).get('total_apis_documented', 0)}")
        print(f"Code Examples: {results.get('summary', {}).get('total_code_examples', 0)}")

        if 'publication' in results:
            print(f"\nOutput Files Generated:")
            for format_type, file_path in results['publication']['output_files'].items():
                print(f"  {format_type.upper()}: {file_path}")

        # Exit with appropriate code
        exit_code = 0 if results.get('success', False) else 1
        sys.exit(exit_code)

    except Exception as e:
        print(f"Documentation generation failed: {e}")
        sys.exit(1)


if __name__ == "__main__":
    asyncio.run(main())