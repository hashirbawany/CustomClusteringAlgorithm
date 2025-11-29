#Enter the folder path that contains the excel file and where you want to store graphs
path=(r"C:\Users\hashi\OneDrive - Higher Education Commission\Desktop\Job Work\DIME\Handicap randomization")






#Packages
import pandas as pd
import matplotlib.pyplot as plt
import seaborn as sns
import numpy as np
from matplotlib.patches import Rectangle
from math import radians, sin, cos, sqrt, atan2
import geopandas as gpd
import matplotlib.pyplot as plt
import contextily as cx
from shapely.geometry import Point
import folium
import os 
import subprocess



#pip install tabulate


# 1. General things

# The heirarchy of geographies is Department --> Commune -->
# Section communale (communal_section) --> Nom de la Localite (locality_name)
# Both Jeremie and Macranc are within the GRAND ANSE department
# Jeremi and Marfranc are themselves communes



# 2. Loading jeremie data
file_name = "jeremie_marfranc unlocked.xlsx"
full_path = os.path.join(path, file_name)
df_jeremie = pd.read_excel(full_path)

#df_jeremie = pd.read_excel(r"C:\Users\hashi\OneDrive - Higher Education Commission\Desktop\DIME\Handicap randomization\jeremie_marfranc unlocked.xlsx")
df_jeremie.dtypes
df_jeremie['key'].is_unique
# Not uniquely identified by key


# 3. Renaming the columns to english
df_jeremie.rename(columns={
    "key": "key",
    "identifiant": "id",
    "Beneficiaire_PSARA": "psara_beneficiary",
    "Departement": "department",
    "Commune": "commune",
    "Section communale": "communal_section",
    "Nom de la Localite": "locality_name",
    "Milieu de residence": "residence_type",
    "Latitude": "latitude",
    "Longitude": "longitude",
    "Altitude": "altitude",
    "Accuracy": "gps_accuracy",
    "Nom du chef de ménage": "head_last_name",
    "Prénom du chef de ménage": "head_first_name",
    "Surnom du chef de ménage": "head_nickname",
    "Téléphone1": "phone1",
    "Téléphone2": "phone2",
    "prenom": "individual_first_name",
    "nom": "individual_last_name",
    "sexe": "gender",
    "date": "interview_date",
    "Age01JANV25": "age_on_01jan2025",
    "relation": "relationship_to_head",
    "statut": "status",
    "NIF": "national_id",
    "vision": "vision_difficulty",
    "audition": "hearing_difficulty",
    "articulation": "speech_difficulty",
    "auto_soins": "self_care_difficulty",
    "Haiti's deprivations and Vulnerability index": "vulnerability_index",
    "Vulnerability": "vulnerability_status",
    "Présence d'au moins une maladie chronique": "has_chronic_disease",
    "Présence de handicap": "has_disability",
    "Difficulté à voir malgré l'aide de lunettes": "vision_issue_with_glasses",
    "Difficulté à entendre malgré l'utilisation de prothèses auditives": "hearing_issue_with_aid",
    "Problème d'articulation/Difficulté à parler correctement": "speech_or_articulation_issue",
    "Difficulté avec les auto-soins": "self_care_issue",
    "autres": "other"
}, inplace=True)

df_jeremie.columns



# 4. Cleaning Communal Section 

counts = df_jeremie['communal_section'].value_counts()
# All of them are unique entried

df_jeremie['communal_section'].nunique() #7
# We cant use this since only 7 sections in jeremie & 3 in Macdranc

# 4.1 Creating table
table = counts.reset_index()
table.columns = ['Communal Section', 'Count']




# 5. Cleaning locality_name
df_jeremie['locality_name'].nunique()
#135

df_jeremie_locality=(df_jeremie['locality_name'].value_counts().reset_index())['locality_name'].values
# Some repetions


# 5.1. Removing repetions 
# 5.1.1. Mapping Names
name_map = {
    'FONDS ROUG': 'FONDS ROUGE',
    'FONDS ROUGE DAHARE': 'FONDS ROUGE DAHERE',
    'FOND ROUGE TORBECK': 'FONDS ROUGE TORBECK',
    'MAGON': 'MARGON',
    'gratineau': 'GATINEAU',
    'GATINO': 'GATINEAU',
    'CASTIYON': 'CASTILLON',
    'KASTIYON': 'CASTILLON',
    'MATINO': 'MATIN',
    'PLASNEG': 'PLAS NEG',
    'LABONB': 'LA BONB',
    'LABOMB': 'LA BONB',
    #'LABASTILLE': 'LA BONB',  
    'MONCLAIR2': 'MONCLAIR',
    'DAVI': 'DAVID',
    'KAYALA': 'KAY ALA',
    'KAY DURI': 'KAY DIRI',
}


