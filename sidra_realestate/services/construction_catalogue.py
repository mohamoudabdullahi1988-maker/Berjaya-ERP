# Copyright (c) 2026, Mohamoud Abdullahi Sheikh
"""Standard construction material list (docs/CONSTRUCTION-MATERIALS_v0.1.md).

Pure data with no Frappe import, so the list is checked in the plain unit tests
(`test_engine_*.py`). `services.construction_materials` creates the records from it.

The materials are bought and moved to a house's site store to be used there; none is sold.
Units are the ones the local market sells in: cement by the 50 kg bag, reinforcement by the
12 m bar, sand and aggregate by the cubic metre, blocks by the piece. No price, valuation
rate or opening stock is part of the list.
"""

PARENT_GROUP = "Construction Materials"

# Item Group name -> item code prefix
GROUPS = {
	"Cement and Binders": "CEM",
	"Sand and Aggregates": "AGG",
	"Blocks and Masonry": "BLK",
	"Steel and Reinforcement": "STL",
	"Timber and Formwork": "TMB",
	"Roofing": "ROF",
	"Waterproofing": "WPF",
	"Tiles and Flooring": "TIL",
	"Paint and Ceiling": "PNT",
	"Plumbing and Sanitary": "PLB",
	"Electrical": "ELE",
	"Doors and Windows": "DWN",
	"Hardware and Fixings": "HDW",
}

# UOM name -> must be a whole number
UOMS = {
	"Bag": True,
	"Bar": True,
	"Box": True,
	"Nos": True,
	"Pair": True,
	"Roll": True,
	"Set": True,
	"Sheet": True,
	"Tin": True,
	"Kg": False,
	"Meter": False,
	"Square Meter": False,
	"Cubic Meter": False,
}

