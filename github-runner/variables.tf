variable "gcp_project_id" {
  description = "GCP Project ID"
  type        = string
}

variable "gcp_region" {
  description = "GCP region for the runner"
  type        = string
  default     = "europe-west4"
}

variable "gcp_zone" {
  description = "GCP zone for the runner"
  type        = string
  default     = "europe-west4-a"
}

variable "machine_type" {
  description = "GCP machine type for the runner"
  type        = string
  default     = "e2-small"
}

variable "runner_name" {
  description = "Name for the GitHub runner instance"
  type        = string
  default     = "gh-runner"
}

variable "ssh_keys" {
  description = "List of SSH public keys to inject into the runner"
  type        = list(string)
  default     = []
}
