"""Main CLI Entry Point for Terraform Refactoring Tool"""

import click
import sys
from pathlib import Path

# Handle imports for both package and script execution
try:
    from .parser import TerraformParser
    from .extractor import ValueExtractor
    from .variable_generator import VariableGenerator
    from .dependency_analyzer import DependencyAnalyzer
    from .id_mapper import IDMapper
    from .code_generator import CodeGenerator
except ImportError:
    # If relative imports fail, try absolute imports
    import os
    sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
    from src.parser import TerraformParser
    from src.extractor import ValueExtractor
    from src.variable_generator import VariableGenerator
    from src.dependency_analyzer import DependencyAnalyzer
    from src.id_mapper import IDMapper
    from src.code_generator import CodeGenerator


@click.command()
@click.option('--input', '-i', required=True, help='Input directory containing hardcoded Terraform code')
@click.option('--output', '-o', required=True, help='Output directory for refactored Terraform code')
@click.option('--verbose', '-v', is_flag=True, help='Enable verbose output')
def main(input, output, verbose):
    """Terraform Code Refactoring Tool
    
    Refactors hardcoded Terraform code by extracting values to terraform.tfvars,
    creating variables.tf, and intelligently mapping resource IDs.
    """
    try:
        if verbose:
            click.echo(f"Starting Terraform refactoring...")
            click.echo(f"Input directory: {input}")
            click.echo(f"Output directory: {output}")
        
        # Step 1: Parse Terraform files
        if verbose:
            click.echo("\n[1/6] Parsing Terraform files...")
        parser = TerraformParser()
        ast = parser.parse_directory(input)
        if verbose:
            resources = parser.get_resources()
            click.echo(f"  Found {len(resources)} resources")
        
        # Step 2: Extract hardcoded values
        if verbose:
            click.echo("\n[2/6] Extracting hardcoded values...")
        extractor = ValueExtractor(parser)
        extractor.extract_all()
        extracted_values = extractor.get_extracted_values()
        if verbose:
            click.echo(f"  Extracted {len(extracted_values)} unique values")
        
        # Step 3: Analyze dependencies
        if verbose:
            click.echo("\n[3/6] Analyzing resource dependencies...")
        dependency_analyzer = DependencyAnalyzer(parser)
        dependency_analyzer.analyze()
        if verbose:
            external_ids = dependency_analyzer.find_external_resource_ids()
            click.echo(f"  Found {len(external_ids)} external resource IDs")
        
        # Step 4: Map resource IDs
        if verbose:
            click.echo("\n[4/6] Mapping resource IDs...")
        id_mapper = IDMapper(parser, dependency_analyzer, extractor)
        id_mapper.map_all_ids()
        data_sources = id_mapper.get_data_sources()
        if verbose:
            click.echo(f"  Created {len(data_sources)} data sources for external resources")
        
        # Step 5: Generate variables
        if verbose:
            click.echo("\n[5/6] Generating variables...")
        variable_generator = VariableGenerator(extractor)
        variable_generator.generate()
        if verbose:
            variables = variable_generator.get_variables()
            click.echo(f"  Generated {len(variables)} variable definitions")
        
        # Step 6: Generate refactored code
        if verbose:
            click.echo("\n[6/6] Generating refactored code...")
        code_generator = CodeGenerator(parser, extractor, variable_generator, id_mapper)
        code_generator.generate_all(output)
        
        if verbose:
            click.echo(f"\n✓ Refactoring complete!")
            click.echo(f"  Output directory: {output}")
            click.echo(f"  Files generated:")
            output_path = Path(output)
            for tf_file in sorted(output_path.glob("*.tf*")):
                click.echo(f"    - {tf_file.name}")
        else:
            click.echo(f"✓ Refactoring complete! Output: {output}")
        
    except ValueError as e:
        click.echo(f"Error: {str(e)}", err=True)
        sys.exit(1)
    except Exception as e:
        click.echo(f"Unexpected error: {str(e)}", err=True)
        if verbose:
            import traceback
            traceback.print_exc()
        sys.exit(1)


if __name__ == '__main__':
    main()

