data "digitalocean_image" "ubuntu" {
  slug = "ubuntu-24-04-x64"
}

resource "digitalocean_droplet" "node" {
  name   = var.name
  size   = var.droplet_size
  image  = data.digitalocean_image.ubuntu.id
  region = var.region

  vpc_uuid = var.vpc_id

  tags = ["pcp-node"]

  user_data = var.cloud_init

  # 100GB disk
  resize_disk = true
}

# Attach additional volume if droplet doesn't come with 100GB
resource "digitalocean_volume" "node" {
  count                   = var.droplet_size == "s-1vcpu-1gb" || var.droplet_size == "s-1vcpu-2gb" ? 1 : 0
  region                  = var.region
  name                    = "${var.name}-data"
  size                    = 100
  initial_filesystem_type = "ext4"
  description             = "Data volume for ${var.name}"
}

resource "digitalocean_volume_attachment" "node" {
  count      = var.droplet_size == "s-1vcpu-1gb" || var.droplet_size == "s-1vcpu-2gb" ? 1 : 0
  droplet_id = digitalocean_droplet.node.id
  volume_id  = digitalocean_volume.node[0].id
}
