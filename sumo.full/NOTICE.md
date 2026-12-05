# SUMO third-party attribution and terms

**SUMO** is the Suggested Upper Merged Ontology. See the [Ontology Portal](https://www.ontologyportal.org/) and [the official SUMO repository](https://github.com/ontologyportal/sumo). SUMO is the upstream ontology, not the sumonix reasoner.

- **Upper ontology (`Merge.kif`):** the Institute of Electrical and Electronics Engineers, Inc. (IEEE), © 2004, is the source and copyright owner. Its [file header at the pinned revision](https://github.com/ontologyportal/sumo/blob/25bb366fdffd8769e741d2e22f215c2785bddce1/Merge.kif) gives the terms, including acknowledgment of IEEE as source and copyright owner in every use.
- **MILO (`Mid-level-ontology.kif`):** copyright Teknowledge © 2003 and Articulate Software © 2004 onward. Its [file header](https://github.com/ontologyportal/sumo/blob/25bb366fdffd8769e741d2e22f215c2785bddce1/Mid-level-ontology.kif) states GNU GPL terms and requests credit to both.
- **Other upstream files:** retain their file-specific notices. The [verbatim upstream README](UPSTREAM-README.txt) states the GNU General Public License notice, credits Articulate Software © 2004 onward and Infosys (2017–2020), and calls for credit in writings, briefings, publications, presentations, and other representations of software that incorporates, builds on, or uses the material. Do not assume that every file has the same terms or infer a GPL version from the generic notice. The project's [LGPL-2.1 COPYING](../COPYING) is not the license for these upstream files.

**Citation:** Ian Niles and Adam Pease. 2001. “Towards a Standard Upper Ontology.” Proceedings of the 2nd International Conference on Formal Ontology in Information Systems (FOIS-2001), Ogunquit, Maine. See [Ontology Portal](https://www.ontologyportal.org/).

## Provenance and reproducible retrieval

`sumo.full/` and `sumo.tests/` hold only project-side manifests and notices, not the ontology or test payloads. [pins.nix](../pins.nix) fetches from the official `ontologyportal/sumo` repository. The normal CLI loads the two core files directly with SHA-256 checks; bulk workflows use the hash-pinned official source archive. Both pin [revision `25bb366fdffd8769e741d2e22f215c2785bddce1`](https://github.com/ontologyportal/sumo/tree/25bb366fdffd8769e741d2e22f215c2785bddce1). [Corpus PINS](PINS) and [test PINS](../sumo.tests/PINS) record the selected paths, byte hashes and benchmark order.

To locate the pinned tree for native tools, run `./nix-eval.sh --raw --expr '(import ./pins.nix).source'` from the repository root. To inspect the latest upstream source without changing any benchmark input:

```sh
rev=$(git ls-remote --exit-code https://github.com/ontologyportal/sumo.git HEAD | cut -f1)
test -n "$rev" && ./nix-eval.sh --raw --expr "toString (builtins.fetchTarball \"https://codeload.github.com/ontologyportal/sumo/tar.gz/$rev\")"
```

To update the default dependency, update `ref` and the unpacked archive hash in `pins.nix`, update the file hash manifests from that same upstream tree, and re-run the proof and query suites before committing the pin. Do not silently move a reproducible benchmark to a floating branch or edit the downloaded ontology locally.
