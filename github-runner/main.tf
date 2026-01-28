module "gcp_network" {
  source = "../modules/gcp-network"

  network_name = "${var.runner_name}-network"
  region       = var.gcp_region
}

module "gcp_node" {
  source = "../modules/gcp-node"

  name         = var.runner_name
  machine_type = var.machine_type
  zone         = var.gcp_zone
  subnetwork   = module.gcp_network.subnetwork_self_link

  # The following are not needed in the module itself
  node_role   = "github-runner"
  num_workers = 0
  backend     = "not-applicable"
  target      = "not-applicable"

  cloud_init = <<EOT
#cloud-config

package_update: true
packages:
  - less
  - tmux

users:
  - default
  - name: training
    groups: sudo
    shell: /bin/bash
    sudo: "ALL=(ALL) NOPASSWD:ALL"
    ssh_authorized_keys: ${jsonencode(var.ssh_keys)}

runcmd:
  # On DigitalOcean the machine-id is reset. (See
  # https://serverfault.com/questions/1058259/journalctl-stops-working-randomly-after-boot-on-digitalocean-droplet). We
  # have to restart journald to get proper logging.
  - "systemctl restart systemd-journald.service"

  # Create a small swapdisk
  - "dd if=/dev/zero of=/swapdisk bs=1M count=1024"
  - "chmod 600 /swapdisk"
  - "mkswap /swapdisk"
  - "swapon /swapdisk"

  - sudo -u training curl -o /home/training/actions-runner-linux.tgz -L https://github.com/actions/runner/releases/download/v2.331.0/actions-runner-linux-x64-2.331.0.tar.gz
  - sudo -u training mkdir /home/training/actions-runner
  - sudo -u training tar -C /home/training/actions-runner -xvzf /home/training/actions-runner-linux.tgz
EOT
}
