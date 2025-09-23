"""
Nova Forge Documentation Generator

Main orchestration system for automated API documentation generation.
Coordinates OpenAPI spec generation, example creation, and multi-format publishing.
"""

import asyncio
import logging
import os
import shutil
from datetime import datetime
from pathlib import Path
from typing import Dict, List, Optional, Set, Union

try:
    from .api_documenter import APIDocumenter
    from .doc_publisher import DocumentationPublisher
    from .example_generator import ExampleGenerator
except ImportError:
    # Fallback to absolute imports for standalone execution
    from api_documenter import APIDocumenter
    from doc_publisher import DocumentationPublisher
    from example_generator import ExampleGenerator

logger = logging.getLogger(__name__)


class DocumentationConfig:
    """Configuration for documentation generation."""

    def __init__(
        self,
        source_paths: List[str] = None,
        output_dir: str = "docs/api",
        title: str = "Nova Forge API",
        version: str = "1.0.0",
        description: str = "Nova Forge Orchestration Platform API Documentation",
        contact_name: str = "Nova Forge Team",
        contact_email: str = "support@novaforge.ai",
        license_name: str = "MIT",
        license_url: str = "https://opensource.org/licenses/MIT",
        servers: List[Dict[str, str]] = None,
        include_examples: bool = True,
        include_schemas: bool = True,
        generate_postman: bool = True,
        generate_openapi: bool = True,
        formats: List[str] = None,
        template_dir: str = None,
    ):
        self.source_paths = source_paths or []
        self.output_dir = Path(output_dir)
        self.title = title
        self.version = version
        self.description = description
        self.contact_name = contact_name
        self.contact_email = contact_email
        self.license_name = license_name
        self.license_url = license_url
        self.servers = servers or [
            {"url": "http://localhost:8000", "description": "Development server"},
            {"url": "https://api.novaforge.ai", "description": "Production server"},
        ]
        self.include_examples = include_examples
        self.include_schemas = include_schemas
        self.generate_postman = generate_postman
        self.generate_openapi = generate_openapi
        self.formats = formats or ["html", "markdown", "pdf"]
        self.template_dir = Path(template_dir) if template_dir else None


