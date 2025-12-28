import streamlit as st
from streamlit_folium import st_folium
import folium
import numpy as np
import pandas as pd
from math import log10, sqrt, pow

# --- SAYFA AYARLARI ---
st.set_page_config(layout="wide", page_title="Neova CAT Modelling - vFinal")

# --- HAFIZA ---
if 'lat_center' not in st.session_state:
    st.session_state.lat_center = 40.74 
if 'lon_center' not in st.session_state:
    st.session_state.lon_center = 29.90

# --- FAY HATLARI ---
FAY_HATLARI = {
    "KAF - İzmit/Gölcük": [(40.72, 29.80), (40.75, 30.10)],
    "KAF - Adalar": [(40.87, 29.10), (40.87, 28.95), (40.85, 28.80)],
    "KAF - Orta Marmara": [(40.85, 28.80), (40.83, 28.20)],
    "KAF - Tekirdağ": [(40.83, 28.20), (40.80, 27.80)],
    "KAF - Ganos": [(40.80, 27.80), (40.70, 27.20)],
    "Yalova - Çınarcık": [(40.65, 29.10), (40.68, 28.90)],
    "Gemlik Fayı": [(40.42, 29.15), (40.43, 29.00)]
}

# --- ZEMİN MODELİ ---
def get_geo_context(lat, lon):
    if (40.96 < lat < 41.02) and (28.66 < lon < 28.78): return 180, "Zayıf (Avcılar/Gürpınar)"
    elif (40.96 < lat < 41.00) and (28.78 < lon < 28.90): return 200, "Zayıf (K.Çekmece/Sahil)"
    elif (40.90 < lat < 41.00) and (28.40 < lon < 28.65): return 210, "Zayıf (Büyükçekmece)"
    elif (40.80 < lat < 40.88) and (29.10 < lon < 29.30): return 250, "Dolgu (Maltepe/Kartal Sahil)"
    elif lat > 41.10: return 900, "Kaya (Sarıyer/Beykoz)"
    elif (41.00 < lat < 41.08) and (28.90 < lon < 29.05): return 400, "Orta (Beyoğlu/Şişli)"
    else: return 550, "Standart Zemin"

# --- HESAPLAMA MOTORU (%30 İndirimli) ---
def calculate_pga(mw, dist_km, vs30):
    dynamic_cap = 0.5 + (0.45 * (mw - 6.0))
    if dynamic_cap > 1.3: dynamic_cap = 1.3
    if dynamic_cap < 0.1: dynamic_cap = 0.1 

    b1, b2 = 0.80, 0.52       
    c2, c3 = -1.10, -0.0025    
    site_term = -0.45 * log10(vs30 / 760)
    
    # Derinlik 10km 
    r = sqrt(dist_km**2 + 10.0**2) 
    
    log_pga = b1 + (b2 * (mw - 6.5)) + (c2 * log10(r)) + (c3 * r) + site_term
    raw_pga = pow(10, log_pga)
    
    final_pga = min(raw_pga, dynamic_cap)
    
    # --- REVİZYON: %30 DÜŞÜRME (KALİBRASYON) ---
    return final_pga * 0.70

def get_intensity(pga):
    if pga < 0.05: return None, "I-III"
    elif pga < 0.12: return "#a3e635", "IV (Hafif)"      
    elif pga < 0.24: return "#facc15", "V (Orta)"        
    elif pga < 0.38: return "#f97316", "VI (Güçlü)"      
    elif pga < 0.65: return "#ef4444", "VII (Çok Güçlü)" 
    elif pga < 0.95: return "#b91c1c", "VIII (YIKICI)"   
    else: return "#7f1d1d", "IX+ (EKSTREM)"

