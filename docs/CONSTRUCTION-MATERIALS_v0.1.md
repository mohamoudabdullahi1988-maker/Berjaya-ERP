# Construction materials v0.1

28 Nov 2026 · Recorded by Claude Code at Mohamoud's request (owner choices of 28 Nov 2026: every site; stock items that are bought and used on site, never sold; full house build; local market units).

## What is created

On install and on every `bench migrate`, `services.construction_materials.ensure_construction_materials` adds whatever is missing of:

- the units below (an existing UOM is left as it is);
- the Item Group **Construction Materials** under *All Item Groups*, with one group per material family;
- one ERPNext **Item** per material, listed in `sidra_realestate/services/construction_catalogue.py`.

Each item is a **stock item**, **purchase item** and **not a sales item**: it is bought, requested for a house's site store (Material Request, G42), moved there and used there. No Item Price, valuation rate, opening stock, Stock Entry or ledger entry is created. Stock moves that post to the ledger into or out of a site store stay refused until Finance approves the stock accounts (G42).

## Rules

- **Existing records are never changed.** An item management renamed, gave a price or disabled stays that way on every migrate.
- **Retire a material by disabling it**, not deleting it: a deleted standard item is added again at the next migrate.
- **Add a material** by adding a row to `construction_catalogue.ITEMS` (code prefix of its group, a listed unit); the plain test `test_engine_construction_catalogue` checks the list. Materials Sidra adds by hand in Desk are kept as they are.
- Sizes and units are the common ones in the local market; they are a starting list for the Project Manager and purchasing to correct, not a specification. Quantities per house come from the job's BOQ.

## Units

Whole numbers: Bag, Bar (12 m), Box, Nos, Pair, Roll, Set, Sheet, Tin. Fractions allowed: Kg, Meter, Square Meter, Cubic Meter.

## Materials (110)

### Cement and Binders (`CEM-`)

| Code | Material | Unit |
| --- | --- | --- |
| `CEM-OPC-425` | Portland cement 42.5N, 50 kg bag | Bag |
| `CEM-OPC-325` | Portland cement 32.5R, 50 kg bag | Bag |
| `CEM-WHITE` | White cement, 25 kg bag | Bag |
| `CEM-LIME` | Hydrated lime, 25 kg bag | Bag |
| `CEM-GYPSUM` | Gypsum plaster, 25 kg bag | Bag |

### Sand and Aggregates (`AGG-`)

| Code | Material | Unit |
| --- | --- | --- |
| `AGG-SAND-COARSE` | Coarse sand for concrete | Cubic Meter |
| `AGG-SAND-FINE` | Fine sand for plaster and mortar | Cubic Meter |
| `AGG-STONE-20` | Crushed aggregate 20 mm | Cubic Meter |
| `AGG-STONE-10` | Crushed aggregate 10 mm | Cubic Meter |
| `AGG-HARDCORE` | Hardcore stone for foundations | Cubic Meter |
| `AGG-FILL` | Fill material (murram) for levelling | Cubic Meter |
| `AGG-WATER` | Construction water by tanker | Cubic Meter |

### Blocks and Masonry (`BLK-`)

| Code | Material | Unit |
| --- | --- | --- |
| `BLK-HOLLOW-20` | Hollow concrete block 20 x 20 x 40 cm | Nos |
| `BLK-HOLLOW-15` | Hollow concrete block 15 x 20 x 40 cm | Nos |
| `BLK-HOLLOW-10` | Hollow concrete block 10 x 20 x 40 cm | Nos |
| `BLK-SOLID-20` | Solid concrete block 20 x 20 x 40 cm | Nos |
| `BLK-STONE` | Cut building stone | Nos |
| `BLK-KERB` | Concrete kerb stone | Nos |
| `BLK-PAVER` | Interlocking paving block | Square Meter |

### Steel and Reinforcement (`STL-`)

