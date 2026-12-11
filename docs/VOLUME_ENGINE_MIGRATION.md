# Volumetric engine migration — phase 1

Source: [Asset Forge snapshot](https://github.com/Softdown-prog/A7-forge-2D-/tree/0aba165e8c8e8cbf4c3a8ebf44b26dd12cdb0b44/tools/visitor_forge_2d/src/visitor_forge_2d).

The optional `a7_dataset.volume_engine` package preserves the mathematical geometry, mesh renderer, minimum shading, rig, skinning, clip sampling, inverse kinematics, foot contact/planting and diagnostics implementations together. Relative imports resolve inside this package. It does not replace the native procedural 2D renderer or the previous character animation migration.

The package uses Python standard library and Pillow; no new Docker dependencies. Five standalone upstream test modules were ported with import adjustments. No CI or tests were executed. No claim of visual parity or production readiness.

Next stages:
1. Verify the native package, migrate representative recipes and integration tests for rig, IK, contact and rendering.
2. Transfer design-form compilation, masks, workers and export/review interfaces with their dependency closure.
3. Connect the engine to the Dataset panel and validate a four-direction character walking cycle visually, including equipment.
4. Only after validation, retire duplicate Forge tool implementations and retain model-facing interfaces.

Original Forge files remain untouched. No automatic training or inference dependencies are needed for the imported core. The advanced engine is a separate volumetric path; no promise of direct compatibility with the existing 2D anatomy contract.
