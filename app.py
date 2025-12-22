# app.py
import streamlit as st
import requests
from datetime import datetime, timezone
import matplotlib.pyplot as plt
import pandas as pd

# ---------- Config ----------
API_BASE = "https://api.openweathermap.org/data/2.5"
ICON_URL = "http://openweathermap.org/img/wn/{}@2x.png"  # icon code -> icon image

st.set_page_config(page_title="Real-Time Weather", layout="centered")

st.title("🌤️ Real-Time Weather App")
st.markdown("Enter a city name, choose units, and view current weather + 5-day forecast.")

# ---------- Inputs ----------
api_key = st.text_input("OpenWeatherMap API key", type="password")
city = st.text_input("City (e.g. London, New York, Mumbai)", value="Mumbai")
unit_choice = st.radio("Units", ("Celsius (°C)", "Fahrenheit (°F)"))
units = "metric" if unit_choice.startswith("Celsius") else "imperial"

if not api_key:
    st.info("You need an OpenWeatherMap API key. Get one at https://openweathermap.org/ (free plan available).")
    st.stop()

if st.button("Get Weather"):
    # ---------- Fetch current weather ----------
    try:
        params_cur = {"q": city, "appid": api_key, "units": units}
        r_cur = requests.get(f"{API_BASE}/weather", params=params_cur, timeout=10)
        r_cur.raise_for_status()
        cur = r_cur.json()
    except requests.RequestException as e:
        st.error(f"Error fetching current weather: {e}")
        st.stop()
    except ValueError:
        st.error("Invalid response for current weather.")
        st.stop()

    # ---------- Fetch 5-day / 3-hour forecast ----------
    try:
        params_fc = {"q": city, "appid": api_key, "units": units}
        r_fc = requests.get(f"{API_BASE}/forecast", params=params_fc, timeout=10)
        r_fc.raise_for_status()
        fc = r_fc.json()
    except requests.RequestException as e:
        st.error(f"Error fetching forecast: {e}")
        st.stop()
    except ValueError:
        st.error("Invalid response for forecast.")
        st.stop()

    # ---------- Parse current weather ----------
    try:
        name = f"{cur.get('name','')} {',' + cur['sys']['country'] if cur.get('sys') else ''}"
        weather_main = cur['weather'][0]['main']
        weather_desc = cur['weather'][0]['description'].title()
        icon_code = cur['weather'][0].get('icon', '')
        temp = cur['main']['temp']
        feels_like = cur['main'].get('feels_like')
        humidity = cur['main']['humidity']
        wind_speed = cur.get('wind', {}).get('speed')
        sunrise = datetime.fromtimestamp(cur['sys']['sunrise'], tz=timezone.utc).astimezone()
        sunset = datetime.fromtimestamp(cur['sys']['sunset'], tz=timezone.utc).astimezone()
    except Exception as e:
        st.error(f"Unexpected data format from API: {e}")
        st.write(cur)
        st.stop()

    # ---------- Display current weather ----------
    col1, col2 = st.columns([2,1])
    with col1:
        st.subheader(f"{name}")
        st.write(f"**{weather_main} — {weather_desc}**")
        st.write(f"Temperature: **{temp}°{'C' if units=='metric' else 'F'}**")
        if feels_like is not None:
            st.write(f"Feels like: {feels_like}°")
        st.write(f"Humidity: {humidity}%")
        if wind_speed is not None:
            st.write(f"Wind speed: {wind_speed} {'m/s' if units=='metric' else 'mph'}")
        st.write(f"Sunrise: {sunrise.strftime('%Y-%m-%d %H:%M:%S %Z')}")
        st.write(f"Sunset: {sunset.strftime('%Y-%m-%d %H:%M:%S %Z')}")
    with col2:
        if icon_code:
            st.image(ICON_URL.format(icon_code), width=120)

    # ---------- Prepare forecast DataFrame ----------
    try:
        items = fc.get('list', [])
        # Each item has: dt (timestamp), main.temp, weather[0].icon, etc.
        rows = []
        for it in items:
            ts = datetime.fromtimestamp(it['dt'], tz=timezone.utc).astimezone()
            rows.append({
                "dt": ts,
                "temp": it['main']['temp'],
                "temp_min": it['main'].get('temp_min'),
                "temp_max": it['main'].get('temp_max'),
                "humidity": it['main'].get('humidity'),
                "wind_speed": it.get('wind', {}).get('speed'),
                "icon": it['weather'][0].get('icon'),
                "desc": it['weather'][0].get('description'),
            })
        df = pd.DataFrame(rows)
    except Exception as e:
        st.error(f"Couldn't parse forecast: {e}")
        st.write(fc)
        st.stop()

    # ---------- Show a small forecast table (first 8 entries ~ 24 hours) ----------
    st.markdown("### Next forecasts (3-hour steps)")
    show_df = df.copy()
    show_df['dt'] = show_df['dt'].dt.strftime("%Y-%m-%d %H:%M")
    st.dataframe(show_df[['dt','temp','humidity','desc']].rename(columns={'dt': 'Time', 'temp': f"Temp (°{'C' if units=='metric' else 'F'})'}))

    # ---------- 5-day aggregated chart (daily average or daily max) ----------
    st.markdown("### 5-day forecast chart")
    # create a 'date' column
    df['date'] = df['dt'].dt.date
    daily = df.groupby('date').agg({
        'temp': 'mean',
        'temp_min': 'min',
        'temp_max': 'max',
        'humidity': 'mean'
    }).reset_index()

    # Plot average temp per day
    fig, ax = plt.subplots(figsize=(8,4))
    ax.plot(daily['date'], daily['temp'], marker='o')  # do not set colors explicitly
    ax.set_title("Daily average temperature")
    ax.set_xlabel("Date")
    ax.set_ylabel(f"Temperature (°{'C' if units=='metric' else 'F'})")
    ax.grid(True)
    st.pyplot(fig)

    # ---------- Show icons for each day's dominant weather ----------
    st.markdown("### Daily summary (icons)")
    daily_icons = df.groupby('date').first().reset_index()  # quick: first icon of the day
    cols = st.columns(len(daily_icons))
    for i, r in daily_icons.iterrows():
        with cols[i]:
            st.write(r['date'].strftime("%a %d"))
            if r['icon']:
                st.image(ICON_URL.format(r['icon']))
            st.write(r['desc'].title())