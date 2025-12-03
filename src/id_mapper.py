"""ID Mapper Module - Maps resource IDs to references or data sources"""

from typing import Dict, List, Optional, Tuple
import re


class IDMapper:
    """Maps Azure resource IDs to resource references or data sources"""
    
    def __init__(self, parser, dependency_analyzer, extractor=None):
        self.parser = parser
        self.dependency_analyzer = dependency_analyzer
        self.extractor = extractor
        self.id_mappings = {}  # Map of resource_id -> mapping_info
        self.data_sources_to_create = {}  # Map of data_source_name -> data_source_config
        self.resource_id_replacements = {}  # Map of old_id -> new_reference
    
    def map_all_ids(self):
        """Map all Azure resource IDs found in the code"""
        # Get external resource IDs from dependency analyzer
        external_ids = self.dependency_analyzer.find_external_resource_ids()
        
        # Also get IDs from extractor if available
        if self.extractor:
            extractor_ids = self.extractor.get_azure_resource_ids()
            external_ids.extend(extractor_ids)
        
        # Remove duplicates
        external_ids = list(set(external_ids))
        
        for resource_id in external_ids:
            self._map_resource_id(resource_id)
    
    def map_resource_id(self, resource_id: str) -> Optional[str]:
        """Map a single resource ID to a reference or data source"""
        return self._map_resource_id(resource_id)
    
    def _map_resource_id(self, resource_id: str) -> Optional[str]:
        """Internal method to map a resource ID"""
        # Parse Azure resource ID
        parsed = self._parse_azure_resource_id(resource_id)
        if not parsed:
            return None
        
        # Check if resource exists in current codebase
        internal_resource = self._find_internal_resource(parsed)
        
        if internal_resource:
            # Use direct resource reference
            ref = f"resource.{internal_resource['type']}.{internal_resource['name']}.id"
            self.resource_id_replacements[resource_id] = ref
            self.id_mappings[resource_id] = {
                'type': 'reference',
                'reference': ref,
                'resource': internal_resource
            }
            return ref
        else:
            # Create data source
            data_source = self._create_data_source(parsed)
            data_source_name = data_source['name']
            self.data_sources_to_create[data_source_name] = data_source
            
            ref = f"data.{data_source['type']}.{data_source_name}.id"
            self.resource_id_replacements[resource_id] = ref
            self.id_mappings[resource_id] = {
                'type': 'data_source',
                'reference': ref,
                'data_source': data_source
            }
            return ref
    
    def _parse_azure_resource_id(self, resource_id: str) -> Optional[Dict[str, str]]:
        """Parse Azure resource ID into components"""
        # Format: /subscriptions/{sub}/resourceGroups/{rg}/providers/{provider}/{type}/{name}
        pattern = r'/subscriptions/([^/]+)/resourceGroups/([^/]+)/providers/([^/]+)/([^/]+)/([^/]+)'
        match = re.match(pattern, resource_id)
        
        if not match:
            return None
        
        subscription_id, resource_group, provider, resource_type, resource_name = match.groups()
        
        # Map Azure provider types to Terraform data source types
        provider_mapping = {
            'Microsoft.Resources': 'azurerm_resource_group',
            'Microsoft.Network': {
                'virtualNetworks': 'azurerm_virtual_network',
                'subnets': 'azurerm_subnet',
                'networkInterfaces': 'azurerm_network_interface',
                'publicIPAddresses': 'azurerm_public_ip',
                'networkSecurityGroups': 'azurerm_network_security_group',
            },
            'Microsoft.Storage': {
                'storageAccounts': 'azurerm_storage_account',
            },
            'Microsoft.Compute': {
                'virtualMachines': 'azurerm_virtual_machine',
                'virtualMachineScaleSets': 'azurerm_virtual_machine_scale_set',
            },
        }
        
        terraform_type = None
        if provider in provider_mapping:
            mapping = provider_mapping[provider]
            if isinstance(mapping, dict):
                terraform_type = mapping.get(resource_type)
            else:
                terraform_type = mapping
        
        return {
            'subscription_id': subscription_id,
            'resource_group': resource_group,
            'provider': provider,
            'resource_type': resource_type,
            'resource_name': resource_name,
            'terraform_type': terraform_type or f"azurerm_{resource_type.lower()}"
        }
    
    def _find_internal_resource(self, parsed: Dict[str, str]) -> Optional[Dict]:
        """Find if a resource exists in the current codebase"""
        terraform_type = parsed['terraform_type']
        resource_name = parsed['resource_name']
        
        # Try exact match first
        resource = self.parser.find_resource(terraform_type, resource_name)
        if resource:
            return resource
        
        # Try partial matches (resource name might be different)
        # Look for resources with same type and similar name
        resources = self.parser.get_resources()
        for res in resources:
            if res['type'] == terraform_type:
                # Check if names are similar (fuzzy matching)
                if resource_name.lower() in res['name'].lower() or res['name'].lower() in resource_name.lower():
                    return res
        
        return None
    
    def _create_data_source(self, parsed: Dict[str, str]) -> Dict:
        """Create a data source configuration for an external resource"""
        terraform_type = parsed['terraform_type']
        resource_name = parsed['resource_name']
        resource_group = parsed['resource_group']
        
        # Create a safe data source name
        data_source_name = self._sanitize_name(resource_name)
        
        # Ensure uniqueness
        counter = 1
        original_name = data_source_name
        while data_source_name in self.data_sources_to_create:
            data_source_name = f"{original_name}_{counter}"
            counter += 1
        
        # Build data source config
        config = {
            'name': data_source_name
        }
        
        # Most Azure data sources need name and resource_group_name
        if terraform_type == 'azurerm_resource_group':
            config['type'] = 'azurerm_resource_group'
            config['attributes'] = {'name': resource_group}
        else:
            config['type'] = terraform_type
            config['attributes'] = {
                'name': resource_name,
                'resource_group_name': resource_group
            }
        
        return config
    
    def _sanitize_name(self, name: str) -> str:
        """Sanitize a name for use as a Terraform identifier"""
        # Replace hyphens and spaces with underscores
        name = re.sub(r'[- ]', '_', name)
        # Remove special characters
        name = re.sub(r'[^a-zA-Z0-9_]', '', name)
        # Ensure it starts with a letter
        if name and name[0].isdigit():
            name = f"resource_{name}"
        return name.lower()
    
    def get_data_sources(self) -> Dict[str, Dict]:
        """Get all data sources that need to be created"""
        return self.data_sources_to_create
    
    def get_id_mappings(self) -> Dict[str, Dict]:
        """Get all ID mappings"""
        return self.id_mappings
    
    def get_replacement(self, resource_id: str) -> Optional[str]:
        """Get the replacement reference for a resource ID"""
        return self.resource_id_replacements.get(resource_id)
    
    def should_replace_id(self, value: str) -> bool:
        """Check if a value contains a resource ID that should be replaced"""
        if isinstance(value, str) and value.startswith('/subscriptions/'):
            return value in self.resource_id_replacements
        return False

