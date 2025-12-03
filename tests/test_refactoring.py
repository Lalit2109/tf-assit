"""Integration tests for Terraform Refactoring Tool"""

import unittest
import tempfile
import shutil
from pathlib import Path
import sys

# Add src to path
sys.path.insert(0, str(Path(__file__).parent.parent / 'src'))

from parser import TerraformParser
from extractor import ValueExtractor
from variable_generator import VariableGenerator
from dependency_analyzer import DependencyAnalyzer
from id_mapper import IDMapper
from code_generator import CodeGenerator


class TestTerraformRefactoring(unittest.TestCase):
    """Test cases for Terraform refactoring"""
    
    def setUp(self):
        """Set up test fixtures"""
        self.test_data_dir = Path(__file__).parent / 'test_data'
        self.temp_output = tempfile.mkdtemp()
    
    def tearDown(self):
        """Clean up test fixtures"""
        shutil.rmtree(self.temp_output, ignore_errors=True)
    
    def test_parse_simple_terraform(self):
        """Test parsing simple Terraform code"""
        input_dir = str(self.test_data_dir / 'hardcoded_example')
        parser = TerraformParser()
        ast = parser.parse_directory(input_dir)
        
        self.assertIsNotNone(ast)
        resources = parser.get_resources()
        self.assertGreater(len(resources), 0)
        
        # Check that we found the resource group
        rg = parser.find_resource('azurerm_resource_group', 'example')
        self.assertIsNotNone(rg)
        self.assertEqual(rg['name'], 'example')
    
    def test_extract_hardcoded_values(self):
        """Test extraction of hardcoded values"""
        input_dir = str(self.test_data_dir / 'hardcoded_example')
        parser = TerraformParser()
        parser.parse_directory(input_dir)
        
        extractor = ValueExtractor(parser)
        extractor.extract_all()
        
        extracted_values = extractor.get_extracted_values()
        self.assertGreater(len(extracted_values), 0)
        
        # Check that location was extracted
        location_vars = [v for v in extracted_values.keys() if 'location' in v.lower()]
        self.assertGreater(len(location_vars), 0)
    
    def test_generate_variables(self):
        """Test variable generation"""
        input_dir = str(self.test_data_dir / 'hardcoded_example')
        parser = TerraformParser()
        parser.parse_directory(input_dir)
        
        extractor = ValueExtractor(parser)
        extractor.extract_all()
        
        variable_generator = VariableGenerator(extractor)
        variable_generator.generate()
        
        variables = variable_generator.get_variables()
        self.assertGreater(len(variables), 0)
        
        # Generate variables.tf content
        variables_tf = variable_generator.generate_variables_tf()
        self.assertIn('variable', variables_tf)
        self.assertIn('type', variables_tf)
        
        # Generate tfvars content
        tfvars = variable_generator.generate_tfvars()
        self.assertIn('=', tfvars)
    
    def test_dependency_analysis(self):
        """Test dependency analysis"""
        input_dir = str(self.test_data_dir / 'hardcoded_example')
        parser = TerraformParser()
        parser.parse_directory(input_dir)
        
        dependency_analyzer = DependencyAnalyzer(parser)
        dependency_analyzer.analyze()
        
        dependencies = dependency_analyzer.get_all_dependencies()
        self.assertIsInstance(dependencies, dict)
        
        # Check that subnet depends on vnet
        subnet_refs = dependency_analyzer.get_resource_references('azurerm_subnet.example')
        self.assertGreater(len(subnet_refs), 0)
    
    def test_id_mapping(self):
        """Test ID mapping for external resources"""
        input_dir = str(self.test_data_dir / 'hardcoded_with_external_id')
        parser = TerraformParser()
        parser.parse_directory(input_dir)
        
        dependency_analyzer = DependencyAnalyzer(parser)
        dependency_analyzer.analyze()
        
        id_mapper = IDMapper(parser, dependency_analyzer)
        id_mapper.map_all_ids()
        
        data_sources = id_mapper.get_data_sources()
        # Should create data source for external NSG
        self.assertGreater(len(data_sources), 0)
    
    def test_full_refactoring(self):
        """Test full refactoring workflow"""
        input_dir = str(self.test_data_dir / 'hardcoded_example')
        
        # Parse
        parser = TerraformParser()
        parser.parse_directory(input_dir)
        
        # Extract
        extractor = ValueExtractor(parser)
        extractor.extract_all()
        
        # Analyze dependencies
        dependency_analyzer = DependencyAnalyzer(parser)
        dependency_analyzer.analyze()
        
        # Map IDs
        id_mapper = IDMapper(parser, dependency_analyzer)
        id_mapper.map_all_ids()
        
        # Generate variables
        variable_generator = VariableGenerator(extractor)
        variable_generator.generate()
        
        # Generate code
        code_generator = CodeGenerator(parser, extractor, variable_generator, id_mapper)
        code_generator.generate_all(self.temp_output)
        
        # Verify output files exist
        output_path = Path(self.temp_output)
        self.assertTrue((output_path / 'variables.tf').exists())
        self.assertTrue((output_path / 'terraform.tfvars').exists())
        self.assertTrue((output_path / 'main.tf').exists())
        
        # Verify variables.tf content
        variables_content = (output_path / 'variables.tf').read_text()
        self.assertIn('variable', variables_content)
        
        # Verify tfvars content
        tfvars_content = (output_path / 'terraform.tfvars').read_text()
        self.assertIn('=', tfvars_content)
        
        # Verify main.tf has variable references
        main_content = (output_path / 'main.tf').read_text()
        self.assertIn('var.', main_content)


if __name__ == '__main__':
    unittest.main()

