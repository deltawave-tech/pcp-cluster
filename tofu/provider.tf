provider "google" {
  project = var.gcp_project_id
}

provider "azurerm" {
  features {}
  subscription_id = var.azure_subscription_id
}

provider "scaleway" {
  # Uses SCW_ACCESS_KEY and SCW_SECRET_KEY from environment
}

provider "digitalocean" {
  # Uses DIGITALOCEAN_TOKEN from environment. We use the `api-amd` endpoint as we are mainly
  # interested in the AMD Developer Cloud resources.
  api_endpoint = "https://api-amd.digitalocean.com"
}
