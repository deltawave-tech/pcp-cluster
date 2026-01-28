output "cluster_node" {
  value = {
    name        = var.name
    ip          = azurerm_public_ip.node.ip_address
    role        = var.node_role
    num_workers = var.num_workers
    backend     = var.backend
    target      = var.target
  }
  description = "Cluster node information for pcp_cluster_mgmt.py"
}
