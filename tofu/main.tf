# ============================================================================
# Random subnet generation for DigitalOcean
# ============================================================================

resource "random_integer" "digitalocean_subnet" {
  count = length(var.digitalocean_nodes) > 0 && var.digitalocean_vpc_subnet == null ? 1 : 0
  min   = 0
  max   = 255
}

# ============================================================================
# Local normalization and role assignment
# ============================================================================

locals {
  # Generate or use provided DigitalOcean VPC subnet
  digitalocean_vpc_subnet = var.digitalocean_vpc_subnet != null ? var.digitalocean_vpc_subnet : (
    length(var.digitalocean_nodes) > 0 ? "192.168.${random_integer.digitalocean_subnet[0].result}.0/24" : null
  )
  # Normalize nodes to a uniform structure
  normalized_azure_nodes = [
    for idx, node in var.azure_nodes : {
      provider    = "azure"
      location    = node.location
      vm_size     = node.vm_size
      num_workers = node.num_workers
      backend     = node.backend
      target      = node.target
      name        = "pcp-${var.run_id}-azure-${idx}"
      global_idx  = length(var.gcp_nodes) + idx
    }
  ]

  normalized_digitalocean_nodes = [
    for idx, node in var.digitalocean_nodes : {
      provider     = "digitalocean"
      region       = node.region
      droplet_size = node.droplet_size
      num_workers  = node.num_workers
      backend      = node.backend
      target       = node.target
      name         = "pcp-${var.run_id}-do-${idx}"
      global_idx   = length(var.gcp_nodes) + length(var.azure_nodes) + length(var.scaleway_nodes) + idx
    }
  ]

  normalized_gcp_nodes = [
    for idx, node in var.gcp_nodes : {
      provider     = "gcp"
      region       = node.region
      zone         = node.zone
      machine_type = node.machine_type
      num_workers  = node.num_workers
      backend      = node.backend
      target       = node.target
      name         = "pcp-${var.run_id}-gcp-${idx}"
      global_idx   = idx
    }
  ]

  normalized_scaleway_nodes = [
    for idx, node in var.scaleway_nodes : {
      provider      = "scaleway"
      zone          = node.zone
      instance_type = node.instance_type
      num_workers   = node.num_workers
      backend       = node.backend
      target        = node.target
      name          = "pcp-${var.run_id}-scw-${idx}"
      global_idx    = length(var.gcp_nodes) + length(var.azure_nodes) + idx
    }
  ]

  # Merge all nodes (Azure, DigitalOcean, GCP, Scaleway, for deterministic ordering)
  all_nodes = concat(
    local.normalized_azure_nodes,
    local.normalized_gcp_nodes,
    local.normalized_scaleway_nodes,
    local.normalized_digitalocean_nodes
    )

  # Assign roles: first node overall is shepherd
  nodes_with_roles = [
    for idx, node in local.all_nodes : merge(node, {
      role = idx == 0 ? "shepherd" : "worker"
    })
  ]

  # Split back into GCP and Azure for provisioning
  azure_nodes_with_roles = [
    for node in local.nodes_with_roles : node
    if node.provider == "azure"
  ]

  gcp_nodes_with_roles = [
    for node in local.nodes_with_roles : node
    if node.provider == "gcp"
  ]

  scaleway_nodes_with_roles = [
    for node in local.nodes_with_roles : node
    if node.provider == "scaleway"
  ]

  digitalocean_nodes_with_roles = [
    for node in local.nodes_with_roles : node
    if node.provider == "digitalocean"
  ]

  # Azure: Get unique locations for network provisioning
  azure_locations = distinct([for node in var.azure_nodes : node.location])

  # gcp: Get unique regions for network provisioning
  gcp_regions = distinct([for node in var.gcp_nodes : node.region])

  # Digital Ocean: Get unique regions for network provisioning
  digitalocean_regions = distinct([for node in var.digitalocean_nodes : node.region])

  # Scaleway: Get unique zones for network provisioning
  scaleway_zones = distinct([for node in var.scaleway_nodes : node.zone])
}

# ----- #
# Azure #
# ----- #

module "azure_network" {
  source = "../modules/azure-network"

  for_each = toset(length(var.azure_nodes) > 0 ? local.azure_locations : [])

  resource_group_name = "pcp-${var.run_id}-${each.value}"
  location            = each.value
}

module "azure_nodes" {
  source = "../modules/azure-node"

  for_each = {
    for node in local.azure_nodes_with_roles :
    node.name => node
  }

  name                = each.value.name
  vm_size             = each.value.vm_size
  location            = each.value.location
  resource_group_name = module.azure_network[each.value.location].resource_group_name
  subnet_id           = module.azure_network[each.value.location].subnet_id
  node_role           = each.value.role
  num_workers         = each.value.num_workers
  backend             = each.value.backend
  target              = each.value.target
  ssh_keys            = var.ssh_keys

