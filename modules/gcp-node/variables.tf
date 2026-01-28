variable "name" {
  type = string
}

variable "machine_type" {
  type = string
}

variable "zone" {
  type = string
}

variable "subnetwork" {
  type        = string
  description = "Subnetwork to attach the instance to"
}

variable "disk_size_gb" {
  type    = number
  default = 100
}

variable "cloud_init" {
  type = string
  description = "cloud-init user-data"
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
  description = "The backend to use for training (cpu, cuda, amd, ...)"
}

variable "target" {
  type        = string
  description = "Optional target architecture for compilation"
  default     = null
}
