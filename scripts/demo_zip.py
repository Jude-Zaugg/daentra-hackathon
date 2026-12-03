"""Which zip code the demo is pre-computed for, and the local series that go with it.

To pre-compute another zip, add an entry here and run, in order:
    pull_places.py <zip>, build_zip_layer.py <zip>, fetch_dynamic.py <zip>
"""
DEFAULT = "94544"
ZIPS = {
    "94544": {
        "name": "Hayward", "city": "Hayward", "county_name": "Alameda", "place": "Alameda County, CA",
        "county": "06001",                               # state + county FIPS code
        "laus_city": "LAUCT063300000000003",             # BLS unemployment series for Hayward city
        "cpi_food": "CUURS49BSAF11",                     # BLS food-at-home prices, San Francisco-Oakland-Hayward
        "metro": "San Francisco–Oakland–Hayward metro",
    },
}
