terraform {
  required_version = ">= 1.9"

  required_providers {
    azurerm      = { source = "hashicorp/azurerm" }
    digitalocean = { source = "digitalocean/digitalocean" }
    google       = { source = "hashicorp/google" }
    random       = { source = "hashicorp/random" }
    scaleway     = { source = "scaleway/scaleway" }
  }
}
