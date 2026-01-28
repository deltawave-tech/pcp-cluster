output "private_network_id" {
  value       = scaleway_vpc_private_network.cluster.id
  description = "ID of the private network"
}

output "security_group_id" {
  value       = scaleway_instance_security_group.cluster.id
  description = "ID of the security group"
}