# 5.1.2 Standardize locality names 
df_jeremie['locality_name_cleaned'] = df_jeremie['locality_name'].apply(
    lambda x: name_map.get(str(x).strip().upper(), x)
)

# 5.1.3 results
df_jeremie['locality_name_cleaned'].nunique()
# 120 --> we removed 15 repeated values

counts = df_jeremie['locality_name_cleaned'].value_counts(dropna=False)
table = counts.reset_index()
table.columns = ['Locality Name', 'Count']
table.to_csv(f"{path}\\locality_counts.csv", index=False)



# 5.2 removing NAs
df_jeremie['locality_name_cleaned'].isna().sum() #81 missing values

# 5.2.1 Assinging unique NA ids
df_jeremie.loc[df_jeremie['locality_name_cleaned'].isna(), 'locality_name_na'] = (
    'NA_' + 
    df_jeremie.loc[df_jeremie['locality_name_cleaned'].isna(), 'key'].astype(str) + '_' +
    df_jeremie.loc[df_jeremie['locality_name_cleaned'].isna()]
        .groupby('key')
        .cumcount()
        .add(1)
        .astype(str)
)

# 5.2.2 Splitting data into 2 
df_known = df_jeremie[df_jeremie['locality_name_cleaned'].notna()]
df_missing = df_jeremie[df_jeremie['locality_name_cleaned'].isna()]

# 5.2.3 Defining neighborhood
lat_delta = 0.002
lon_delta = 0.002

# 5.2.4 finding neighbors
def find_neighbors(lat, lon):
    mask = (
        df_known['latitude'].between(lat - lat_delta, lat + lat_delta) &
        df_known['longitude'].between(lon - lon_delta, lon + lon_delta)
    )
    return df_known.loc[mask, 'locality_name_cleaned'].unique().tolist()

# 5.2.5 report closes neighbor for each missing
df_jeremie['neighbor_localities'] = df_jeremie.apply(
    lambda r: find_neighbors(r['latitude'], r['longitude']), axis=1
)

(df_jeremie['neighbor_localities'].astype(str) == '[]').sum()
# 53/81 doesnt have close neighbors


# 5.2.6 Finding the closest neighbor

coords = (
    df_known
      .drop_duplicates(subset='locality_name_cleaned')
      .set_index('locality_name_cleaned')[['latitude','longitude']]
)

# function for finding distance by inputting lat and long
def haversine(lat1, lon1, lat2, lon2):
    R = 6371.0
    φ1, φ2 = radians(lat1), radians(lat2)
    Δφ = radians(lat2 - lat1)
    Δλ = radians(lon2 - lon1)
    a = sin(Δφ/2)**2 + cos(φ1)*cos(φ2)*sin(Δλ/2)**2
    c = 2 * atan2(sqrt(a), sqrt(1-a))
    return R * c

# function for applying haversince and fincding distance to neigbor
def compute_distances(row):
    dists = []
    for neigh in row['neighbor_localities']:
        try:
            lat2, lon2 = coords.loc[neigh]
            d = haversine(row['latitude'], row['longitude'], lat2, lon2)
        except KeyError:
            d = np.nan
        dists.append(d)
    return dists

df_jeremie['dist_to_neigh'] = df_jeremie.apply(compute_distances, axis=1)

# Finding the  closest neighbor
def pick_closest(row):
    dists = row['dist_to_neigh']
    if not dists: 
        return pd.Series([np.nan, None])
    # find index of the min (ignoring NaNs)
    idx = int(np.nanargmin(dists))
    return pd.Series([dists[idx], row['neighbor_localities'][idx]])

df_jeremie[['min_dist_km','closest_neigh']] = df_jeremie.apply(pick_closest, axis=1)

# Replacing NA with closest neighbors
df_jeremie['replace'] = (
    df_jeremie['locality_name_cleaned'].isna() & df_jeremie['closest_neigh'].notna()
).astype(int)

df_jeremie.loc[df_jeremie['replace'] == 1, 'locality_name_cleaned'] = (
    df_jeremie.loc[df_jeremie['replace'] == 1, 'closest_neigh']
)

# 5.2.7. Checking results
df_jeremie['locality_name_cleaned'].isna().sum() #81 --> 53 





