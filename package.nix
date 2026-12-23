{
  lib,
  python3Packages,
  wrapGAppsHook4,
  gobject-introspection,
  gtk4,
  libadwaita,
  ludusavi,
}:

python3Packages.buildPythonApplication {
  pname = "ludusavi-gnome";
  version = "0.1.0";
  pyproject = true;

  # only what the app is made of, so editing the README doesn't rebuild it
  src = lib.fileset.toSource {
    root = ./.;
    fileset = lib.fileset.unions [ ./pyproject.toml ./ludusavi_gnome ./data ];
  };

  build-system = [ python3Packages.setuptools ];
  dependencies = with python3Packages; [ pygobject3 pyyaml ];

  nativeBuildInputs = [ wrapGAppsHook4 gobject-introspection ];
  buildInputs = [ gtk4 libadwaita ];

  # one wrapper: python's, with the GApps environment and ludusavi on PATH
  dontWrapGApps = true;
  preFixup = ''
    makeWrapperArgs+=("''${gappsWrapperArgs[@]}" --prefix PATH : ${lib.makeBinPath [ ludusavi ]})
  '';

  postInstall = ''
    install -Dm644 data/io.github.kalenig.GameSaves.desktop -t $out/share/applications
    install -Dm644 data/icons/io.github.kalenig.GameSaves.svg -t $out/share/icons/hicolor/scalable/apps
    install -Dm644 data/icons/io.github.kalenig.GameSaves-symbolic.svg -t $out/share/icons/hicolor/symbolic/apps
  '';

  meta = {
    description = "GNOME front end for Ludusavi, the PC game save backup tool";
    mainProgram = "ludusavi-gnome";
    license = lib.licenses.mit;
    platforms = lib.platforms.linux;
  };
}
