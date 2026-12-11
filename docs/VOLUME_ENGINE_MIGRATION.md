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

## Phase 2a — static dependency and contract review

Reviewed imports of all 25 Python modules in the migrated package at
`5422c33bc5661a5da8adee31a67c266286e3a36b`: only standard library, package-local modules and Pillow.
The generator Docker image already uses Python 3.11 and installs Pillow.
No external Forge checkout or neural runtime is required by these imports.
This is a source inspection, not an executed import smoke.

- `A7_VOLUMETRIC_V1`: right-handed XYZ, Z up; Euler rotations in degrees,
  model-unit dimensions, orthographic projection, RGBA output.
- `A7_VOLUME_RIG_V1`: bind-space pivots, parent chains, optional skinning,
  IK limits in degrees (0 straight, 180 folded), pole coordinates and
  equipment contacts. A contact names exactly one joint or IK chain;
  orientation is only accepted for the chain form. The TypedDict now
  exposes those already-supported fields without changing runtime validation.
- `A7_VOLUME_CLIP_V1`: normalized time [0,1], frame duration in milliseconds;
  loops omit the duplicate endpoint and require matching authored endpoints.
  Foot plants and equipment targets use the spatial rig, not 2D normalized anatomy.
- Existing native 2D anatomy and geometry contracts remain separate; no
  implicit conversion between coordinate spaces or angle units.

Added unittest-discoverable package import and rig contract checks.
Run only these checks locally with:
`python -m unittest discover -s tests -p test_volume_engine_contract.py -v`.
The checks were not executed here. Existing imported pytest-style suites
still need conversion to the repository's unittest convention; do not
interpret unittest discovery as covering their parameterized functions.
Next: port the original walking recipe/clip with provenance and then
migrate the remaining integration tests. No runtime or artistic approval.

## Phase 2b — original animation fixtures

Imported the original wizard V03 rigged recipe and walk clip plus the abyssal pirate V04 recipe and complete eight-clip bundle under [examples/volume_engine](../examples/volume_engine/README.md). Preserved original source revision and blob identities in the provenance manifest. Static cross-reference and loop checks passed; no Python execution or CI. The fixtures are not datasets, and no game profile, weights, Docker or Forge source was modified. Next: port mathematical and rig/contact integration tests to unittest, then render these fixtures for visual review.

## Phase 2c.1 — existing mathematical tests

Converted the five previously imported pytest modules to native unittest.TestCase methods, with subTest for parameterized inputs. Original test data, negative cases, and numeric tolerance semantics are retained (default relative 1e-6, absolute 1e-12; explicit absolute tolerance disables the relative default). No new test dependency. No runtime engine, source assets or infrastructure changed. These tests were not executed in this session; CI intentionally skipped. Next: migrate original rig/contact/walking integration tests before renderer integration.

## Phase 2c.2 — original gait and equipment integration checks