# Average distance of replaced NA and Neighbor
df_jeremie.loc[df_jeremie['replace'] == 1, 'min_dist_km'].mean()

df_jeremie_tab_locality=df_jeremie['locality_name_cleaned'].value_counts(dropna=False).reset_index()
df_jeremie_tab_locality[df_jeremie_tab_locality['count'] > 2]
# Previously  17 localities have count>3 & 26 have count >2
# Now 20 localities have count>3 & 31 have count >2

counts2 = df_jeremie['locality_name_cleaned'].value_counts(dropna=False)
table = counts2.reset_index()
table.columns = ['Locality Name', 'Count']
table.to_csv(f"{path}\\locality_counts_cleaned.csv", index=False)

# 5.2.8 Visualizing what neighborhoods look like

# I plotted NA and noticed that most of them were situated on the right quadrant
lat_min = 18.60
lon_min = -75

plt.figure(figsize=(10, 8))

# Plot known localities
sns.scatterplot(
    data=df_known,
    x='longitude',
    y='latitude',
    hue='locality_name_cleaned',
    palette='tab20',
    alpha=0.8,
    edgecolor='black',
    linewidth=0.3,
    legend=False
)

# Plot missing localities
sns.scatterplot(
    data=df_missing,
    x='longitude',
    y='latitude',
    color='black',
    marker='X',
    s=80,
    label='Missing locality'
)

# Draw dashed squares around each missing point
ax = plt.gca()
for _, row in df_missing.iterrows():
    blx = row['longitude'] - lon_delta   # bottom-left x
    bly = row['latitude']  - lat_delta   # bottom-left y
    square = Rectangle(
        (blx, bly),
        width=2 * lon_delta,
        height=2 * lat_delta,
        edgecolor='black',
        facecolor='none',
        linestyle='--',
        linewidth=1
    )
    ax.add_patch(square)

# Finalize
plt.title("Known vs. Missing Localities with Square Neighborhoods", fontsize=14)
plt.xlabel("Longitude")
plt.ylabel("Latitude")
plt.tight_layout()
plt.show()




# 6. Calculating average distance from centroid

centroid_lat = df_jeremie['latitude'].mean()
centroid_lon = df_jeremie['longitude'].mean()


# Applying haversine formula
df_jeremie['distance_to_centroid_km'] = df_jeremie.apply(
    lambda row: haversine(row['latitude'], row['longitude'], centroid_lat, centroid_lon),
    axis=1
)

average_distance = df_jeremie['distance_to_centroid_km'].mean()
# 7.8 km

df_jeremie['distance_to_centroid_km'].max()
# 19.2 Km



# 7. Calculating avg distance from centroid for each communal_section

centroids = df_jeremie.groupby('communal_section')[['latitude', 'longitude']].mean().reset_index()
centroids.columns = ['communal_section', 'centroid_lat', 'centroid_lon']

df_jeremie = df_jeremie.merge(centroids, on='communal_section', how='left')

df_jeremie['distance_to_communal_centroid_km'] = df_jeremie.apply(
    lambda row: haversine(row['latitude'], row['longitude'], row['centroid_lat'], row['centroid_lon']),
    axis=1
)

avg_distances = df_jeremie.groupby('communal_section')['distance_to_communal_centroid_km'].mean()

table = avg_distances.reset_index()
table.columns = ['Communal Section', 'Average Distance to Centroid (km)']
table.to_csv(f"{path}\\avg_distance_by_communal_section.csv", index=False)




# 8. Calculating avg distance from centroid for each Locality name
locality_centroids = df_jeremie.groupby('locality_name_cleaned')[['latitude', 'longitude']].mean().reset_index()
locality_centroids.columns = ['locality_name_cleaned', 'centroid_lat_local', 'centroid_lon_local']

df_jeremie = df_jeremie.merge(locality_centroids, on='locality_name_cleaned', how='left')

df_jeremie['distance_to_locality_centroid_km'] = df_jeremie.apply(
    lambda row: haversine(row['latitude'], row['longitude'], row['centroid_lat_local'], row['centroid_lon_local']),
    axis=1
)

avg_distances_local = df_jeremie.groupby('locality_name_cleaned')['distance_to_locality_centroid_km'].mean()

