output "resource_group_name" {
  value       = azurerm_resource_group.cluster.name
  description = "Name of the created resource group"
}

output "subnet_id" {
  value       = azurerm_subnet.cluster.id
  description = "ID of the created subnet"
}
