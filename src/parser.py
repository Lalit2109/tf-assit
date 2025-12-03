"""Terraform HCL Parser Module"""

import os
from pathlib import Path
from typing import Dict, List, Any, Optional
import hcl2


class TerraformParser:
    """Parses Terraform HCL files and builds AST representation"""
    
    def __init__(self):
        self.resources = []
        self.data_sources = []
        self.variables = []
        self.raw_ast = {}
    
    def parse_file(self, file_path: str) -> Dict[str, Any]:
        """Parse a single Terraform file"""
        with open(file_path, 'r', encoding='utf-8') as f:
            content = f.read()
        
        try:
            ast = hcl2.loads(content)
            return ast
        except Exception as e:
            raise ValueError(f"Failed to parse {file_path}: {str(e)}")
    
    def parse_directory(self, directory: str) -> Dict[str, Any]:
        """Parse all .tf files in a directory"""
        directory_path = Path(directory)
        if not directory_path.exists():
            raise ValueError(f"Directory does not exist: {directory}")
        
        all_ast = {}
        tf_files = list(directory_path.glob("*.tf"))
        
        if not tf_files:
            raise ValueError(f"No .tf files found in {directory}")
        
        for tf_file in tf_files:
            file_ast = self.parse_file(str(tf_file))
            # Merge AST from all files
            for key, value in file_ast.items():
                if key not in all_ast:
                    all_ast[key] = []
                if isinstance(value, list):
                    all_ast[key].extend(value)
                else:
                    all_ast[key].append(value)
        
        self.raw_ast = all_ast
        self._extract_blocks()
        return all_ast
    
    def _extract_blocks(self):
        """Extract resource, data, and variable blocks from AST"""
        self.resources = []
        self.data_sources = []
        self.variables = []
        
        # Extract resources
        if 'resource' in self.raw_ast:
            for resource_block in self.raw_ast['resource']:
                for resource_type, resource_instances in resource_block.items():
                    for resource_name, resource_config in resource_instances.items():
                        self.resources.append({
                            'type': resource_type,
                            'name': resource_name,
                            'config': resource_config,
                            'full_name': f"{resource_type}.{resource_name}"
                        })
        
        # Extract data sources
        if 'data' in self.raw_ast:
            for data_block in self.raw_ast['data']:
                for data_type, data_instances in data_block.items():
                    for data_name, data_config in data_instances.items():
                        self.data_sources.append({
                            'type': data_type,
                            'name': data_name,
                            'config': data_config,
                            'full_name': f"data.{data_type}.{data_name}"
                        })
        
        # Extract variables
        if 'variable' in self.raw_ast:
            for var_block in self.raw_ast['variable']:
                for var_name, var_config in var_block.items():
                    self.variables.append({
                        'name': var_name,
                        'config': var_config
                    })
    
    def get_resources(self) -> List[Dict[str, Any]]:
        """Get all resource blocks"""
        return self.resources
    
    def get_data_sources(self) -> List[Dict[str, Any]]:
        """Get all data source blocks"""
        return self.data_sources
    
    def get_variables(self) -> List[Dict[str, Any]]:
        """Get all variable blocks"""
        return self.variables
    
    def find_resource(self, resource_type: str, resource_name: str) -> Optional[Dict[str, Any]]:
        """Find a specific resource by type and name"""
        for resource in self.resources:
            if resource['type'] == resource_type and resource['name'] == resource_name:
                return resource
        return None
    
    def get_resource_by_id(self, resource_id: str) -> Optional[Dict[str, Any]]:
        """Find a resource by Azure resource ID"""
        # Parse Azure resource ID: /subscriptions/{sub}/resourceGroups/{rg}/providers/{provider}/{type}/{name}
        parts = resource_id.split('/')
        if len(parts) < 9:
            return None
        
        provider = parts[6]  # e.g., Microsoft.Network
        resource_type = parts[7]  # e.g., virtualNetworks
        resource_name = parts[8]
        
        # Map Azure resource types to Terraform resource types
        azure_to_tf = {
            'Microsoft.Resources/resourceGroups': 'azurerm_resource_group',
            'Microsoft.Network/virtualNetworks': 'azurerm_virtual_network',
            'Microsoft.Network/subnets': 'azurerm_subnet',
            'Microsoft.Storage/storageAccounts': 'azurerm_storage_account',
            'Microsoft.Compute/virtualMachines': 'azurerm_virtual_machine',
            'Microsoft.Compute/virtualMachineScaleSets': 'azurerm_virtual_machine_scale_set',
        }
        
        # Try to find matching resource
        for resource in self.resources:
            # Simple matching - could be enhanced
            if resource['name'] == resource_name:
                return resource
        
        return None

