# Maps from already-computed data

Create a [conversation session](choices.md) with `"prepared":true` and the region, input manifest and proposed style paths. The state helper passes the matching confirmation receipt to the renderer. For an explicitly authorized automatic run, the renderer accepts `--unattended "the user's automatic-run instruction"`. The input describes ordered, single-band GeoTIFFs with a common, unrotated native EPSG:4326 grid.

```json
{"method":"Rx5d","unit":"mm","rasters":[{"year":2021,"path":"rx5d_2021.tif"}]}
```

Paths are relative to the input JSON. The renderer preserves pixel values and NoData, and saves a SHA-256 for each raster. If the ready raster uses another grid, prepare a GIS export explicitly. Retain exact class codes using nearest-neighbor for categorical data and document any reprojection.

Use a continuous color scale by keeping classification unset. For already classified maps put the classes in a separate JSON file or directly in the style. Supply either numeric thresholds, or code definitions:

```json
{"mode":"breaks","breaks":[40,80,120,180],"labels":["40–<80","80–<120","120–180"],"colors":["#e8f2da","#7cbdb6","#224e70"]}
```

```json
{"mode":"codes","codes":[1,2,3],"labels":["Low","Medium","High"],"colors":["#e8f2da","#7cbdb6","#224e70"]}
```

With thresholds each lower bound is inclusive and each upper bound is exclusive, except for the final upper bound. Code values are matched exactly. The file may include a provenance field. The renderer stops for an unmapped code or an uncovered numeric range. It keeps the raw grid, saves the resolved style, and exports area by class. Ordinal codes do not receive an arithmetic mean. Transcribe a supplied table, legend image or standard into this JSON before rendering. Keep the source and numeric units beside the rules, and check the order of the supplied classes. Use `palette_id` for a named continuous palette or save an ordered `palette` of hex colors in the style. Remove `palette_id` to apply a custom continuous palette. A classified map takes colors directly from its class definitions.

Select `"layout":"focus"` for a local primary map with an optional broader locator in the right rail. Supply the actual study polygon, a broader locator bounding box, and named site coordinates with sources if relevant. The locator shows the main map's viewport in red. Give each site a `name`, `coordinates` in longitude-latitude order, and a `source`. Use `"site_labels":"direct"` for names on the map with optional `[x, y]` offsets in points. The default uses numbered markers and a sidebar key. A precomputed hillshade can be supplied as a 0–1 GeoTIFF with `--hillshade`. Add `--terrain-boundary` for a vector display mask. Use a city overview without a locator when its orientation is already clear, or use the parallel overview-and-detail layout when a crop of the same theme needs magnification.

The scale bar uses four alternating black-white segments. Both it and the north arrow stay inside the thematic map frame. The scale uses the WGS 84 parallel at the bar's latitude. The midpoint label is included when the printed bar is at least 12 mm long. Unit km is printed once. Check the map keys against the frame and review the map for collisions before delivery. For a named township, use the complete administrative feature for clipping and statistics. Set the view independently in the style.

If layout checks fail, adjust the saved style. Shorten labels without changing their meaning, use fewer graticule ticks, give the map more page width, or switch crowded site labels to numbered markers. Read the diagnostic, rerender with the same data and thresholds, then inspect the actual exported preview. Keep classification and palette choices in the saved style to redraw without repeating the research intake or index calculation.
