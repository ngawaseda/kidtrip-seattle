import pandas as pd
import geopandas as gpd

# libraries
library = gpd.read_file("data/raw/opendata/Seattle_Public_Library_3440329868292800526.geojson")

# parks 
parks_rec = pd.read_csv("data/raw/opendata/Seattle_Parks_And_Recreation_Park_Addresses_20261021.csv")
parks_rec = gpd.GeoDataFrame(parks_rec, geometry=gpd.points_from_xy(parks_rec['X Coord'], parks_rec['Y Coord']), crs = 2926)

# play areas
play_area = gpd.read_file("data/raw/opendata/Play_Area_-5283801391325964257.geojson")

# write to output
out_df = pd.concat([
    gpd.GeoDataFrame({"name": library['NAME'], "loc_type": "library",   "address": library['ADDRESS'], "geometry": library['geometry']}, crs=2926),
    gpd.GeoDataFrame({"name": play_area['PROPNAME'], "loc_type": "play_area", "address": play_area['ADDRESS'], "geometry": play_area['geometry']}, crs=2926),
    gpd.GeoDataFrame({"name": parks_rec['Name'], "loc_type": "park", "address": parks_rec['Address'], "geometry": parks_rec['geometry']}, crs=2926),
], ignore_index=True)

out_df.to_file("data/processed/opendata_libsParksPlayAreas.geojson", driver="GeoJSON")