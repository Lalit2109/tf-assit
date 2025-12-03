"""Dependency Analyzer Module - Maps resource relationships and dependencies"""

from typing import Dict, List, Set, Any, Optional
import re


class DependencyAnalyzer:
    """Analyzes resource dependencies and relationships"""
    
    def __init__(self, parser):
        self.parser = parser
        self.dependencies = {}  # Map of resource_name -> set of dependencies
        self.dependency_graph = {}  # Full dependency graph
        self.resource_references = {}  # Map of resource_name -> list of references found
    
    def analyze(self):
        """Analyze all resource dependencies"""
        resources = self.parser.get_resources()
        
        for resource in resources:
            resource_name = resource['full_name']
            self.dependencies[resource_name] = set()
            self.resource_references[resource_name] = []
            self._analyze_resource(resource)
    
    def _analyze_resource(self, resource: Dict[str, Any]):
        """Analyze dependencies for a single resource"""
        resource_name = resource['full_name']
        config = resource['config']
        
        self._traverse_for_dependencies(config, resource_name)
    
    def _traverse_for_dependencies(self, config: Any, resource_name: str):
        """Recursively traverse config to find resource references"""
        if isinstance(config, dict):
            for key, value in config.items():
                self._traverse_for_dependencies(value, resource_name)
        
        elif isinstance(config, list):
            for item in config:
                self._traverse_for_dependencies(item, resource_name)
        
        elif isinstance(config, str):
            # Look for resource references
            refs = self._extract_references(config)
            for ref in refs:
                self.resource_references[resource_name].append(ref)
                # Add to dependencies if it's a resource in our codebase
                if self._is_internal_resource(ref):
                    self.dependencies[resource_name].add(ref)
    
    def _extract_references(self, value: str) -> List[str]:
        """Extract resource/data references from a string value"""
        references = []
        
        # Pattern for resource references: resource.TYPE.NAME.ATTR
        resource_pattern = r'resource\.([a-z0-9_]+)\.([a-z0-9_]+)'
        matches = re.findall(resource_pattern, value)
        for resource_type, resource_name in matches:
            full_name = f"resource.{resource_type}.{resource_name}"
            references.append(full_name)
        
        # Pattern for data references: data.TYPE.NAME.ATTR
        data_pattern = r'data\.([a-z0-9_]+)\.([a-z0-9_]+)'
        matches = re.findall(data_pattern, value)
        for data_type, data_name in matches:
            full_name = f"data.{data_type}.{data_name}"
            references.append(full_name)
        
        # Check for Azure resource IDs
        if value.startswith('/subscriptions/'):
            references.append(f"external_id:{value}")
        
        return references
    
    def _is_internal_resource(self, ref: str) -> bool:
        """Check if a reference points to an internal resource"""
        if ref.startswith('external_id:'):
            return False
        
        # Extract resource type and name
        if ref.startswith('resource.'):
            parts = ref.split('.')
            if len(parts) >= 3:
                resource_type = parts[1]
                resource_name = parts[2]
                # Check if this resource exists in our parser
                found = self.parser.find_resource(resource_type, resource_name)
                return found is not None
        
        elif ref.startswith('data.'):
            parts = ref.split('.')
            if len(parts) >= 3:
                data_type = parts[1]
                data_name = parts[2]
                # Check if this data source exists
                for data_source in self.parser.get_data_sources():
                    if data_source['type'] == data_type and data_source['name'] == data_name:
                        return True
        
        return False
    
    def get_dependencies(self, resource_name: str) -> Set[str]:
        """Get dependencies for a specific resource"""
        return self.dependencies.get(resource_name, set())
    
    def get_all_dependencies(self) -> Dict[str, Set[str]]:
        """Get all resource dependencies"""
        return self.dependencies
    
    def get_resource_references(self, resource_name: str) -> List[str]:
        """Get all references found in a resource"""
        return self.resource_references.get(resource_name, [])
    
    def find_external_resource_ids(self) -> List[str]:
        """Find all external resource IDs (not in current codebase)"""
        external_ids = []
        
        for resource_name, refs in self.resource_references.items():
            for ref in refs:
                if ref.startswith('external_id:'):
                    resource_id = ref.replace('external_id:', '')
                    external_ids.append(resource_id)
        
        return list(set(external_ids))  # Remove duplicates
    
    def get_dependency_order(self) -> List[str]:
        """Get resources in dependency order (topological sort)"""
        # Simple topological sort
        visited = set()
        result = []
        
        def visit(resource_name: str):
            if resource_name in visited:
                return
            visited.add(resource_name)
            
            # Visit dependencies first
            for dep in self.dependencies.get(resource_name, set()):
                visit(dep)
            
            result.append(resource_name)
        
        # Visit all resources
        for resource_name in self.dependencies.keys():
            visit(resource_name)
        
        return result

