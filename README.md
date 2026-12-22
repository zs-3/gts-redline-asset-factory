# GTS: REDLINE — PS1/PS2 Asset Factory

A headless Blender pipeline for a cohesive, low-poly 3D asset library for GTS: REDLINE.

## Art direction
- Late-PS1 / early-PS2 era proportions and readable silhouettes.
- Low-poly geometry with deliberate bevels, faceted surfaces and restrained material palettes.
- No pixel-art rendering, no toy-like cube stacks, and no recolour-only vehicle variants.
- Each vehicle class has its own chassis, cabin, proportions, wheelbase and equipment.
- Models are designed for a fixed orthographic 2.5D camera but remain real 3D assets.

## Budgets and conventions
- Hard limit: **30,000 triangles per asset** (validated from the generated manifest).
- Target budget: 500–5,000 triangles for vehicles; static props should be substantially lower.
- Blender scene units: metres; Z-up; vehicle nose points toward +Y; wheels rotate around local X.
- Outputs: editable .blend, engine-ready .glb, per-asset preview PNG, manifest and ZIP pack.

## Build
Run in GitHub Actions with Blender in background mode, or locally:

```bash
blender --background --python scripts/build_vehicle_pack.py -- --output output/vehicles-v1
python3 scripts/validate_pack.py output/vehicles-v1
```

## First batch
Sedan, classic coupe, muscle car, sports coupe, SUV, taxi, police cruiser, pickup, delivery van, city bus, motorcycle, sport bike, speedboat, helicopter and propeller aircraft.

The first batch establishes the modelling standard. Buildings, roads, vegetation, interiors and props will use the same material, scale, naming and export conventions in later packs.
