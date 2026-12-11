# Native character animation — migration phase 1

Source: [Asset Forge main at 0aba165e8c8e8cbf4c3a8ebf44b26dd12cdb0b44](https://github.com/Softdown-prog/A7-forge-2D-/tree/0aba165e8c8e8cbf4c3a8ebf44b26dd12cdb0b44/tools/visitor_forge_2d/).

- Native `a7_dataset.character_animation` adapts V5.3 authored local-angle interpolation, four independent tracks, exact loop closure, FK and transition validation. It calls the Dataset anatomy/appearance renderer directly, without a Forge checkout.
- `a7_dataset.animation_export` ports the independent PNG/GIF/manifest packager, retaining its existing recipe contract and local-file interface. Use only with trusted local recipes, not arbitrary HTTP input.
- Existing Dataset anatomy and direction contracts remain unchanged. No additional Python or Docker dependencies.
- CLI: `python -m a7_dataset.character_animation --job animation-job.json --job-sha HASH --output animation-out`. Hash with `a7_dataset.directional_batch.semantic_hash`; job uses the original A7_CHARACTER_ANIMATION_JOB_V1 fields. Directions south/east/north/west; 2–16 frames each. A loop has a virtual closing keyframe at frameCount.
- Output is a four-row RGBA sheet plus JSON diagnostic report only if every direction/frame and transition passes. No automatic art approval, training promotion or runtime promotion. The sheet is omitted when blocked.
- The native outfit renderer currently supports its restricted one-piece right-hand equipment pilot and color/material wardrobe patches, not general clothing deformation.
- No foot planting, inverse kinematics, automatic walk generator, volumetric rig, or panel endpoint yet. Bring those in separate stages; the original Forge implementation remains untouched until parity is established.
- Unit tests are included but were not executed in this migration. Real-character rendering and visual review remain required.