def run_simulation(lat_c, lon_c, mw):
    data = []
    min_lat, max_lat = 40.60, 41.35 
    min_lon, max_lon = 27.80, 30.20
    step_size = 0.04 
    
    lat_steps = np.arange(min_lat, max_lat, step_size)
    lon_steps = np.arange(min_lon, max_lon, step_size)
    
    for lat in lat_steps:
        for lon in lon_steps:
            dist = sqrt(((lat-lat_c)*111)**2 + ((lon-lon_c)*85)**2)
            vs30, soil_txt = get_geo_context(lat, lon)
            pga = calculate_pga(mw, dist, vs30)
            color, desc = get_intensity(pga)
            
            if color: 
                data.append({
                    "bounds": [[lat, lon], [lat+step_size, lon+step_size]],
                    "color": color,
                    "pga": pga,
                    "desc": desc,
                    "soil": soil_txt
                })
    return data

# --- ARAYÜZ ---
st.title("🏢 Neova Sigorta - Deprem Modelleme Aracı")

with st.sidebar:
    st.header("⚙️ Parametreler")
    mw = st.number_input("Büyüklük (Mw)", 5.0, 9.0, 7.4, step=0.1)
    
    st.divider()
    st.subheader("📍 Merkez Üssü")
    st.info("Haritada istediğiniz noktayı seçebilirsiniz.")
    
    def update_coords():
        st.session_state.lat_center = st.session_state.inp_lat
        st.session_state.lon_center = st.session_state.inp_lon

    st.number_input("Enlem", value=st.session_state.lat_center, format="%.4f", key="inp_lat", on_change=update_coords)
    st.number_input("Boylam", value=st.session_state.lon_center, format="%.4f", key="inp_lon", on_change=update_coords)

    with st.spinner("Hesaplanıyor..."):
        results = run_simulation(st.session_state.lat_center, st.session_state.lon_center, mw)
        
    if results:
        df = pd.DataFrame(results)
        max_pga = df['pga'].max()
        high_risk = len(df[df['pga'] > 0.38])
        
        st.divider()
        st.metric("Maksimum PGA", f"{max_pga:.3f} g")
        st.metric("Riskli Grid", high_risk)
        
        st.markdown("### Lejant")
        st.markdown(
            """
            <div style='background-color:#ef4444; padding:3px; color:white; font-size:12px'>VII - Çok Güçlü (>0.65g)</div>
            <div style='background-color:#f97316; padding:3px; color:white; margin-top:2px; font-size:12px'>VI - Güçlü (0.38-0.65g)</div>
            <div style='background-color:#facc15; padding:3px; color:black; margin-top:2px; font-size:12px'>V - Orta (0.24-0.38g)</div>
            <div style='background-color:#a3e635; padding:3px; color:black; margin-top:2px; font-size:12px'>IV - Hafif (0.12-0.24g)</div>
            """, unsafe_allow_html=True
        )
    
    # --- İMZA KISMI ---
    st.markdown("---")
    st.markdown("**by Kadir Kırlangıç**")

# --- HARİTA ---
m = folium.Map(location=[40.95, 29.00], zoom_start=9, tiles="CartoDB positron")

# Faylar (Etkileşimsiz)
for isim, koord in FAY_HATLARI.items():
    folium.PolyLine(
        koord, color="red", weight=3, opacity=0.7, dash_array='5,5',
        interactive=False 
    ).add_to(m)

# Gridler
if results:
    for item in results:
        folium.Rectangle(
            bounds=item['bounds'], 
            color="#555555", weight=0.5, opacity=0.3,
            fill=True, fill_color=item['color'], fill_opacity=0.5,
            tooltip=f"{item['desc']} | PGA: {item['pga']:.2f}g"
        ).add_to(m)

# Merkez Üssü
folium.Marker(
    [st.session_state.lat_center, st.session_state.lon_center],
    icon=folium.Icon(color="black", icon="star", prefix="fa"),
    interactive=False
).add_to(m)

output = st_folium(m, width=1400, height=750, key="main_map")

if output and output['last_clicked']:
    clat = output['last_clicked']['lat']
    clng = output['last_clicked']['lng']
    if abs(clat - st.session_state.lat_center) > 0.00001 or abs(clng - st.session_state.lon_center) > 0.00001:
        st.session_state.lat_center = clat
        st.session_state.lon_center = clng
        st.rerun()