# Count how many points each locality has
locality_counts = df_jeremie['locality_name_cleaned'].value_counts(dropna=False)
valid_localities = locality_counts[locality_counts > 2].index
filtered_avg_distances = avg_distances_local.loc[avg_distances_local.index.isin(valid_localities)].reset_index()
filtered_avg_distances.columns = ['Locality Name', 'Average Distance to Centroid (km)']
filtered_avg_distances = filtered_avg_distances.sort_values(by='Average Distance to Centroid (km)', ascending=False)
print(filtered_avg_distances.to_string(index=False))

# 8.1. Avg of the avg distance for localities with > 3 count
overall_avg = filtered_avg_distances['Average Distance to Centroid (km)'].mean() 

# 9. Making interactive map

gdf = gpd.GeoDataFrame(
    df_jeremie,
    geometry=gpd.points_from_xy(df_jeremie['longitude'], df_jeremie['latitude']),
    crs='EPSG:4326'  # WGS84
)

# Plot with basemap
gdf = gdf.to_crs(epsg=4326)

# Initialize the map at the center of your points
center = [gdf.geometry.y.mean(), gdf.geometry.x.mean()]
m = folium.Map(location=center, zoom_start=12)

# Add points
for _, row in gdf.iterrows():
    folium.CircleMarker(
        location=[row.geometry.y, row.geometry.x],
        radius=5,
        popup=row['locality_name'],
        color='blue',
        fill=True
    ).add_to(m)

# Show map
file_name = "interactive_map_jeremie.html"
full_path = os.path.join(path, file_name)
m.save(full_path)

subprocess.run(["streamlit", "run", "your_app.py"])




# Saving results
df_jeremie.to_csv(f"{path}\\df_jeremie_cleaned.csv", index=False)




















#Loading Marfranc data
file_name = "jeremie_marfranc unlocked.xlsx"
full_path = os.path.join(path, file_name)
df_marfranc = pd.read_excel(full_path, sheet_name="Marfranc")

df_marfranc.dtypes
df_marfranc['key'].is_unique
# Not uniquely identified by key


# 3. Renaming the columns to english
df_marfranc.rename(columns={
    "key": "key",
    "identifiant": "id",
    "Beneficiaire_PSARA": "psara_beneficiary",
    "Departement": "department",
    "Commune": "commune",
    "Section communale": "communal_section",
    "Nom de la Localite": "locality_name",
    "Milieu de residence": "residence_type",
    "Latitude": "latitude",
    "Longitude": "longitude",
    "Altitude": "altitude",
    "Accuracy": "gps_accuracy",
    "Nom du chef de ménage": "head_last_name",
    "Prénom du chef de ménage": "head_first_name",
    "Surnom du chef de ménage": "head_nickname",
    "Téléphone1": "phone1",
    "Téléphone2": "phone2",
    "prenom": "individual_first_name",
    "nom": "individual_last_name",
    "sexe": "gender",
    "date": "interview_date",
    "Age01JANV25": "age_on_01jan2025",
    "relation": "relationship_to_head",
    "statut": "status",
    "NIF": "national_id",
    "vision": "vision_difficulty",
    "audition": "hearing_difficulty",
    "articulation": "speech_difficulty",
    "auto_soins": "self_care_difficulty",
    "Haiti's deprivations and Vulnerability index": "vulnerability_index",
    "Vulnerability": "vulnerability_status",
    "Présence d'au moins une maladie chronique": "has_chronic_disease",
    "Présence de handicap": "has_disability",
    "Difficulté à voir malgré l'aide de lunettes": "vision_issue_with_glasses",
    "Difficulté à entendre malgré l'utilisation de prothèses auditives": "hearing_issue_with_aid",
    "Problème d'articulation/Difficulté à parler correctement": "speech_or_articulation_issue",
    "Difficulté avec les auto-soins": "self_care_issue",
    "autres": "other"
}, inplace=True)

df_marfranc.columns



# 4. Cleaning Communal Section 

df_marfranc['communal_section'].value_counts()
# All of them are unique entried

df_marfranc['communal_section'].nunique() #3
# We cant use this since only 7 sections in jeremie & 3 in Macdranc



# 5. Cleaning locality_name
df_marfranc['locality_name'].nunique()
#57

df_marfranc_locality=(df_marfranc['locality_name'].value_counts().reset_index())['locality_name'].values
# Some repetions

table = df_marfranc['locality_name'].value_counts(dropna=False).reset_index()
table.columns = ['Locality Name', 'Count']
table.to_csv(f"{path}\\marfranc_locality_counts.csv", index=False)