class DocumentationGenerator:
    """Main documentation generation orchestrator."""

    def __init__(self, config: DocumentationConfig):
        self.config = config
        self.api_documenter = APIDocumenter(config)
        self.example_generator = ExampleGenerator(config)
        self.publisher = DocumentationPublisher(config)

        # Ensure output directory exists
        self.config.output_dir.mkdir(parents=True, exist_ok=True)

        # Setup logging
        self._setup_logging()

    def _setup_logging(self) -> None:
        """Configure logging for documentation generation."""
        log_file = self.config.output_dir / "generation.log"

        # Create file handler
        file_handler = logging.FileHandler(log_file)
        file_handler.setLevel(logging.DEBUG)

        # Create console handler
        console_handler = logging.StreamHandler()
        console_handler.setLevel(logging.INFO)

        # Create formatter
        formatter = logging.Formatter(
            '%(asctime)s - %(name)s - %(levelname)s - %(message)s'
        )
        file_handler.setFormatter(formatter)
        console_handler.setFormatter(formatter)

        # Add handlers to logger
        logger.addHandler(file_handler)
        logger.addHandler(console_handler)
        logger.setLevel(logging.DEBUG)

    async def generate_full_documentation(self) -> Dict[str, str]:
        """Generate complete API documentation suite."""
        logger.info("Starting full documentation generation")
        start_time = datetime.now()

        try:
            results = {}

            # Step 1: Generate OpenAPI specification
            logger.info("Generating OpenAPI specification...")
            openapi_spec = await self.api_documenter.generate_openapi_spec()
            if openapi_spec:
                results["openapi_spec"] = str(self.config.output_dir / "openapi.json")

            # Step 2: Generate code examples
            if self.config.include_examples:
                logger.info("Generating code examples...")
                examples = await self.example_generator.generate_all_examples(openapi_spec)
                if examples:
                    results["examples"] = str(self.config.output_dir / "examples")

            # Step 3: Generate documentation in multiple formats
            logger.info("Publishing documentation...")
            published_docs = await self.publisher.publish_all_formats(
                openapi_spec,
                examples if self.config.include_examples else None
            )
            results.update(published_docs)

            # Step 4: Generate additional assets
            if self.config.generate_postman:
                logger.info("Generating Postman collection...")
                postman_collection = await self.publisher.generate_postman_collection(openapi_spec)
                if postman_collection:
                    results["postman_collection"] = postman_collection

            # Step 5: Create index and navigation
            await self._create_documentation_index(results)

            duration = datetime.now() - start_time
            logger.info(f"Documentation generation completed in {duration.total_seconds():.2f} seconds")

            return results

        except Exception as e:
            logger.error(f"Documentation generation failed: {e}", exc_info=True)
            raise

    async def generate_incremental_update(self, changed_files: Set[str]) -> Dict[str, str]:
        """Generate documentation updates for specific changed files."""
        logger.info(f"Generating incremental update for {len(changed_files)} changed files")

        try:
            results = {}

            # Filter relevant files (API routes, schemas, etc.)
            relevant_files = self._filter_relevant_files(changed_files)

            if not relevant_files:
                logger.info("No relevant files changed, skipping update")
                return {}

            # Update OpenAPI spec for changed routes
            openapi_spec = await self.api_documenter.update_openapi_spec(relevant_files)
            if openapi_spec:
                results["openapi_spec"] = str(self.config.output_dir / "openapi.json")

            # Update examples for changed endpoints
            if self.config.include_examples:
                updated_examples = await self.example_generator.update_examples(
                    relevant_files, openapi_spec
                )
                if updated_examples:
                    results["examples"] = str(self.config.output_dir / "examples")

            # Republish affected documentation
            republished_docs = await self.publisher.republish_changed_docs(
                relevant_files, openapi_spec
            )
            results.update(republished_docs)

            logger.info("Incremental documentation update completed")
            return results

        except Exception as e:
            logger.error(f"Incremental update failed: {e}", exc_info=True)
            raise

    def _filter_relevant_files(self, changed_files: Set[str]) -> Set[str]:
        """Filter files that are relevant for documentation updates."""
        relevant_extensions = {'.py'}
        relevant_patterns = {'routes', 'api', 'schemas', 'models'}

        relevant_files = set()

        for file_path in changed_files:
            path = Path(file_path)

            # Check file extension
            if path.suffix not in relevant_extensions:
                continue

            # Check if file contains relevant patterns
            file_str = str(path).lower()
            if any(pattern in file_str for pattern in relevant_patterns):
                relevant_files.add(file_path)
                continue

            # Check file content for FastAPI decorators
            try:
                with open(path, 'r', encoding='utf-8') as f:
                    content = f.read()
                    if any(decorator in content for decorator in ['@router.', '@app.', 'FastAPI']):
                        relevant_files.add(file_path)
            except Exception:
                # If we can't read the file, skip it
                continue

        return relevant_files

    async def _create_documentation_index(self, results: Dict[str, str]) -> None:
        """Create a main index page for all generated documentation."""
        index_content = f"""# {self.config.title}

Generated on: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}

## Documentation Assets

"""

        for doc_type, path in results.items():
            relative_path = Path(path).relative_to(self.config.output_dir)
            index_content += f"- [{doc_type.replace('_', ' ').title()}]({relative_path})\n"

        index_content += f"""

## API Information

- **Version**: {self.config.version}
- **Description**: {self.config.description}
- **Contact**: {self.config.contact_name} ({self.config.contact_email})
- **License**: [{self.config.license_name}]({self.config.license_url})

## Servers

"""

        for server in self.config.servers:
            index_content += f"- **{server['description']}**: {server['url']}\n"

        index_path = self.config.output_dir / "index.md"
        with open(index_path, 'w', encoding='utf-8') as f:
            f.write(index_content)

        logger.info(f"Documentation index created at {index_path}")

    async def validate_documentation(self) -> Dict[str, bool]:
        """Validate generated documentation for completeness and accuracy."""
        logger.info("Validating generated documentation...")

        validation_results = {}

        try:
            # Validate OpenAPI spec
            openapi_path = self.config.output_dir / "openapi.json"
            validation_results["openapi_spec"] = openapi_path.exists()

            # Validate examples
            if self.config.include_examples:
                examples_dir = self.config.output_dir / "examples"
                validation_results["examples"] = examples_dir.exists() and any(examples_dir.iterdir())

            # Validate output formats
            for format_type in self.config.formats:
                format_file = self.config.output_dir / f"api.{format_type}"
                validation_results[f"{format_type}_output"] = format_file.exists()

            # Validate additional assets
            if self.config.generate_postman:
                postman_path = self.config.output_dir / "postman_collection.json"
                validation_results["postman_collection"] = postman_path.exists()

            # Check index file
            index_path = self.config.output_dir / "index.md"
            validation_results["index"] = index_path.exists()

            success_count = sum(validation_results.values())
            total_count = len(validation_results)

            logger.info(f"Documentation validation: {success_count}/{total_count} checks passed")

            return validation_results

        except Exception as e:
            logger.error(f"Documentation validation failed: {e}", exc_info=True)
            return {"validation_error": False}

    async def cleanup_old_documentation(self, keep_versions: int = 5) -> None:
        """Clean up old documentation versions to save space."""
        logger.info(f"Cleaning up documentation, keeping {keep_versions} versions")

        try:
            # Look for versioned directories
            version_dirs = []
            for item in self.config.output_dir.parent.iterdir():
                if item.is_dir() and item.name.startswith(f"{self.config.output_dir.name}_"):
                    version_dirs.append(item)

            # Sort by modification time (newest first)
            version_dirs.sort(key=lambda x: x.stat().st_mtime, reverse=True)

            # Remove old versions
            for old_dir in version_dirs[keep_versions:]:
                logger.info(f"Removing old documentation version: {old_dir}")
                shutil.rmtree(old_dir)

        except Exception as e:
            logger.warning(f"Failed to cleanup old documentation: {e}")


