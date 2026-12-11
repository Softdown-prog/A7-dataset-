# Volumetric animation migration fixtures

Original project-authored JSON from [Asset Forge snapshot 0aba165e8c8e8cbf4c3a8ebf44b26dd12cdb0b44](https://github.com/Softdown-prog/A7-forge-2D-/tree/0aba165e8c8e8cbf4c3a8ebf44b26dd12cdb0b44). See [provenance.json](provenance.json) for the exact paths and Git blob identities. These are review fixtures, not training records or game-ready assets.

| Fixture | Purpose | Animation |
| --- | --- | --- |
| wizard | Spatial IK, alternating feet, staff grip and skinned geometry | walk, 8 frames × 120 ms |
| abyssal_pirate | Legacy rigid/skinned rig, horizontal contact anchoring and airborne phases | idle, attack, defend, death, walk, run, interact, get_hit |

The wizard walk proposes 0.24 model units of travel along -Y per cycle; this is an authoring assumption, not a measured game speed. See [original walking notes](https://github.com/Softdown-prog/A7-forge-2D-/blob/0aba165e8c8e8cbf4c3a8ebf44b26dd12cdb0b44/tools/visitor_forge_2d/projects/terrania/wizard/WALK_V03.md). The abyssal pirate clip bundle is preserved in full rather than extracting the walk and changing its original file identity.

Use the recipe and clip from the same fixture. The wizard clip is a JSON object; the pirate clips are a JSON list (select an explicit id). The native APIs are `volumetric.mesh(recipe)`, `volume_rig_spec.compile_rig(recipe["rig"], part_ids)` and `volume_animation.clip_samples(triangles, rig, clip)`. Full rendering, diagnostic parity and visual approval are pending; no CI, training, deployment or promotion was triggered. Static checks verified part/binding identities, referenced joints and ground parts, keyframe ordering, authored loop endpoints and foot/equipment references. Runtime validation remains necessary.

Original mask specifications for both characters are included beside their recipes. The mask exporter is `python -m a7_dataset.volume_engine.volume_masks --recipe ... --spec ... --output ... --size 96`. Masks are visible-surface partitions, not hidden layers or interchangeable equipment sprites; animated masks are available as an opt-in preview via `--mask-spec PATH` on the animation exporter. See [migration notes](../../docs/VOLUME_ENGINE_MIGRATION.md).
