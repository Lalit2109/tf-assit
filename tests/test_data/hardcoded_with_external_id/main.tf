# Example with external resource ID reference

resource "azurerm_virtual_network" "example" {
  name                = "my-vnet"
  address_space       = ["10.0.0.0/16"]
  location            = "West US 2"
  resource_group_name = "existing-rg"
}

resource "azurerm_subnet" "example" {
  name                 = "my-subnet"
  resource_group_name  = "existing-rg"
  virtual_network_name = azurerm_virtual_network.example.name
  address_prefixes     = ["10.0.1.0/24"]
}

# This references an external resource by ID
resource "azurerm_network_security_group" "example" {
  name                = "my-nsg"
  location            = "West US 2"
  resource_group_name = "existing-rg"
}

resource "azurerm_subnet_network_security_group_association" "example" {
  subnet_id                 = azurerm_subnet.example.id
  network_security_group_id = "/subscriptions/12345678-1234-1234-1234-123456789012/resourceGroups/existing-rg/providers/Microsoft.Network/networkSecurityGroups/external-nsg"
}

