variable "network_name" {
  type        = string
  description = "Name of the VPC network"
}

variable "region" {
  type        = string
  description = "Digital Ocean region (e.g., nyc3, sfo3, fra1)"
}

variable "ip_range" {
  type        = string
  description = "IP range for the VPC (e.g., '192.168.1.0/24')"
}
