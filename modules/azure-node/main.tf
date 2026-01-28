resource "azurerm_public_ip" "node" {
  name                = "${var.name}-pip"
  location            = var.location
  resource_group_name = var.resource_group_name
  allocation_method   = "Static"
  sku                 = "Standard"
}

resource "azurerm_network_interface" "node" {
  name                = "${var.name}-nic"
  location            = var.location
  resource_group_name = var.resource_group_name

  ip_configuration {
    name                          = "internal"
    subnet_id                     = var.subnet_id
    private_ip_address_allocation = "Dynamic"
    public_ip_address_id          = azurerm_public_ip.node.id
  }
}

resource "azurerm_linux_virtual_machine" "node" {
  name                = var.name
  location            = var.location
  resource_group_name = var.resource_group_name
  size                = var.vm_size
  admin_username      = "training"

  priority        = "Regular"
  max_bid_price   = -1 # Pay up to regular price

  network_interface_ids = [
    azurerm_network_interface.node.id,
  ]

  # Extract first SSH key for required admin_ssh_key block
  # All keys will be injected via cloud-init
  admin_ssh_key {
    username   = "training"
    public_key = var.ssh_keys[0]
  }

  os_disk {
    caching              = "ReadWrite"
    storage_account_type = "Standard_LRS"
    disk_size_gb         = var.disk_size_gb
  }

  source_image_reference {
    publisher = data.azurerm_platform_image.ubuntu.publisher
    offer     = data.azurerm_platform_image.ubuntu.offer
    sku       = data.azurerm_platform_image.ubuntu.sku
    version   = data.azurerm_platform_image.ubuntu.version
  }

  custom_data = base64encode(var.cloud_init)
}

# Run `az vm image list -p Canonical --all -o table > azure-vm-images` to get a list of VM
# images.
data "azurerm_platform_image" "ubuntu" {
  location  = var.location
  publisher = "Canonical"
  offer     = "ubuntu-24_04-lts-daily"
  sku       = "minimal"
}