# (item code, item name, group, stock UOM)
ITEMS = (
	# Cement and binders
	("CEM-OPC-425", "Portland cement 42.5N, 50 kg bag", "Cement and Binders", "Bag"),
	("CEM-OPC-325", "Portland cement 32.5R, 50 kg bag", "Cement and Binders", "Bag"),
	("CEM-WHITE", "White cement, 25 kg bag", "Cement and Binders", "Bag"),
	("CEM-LIME", "Hydrated lime, 25 kg bag", "Cement and Binders", "Bag"),
	("CEM-GYPSUM", "Gypsum plaster, 25 kg bag", "Cement and Binders", "Bag"),
	# Sand and aggregates
	("AGG-SAND-COARSE", "Coarse sand for concrete", "Sand and Aggregates", "Cubic Meter"),
	("AGG-SAND-FINE", "Fine sand for plaster and mortar", "Sand and Aggregates", "Cubic Meter"),
	("AGG-STONE-20", "Crushed aggregate 20 mm", "Sand and Aggregates", "Cubic Meter"),
	("AGG-STONE-10", "Crushed aggregate 10 mm", "Sand and Aggregates", "Cubic Meter"),
	("AGG-HARDCORE", "Hardcore stone for foundations", "Sand and Aggregates", "Cubic Meter"),
	("AGG-FILL", "Fill material (murram) for levelling", "Sand and Aggregates", "Cubic Meter"),
	("AGG-WATER", "Construction water by tanker", "Sand and Aggregates", "Cubic Meter"),
	# Blocks and masonry
	("BLK-HOLLOW-20", "Hollow concrete block 20 x 20 x 40 cm", "Blocks and Masonry", "Nos"),
	("BLK-HOLLOW-15", "Hollow concrete block 15 x 20 x 40 cm", "Blocks and Masonry", "Nos"),
	("BLK-HOLLOW-10", "Hollow concrete block 10 x 20 x 40 cm", "Blocks and Masonry", "Nos"),
	("BLK-SOLID-20", "Solid concrete block 20 x 20 x 40 cm", "Blocks and Masonry", "Nos"),
	("BLK-STONE", "Cut building stone", "Blocks and Masonry", "Nos"),
	("BLK-KERB", "Concrete kerb stone", "Blocks and Masonry", "Nos"),
	("BLK-PAVER", "Interlocking paving block", "Blocks and Masonry", "Square Meter"),
	# Steel and reinforcement
	("STL-REBAR-08", "Deformed steel bar 8 mm x 12 m", "Steel and Reinforcement", "Bar"),
	("STL-REBAR-10", "Deformed steel bar 10 mm x 12 m", "Steel and Reinforcement", "Bar"),
	("STL-REBAR-12", "Deformed steel bar 12 mm x 12 m", "Steel and Reinforcement", "Bar"),
	("STL-REBAR-14", "Deformed steel bar 14 mm x 12 m", "Steel and Reinforcement", "Bar"),
	("STL-REBAR-16", "Deformed steel bar 16 mm x 12 m", "Steel and Reinforcement", "Bar"),
	("STL-REBAR-20", "Deformed steel bar 20 mm x 12 m", "Steel and Reinforcement", "Bar"),
	("STL-WIRE", "Binding wire, 25 kg roll", "Steel and Reinforcement", "Roll"),
	("STL-MESH", "Welded steel mesh A142, 2.4 x 4.8 m", "Steel and Reinforcement", "Sheet"),
	("STL-BOX-40", "Steel box section 40 x 40 mm x 6 m", "Steel and Reinforcement", "Nos"),
	("STL-BOX-50", "Steel box section 50 x 50 mm x 6 m", "Steel and Reinforcement", "Nos"),
	("STL-ANGLE-40", "Steel angle 40 x 40 mm x 6 m", "Steel and Reinforcement", "Nos"),
	("STL-ELECTRODE", "Welding electrodes 3.2 mm, 5 kg box", "Steel and Reinforcement", "Box"),
	# Timber and formwork
	("TMB-BOARD", "Timber board 25 x 250 mm x 4 m", "Timber and Formwork", "Nos"),
	("TMB-50X100", "Timber 50 x 100 mm x 4 m", "Timber and Formwork", "Nos"),
	("TMB-50X50", "Timber 50 x 50 mm x 4 m", "Timber and Formwork", "Nos"),
	("TMB-PLY-18", "Plywood 18 mm, 1.22 x 2.44 m", "Timber and Formwork", "Sheet"),
	("TMB-POLE", "Wooden support pole, 3 m", "Timber and Formwork", "Nos"),
	("TMB-NAIL-75", "Wire nails 75 mm (3 in)", "Timber and Formwork", "Kg"),
	("TMB-NAIL-100", "Wire nails 100 mm (4 in)", "Timber and Formwork", "Kg"),
	# Roofing
	("ROF-SHEET-28", "Corrugated iron sheet, gauge 28, 3 m", "Roofing", "Sheet"),
	("ROF-SHEET-30", "Corrugated iron sheet, gauge 30, 3 m", "Roofing", "Sheet"),
	("ROF-IBR", "Pre-painted IBR roofing sheet 0.4 mm, 3 m", "Roofing", "Sheet"),
	("ROF-RIDGE", "Roof ridge cap, 2 m", "Roofing", "Nos"),
	("ROF-SCREW", "Roofing screws with washers, box of 100", "Roofing", "Box"),
	("ROF-NAIL", "Roofing nails", "Roofing", "Kg"),
	("ROF-GUTTER", "PVC rain gutter, 3 m", "Roofing", "Nos"),
	# Waterproofing
	("WPF-BITUMEN", "Bitumen paint, 20 L tin", "Waterproofing", "Tin"),
	("WPF-MEMBRANE", "Bitumen membrane 4 mm, 10 m2 roll", "Waterproofing", "Roll"),
	("WPF-DPC", "Damp-proof course 225 mm x 30 m roll", "Waterproofing", "Roll"),
	("WPF-POLYTHENE", "Polythene sheet 1000 gauge, 4 x 25 m roll", "Waterproofing", "Roll"),
	("WPF-ADMIX", "Waterproofing admixture for concrete, 20 L", "Waterproofing", "Tin"),
	# Tiles and flooring
	("TIL-FLOOR-60", "Ceramic floor tile 60 x 60 cm", "Tiles and Flooring", "Square Meter"),
	("TIL-FLOOR-40", "Ceramic floor tile 40 x 40 cm", "Tiles and Flooring", "Square Meter"),
	("TIL-WALL-30", "Ceramic wall tile 30 x 60 cm", "Tiles and Flooring", "Square Meter"),
	("TIL-GRANITE", "Granite worktop slab", "Tiles and Flooring", "Square Meter"),
	("TIL-SKIRTING", "Tile skirting", "Tiles and Flooring", "Meter"),
	("TIL-ADHESIVE", "Tile adhesive, 20 kg bag", "Tiles and Flooring", "Bag"),
	("TIL-GROUT", "Tile grout", "Tiles and Flooring", "Kg"),
	# Paint and ceiling
	("PNT-EMULSION-INT", "Interior emulsion paint, 20 L", "Paint and Ceiling", "Tin"),
	("PNT-EMULSION-EXT", "Exterior weatherproof paint, 20 L", "Paint and Ceiling", "Tin"),
	("PNT-PRIMER", "Wall primer and undercoat, 20 L", "Paint and Ceiling", "Tin"),
	("PNT-GLOSS", "Oil gloss paint, 4 L", "Paint and Ceiling", "Tin"),
	("PNT-METAL-PRIMER", "Anti-rust metal primer, 4 L", "Paint and Ceiling", "Tin"),
	("PNT-THINNER", "Paint thinner, 4 L", "Paint and Ceiling", "Tin"),
	("PNT-PUTTY", "Wall putty (skim coat), 20 kg bag", "Paint and Ceiling", "Bag"),
	("PNT-GYPSUM-BOARD", "Gypsum ceiling board 12.5 mm, 1.2 x 2.4 m", "Paint and Ceiling", "Sheet"),
	("PNT-CEILING-CHANNEL", "Ceiling channel, 3 m", "Paint and Ceiling", "Nos"),
	# Plumbing and sanitary
	("PLB-PPR-20", "PPR water pipe 20 mm x 4 m", "Plumbing and Sanitary", "Nos"),
	("PLB-PPR-25", "PPR water pipe 25 mm x 4 m", "Plumbing and Sanitary", "Nos"),
	("PLB-PPR-32", "PPR water pipe 32 mm x 4 m", "Plumbing and Sanitary", "Nos"),
	("PLB-PPR-ELBOW-20", "PPR elbow 20 mm", "Plumbing and Sanitary", "Nos"),
	("PLB-PPR-TEE-20", "PPR tee 20 mm", "Plumbing and Sanitary", "Nos"),
	("PLB-PVC-110", "PVC drain pipe 110 mm x 6 m", "Plumbing and Sanitary", "Nos"),
	("PLB-PVC-50", "PVC waste pipe 50 mm x 6 m", "Plumbing and Sanitary", "Nos"),
	("PLB-VALVE-20", "Gate valve 20 mm (3/4 in)", "Plumbing and Sanitary", "Nos"),
	("PLB-TAP", "Bib tap 15 mm (1/2 in)", "Plumbing and Sanitary", "Nos"),
	("PLB-TANK-1000", "Plastic water tank 1000 L", "Plumbing and Sanitary", "Nos"),
	("PLB-TANK-2000", "Plastic water tank 2000 L", "Plumbing and Sanitary", "Nos"),
	("PLB-WC", "Toilet suite with cistern", "Plumbing and Sanitary", "Set"),
	("PLB-SQUAT", "Squat toilet pan", "Plumbing and Sanitary", "Nos"),
	("PLB-BASIN", "Wash basin with pedestal", "Plumbing and Sanitary", "Set"),
	("PLB-SINK", "Stainless kitchen sink, single bowl", "Plumbing and Sanitary", "Nos"),
	("PLB-SHOWER", "Shower mixer set", "Plumbing and Sanitary", "Set"),
	# Electrical
	("ELE-CABLE-1.5", "Electrical cable 1.5 mm2, 100 m roll", "Electrical", "Roll"),
	("ELE-CABLE-2.5", "Electrical cable 2.5 mm2, 100 m roll", "Electrical", "Roll"),
	("ELE-CABLE-4", "Electrical cable 4 mm2, 100 m roll", "Electrical", "Roll"),
	("ELE-CABLE-6", "Electrical cable 6 mm2, 100 m roll", "Electrical", "Roll"),
	("ELE-CONDUIT-20", "PVC conduit 20 mm x 3 m", "Electrical", "Nos"),
	("ELE-CONDUIT-25", "PVC conduit 25 mm x 3 m", "Electrical", "Nos"),
	("ELE-BACKBOX", "Switch and socket back box", "Electrical", "Nos"),
	("ELE-SWITCH-1G", "Light switch, one gang", "Electrical", "Nos"),
	("ELE-SWITCH-2G", "Light switch, two gang", "Electrical", "Nos"),
	("ELE-SOCKET", "Double socket outlet 13 A", "Electrical", "Nos"),
	("ELE-DB-12", "Distribution board, 12 way", "Electrical", "Nos"),
	("ELE-MCB-16", "Circuit breaker (MCB) 16 A", "Electrical", "Nos"),
	("ELE-MCB-32", "Circuit breaker (MCB) 32 A", "Electrical", "Nos"),
	("ELE-RCD", "Residual current device 40 A, 30 mA", "Electrical", "Nos"),
	("ELE-LIGHT", "LED ceiling light", "Electrical", "Nos"),
	("ELE-EARTH-ROD", "Earth rod with clamp", "Electrical", "Nos"),
	# Doors and windows
	("DWN-DOOR-STEEL", "Steel entrance door with frame, 0.9 x 2.1 m", "Doors and Windows", "Nos"),
	("DWN-DOOR-WOOD", "Interior wooden door with frame, 0.8 x 2.1 m", "Doors and Windows", "Nos"),
	("DWN-WINDOW-ALU", "Aluminium sliding window", "Doors and Windows", "Square Meter"),
	("DWN-GLASS", "Clear glass 5 mm", "Doors and Windows", "Square Meter"),
	("DWN-GRILLE", "Steel window grille", "Doors and Windows", "Square Meter"),
	("DWN-LOCK", "Mortice lock set", "Doors and Windows", "Set"),
	("DWN-HINGE", "Butt hinges 100 mm", "Doors and Windows", "Pair"),
	("DWN-HANDLE", "Door handle set", "Doors and Windows", "Set"),
	# Hardware and fixings
	("HDW-SCREW", "Wood screws, box of 200", "Hardware and Fixings", "Box"),
	("HDW-PLUG", "Wall plugs, box of 100", "Hardware and Fixings", "Box"),
	("HDW-ANCHOR", "Expansion anchor bolts M10, box of 50", "Hardware and Fixings", "Box"),
	("HDW-SILICONE", "Silicone sealant cartridge", "Hardware and Fixings", "Nos"),
)


def catalogue_problems(items=ITEMS, groups=GROUPS, uoms=UOMS):
	"""What is wrong with the list; empty when every row can be created as given."""
	problems = []
	seen_codes, seen_names = set(), set()
	for code, name, group, uom in items:
		if code in seen_codes:
			problems.append(f"{code}: item code is listed twice")
		if name.lower() in seen_names:
			problems.append(f"{code}: item name '{name}' is listed twice")
		seen_codes.add(code)
		seen_names.add(name.lower())
		if group not in groups:
			problems.append(f"{code}: unknown group '{group}'")
		elif not code.startswith(groups[group] + "-"):
			problems.append(f"{code}: code does not start with {groups[group]}-")
		if uom not in uoms:
			problems.append(f"{code}: unknown unit '{uom}'")
		if len(code) > 140 or len(name) > 140:
			problems.append(f"{code}: code or name longer than 140 characters")
	return problems
