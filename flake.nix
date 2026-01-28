{
  description = "Training infrastructure for PCP tests";

  inputs = {
    nixpkgs.url = "github:nixos/nixpkgs/nixos-25.11";
    flake-utils.url = "github:numtide/flake-utils";
  };

  outputs = { self, nixpkgs, flake-utils }@inputs:
    flake-utils.lib.eachDefaultSystem (system:
      let
        pkgs = import nixpkgs {
          inherit system;
          config.allowUnfree = true;
        };
      in {
        # The development environment is our primary interest here
        devShells.default = pkgs.mkShell {
          nativeBuildInputs = with pkgs; [
            cachix
            # claude-code is taken from the overlay defined above
            claude-code

            (opentofu.withPlugins (plugins: [
              plugins.digitalocean_digitalocean
              plugins.hashicorp_azurerm
              plugins.hashicorp_google
              plugins.hashicorp_random
              plugins.scaleway_scaleway
            ]))
            tofu-ls

            azure-cli
            doctl
            google-cloud-sdk
            scaleway-cli
          ];
        };
      });
}

