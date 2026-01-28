output "cluster_node" {
  value = {
    name        = var.name
    ip          = scaleway_instance_ip.node.address
    role        = var.node_role
    num_workers = var.num_workers
    backend     = var.backend
    target      = var.target
  }
  description = "Cluster node information for pcp_cluster_mgmt.py"
}
