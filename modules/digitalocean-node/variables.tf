variable "name" {
  type        = string
  description = "Name of the droplet"
}

variable "droplet_size" {
  type        = string
  description = "Digital Ocean droplet size (e.g., s-1vcpu-1gb, s-2vcpu-2gb)"
}

variable "region" {
  type        = string
  description = "Digital Ocean region"
}

variable "vpc_id" {
  type        = string
  description = "ID of the VPC"
}

variable "cloud_init" {
  type        = string
  description = "cloud-init user-data configuration"
}

variable "node_role" {
  type        = string
  description = "Logical role of this node (e.g. shepherd, worker)"
}

variable "num_workers" {
  type        = number
  description = "Number of worker processes this node can run"
}

variable "backend" {
  type        = string
  description = "The backend to use for training (cpu, cuda, amd, etc.)"
}

variable "target" {
  type        = string
  description = "Optional target architecture for compilation"
  default     = null
}
