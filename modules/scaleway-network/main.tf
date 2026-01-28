resource "scaleway_vpc_private_network" "cluster" {
  name = var.network_name
  zone = var.zone
}

resource "scaleway_vpc_public_gateway_ip" "cluster" {
  zone = var.zone
}

resource "scaleway_vpc_public_gateway" "cluster" {
  name  = "${var.network_name}-gw"
  type  = "VPC-GW-S"
  zone  = var.zone
  ip_id = scaleway_vpc_public_gateway_ip.cluster.id
}

resource "scaleway_vpc_gateway_network" "cluster" {
  gateway_id         = scaleway_vpc_public_gateway.cluster.id
  private_network_id = scaleway_vpc_private_network.cluster.id
  enable_masquerade  = true
  zone               = var.zone
}

resource "scaleway_instance_security_group" "cluster" {
  name = "${var.network_name}-sg"
  zone = var.zone

  inbound_default_policy  = "drop"
  outbound_default_policy = "accept"

  inbound_rule {
    action = "accept"
    port   = 22
  }

  inbound_rule {
    action = "accept"
    port   = 8080
  }
}
