"""Variable Generator Module - Generates variables.tf and terraform.tfvars"""

from typing import Dict, List, Any


class VariableGenerator:
    """Generates variable definitions and values files"""
    
    def __init__(self, extractor):
        self.extractor = extractor
        self.variables = {}
        self.tfvars_values = {}
    
    def generate(self):
        """Generate variable definitions and tfvars values"""
        extracted_values = self.extractor.get_extracted_values()
        
        for var_name, var_data in extracted_values.items():
            self.variables[var_name] = {
                'name': var_name,
                'type': var_data['type'],
                'description': self._generate_description(var_name, var_data),
                'default': None  # No defaults, use tfvars
            }
            
            self.tfvars_values[var_name] = var_data['value']
    
    def _generate_description(self, var_name: str, var_data: Dict[str, Any]) -> str:
        """Generate a description for a variable based on its usage"""
        used_in = var_data['used_in']
        paths = var_data['paths']
        resource_type = var_data.get('resource_type', '')
        attribute = var_data.get('attribute', '')
        
        # Comprehensive description mapping
        desc_map = {
            # Common attributes
            'location': 'The Azure region where resources will be created (e.g., "East US", "West Europe")',
            'resource_group_name': 'The name of the Azure resource group',
            'tags': 'A map of tags to apply to resources',
            
            # Resource names
            'rg_name': 'The name of the Azure resource group',
            'vnet_name': 'The name of the virtual network',
            'subnet_name': 'The name of the subnet',
            'sa_name': 'The name of the storage account',
            'nic_name': 'The name of the network interface',
            'vm_name': 'The name of the virtual machine',
            'nsg_name': 'The name of the network security group',
            
            # Network attributes
            'vnet_address_space': 'The address space for the virtual network (CIDR notation)',
            'subnet_address_prefixes': 'The address prefixes for the subnet (CIDR notation)',
            'address_space': 'The address space for the network (CIDR notation)',
            'address_prefixes': 'The address prefixes (CIDR notation)',
            'address_prefix': 'The address prefix (CIDR notation)',
            
            # Storage attributes
            'account_tier': 'The storage account tier (Standard or Premium)',
            'account_replication_type': 'The storage account replication type (LRS, GRS, RAGRS, ZRS)',
            
            # Compute attributes
            'vm_size': 'The size of the virtual machine (e.g., "Standard_DS1_v2")',
            'admin_username': 'The administrator username for the virtual machine',
            'admin_password': 'The administrator password for the virtual machine',
            'computer_name': 'The computer name for the virtual machine',
            'disable_password_authentication': 'Whether to disable password authentication',
            
            # Disk attributes
            'caching': 'The caching type for the disk (None, ReadOnly, ReadWrite)',
            'create_option': 'The disk creation option (FromImage, Empty, Attach)',
            'managed_disk_type': 'The managed disk type (Standard_LRS, Premium_LRS, etc.)',
            
            # Network interface attributes
            'private_ip_address_allocation': 'The private IP address allocation method (Dynamic or Static)',
        }
        
        # Check exact match first
        if var_name in desc_map:
            return desc_map[var_name]
        
        # Check pattern matches
        if var_name.endswith('_name'):
            resource_type_from_name = var_name.replace('_name', '')
            resource_type_map = {
                'rg': 'resource group',
                'vnet': 'virtual network',
                'subnet': 'subnet',
                'sa': 'storage account',
                'nic': 'network interface',
                'vm': 'virtual machine',
                'nsg': 'network security group',
            }
            resource_desc = resource_type_map.get(resource_type_from_name, resource_type_from_name)
            return f'The name of the {resource_desc}'
        
        # Use attribute and resource type context
        if attribute and resource_type:
            # Try to infer from attribute name
            attribute_descriptions = {
                'name': 'The name of the resource',
                'location': 'The Azure region where the resource will be created',
                'tags': 'Tags to apply to the resource',
                'sku': 'The SKU for the resource',
                'size': 'The size of the resource',
            }
            
            if attribute.lower() in attribute_descriptions:
                base_desc = attribute_descriptions[attribute.lower()]
                resource_type_clean = resource_type.replace('azurerm_', '').replace('_', ' ')
                return f'{base_desc} ({resource_type_clean})'
        
        # Generate generic description with resource context
        if resource_type:
            resource_type_clean = resource_type.replace('azurerm_', '').replace('_', ' ')
            return f'Variable for {attribute or var_name} used in {resource_type_clean}'
        
        # Fallback
        return f'Variable for {var_name}'
    
    def generate_variables_tf(self) -> str:
        """Generate variables.tf content"""
        lines = []
        lines.append('# Auto-generated variables file')
        lines.append('# This file was generated by Terraform Refactoring Tool')
        lines.append('')
        
        # Sort variables by name for consistency
        sorted_vars = sorted(self.variables.items())
        
        for var_name, var_def in sorted_vars:
            lines.append(f'variable "{var_name}" {{')
            lines.append(f'  type        = {var_def["type"]}')
            
            if var_def['description']:
                lines.append(f'  description = "{var_def["description"]}"')
            
            if var_def['default'] is not None:
                lines.append(f'  default     = {self._format_value(var_def["default"])}')
            
            lines.append('}')
            lines.append('')
        
        return '\n'.join(lines)
    
    def generate_tfvars(self) -> str:
        """Generate terraform.tfvars content"""
        lines = []
        lines.append('# Auto-generated values file')
        lines.append('# This file was generated by Terraform Refactoring Tool')
        lines.append('')
        
        # Sort by variable name
        sorted_vars = sorted(self.tfvars_values.items())
        
        for var_name, value in sorted_vars:
            formatted_value = self._format_value(value)
            lines.append(f'{var_name} = {formatted_value}')
        
        return '\n'.join(lines)
    
    def _format_value(self, value: Any) -> str:
        """Format a Python value as Terraform HCL"""
        if isinstance(value, bool):
            return 'true' if value else 'false'
        elif isinstance(value, (int, float)):
            return str(value)
        elif isinstance(value, str):
            # Escape quotes and wrap in quotes
            escaped = value.replace('"', '\\"')
            return f'"{escaped}"'
        elif isinstance(value, list):
            items = [self._format_value(item) for item in value]
            return f'[{", ".join(items)}]'
        elif isinstance(value, dict):
            items = []
            for k, v in value.items():
                key = f'"{k}"' if isinstance(k, str) else str(k)
                items.append(f'{key} = {self._format_value(v)}')
            newline = '\n    '
            return f'{{\n    {newline.join(items)}\n  }}'
        else:
            return str(value)
    
    def get_variables(self) -> Dict[str, Any]:
        """Get generated variable definitions"""
        return self.variables
    
    def get_tfvars_values(self) -> Dict[str, Any]:
        """Get tfvars values"""
        return self.tfvars_values

