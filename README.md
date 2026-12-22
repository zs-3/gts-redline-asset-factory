# GTS: REDLINE — Asset Factory

Headless Blender asset generation for the GTS: REDLINE retro 2.5D open-world game.

## Visual target
Create compact, stylized low-poly 3D assets with carefully shaped silhouettes and hand-authored-looking low-resolution pixel materials. Avoid primitive-only blockouts and large flat unbroken surfaces.

- Fixed orthographic gameplay camera; assets must read clearly from the intended elevated camera angle.
- Low-poly geometry, but bevels, trim, wheel arches, window recesses, bumpers, lamps, roof details and layered construction should give each model a finished silhouette.
- Low-resolution nearest-filtered textures / palette-limited materials; dark edge definition comes from geometry/material design, not a mandatory thick outline mesh.
- Keep model scale, origins, forward axis, collision proxy and material naming consistent.
- Use modular construction only where it genuinely supports reuse; don't make visually generic assets by overusing cubes.

## Build approach
GitHub Actions runs Blender in background mode on an ephemeral Ubuntu runner. The pipeline builds assets, renders previews, validates exports and uploads ZIP artifacts. It does not require a user PC or shared-hosting compute.

## Current milestone
Vehicle Pack v1: sedan, sports coupe, taxi, police cruiser and SUV.
Each model should include a .blend, .glb, texture images, preview render, collision proxy and JSON metadata.

## Directories
- blender/: Blender Python modules and asset builders
- configs/: asset specs and palette
- scripts/: command-line build/validation/package tools
- output/: generated local output (not committed)
- .github/workflows/: headless build jobs
