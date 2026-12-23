{
  description = "Game Saves: a GNOME front end for Ludusavi";

  inputs.nixpkgs.url = "github:NixOS/nixpkgs/nixos-26.11";

  outputs = { self, nixpkgs }:
    let
      systems = [ "x86_64-linux" "aarch64-linux" ];
      forAll = f: nixpkgs.lib.genAttrs systems (system: f nixpkgs.legacyPackages.${system});
    in
    {
      packages = forAll (pkgs: rec {
        ludusavi-gnome = pkgs.callPackage ./package.nix { };
        default = ludusavi-gnome;
      });

      overlays.default = final: _prev: {
        ludusavi-gnome = final.callPackage ./package.nix { };
      };

      # syntax errors, undefined names, unused imports
      checks = forAll (pkgs: {
        pyflakes = pkgs.runCommand "ludusavi-gnome-pyflakes" { nativeBuildInputs = [ pkgs.python3Packages.pyflakes ]; } ''
          pyflakes ${./ludusavi_gnome}
          touch $out
        '';
      });

      devShells = forAll (pkgs: {
        default = pkgs.mkShell {
          inputsFrom = [ self.packages.${pkgs.stdenv.hostPlatform.system}.default ];
          packages = [ pkgs.ludusavi ];
        };
      });
    };
}
