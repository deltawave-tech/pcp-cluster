output "cluster_node" {
  value = {
    name        = var.name
    ip          = google_compute_instance.node.network_interface[0].access_config[0].nat_ip
    role        = var.node_role
    num_workers = var.num_workers
    backend     = var.backend
    target      = var.target
  }
}