Ported from [Forge snapshot 0aba165e8c8e8cbf4c3a8ebf44b26dd12cdb0b44](https://github.com/Softdown-prog/A7-forge-2D-/tree/0aba165e8c8e8cbf4c3a8ebf44b26dd12cdb0b44/tools/visitor_forge_2d):

- `tests/test_volume_foot_ik.py` (source blob 69fb4bde454df0a942df12286a53308fc4ded70b): nine foot-planning methods and four pirate integration methods; adapted imports and fixture paths, replaced the catalog with explicit declarative rig compilation. Original assertions and thresholds preserved.
- `tests/test_wizard_walk_ik.py` (source blob d70b7f8b99c12248a58a2c6175c3b3224d5ccebb): original walking test converted to unittest, explicit absolute tolerances retained. Foot residual and penetration metrics remain diagnostics, not approval thresholds.
- `examples/volume_engine/abyssal_pirate/volume_ik_pilot.py` (source blob 510500a7a53a11f5ffb0b97d11f8619eacf2d904): original FK/IK comparison recipe builder, preserved without its CLI, which depends on the still-unmigrated animation review/export layer. No changes to the original JSON.

These 14 test methods cover support, ground clearance, continuity, rigid equipment and limb lengths. They were not executed in this session. No CI, training or promotion. Additional sword/shield integration and renderer-specific suites depend on the export layer and will be handled separately; do not interpret this as complete upstream test parity. Next: renderer/animation export dependencies and visual review.

## Phase 2d.1 — four-direction animation exporter

Ported [the original CPU exporter](https://github.com/Softdown-prog/A7-forge-2D-/blob/0aba165e8c8e8cbf4c3a8ebf44b26dd12cdb0b44/tools/visitor_forge_2d/src/visitor_forge_2d/motion_rig/volume_animation_preview.py) (source blob e37c36256a1b0f9af45d45982dff400198e3c8fe) into `a7_dataset.volume_engine.volume_animation_preview`. Preserves its export contract, PNG RGBA, row order south/east/north/west, timeline, transparent atlas, GIF overview, native 32–1024 px frames and review tile capped at 256 px. The exporter uses the existing CPU rasterizer and optional per-pose shadow map; no new dependency.

Adaptation: require explicit declarative rigs rather than silently guessing a pirate rig for arbitrary assets. Both migrated character recipes include one. The CLI accepts the original wizard single clip object or pirate list; the Python API retains its original 1–8 clip list contract. Original recipes and Forge files remain untouched. Existing nonempty output directories are refused. Exports are unapproved local previews, not training samples; the 1 MB game budget is not enforced by this preview exporter. Masks, RGB565 comparison boards, review metrics export, panel integration, additional weapon tests and actual visual parity are separate follow-up stages.

Example (from repository root; use a fresh output directory):

```sh
python -m a7_dataset.volume_engine.volume_animation_preview --recipe examples/volume_engine/wizard/wizard_v03.rigged.recipe.json --clips examples/volume_engine/wizard/wizard_v03.walk.json --output out/wizard-walk-preview --size 96
```

This sets the frame canvas to 96 px, not the silhouette height; game-scale planning is a separate operation. A walking export should contain 32 individual PNG frames, a spritesheet, GIF and animation.json. Added three unittest methods covering real small raster/atlas consistency, invalid rig/duplicate clips, and the original mocked 1024 px export regression. These tests and the example command have not been executed in this session. CI not requested. No assets, datasets, deployment or weights promoted.

## Phase 2d.2a — depth-resolved semantic masks

Ported the original `volume_masks.py` unchanged (source blob 832c003964b9d76e66f883bcca899e133cf05279). Added exact original wizard V03 and abyssal pirate V04 mask specifications with Git blob identities in the provenance manifest. Verified asset IDs and complete disjoint partitions statically: wizard 72 parts, pirate 107 parts. Slots, materials, optional regions and optional equipmentSlots are resolved from the same native depth pass; RGB part IDs use R+256*G, with zero reserved for background. Static export retains the original 32–256 px bounds; the underlying posed view function uses the renderer's native size limits. It is not an equipment replacement/compositing system: hidden surfaces are excluded by design, and a new equipped configuration needs a new render.

Seven unittest methods cover original depth/partition/ID-256/invalid-group cases, the imported fixtures, static file export and real posed wizard geometry in four views. Source inspection only; no tests or CI executed. The original skeleton pirate V03 export fixture was not imported; the test here instead exercises the already migrated characters and a small original fixture. No change to the existing animation exporter yet. Next: opt-in animated mask sequences and original sword/shield integration checks, then comparison boards and diagnostics. No promotion, training or deploy.

## Phase 2d.2b — opt-in animated masks

The native animation exporter now accepts the keyword-only `mask_spec` and CLI
`--mask-spec PATH`. The original beauty, atlas, GIF and manifest fields stay
unchanged when omitted. When provided, `animation.json` adds a `masks` object
(`A7_VOLUME_ANIMATION_MASKS_V1`) with stable part IDs, semantic groups and
one entry per direction/frameIndex, referencing the corresponding beauty PNG,
RGB part-ID PNG and binary L PNG for each group. Paths are relative to the
clip directory. All masks and beauty use the same posed mesh, camera, depth
pass and shadow map at native resolution, without resampling. The original
32–1024 px animation range stays intact; no mask atlases are allocated.
Individual masks are written per frame, not retained for the entire timeline.

Example (fresh output directory):
```sh
python -m a7_dataset.volume_engine.volume_animation_preview --recipe examples/volume_engine/wizard/wizard_v03.rigged.recipe.json --clips examples/volume_engine/wizard/wizard_v03.walk.json --mask-spec examples/volume_engine/wizard/wizard_v03.masks.json --output out/wizard-walk-masks --size 96
```

Masks describe visible pixels only, not hidden layers or interchangeable
equipment. No automatic game-size/1 MB enforcement or asset promotion. Many
groups and large frames can produce substantial disk usage; no automatic
reduction or skipped groups. Added two unittest methods for per-pixel
partition and ID correspondence, moving masks, unchanged legacy export,
and rejection before writing. Tests not executed in this session; CI skipped.
Next: original sword/shield integration checks, then comparison boards and
diagnostics, followed by panel integration and actual visual review.

## Phase 2d.3 — combat and equipment regression tests

Ported all five original integration cases from [the Forge test module](https://github.com/Softdown-prog/A7-forge-2D-/blob/0aba165e8c8e8cbf4c3a8ebf44b26dd12cdb0b44/tools/visitor_forge_2d/tests/test_volume_ik_integration.py) (blob 4ccd1e02c4b1b9397412fac4400a244ec5a000ae). Converted pytest fixtures/assertions to unittest, using an explicit declarative rig, temporary local output and the original numeric tolerances (relative 1e-6, absolute 1e-12, explicit absolute 1e-8 with relative tolerance disabled). Preserved source geometry, animation timelines, expected poses and rigidity assertions. Extended the four-view skinned render case to export actual per-frame part IDs and semantic equipment/clothing masks, comparing saved IDs and every group pixel to the native renderer. Tests use a synthetic fighter, not a game-approved character. No runtime changes, CI, training, deploy or promotion. Test execution and visual review remain pending. Next: review boards and diagnostics export, then Flask integration.

## Phase 2d.4 — paired review boards and diagnostics

Migrated the original animation comparison exporter (source blob 9cbeb67f1e54288f0f520d8d5475233ff8ae9ea1) and unchanged color-depth helper (source blob e509bd542eebd64e122690f227198ed32493520f) from Forge revision 0aba165e8c8e8cbf4c3a8ebf44b26dd12cdb0b44. The diagnostic core already matches the upstream blob 5d0a3ae87357d569d33c23c65a58bf3b5bbbce41. Compare two explicit rig/clip revisions with matching IDs, loop flags, frame counts and durations. The CLI accepts single clip objects or lists. It writes before/after native RGBA atlases, GIFs, RGB565-simulated RGBA PNGs, an eight-row comparison PNG and metrics.json. Retains original tolerances and uses candidate full support schedule for both sides; rejects missing candidate ground parts in the baseline before output. Metrics are in exported in-place mesh space, not world-space gait measurements. Reports distinguish absent ankle target observations (null) from zero errors. CPU times are observational, not benchmarks. Budget flags separately report RGBA and simulated RGB565 PNG size against 1,000,000 bytes; no automatic compression or quality reduction. RGB565 simulation retains PNG RGBA and alpha, not a packed 16-bit file. All results remain unapproved, no runtime promotion. Six unittest methods cover original diagnostics and color depth cases plus real comparison export and invalid input rejection; upstream 1024 px regression is already in test_volume_animation_preview.py. No tests or CI executed, no actual review boards generated in this session. Next: Flask integration and functional/visual review. No Docker, model, or game changes.

CLI example: `python -m a7_dataset.volume_engine.volume_animation_review --before-recipe BASE.json --before-clips BASE_CLIPS.json --after-recipe CANDIDATE.json --after-clips CANDIDATE_CLIPS.json --output out/review --size 96`.

## Phase 2e.1 — panel Python adapter and authenticated API

Added a separate panel_volume module and the existing authenticated API v1
route /api/v1/volume-animation-preview, plus capabilities discovery. One
explicit recipe/clip per request, optional mask_spec, original native
resolution range, temporary output only, real atlas and GIF payloads with
SHA256 and a ZIP containing all outputs and replay inputs. No client paths,
dataset writes, queue changes, infrastructure or neural dependencies.
Synchronous export and in-memory ZIP/base64 are a deliberate initial
interface; large outputs may require a later streaming design. Added three
unittest methods covering raster/ZIP/mask integrity, auth and isolation, and
invalid input rejection. Tests and CI not executed; no deployment. Browser
controls and before/after comparison endpoint remain separate next steps.
See docs/PANEL.md for API details.

## Phase 2e.2 — native browser animation controls

Added a Flask/Jinja2 partial, native JS and scoped CSS for local JSON
recipe/clip/mask import or paste, clip selection by ID, size and optional
mask specification, one explicit authenticated render and basic real GIF
and manifest preview. Uses existing prefix-aware api() and Bearer token.
No external libraries, inline script, preset file packaging, library or
queue writes. Clears stale preview on input changes, disables controls while
busy, rejects invalid input/response, retains the existing 1 MiB JSON format
budget and native size range. One new unittest verifies template mounting,
unique controls, CSP and static API wiring; no browser execution, tests,
CI or deployment performed. Detailed atlas, frame inspection and downloads
remain next, then paired comparison UI and functional/visual homologation.

## Phase 2e.3 — atlas inspection and original artifact downloads

Extended the existing browser animation lab with native scrollable RGBA
atlas, direction/frame selection, previous/next controls and canvas
inspection of the corresponding manifest cell. Original PNG, GIF and ZIP
payloads download without re-rendering or re-encoding; a separate JSON
manifest download is provided. Individual original PNGs and masks remain
in ZIP, not reconstructed from canvas. Validate response shape, timeline,
row order, encoded length and decoded byte count on download; server
SHA256 is retained in payload, not verified client-side. If a browser
cannot decode a very large atlas, preserve original downloads. Stale
results and download controls clear with input edits; no new API, library
write or dependency. Expanded template/static wiring unittest. No CI,
local tests, browser run or deployment in this session. Next: comparison
and diagnostic API/UI, then functional and visual homologation.

## Phase 2e.4a — authenticated paired comparison API

Exposed the migrated comparison exporter through POST
/api/v1/volume-animation-compare with separate capabilities discovery.
One explicit before/after pair per request; both must have matching clip
IDs and timeline fields. Native resolution range preserved; strict request
shape and no arbitrary paths. Temporary outputs only. Returns original
comparison PNG and metrics JSON with SHA256, parsed report, replay input
hashes, and ZIP of both variants' original exports and replay inputs.
No changes to diagnostic formulas, preview contract, library, SQLite,
queue, Docker, model or deployment. Three unittest methods cover real
comparison archive and atlas/frame identity, authorization and isolation,
and mismatched/invalid requests. Not executed; CI skipped. Next: browser
comparison controls, metric presentation and downloads, then functional
and visual homologation. Large responses remain synchronous/in-memory.

## Phase 2e.4b — browser paired comparison and diagnostic presentation

Added a Jinja partial and native JS/CSS for explicit before/after recipe
and single clip import/paste, copy from the selected studio motion,
shared resolution, matching timeline validation, authenticated comparison
request, original PNG board, raw metric values and differences, observation
counts, budget flags, full report/input hashes, and original PNG/JSON/ZIP
downloads. UI clears stale results and blocks overlapping volumetric
renders in the same page (not cross-client resource control). No model,
renderer, API, SQLite, queue, dependency or infrastructure changes.
Null/known absent observations are not shown as zero; no automatic
ranking or approval. Expanded template/static wiring tests. JavaScript
syntax checked before commit, no Python tests, CI, browser execution
or deployment. Next: functional and visual homologation, including actual
CPU renders and browser checks; no automatic art or runtime promotion.
