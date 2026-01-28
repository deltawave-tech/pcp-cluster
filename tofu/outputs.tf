# Merge all cloud provider nodes into a single sorted list
# Maintain deterministic ordering: GCP, Azure, Scaleway, Digital Ocean
output "cluster_nodes" {
  value = concat(
    [for m in module.gcp_nodes : m.cluster_node],
    [for m in module.azure_nodes : m.cluster_node],
    [for m in module.scaleway_nodes : m.cluster_node],
    [for m in module.digitalocean_nodes : m.cluster_node]
  )
  description = "Complete list of all cluster nodes for pcp_cluster_mgmt.py"
}
