variable "name" {
  type        = string
  description = "Name of the instance"
}

variable "instance_type" {
  type        = string
  description = "Scaleway instance type (e.g., DEV1-S, GP1-XS)"
}

variable "zone" {
  type        = string
  description = "Scaleway zone"
}

variable "private_network_id" {
  type        = string
  description = "ID of the private network"
}

variable "security_group_id" {
  type        = string
  description = "ID of the security group"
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
