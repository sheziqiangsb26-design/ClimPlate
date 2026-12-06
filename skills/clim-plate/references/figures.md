# Map design and evidence

- Use one study scope, unit and color scale for all years of each index. Different indices may use separate, labeled legends. Automatic scales cover all valid map years. The final limits are saved in the style snapshot.
- Display native cell values and clip the drawing at the polygon boundary. Weight regional means by the area of overlap between each cell and the polygon. Report the valid area fraction.
- Use a georeferenced DEM or a reusable 0–1 hillshade with `--hillshade`. Set its mask with `--terrain-boundary`. The locator and detail views omit terrain. Put the vector north arrow and alternating scale segments in clear space inside each thematic map frame. Scale length is calibrated at the latitude where the bar is placed. The renderer checks positions against the map frame, thematic boundary and map overlays before export.
- Preview exports lightweight PNGs. Panel mode exports PNG, PDF and SVG. Single mode exports one PNG per year. Both mode combines the final outputs.
- Use the saved figure_evidence.json and style.json to redraw using the original calculation manifest and polygon. The renderer verifies the calculated grid file's hash.

The standard water palette goes from pale green to teal and deep blue in descending luminance. A separate ochre-to-red scale is available for ordered exposure values. Pick a palette by meaning and inspect it at print size. Keep the minimum, maximum and area-weighted mean in the data table. A coverage label appears above a panel only when coverage is incomplete.

Add `locator` (a broader orientation inset) and `zoom` (a shared detail window) to the style JSON when the study needs both spatial scales. Bounding boxes are `[west, south, east, north]` in WGS 84, and the detail box must lie inside the main view. The locator highlights the full study polygon. Each detail view uses the same native raster, color scale and time period as its main panel.

```json
{
  "palette_id": "water_sequential",
  "locator": {"bbox": [9.99, 44.99, 10.24, 45.23], "label": "Study location"},
  "zoom": {"bbox": [10.065, 45.073, 10.16, 45.123], "label": "Central basin detail", "scale_km": 1}
}
```

Merge these fields into an existing style JSON. With `--context boundaries.geojson`, feature properties `kind: district` or `kind: township` render administrative lines. The optional `wall` line and `heritage` point symbols provide reference overlays. Context data must use WGS 84 and have a documented source.

`frame_bbox` can show a broader administrative map without changing the study area or statistics. It must contain the study polygon. `--terrain-boundary` accepts a WGS 84 GeoJSON Polygon, MultiPolygon or one Feature containing either geometry. Thematic values continue to be clipped to the study polygon. Use the [focus layout](prepared-maps.md) when the smaller area is the subject and the broader area only provides orientation. Layout checks reject furniture overlap and page overflow. Use the approved figure width, keep symbol and color legends visually distinct, and review the exported PDF at its target size.

English templates use Matplotlib's packaged font stack. For Chinese figures, use a zh style and pass an installed Chinese font with the font option. [Nature research figure guide](https://research-figure-guide.nature.com/figures/building-and-exporting-figure-panels/)