# 5.1. Removing repetions 
# 5.1.1. Mapping Names
name_map_mcfranc = {
    'RAVINE CHARLE': 'RAVINE CHARLES',
    'LORI': 'LORY',
    'BELVI': 'BELLEVUE',  
    'GONDYE': 'GONDAYE',
    'MAFRANC': 'MARFRANC',
    'TESYE': 'TESSIER',
    'ZILblanch': 'ZILBLANCH',
    'RAVIN BLANCH': 'RAVINE BLANCHE',
    'LASISSE': 'LASSISE',
    'FOUACHE2': 'FOUACHE',  
}


# 5.1.2 Standardize locality names 
df_marfranc['locality_name_cleaned'] = df_marfranc['locality_name'].apply(
    lambda x: name_map_mcfranc.get(str(x).strip().upper(), x)
)

# 5.1.3 results
df_marfranc['locality_name_cleaned'].nunique()
# 57 -->49 we removed 8 repeated values


# 5.2 removing NAs
df_marfranc['locality_name_cleaned'].isna().sum() #10


# 5.2.1 Splitting data into 2 
df_known_mcfranc = df_marfranc[df_marfranc['locality_name_cleaned'].notna()]
df_missing_mcfranc = df_marfranc[df_marfranc['locality_name_cleaned'].isna()]

# 5.2.2 Defining neighborhood
lat_delta = 0.002
lon_delta = 0.002

# 5.2.3 finding neighbors
def find_neighbors(lat, lon):
    mask = (
        df_known_mcfranc['latitude'].between(lat - lat_delta, lat + lat_delta) &
        df_known_mcfranc['longitude'].between(lon - lon_delta, lon + lon_delta)
    )
    return df_known_mcfranc.loc[mask, 'locality_name_cleaned'].unique().tolist()

# 5.3.5 report closes neighbor for each missing
df_marfranc['neighbor_localities'] = df_marfranc.apply(
    lambda r: find_neighbors(r['latitude'], r['longitude']), axis=1
)

(df_marfranc['neighbor_localities'].astype(str) == '[]').sum()
# 1/10 doesnt have close neighbors


# 5.3.5 Finding the closest neighbor

coords = (
    df_known_mcfranc
      .drop_duplicates(subset='locality_name_cleaned')
      .set_index('locality_name_cleaned')[['latitude','longitude']]
)


df_marfranc['dist_to_neigh'] = df_marfranc.apply(compute_distances, axis=1)

# Finding the  closest neighbor
df_marfranc[['min_dist_km','closest_neigh']] = df_marfranc.apply(pick_closest, axis=1)

# Replacing NA with closest neighbors
df_marfranc['replace'] = (
    df_marfranc['locality_name_cleaned'].isna() & df_marfranc['closest_neigh'].notna()
).astype(int)

df_marfranc.loc[df_marfranc['replace'] == 1, 'locality_name_cleaned'] = (
    df_marfranc.loc[df_marfranc['replace'] == 1, 'closest_neigh']
)

# 5.3.6. Checking results
df_marfranc['locality_name_cleaned'].isna().sum() #10 --> 1 

# Average distance of replaced NA and Neighbor
df_marfranc.loc[df_marfranc['replace'] == 1, 'min_dist_km'].mean()
#0.67km

df_marfranc['locality_name_cleaned'].value_counts()
df_marfranc_tab_locality=df_marfranc['locality_name_cleaned'].value_counts(dropna=False).reset_index()
df_marfranc_tab_locality[df_marfranc_tab_locality['count'] > 2]
#Previously  9 localities have count>3 & 13 have count >2

table = df_marfranc['locality_name_cleaned'].value_counts(dropna=False).reset_index()
table.columns = ['Locality Name', 'Count']
table.to_csv(f"{path}\\marfranc_locality_counts_cleaned.csv", index=False)



# 5.3.7 Visualizing what neighborhoods look like

# I plotted NA and noticed that most of them were situated on the right quadrant
lat_min = 18.60
lon_min = -75

plt.figure(figsize=(10, 8))

# Plot known localities
sns.scatterplot(
    data=df_known_mcfranc,
    x='longitude',
    y='latitude',
    hue='locality_name_cleaned',
    palette='tab20',
    alpha=0.8,
    edgecolor='black',
    linewidth=0.3,
    legend=False
)

# Plot missing localities
sns.scatterplot(
    data=df_missing_mcfranc,
    x='longitude',
    y='latitude',
    color='black',
    marker='X',
    s=80,
    label='Missing locality'
)

