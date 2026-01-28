# =============================================================================
# Cloud Provider Variables
# =============================================================================

variable "azure_subscription_id" {
  description = "Azure Subscription ID"
  type        = string
}

variable "gcp_project_id" {
  description = "GCP Project ID"
  type        = string
}

# =============================================================================
# Nix Binary Cache Variables
# =============================================================================

variable "git_repo_owner" {
  description = "GitHub organization or user that owns the pcp repository"
  type        = string
}

variable "git_repo_name" {
  description = "Name of the pcp GitHub repository"
  type        = string
}

variable "nix_binary_cache_url" {
  description = "URL of the Nix binary cache (e.g., https://my-cache.cachix.org)"
  type        = string
}

variable "nix_binary_cache_key" {
  description = "Public key for the Nix binary cache (e.g., my-cache.cachix.org-1:...)"
  type        = string
}

variable "cachix_cache_name" {
  description = "Name of the Cachix cache to use (e.g., my-cache)"
  type        = string
}

# =============================================================================
# Cluster Configuration Variables
# =============================================================================

variable "pcp_git_ref" {
  description = "The branch/ref to use when installing pcp."
  type        = string
  default     = "main"
}

variable "run_id" {
  description = "Unique identifier for this run"
  type        = string
}

variable "ssh_keys" {
  description = "List of SSH public keys to inject into nodes"
  type        = list(string)
  default     = [] # Users must provide their own keys via tfvars or CLI
}

# =============================================================================
# Node Configuration Variables
# =============================================================================

variable "azure_nodes" {
  description = "List of Azure nodes to instantiate"
  type = list(object({
    location    = string
    vm_size     = string
    num_workers = number
    backend     = string
    target      = optional(string)
  }))
  default = []
}

variable "digitalocean_nodes" {
  description = "List of Digital Ocean nodes to instantiate"
  type = list(object({
    region       = string
    droplet_size = string
    num_workers  = number
    backend      = string
    target       = optional(string)
  }))
  default = []
}

variable "gcp_nodes" {
  description = "List of GCP nodes to instantiate"
  type = list(object({
    region       = string
    zone         = string
    machine_type = string
    num_workers  = number
    backend      = string
    target       = optional(string)
  }))
  default = []
}

variable "scaleway_nodes" {
  description = "List of Scaleway nodes to instantiate"
  type = list(object({
    zone          = string
    instance_type = string
    num_workers   = number
    backend       = string
    target        = optional(string)
  }))
  default = []
}

variable "digitalocean_vpc_subnet" {
  description = "VPC subnet for DigitalOcean (e.g., '192.168.1.0/24'). If not provided, a random subnet in 192.168.x.0/24 range will be generated."
  type        = string
  default     = null
}
