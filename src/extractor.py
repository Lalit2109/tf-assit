"""Value Extractor Module - Identifies hardcoded values in Terraform code"""

from typing import Dict, List, Any, Set, Optional
import re


class ValueExtractor:
    """Extracts hardcoded values from Terraform resources"""
    
    def __init__(self, parser):
        self.parser = parser
        self.extracted_values = {}  # Map of variable_name -> value
        self.value_to_var = {}  # Map of value -> variable_name (for deduplication)
        self.resource_attributes = {}  # Map of resource.full_name -> {attr: var_name}
        self.azure_resource_ids = []  # List of hardcoded Azure resource IDs
    
    def extract_all(self):
        """Extract all hardcoded values from parsed resources"""
        resources = self.parser.get_resources()
        
        for resource in resources:
            self._extract_from_resource(resource)
    
    def _extract_from_resource(self, resource: Dict[str, Any]):
        """Extract hardcoded values from a single resource"""
        resource_name = resource['full_name']
        config = resource['config']
        
        if resource_name not in self.resource_attributes:
            self.resource_attributes[resource_name] = {}
        
        self._traverse_config(config, resource, '')
    
    def _traverse_config(self, config: Any, resource: Dict[str, Any], path: str):
        """Recursively traverse resource configuration to find hardcoded values"""
        if isinstance(config, dict):
            for key, value in config.items():
                current_path = f"{path}.{key}" if path else key
                self._traverse_config(value, resource, current_path)
        
        elif isinstance(config, list):
            for idx, item in enumerate(config):
                current_path = f"{path}[{idx}]"
                self._traverse_config(item, resource, current_path)
        
        else:
            # Leaf value - check if it's hardcoded
            if self._is_hardcoded_value(config, path):
                var_name = self._create_variable_name(resource, path, config)
                self._register_value(var_name, config, resource['full_name'], path)
    
    def _is_hardcoded_value(self, value: Any, path: str) -> bool:
        """Check if a value is hardcoded (not a variable or resource reference)"""
        if value is None:
            return False
        
        # Skip if it's already a variable reference
        if isinstance(value, str):
            if value.startswith('var.'):
                return False
            if value.startswith('resource.'):
                return False
            if value.startswith('data.'):
                return False
            # Check for Terraform resource references (e.g., "azurerm_resource_group.example.name")
            # Pattern: provider_resource_type.resource_name.attribute
            if re.match(r'^[a-z0-9_]+\.([a-z0-9_]+)\.([a-z0-9_]+)$', value):
                # Could be a resource reference, check if it exists in our resources
                parts = value.split('.')
                if len(parts) >= 2:
                    resource_type = parts[0]
                    resource_name = parts[1]
                    if self.parser.find_resource(resource_type, resource_name):
                        return False
            # Check for interpolations
            if '${' in value or '$' in value:
                return False
        
        # Skip common Terraform functions and expressions
        if isinstance(value, str):
            if any(func in value for func in ['${', '${var.', '${resource.', '${data.', '${local.', '${module.']):
                return False
        
        # Check if it's an Azure resource ID (should be handled by ID mapper)
        if isinstance(value, str) and value.startswith('/subscriptions/'):
            self.azure_resource_ids.append(value)
            return True  # Still extract it, but ID mapper will handle it
        
        # Extract strings, numbers, booleans, but skip empty strings
        if isinstance(value, (str, int, float, bool)):
            if isinstance(value, str) and value == '':
                return False
            return True
        
        return False
    
    def _create_variable_name(self, resource: Dict[str, Any], path: str, value: Any) -> str:
        """Create a meaningful variable name from resource context"""
        # Get the last part of the path (attribute name)
        attr_name = path.split('.')[-1] if '.' in path else path
        attr_name = attr_name.split('[')[0]  # Remove array indices
        
        # Get resource type and name for context
        resource_type = resource['type'].replace('azurerm_', '')
        resource_name = resource['name']
        
        # Resource type abbreviations for better naming
        resource_abbrev = {
            'resource_group': 'rg',
            'virtual_network': 'vnet',
            'subnet': 'subnet',
            'storage_account': 'sa',
            'network_interface': 'nic',
            'virtual_machine': 'vm',
            'network_security_group': 'nsg',
            'public_ip': 'pip',
            'key_vault': 'kv',
            'app_service': 'app',
            'app_service_plan': 'asp',
        }
        
        # Common attributes that should include resource context
        context_attributes = {'name', 'id', 'address_space', 'address_prefixes', 'address_prefix'}
        
        # Build variable name with resource context
        if attr_name.lower() in context_attributes:
            # Use resource abbreviation if available
            abbrev = resource_abbrev.get(resource_type, resource_type)
            if attr_name.lower() == 'name':
                var_name = f"{abbrev}_name"
            elif attr_name.lower() in ['address_space', 'address_prefixes', 'address_prefix']:
                var_name = f"{abbrev}_{attr_name.lower()}"
            else:
                var_name = f"{abbrev}_{attr_name.lower()}"
        else:
            # For other attributes, use attribute name directly if it's common
            common_attrs = {
                'location': 'location',
                'resource_group_name': 'resource_group_name',
                'tags': 'tags',
                'sku': 'sku',
                'size': 'size',
                'admin_username': 'admin_username',
                'admin_password': 'admin_password',
                'account_tier': 'account_tier',
                'account_replication_type': 'account_replication_type',
            }
            
            if attr_name.lower() in common_attrs:
                var_name = common_attrs[attr_name.lower()]
            else:
                # Convert attribute name to snake_case
                var_name = self._to_snake_case(attr_name)
        
        # If value already exists, check if we can reuse (for common shared values)
        if value in self.value_to_var:
            existing_var = self.value_to_var[value]
            # Reuse if it's a common shared value
            if var_name in ['location', 'resource_group_name']:
                return existing_var
        
        # Make unique if needed
        counter = 1
        original_var_name = var_name
        while var_name in self.extracted_values:
            var_name = f"{original_var_name}_{counter}"
            counter += 1
        
        return var_name
    
    def _to_snake_case(self, text: str) -> str:
        """Convert text to snake_case"""
        # Insert underscore before uppercase letters
        text = re.sub(r'(?<!^)(?=[A-Z])', '_', text)
        return text.lower().replace('-', '_').replace(' ', '_')
    
    def _register_value(self, var_name: str, value: Any, resource_name: str, path: str):
        """Register an extracted value"""
        if var_name not in self.extracted_values:
            # Extract resource type and attribute info for better descriptions
            parts = resource_name.split('.')
            resource_type = parts[0] if len(parts) > 0 else ''
            attr_name = path.split('.')[-1] if '.' in path else path
            
            self.extracted_values[var_name] = {
                'value': value,
                'type': self._infer_type(value),
                'used_in': [],
                'paths': [],
                'resource_type': resource_type,
                'attribute': attr_name
            }
        
        self.extracted_values[var_name]['used_in'].append(resource_name)
        self.extracted_values[var_name]['paths'].append(path)
        self.value_to_var[value] = var_name
        self.resource_attributes[resource_name][path] = var_name
    
    def _infer_type(self, value: Any) -> str:
        """Infer Terraform variable type from Python value"""
        if isinstance(value, bool):
            return 'bool'
        elif isinstance(value, int):
            return 'number'
        elif isinstance(value, float):
            return 'number'
        elif isinstance(value, list):
            if value and isinstance(value[0], dict):
                return 'list(object)'
            elif value and isinstance(value[0], str):
                return 'list(string)'
            else:
                return 'list(any)'
        elif isinstance(value, dict):
            return 'map(any)'
        else:
            return 'string'
    
    def get_extracted_values(self) -> Dict[str, Any]:
        """Get all extracted values"""
        return self.extracted_values
    
    def get_resource_attributes(self) -> Dict[str, Dict[str, str]]:
        """Get resource attribute mappings"""
        return self.resource_attributes
    
    def get_azure_resource_ids(self) -> List[str]:
        """Get all Azure resource IDs found"""
        return self.azure_resource_ids