# Factory function for easy instantiation
def create_documentation_generator(
    source_paths: List[str] = None,
    output_dir: str = "docs/api",
    **kwargs
) -> DocumentationGenerator:
    """Create a documentation generator with default Nova Forge configuration."""

    # Default source paths for Nova Forge
    if source_paths is None:
        source_paths = [
            "backend/forge_orchestrator/forge_orchestrator",
            "connectors",
        ]

    config = DocumentationConfig(
        source_paths=source_paths,
        output_dir=output_dir,
        **kwargs
    )

    return DocumentationGenerator(config)


# CLI interface
async def main():
    """Command-line interface for documentation generation."""
    import argparse

    parser = argparse.ArgumentParser(description="Generate Nova Forge API documentation")
    parser.add_argument("--output", "-o", default="docs/api", help="Output directory")
    parser.add_argument("--source", "-s", action="append", help="Source code paths")
    parser.add_argument("--incremental", "-i", action="store_true", help="Incremental update")
    parser.add_argument("--validate", "-v", action="store_true", help="Validate documentation")
    parser.add_argument("--cleanup", "-c", action="store_true", help="Cleanup old versions")

    args = parser.parse_args()

    generator = create_documentation_generator(
        source_paths=args.source,
        output_dir=args.output
    )

    if args.incremental:
        # For incremental updates, you'd typically get changed files from git
        # This is a simplified version
        changed_files = set()  # Would be populated from git diff
        results = await generator.generate_incremental_update(changed_files)
    else:
        results = await generator.generate_full_documentation()

    if args.validate:
        validation_results = await generator.validate_documentation()
        print("Validation Results:")
        for check, passed in validation_results.items():
            status = "✓" if passed else "✗"
            print(f"  {status} {check}")

    if args.cleanup:
        await generator.cleanup_old_documentation()

    print(f"Documentation generated successfully:")
    for doc_type, path in results.items():
        print(f"  - {doc_type}: {path}")


if __name__ == "__main__":
    asyncio.run(main())