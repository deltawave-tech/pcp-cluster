variable "name" {
  type        = string
  description = "Name of the virtual machine"
}

variable "vm_size" {
  type        = string
  description = "Azure VM size (e.g., Standard_B1s, Standard_D2s_v3)"
}

variable "location" {
  type        = string
  description = "Azure location/region"
}

variable "resource_group_name" {
  type        = string
  description = "Name of the resource group"
}

variable "subnet_id" {
  type        = string
  description = "ID of the subnet to attach to"
}

variable "disk_size_gb" {
  type        = number
  description = "OS disk size in GB"
  default     = 100
}

variable "ssh_keys" {
  type        = list(string)
  description = "SSH public keys (newline-separated)"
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
