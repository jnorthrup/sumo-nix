# A clean checkout must resolve real upstream bytes, not a local corpus copy.
let
  pins = import ../pins.nix;
  hash = builtins.hashFile "sha256";
  entries = builtins.attrNames pins.tests;
in
assert !(builtins.pathExists ../sumo.full/Merge.kif);
assert !(builtins.pathExists ../sumo.tests/SP01.kif.tq);
assert builtins.length entries == 96;
assert hash pins.merge == "bda2f68ce375f64134c5c58656f94a50f920444b3b17b0329ee00fd0437b3cc2";
assert hash pins.tests."SP01.kif.tq" == "10a7bf2cf397aa6956bd2b121103cbe90bb24707c6f9e6a045bee257959f89c4";
"official SUMO dependency verified"
