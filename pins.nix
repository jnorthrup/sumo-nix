# Upstream SUMO is a dependency, not a source subtree of sumonix.
let
  ref = "25bb366fdffd8769e741d2e22f215c2785bddce1";
  upstream = "https://github.com/ontologyportal/sumo";
  raw = "https://raw.githubusercontent.com/ontologyportal/sumo/${ref}";
  source = builtins.fetchTarball {
    url = "https://codeload.github.com/ontologyportal/sumo/tar.gz/${ref}";
    sha256 = "sha256-75XuqoeFb2pPixZ9HUeTeGtZlf/x82NcvCNzEcGCCi8=";
  };
  manifest = path: map (line: builtins.match "([0-9a-f]+) +([^ ]+)" line)
    (builtins.filter (line: builtins.isString line && line != "" && builtins.substring 0 1 line != "#")
      (builtins.split "\n" (builtins.readFile path)));
  kb = manifest ./sumo.full/PINS;
  testEntries = manifest ./sumo.tests/PINS;
  nameOf = entry: builtins.elemAt entry 1;
  files = prefix: entries: builtins.listToAttrs (map (entry: {
    name = nameOf entry;
    value = "${source}/${prefix}${nameOf entry}";
  }) entries);
  corpus = files "" kb;
  corpusPaths = map (entry: corpus.${nameOf entry}) kb;
  # Fetch just the core files for CLI paths that don't need the whole corpus.
  core = name: builtins.fetchurl {
    url = "${raw}/${name}";
    sha256 = builtins.head (builtins.head (builtins.filter (entry: nameOf entry == name) kb));
  };
in {
  inherit ref upstream source corpus corpusPaths;
  merge = core "Merge.kif";
  midLevel = core "Mid-level-ontology.kif";
  mergeUrl = "${upstream}/blob/${ref}/Merge.kif";
  corpusNames = map nameOf kb;
  corpusPathsText = builtins.concatStringsSep "\n" corpusPaths;
  tests = files "tests/" testEntries;
  testNames = map nameOf testEntries;
}
