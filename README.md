# Experimental setups and technical workflows

Create layered diagrams from equipment and process descriptions. Check ports, stream direction, provenance and printed size before delivery.

[Skill instructions](challenge-9034312d/SKILL.md) · [Setup and dependencies](challenge-9034312d/README.md) · [Illustrative examples](challenge-9034312d/examples)

The self-contained Skill is in [`challenge-9034312d`](challenge-9034312d/). Use that directory as the package root. The source is editable SVG with named elements. The export workflow produces PDF and PNG previews.

## Verification

From this repository, after installing the dependencies, run the following in a terminal.

```sh
cd challenge-9034312d
python tests/run_self_test.py
python tests/regression.py
```

The local regression suite uses synthetic fixtures. The [public-data check](challenge-9034312d/README.md#reproducing-a-public-data-check) describes a separate test using Michelson’s optical observations. Publication-size warnings remain visible for dense figures. Review them against the intended output size and the source material.
