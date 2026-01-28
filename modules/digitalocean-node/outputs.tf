output "cluster_node" {
  value = {
    name        = var.name
    ip          = digitalocean_droplet.node.ipv4_address
    role        = var.node_role
    num_workers = var.num_workers
    backend     = var.backend
    target      = var.target
  }
  description = "Cluster node information for pcp_cluster_mgmt.py"
}