| Code | Material | Unit |
| --- | --- | --- |
| `STL-REBAR-08` | Deformed steel bar 8 mm x 12 m | Bar |
| `STL-REBAR-10` | Deformed steel bar 10 mm x 12 m | Bar |
| `STL-REBAR-12` | Deformed steel bar 12 mm x 12 m | Bar |
| `STL-REBAR-14` | Deformed steel bar 14 mm x 12 m | Bar |
| `STL-REBAR-16` | Deformed steel bar 16 mm x 12 m | Bar |
| `STL-REBAR-20` | Deformed steel bar 20 mm x 12 m | Bar |
| `STL-WIRE` | Binding wire, 25 kg roll | Roll |
| `STL-MESH` | Welded steel mesh A142, 2.4 x 4.8 m | Sheet |
| `STL-BOX-40` | Steel box section 40 x 40 mm x 6 m | Nos |
| `STL-BOX-50` | Steel box section 50 x 50 mm x 6 m | Nos |
| `STL-ANGLE-40` | Steel angle 40 x 40 mm x 6 m | Nos |
| `STL-ELECTRODE` | Welding electrodes 3.2 mm, 5 kg box | Box |

### Timber and Formwork (`TMB-`)

| Code | Material | Unit |
| --- | --- | --- |
| `TMB-BOARD` | Timber board 25 x 250 mm x 4 m | Nos |
| `TMB-50X100` | Timber 50 x 100 mm x 4 m | Nos |
| `TMB-50X50` | Timber 50 x 50 mm x 4 m | Nos |
| `TMB-PLY-18` | Plywood 18 mm, 1.22 x 2.44 m | Sheet |
| `TMB-POLE` | Wooden support pole, 3 m | Nos |
| `TMB-NAIL-75` | Wire nails 75 mm (3 in) | Kg |
| `TMB-NAIL-100` | Wire nails 100 mm (4 in) | Kg |

### Roofing (`ROF-`)

| Code | Material | Unit |
| --- | --- | --- |
| `ROF-SHEET-28` | Corrugated iron sheet, gauge 28, 3 m | Sheet |
| `ROF-SHEET-30` | Corrugated iron sheet, gauge 30, 3 m | Sheet |
| `ROF-IBR` | Pre-painted IBR roofing sheet 0.4 mm, 3 m | Sheet |
| `ROF-RIDGE` | Roof ridge cap, 2 m | Nos |
| `ROF-SCREW` | Roofing screws with washers, box of 100 | Box |
| `ROF-NAIL` | Roofing nails | Kg |
| `ROF-GUTTER` | PVC rain gutter, 3 m | Nos |

### Waterproofing (`WPF-`)

| Code | Material | Unit |
| --- | --- | --- |
| `WPF-BITUMEN` | Bitumen paint, 20 L tin | Tin |
| `WPF-MEMBRANE` | Bitumen membrane 4 mm, 10 m2 roll | Roll |
| `WPF-DPC` | Damp-proof course 225 mm x 30 m roll | Roll |
| `WPF-POLYTHENE` | Polythene sheet 1000 gauge, 4 x 25 m roll | Roll |
| `WPF-ADMIX` | Waterproofing admixture for concrete, 20 L | Tin |

### Tiles and Flooring (`TIL-`)

| Code | Material | Unit |
| --- | --- | --- |
| `TIL-FLOOR-60` | Ceramic floor tile 60 x 60 cm | Square Meter |
| `TIL-FLOOR-40` | Ceramic floor tile 40 x 40 cm | Square Meter |
| `TIL-WALL-30` | Ceramic wall tile 30 x 60 cm | Square Meter |
| `TIL-GRANITE` | Granite worktop slab | Square Meter |
| `TIL-SKIRTING` | Tile skirting | Meter |
| `TIL-ADHESIVE` | Tile adhesive, 20 kg bag | Bag |
| `TIL-GROUT` | Tile grout | Kg |

### Paint and Ceiling (`PNT-`)

| Code | Material | Unit |
| --- | --- | --- |
| `PNT-EMULSION-INT` | Interior emulsion paint, 20 L | Tin |
| `PNT-EMULSION-EXT` | Exterior weatherproof paint, 20 L | Tin |
| `PNT-PRIMER` | Wall primer and undercoat, 20 L | Tin |
| `PNT-GLOSS` | Oil gloss paint, 4 L | Tin |
| `PNT-METAL-PRIMER` | Anti-rust metal primer, 4 L | Tin |
| `PNT-THINNER` | Paint thinner, 4 L | Tin |
| `PNT-PUTTY` | Wall putty (skim coat), 20 kg bag | Bag |
| `PNT-GYPSUM-BOARD` | Gypsum ceiling board 12.5 mm, 1.2 x 2.4 m | Sheet |
| `PNT-CEILING-CHANNEL` | Ceiling channel, 3 m | Nos |

