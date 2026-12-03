"""Which zip code the demo is pre-computed for, and the local series that go with it.

To pre-compute another zip, add an entry here and run, in order:
    pull_places.py <zip>, pull_context.py <zip>, build_zip_layer.py <zip>, fetch_dynamic.py <zip>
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
    "94601": {
        "name": "Oakland", "city": "Oakland", "county_name": "Alameda", "place": "Alameda County, CA",
        "county": "06001", "laus_city": "LAUCT065300000000003", "cpi_food": "CUURS49BSAF11",
        "metro": "San Francisco–Oakland–Hayward metro",
    },
    "94577": {
        "name": "San Leandro", "city": "San Leandro", "county_name": "Alameda", "place": "Alameda County, CA",
        "county": "06001", "laus_city": "LAUCT066808400000003", "cpi_food": "CUURS49BSAF11",
        "metro": "San Francisco–Oakland–Hayward metro",
    },
    "94538": {
        "name": "Fremont", "city": "Fremont", "county_name": "Alameda", "place": "Alameda County, CA",
        "county": "06001", "laus_city": "LAUCT062600000000003", "cpi_food": "CUURS49BSAF11",
        "metro": "San Francisco–Oakland–Hayward metro",
    },
    "94541": {
        "name": "Hayward", "city": "Hayward", "county_name": "Alameda", "place": "Alameda County, CA",
        "county": "06001", "laus_city": "LAUCT063300000000003", "cpi_food": "CUURS49BSAF11",
        "metro": "San Francisco–Oakland–Hayward metro",
    },
    "94545": {
        "name": "Hayward", "city": "Hayward", "county_name": "Alameda", "place": "Alameda County, CA",
        "county": "06001", "laus_city": "LAUCT063300000000003", "cpi_food": "CUURS49BSAF11",
        "metro": "San Francisco–Oakland–Hayward metro",
    },
}
