# Region profiles

One JSON file per city or county area (`<name>.json`, for example `city-st.json`), so a new city is one file and no
code. `demo_run.py`, `records.py`, `hazards.py` and `pm.py features` take `--profile NAME` (this folder) or
`--profile PATH`. No profile ships with the repository: write one for your area with the checklist below, check it,
and keep it here or next to your jobs.

A profile holds public endpoints and explicit field lists only: never an address, a parcel id, a house coordinate or
a person's name. Check every profile before use (exit 0 = valid; the same check runs in
`tests/test_regions.py` on every `*.json` in this folder):

```bash
cd property-model-pipeline && python3 -m propmodel.regions --check references/regions/<name>.json
```

## Schema

The full schema, the layer roles and the per-layer extras the stages read are in the docstring of
`propmodel/regions.py`. In short:

```json
{
  "name": "city-st", "title": "City, ST", "checked": "YYYY-MM-DD", "state": "ST",
  "counties": ["County A"],
  "never_global": ["FIELD"],
  "layers": {
    "parcels": {
      "url": "https://<host>/arcgis/rest/services/<service>/MapServer/<n>",
      "role": "parcel",
      "match": ["point"],
      "out_fields": ["OBJECTID", "PARCEL_KEY_FIELD", "ACRES"],
      "never": ["OWNER_NAME_FIELD"],
      "map": {"lot_acres": "ACRES"}
    }
  },
  "county_sources": {"County A": {"match_values": ["COUNTY A"], "layers": {}}},
  "hazards": {"wfo": ["XXX"], "layers": {}},
  "lidar": {"dataset": "<3DEP or state dataset>", "year": 2020},
  "ortho": {"url": "https://<host>/.../ImageServer/exportImage", "attribution": "<owner of the imagery>"}
}
```

`out_fields` is always an explicit list: never `"*"`, and no name, mailing-address or free-text field. List a
layer's dangerous fields in `never` so a later edit cannot add them back.

## New city checklist

Follow "A new city or state" in `../data-sources.md` (about 20 minutes):

1. Find the local parcel, assessor, permit, footprint / LOD2, planimetric (paving, sidewalks, curbs) and LiDAR
   inventory layers. Find the city's ArcGIS host through one of its public web-app items, never by guessing host
   names. A source that needs a login, a token or a bot-wall workaround is "not publicly available": leave it out.
2. Write each layer with explicit `out_fields` and `never` lists, the county split (`county_sources`), the NWS
   office (`hazards.wfo`), the LiDAR dataset and year, and the orthophoto service with its attribution.
3. Run `--check` until it exits 0, then run the demo as normal.
