# Map design and evidence

- Use one study scope, unit and color scale for all years of each index. Different indices may use separate, labeled legends. Automatic scales cover all valid map years. The final limits are saved in the style snapshot.
- Display native cell values and clip the drawing at the polygon boundary. Weight regional means by the area of overlap between each cell and the polygon. Report the valid area fraction.
- Use a georeferenced DEM when supplied. Treat muted terrain as context, with a subtle graticule, scale bar and north arrow. Check labels at the final print width.
- Preview exports lightweight PNGs. Panel mode exports PNG, PDF and SVG. Single mode exports one PNG per year. Both mode combines the final outputs.
- Use the saved figure_evidence.json and style.json to redraw using the original calculation manifest and polygon. The renderer verifies the calculated grid file's hash.

English templates use Matplotlib's packaged font stack. For Chinese figures, use a zh style and pass an installed Chinese font with the font option. [Nature research figure guide](https://research-figure-guide.nature.com/figures/building-and-exporting-figure-panels/)