# Draw dashed squares around each missing point
ax = plt.gca()
for _, row in df_missing_mcfranc.iterrows():
    blx = row['longitude'] - lon_delta   # bottom-left x
    bly = row['latitude']  - lat_delta   # bottom-left y
    square = Rectangle(
        (blx, bly),
        width=2 * lon_delta,
        height=2 * lat_delta,
        edgecolor='black',
        facecolor='none',
        linestyle='--',
        linewidth=1
    )
    ax.add_patch(square)

# Finalize
plt.title("Known vs. Missing Localities with Square Neighborhoods", fontsize=14)
plt.xlabel("Longitude")
plt.ylabel("Latitude")
plt.tight_layout()
plt.show()




# 6. Calculating average distance from centroid

centroid_lat = df_marfranc['latitude'].mean()
centroid_lon = df_marfranc['longitude'].mean()


# Applying haversine formula
df_marfranc['distance_to_centroid_km'] = df_marfranc.apply(
    lambda row: haversine(row['latitude'], row['longitude'], centroid_lat, centroid_lon),
    axis=1
)

average_distance = df_marfranc['distance_to_centroid_km'].mean()
# 4.7 km

df_marfranc['distance_to_centroid_km'].max()
# 10.17 Km



# 7. Calculating avg distance from centroid for each communal_section

centroids = df_marfranc.groupby('communal_section')[['latitude', 'longitude']].mean().reset_index()
centroids.columns = ['communal_section', 'centroid_lat', 'centroid_lon']

df_marfranc = df_marfranc.merge(centroids, on='communal_section', how='left')

df_marfranc['distance_to_communal_centroid_km'] = df_marfranc.apply(
    lambda row: haversine(row['latitude'], row['longitude'], row['centroid_lat'], row['centroid_lon']),
    axis=1
)

avg_distances = df_marfranc.groupby('communal_section')['distance_to_communal_centroid_km'].mean()



# 8. Calculating avg distance from centroid for each Locality name
locality_centroids = df_marfranc.groupby('locality_name_cleaned')[['latitude', 'longitude']].mean().reset_index()
locality_centroids.columns = ['locality_name_cleaned', 'centroid_lat_local', 'centroid_lon_local']

df_marfranc = df_marfranc.merge(locality_centroids, on='locality_name_cleaned', how='left')

df_marfranc['distance_to_locality_centroid_km'] = df_marfranc.apply(
    lambda row: haversine(row['latitude'], row['longitude'], row['centroid_lat_local'], row['centroid_lon_local']),
    axis=1
)

avg_distances_local = df_marfranc.groupby('locality_name_cleaned')['distance_to_locality_centroid_km'].mean()

# Count points per locality
locality_counts = df_marfranc['locality_name_cleaned'].value_counts(dropna=False)

# Keep only those with >3 points
valid_localities = locality_counts[locality_counts > 2].index
filtered_avg_distances = avg_distances_local.loc[avg_distances_local.index.isin(valid_localities)].reset_index()
filtered_avg_distances.columns = ['Locality Name', 'Average Distance to Centroid (km)']
filtered_avg_distances = filtered_avg_distances.sort_values(by='Average Distance to Centroid (km)', ascending=False)
print(filtered_avg_distances.to_string(index=False))
overall_avg = filtered_avg_distances['Average Distance to Centroid (km)'].mean()



# 9. Making interactive map

gdf = gpd.GeoDataFrame(
    df_marfranc,
    geometry=gpd.points_from_xy(df_marfranc['longitude'], df_marfranc['latitude']),
    crs='EPSG:4326'  # WGS84
)

# Plot with basemap
gdf = gdf.to_crs(epsg=4326)

# Initialize the map at the center of your points
center = [gdf.geometry.y.mean(), gdf.geometry.x.mean()]
m = folium.Map(location=center, zoom_start=12)

# Add points
for _, row in gdf.iterrows():
    folium.CircleMarker(
        location=[row.geometry.y, row.geometry.x],
        radius=5,
        popup=row['locality_name'],
        color='blue',
        fill=True
    ).add_to(m)

# Show map
file_name = "interactive_map_marfranc.html"
full_path = os.path.join(path, file_name)
m.save(full_path)




#10. Saving results
df_marfranc.to_csv(f"{path}\\df_marfranc_cleaned.csv", index=False)




#Joining both files
df_combined = pd.concat([df_jeremie, df_marfranc], ignore_index=True)
df_combined.to_csv(f"{path}\\df_combined_cleaned.csv", index=False)