  cloud_init = templatefile("${path.module}/cloud-init.yaml", {
    pcp_git_ref          = var.pcp_git_ref
    ssh_keys             = jsonencode(var.ssh_keys)
    provider             = "azure"
    backend              = each.value.backend
    git_repo_owner       = var.git_repo_owner
    git_repo_name        = var.git_repo_name
    nix_binary_cache_url = var.nix_binary_cache_url
    nix_binary_cache_key = var.nix_binary_cache_key
    cachix_cache_name    = var.cachix_cache_name
  })

  # Ensure network is created first
  depends_on = [module.azure_network]
}


# ------------ #
# DigitalOcean #
# ------------ #

module "digitalocean_network" {
  source = "../modules/digitalocean-network"

  for_each = toset(length(var.digitalocean_nodes) > 0 ? local.digitalocean_regions : [])

  network_name = "pcp-${var.run_id}"
  region       = each.value
  ip_range     = local.digitalocean_vpc_subnet
}

module "digitalocean_nodes" {
  source = "../modules/digitalocean-node"

  for_each = {
    for node in local.digitalocean_nodes_with_roles :
    node.name => node
  }

  name         = each.value.name
  droplet_size = each.value.droplet_size
  region       = each.value.region
  vpc_id       = module.digitalocean_network[each.value.region].vpc_id
  node_role    = each.value.role
  num_workers  = each.value.num_workers
  backend      = each.value.backend
  target       = each.value.target

  cloud_init = templatefile("${path.module}/cloud-init.yaml", {
    pcp_git_ref          = var.pcp_git_ref
    ssh_keys             = jsonencode(var.ssh_keys)
    provider             = "digitalocean"
    backend              = each.value.backend
    git_repo_owner       = var.git_repo_owner
    git_repo_name        = var.git_repo_name
    nix_binary_cache_url = var.nix_binary_cache_url
    nix_binary_cache_key = var.nix_binary_cache_key
    cachix_cache_name    = var.cachix_cache_name
  })

  # Ensure network is created first
  depends_on = [module.digitalocean_network]
}

# --- #
# GCP #
# --- #

module "gcp_network" {
  source = "../modules/gcp-network"

  for_each = toset(length(var.gcp_nodes) > 0 ? local.gcp_regions : [])

  network_name = "pcp-${var.run_id}"
  region       = each.value
}

module "gcp_nodes" {
  source = "../modules/gcp-node"

  for_each = {
    for node in local.gcp_nodes_with_roles :
    node.name => node
  }

  name         = each.value.name
  machine_type = each.value.machine_type
  zone         = each.value.zone
  subnetwork   = module.gcp_network[each.value.region].subnetwork_self_link
  node_role    = each.value.role
  num_workers  = each.value.num_workers
  backend      = each.value.backend
  target       = each.value.target

  cloud_init = templatefile("${path.module}/cloud-init.yaml", {
    pcp_git_ref          = var.pcp_git_ref
    ssh_keys             = jsonencode(var.ssh_keys)
    provider             = "gcp"
    backend              = each.value.backend
    git_repo_owner       = var.git_repo_owner
    git_repo_name        = var.git_repo_name
    nix_binary_cache_url = var.nix_binary_cache_url
    nix_binary_cache_key = var.nix_binary_cache_key
    cachix_cache_name    = var.cachix_cache_name
  })

  # Ensure network is created first
  depends_on = [module.gcp_network]
}

# -------- #
# Scaleway #
# -------- #

module "scaleway_network" {
  source = "../modules/scaleway-network"

  for_each = toset(length(var.scaleway_nodes) > 0 ? local.scaleway_zones : [])

  network_name = "pcp-${var.run_id}"
  zone         = each.value
}

module "scaleway_nodes" {
  source = "../modules/scaleway-node"

  for_each = {
    for node in local.scaleway_nodes_with_roles :
    node.name => node
  }

  name               = each.value.name
  instance_type      = each.value.instance_type
  zone               = each.value.zone
  private_network_id = module.scaleway_network[each.value.zone].private_network_id
  security_group_id  = module.scaleway_network[each.value.zone].security_group_id
  node_role          = each.value.role
  num_workers        = each.value.num_workers
  backend            = each.value.backend
  target             = each.value.target

  cloud_init = templatefile("${path.module}/cloud-init.yaml", {
    pcp_git_ref          = var.pcp_git_ref
    ssh_keys             = jsonencode(var.ssh_keys)
    provider             = "scaleway"
    backend              = each.value.backend
    git_repo_owner       = var.git_repo_owner
    git_repo_name        = var.git_repo_name
    nix_binary_cache_url = var.nix_binary_cache_url
    nix_binary_cache_key = var.nix_binary_cache_key
    cachix_cache_name    = var.cachix_cache_name
  })

  # Ensure network is created first
  depends_on = [module.scaleway_network]
}
