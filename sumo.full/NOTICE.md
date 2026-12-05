# SUMO third-party attribution and terms

**SUMO** is the Suggested Upper Merged Ontology. See the [Ontology Portal](https://www.ontologyportal.org/) and [the official SUMO repository](https://github.com/ontologyportal/sumo). SUMO is the upstream ontology, not the sumonix reasoner.

- **Upper ontology (`Merge.kif`):** the Institute of Electrical and Electronics Engineers, Inc. (IEEE), © 2004, is the source and copyright owner. Its [file header at the pinned revision](https://github.com/ontologyportal/sumo/blob/25bb366fdffd8769e741d2e22f215c2785bddce1/Merge.kif) gives the terms, including acknowledgment of IEEE as source and copyright owner in every use.
- **MILO (`Mid-level-ontology.kif`):** copyright Teknowledge © 2003 and Articulate Software © 2004 onward. Its [file header](https://github.com/ontologyportal/sumo/blob/25bb366fdffd8769e741d2e22f215c2785bddce1/Mid-level-ontology.kif) states GNU GPL terms and requests credit to both.
- **Other upstream files:** retain their file-specific notices. The [verbatim upstream README](UPSTREAM-README.txt) states the GNU General Public License notice, credits Articulate Software © 2004 onward and Infosys (2017–2020), and calls for credit in writings, briefings, publications, presentations, and other representations of software that incorporates, builds on, or uses the material. Do not assume that every file has the same terms or infer a GPL version from the generic notice. The project's [LGPL-2.1 COPYING](../COPYING) is not the license for these upstream files.

**Citation:** Ian Niles and Adam Pease. 2001. “Towards a Standard Upper Ontology.” Proceedings of the 2nd International Conference on Formal Ontology in Information Systems (FOIS-2001), Ogunquit, Maine. See [Ontology Portal](https://www.ontologyportal.org/).

## Provenance and reproducible retrieval

The corpus files listed in [PINS](PINS), and the upstream test inputs listed in [sumo.tests/PINS](../sumo.tests/PINS), are byte-for-byte snapshots of [ontologyportal/sumo at `25bb366fdffd8769e741d2e22f215c2785bddce1`](https://github.com/ontologyportal/sumo/tree/25bb366fdffd8769e741d2e22f215c2785bddce1). The manifests record the SHA-256 of each upstream file. The tests come from upstream's `tests/` directory.

The corpus snapshots in `sumo.full/` are stored with Git LFS; the tests in `sumo.tests/` are tracked directly in Git. For the default runtime corpus, [pins.nix](../pins.nix) uses a local file only if it matches its pinned SHA-256; otherwise it downloads the file directly from the official repository at the pinned revision and checks its hash. The pin is for reproducible proofs; advance it against upstream and verify the corpus and proof fixtures together rather than maintaining an independent ontology fork.
