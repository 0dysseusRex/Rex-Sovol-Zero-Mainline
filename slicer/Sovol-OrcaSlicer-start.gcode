; Sovol Zero — Mainline Klipper start g-code
; For Orca Slicer / Creality Print (Sovol OEM fork)
;
; PRINT_START handles: homing, bed/chamber heat, load cell Z offset,
; eddy mesh, skew profile, and adaptive LINE_PURGE.
; Do NOT duplicate heat, home, purge, or extrude here.
;
; Enable "Exclude Objects" in the slicer for adaptive line purge placement.
;
; CHAMBER sets the chamber target (M141) without waiting. To wait for a
; minimum first (M191), a slicer with a minimal chamber temperature
; (OrcaSlicer 2.4.1 and later, not Sovol's fork) can add
; CHAMBER_MIN=[chamber_minimal_temperature]. The M191 Orca adds ahead of
; START_PRINT when "Activate temperature control" is ticked only sets the
; target: in a print, M191 waits only once START_PRINT has begun.

M117
START_PRINT BED=[bed_temperature_initial_layer_single] HOTEND=[nozzle_temperature_initial_layer] CHAMBER=[chamber_temperature]
SET_PRINT_STATS_INFO TOTAL_LAYER=[total_layer_count]
G90
