"""Rendering helpers for verified annual grids."""
import hashlib
import json

from matplotlib import patheffects
from matplotlib.colors import LightSource
import numpy as np
from osgeo import gdal


def load_panel(base, panel):
    path = base / panel["manifest"]
    manifest = json.loads(path.read_text(encoding="utf-8"))
    record = manifest["outputs"][panel["method"]]
    file = path.parent / record["file"]
    actual = hashlib.sha256(file.read_bytes()).hexdigest()
    if record["status"] != "done" or actual != record["sha256"]:
        raise ValueError(f"Invalid result or hash: {file}")
    with np.load(file,allow_pickle=False) as z:
        y, x, years, values = (z[k] for k in ("lat","lon","year","value"))
        unit=z["unit"].item()
    definition=record["definition"]
    return x,y,years,values,unit,actual,tuple(definition[k] for k in ("version","window","rule"))


def degrees(value, longitude):
    total=int(round(abs(value)*60))
    d,m=divmod(total,60)
    suffix=("E" if value>=0 else "W") if longitude else ("N" if value>=0 else "S")
    return f"{d}°{m:02d}′{suffix}" if m else f"{d}°{suffix}"


def scale_north(ax, extent, km):
    w,e,s,n=extent
    x=w+.07*(e-w)
    y=s+.11*(n-s)
    phi=np.radians(y)
    radius=6378137/np.sqrt(1-.00669437999014*np.sin(phi)**2)
    step=np.degrees(1000*km/(radius*np.cos(phi)))
    if step>.40*(e-w):
        raise ValueError("Scale bar too long for map")
    ax.plot([x,x+step],[y,y],color="white",lw=4.2,zorder=6,solid_capstyle="butt")
    for index in range(2):
        lo=x+index*step/2
        ax.plot([lo,lo+step/2],[y,y],color=("#172128" if index==0 else "#a5adb1"),
                lw=2.7,zorder=7,solid_capstyle="butt")
    for px,txt in ((x,"0"),(x+step,f"{km:g} km")):
        ax.text(px,y+.021*(n-s),txt,fontsize=6.5,ha="center",va="bottom",zorder=8,
                path_effects=[patheffects.withStroke(linewidth=1.5,foreground="white")])
    ax.annotate("",(.91,.92),(.91,.79),xycoords="axes fraction",
                arrowprops={"arrowstyle":"-|>","lw":.8,"color":"#20292f"},zorder=7)
    ax.text(.91,.925,"N",ha="center",va="bottom",transform=ax.transAxes,zorder=8,fontsize=7)


def hillshade(path, extent):
    gdal.UseExceptions()
    west, east, south, north = extent
    d = gdal.Warp("", str(path), format="MEM", dstSRS="EPSG:4326",
                  outputBounds=(west, south, east, north), width=400, height=370,
                  resampleAlg="bilinear", dstNodata=-9999)
    z = d.ReadAsArray().astype(float)
    z[z == -9999] = np.nan
    if not np.any(np.isfinite(z)):
        raise ValueError("DEM 没有覆盖试验窗口")
    dx = (east - west) / z.shape[1] * 111320 * np.cos(np.deg2rad((south + north) / 2))
    dy = (north - south) / z.shape[0] * 110900
    return LightSource(azdeg=315, altdeg=40).hillshade(z, dx=dx, dy=dy)
