output "vpc_id" {
  value       = digitalocean_vpc.cluster.id
  description = "ID of the VPC"
}

output "firewall_id" {
  value       = digitalocean_firewall.cluster.id
  description = "ID of the firewall"
}