### Plumbing and Sanitary (`PLB-`)

| Code | Material | Unit |
| --- | --- | --- |
| `PLB-PPR-20` | PPR water pipe 20 mm x 4 m | Nos |
| `PLB-PPR-25` | PPR water pipe 25 mm x 4 m | Nos |
| `PLB-PPR-32` | PPR water pipe 32 mm x 4 m | Nos |
| `PLB-PPR-ELBOW-20` | PPR elbow 20 mm | Nos |
| `PLB-PPR-TEE-20` | PPR tee 20 mm | Nos |
| `PLB-PVC-110` | PVC drain pipe 110 mm x 6 m | Nos |
| `PLB-PVC-50` | PVC waste pipe 50 mm x 6 m | Nos |
| `PLB-VALVE-20` | Gate valve 20 mm (3/4 in) | Nos |
| `PLB-TAP` | Bib tap 15 mm (1/2 in) | Nos |
| `PLB-TANK-1000` | Plastic water tank 1000 L | Nos |
| `PLB-TANK-2000` | Plastic water tank 2000 L | Nos |
| `PLB-WC` | Toilet suite with cistern | Set |
| `PLB-SQUAT` | Squat toilet pan | Nos |
| `PLB-BASIN` | Wash basin with pedestal | Set |
| `PLB-SINK` | Stainless kitchen sink, single bowl | Nos |
| `PLB-SHOWER` | Shower mixer set | Set |

### Electrical (`ELE-`)

| Code | Material | Unit |
| --- | --- | --- |
| `ELE-CABLE-1.5` | Electrical cable 1.5 mm2, 100 m roll | Roll |
| `ELE-CABLE-2.5` | Electrical cable 2.5 mm2, 100 m roll | Roll |
| `ELE-CABLE-4` | Electrical cable 4 mm2, 100 m roll | Roll |
| `ELE-CABLE-6` | Electrical cable 6 mm2, 100 m roll | Roll |
| `ELE-CONDUIT-20` | PVC conduit 20 mm x 3 m | Nos |
| `ELE-CONDUIT-25` | PVC conduit 25 mm x 3 m | Nos |
| `ELE-BACKBOX` | Switch and socket back box | Nos |
| `ELE-SWITCH-1G` | Light switch, one gang | Nos |
| `ELE-SWITCH-2G` | Light switch, two gang | Nos |
| `ELE-SOCKET` | Double socket outlet 13 A | Nos |
| `ELE-DB-12` | Distribution board, 12 way | Nos |
| `ELE-MCB-16` | Circuit breaker (MCB) 16 A | Nos |
| `ELE-MCB-32` | Circuit breaker (MCB) 32 A | Nos |
| `ELE-RCD` | Residual current device 40 A, 30 mA | Nos |
| `ELE-LIGHT` | LED ceiling light | Nos |
| `ELE-EARTH-ROD` | Earth rod with clamp | Nos |

### Doors and Windows (`DWN-`)

| Code | Material | Unit |
| --- | --- | --- |
| `DWN-DOOR-STEEL` | Steel entrance door with frame, 0.9 x 2.1 m | Nos |
| `DWN-DOOR-WOOD` | Interior wooden door with frame, 0.8 x 2.1 m | Nos |
| `DWN-WINDOW-ALU` | Aluminium sliding window | Square Meter |
| `DWN-GLASS` | Clear glass 5 mm | Square Meter |
| `DWN-GRILLE` | Steel window grille | Square Meter |
| `DWN-LOCK` | Mortice lock set | Set |
| `DWN-HINGE` | Butt hinges 100 mm | Pair |
| `DWN-HANDLE` | Door handle set | Set |

### Hardware and Fixings (`HDW-`)

| Code | Material | Unit |
| --- | --- | --- |
| `HDW-SCREW` | Wood screws, box of 200 | Box |
| `HDW-PLUG` | Wall plugs, box of 100 | Box |
| `HDW-ANCHOR` | Expansion anchor bolts M10, box of 50 | Box |
| `HDW-SILICONE` | Silicone sealant cartridge | Nos |
