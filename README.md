# GTS: REDLINE — Realistic 3D Asset Factory

A headless Blender production pipeline for realistic, game-ready 3D assets. The art direction is realistic—not low-poly, not PS1/PS2 stylized, not pixel art.

## Non-negotiable modelling standard

- **Hard ceiling: 30,000 triangles per exported asset**, including visible mesh parts. The build fails if an asset exceeds the ceiling.
- The limit is a ceiling, not a modelling target. Use as much geometry as the silhouette, curvature, close-up distance and game performance justify.
- Smooth automotive body panels, curved glass, shaped lights, detailed wheels, real trim, plausible interiors and separate components.
- Physically based materials: metallic/roughness, clearcoat paint, tinted glass, rubber, leather, fabric, plastics and chrome.
- Real UV maps; exported GLB materials must be compatible with glTF 2.0.
- Realistic proportions and distinct engineering per vehicle class. Never generate a fleet by re-colouring one generic mesh.
- Each asset has an origin, useful naming, collision proxy, dimensions and triangle-count metadata.

## Visual target

Photoreal-leaning real-time game assets with good silhouettes, smooth shading, physically plausible materials and detailed construction. The game may use different render settings at runtime, but assets themselves should not be intentionally simplified into low-poly or pixel-art shapes.

## Asset groups and order

1. **Vehicles:** sedans, coupes, muscle cars, sports cars, SUVs, taxis, police vehicles, pickups, vans, motorcycles, boats, helicopters and aircraft.
2. **Buildings and world:** houses, apartments, shops, service stations, police/fire stations, hospitals, warehouses, bridges and modular road pieces.
3. **Environment:** trees, shrubs, grass, rocks, fences, street furniture, signs, billboards, utility poles and traffic equipment.
4. **Interiors and props:** furniture, counters, shelves, doors, windows, appliances, tools, clutter and mission props.

## Vehicle pack v1

The first build focuses on ten genuinely distinct road vehicles: classic sedan, modern sedan, luxury sedan, muscle coupe, sports coupe, SUV, taxi, police cruiser, pickup and cargo van.

Later vehicle packs add motorcycles, boats, helicopters and fixed-wing aircraft. They will use the same 30k triangle budget and export/validation pipeline.

## Pipeline

GitHub Actions runs Blender headlessly on an Ubuntu runner. No local PC or shared-hosting compute is required.

~~~~bash
blender --background --python-exit-code 1 --python scripts/build_realistic_vehicles.py
python3 scripts/validate_realistic_pack.py output/realistic-vehicles-v1
~~~~

Each model is delivered as:
- Editable .blend
- Engine-ready .glb
- Individual presentation render PNG
- Manifest JSON with dimensions, object names and triangle counts
- Collision proxy included in the Blender source and clearly identified

Generated output is stored as a GitHub Actions artifact, not committed into the source repository.
