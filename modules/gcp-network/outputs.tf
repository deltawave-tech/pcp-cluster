output "network_name" {
  value       = google_compute_network.cluster.name
  description = "Name of the created VPC network"
}

output "subnetwork_name" {
  value       = google_compute_subnetwork.cluster.name
  description = "Name of the created subnet"
}

output "subnetwork_self_link" {
  value       = google_compute_subnetwork.cluster.self_link
  description = "Self link of the created subnet"
}
