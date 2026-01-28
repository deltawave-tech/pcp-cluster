data "scaleway_instance_image" "ubuntu" {
  architecture = "x86_64"
  name         = "Ubuntu 24.04 Noble Numbat"
  zone         = var.zone
}

resource "scaleway_instance_ip" "node" {
  zone = var.zone
}

resource "scaleway_instance_server" "node" {
  name  = var.name
  type  = var.instance_type
  image = data.scaleway_instance_image.ubuntu.id
  zone  = var.zone

  ip_id = scaleway_instance_ip.node.id

  root_volume {
    size_in_gb = 100
  }

  private_network {
    pn_id = var.private_network_id
  }

  security_group_id = var.security_group_id

  user_data = {
    cloud-init = var.cloud_init
  }

  tags = ["pcp-node"]
}
