#!/usr/bin/env python3
"""
openroute_directions.py
A simple CLI app that:
- Geocodes origin & destination using OpenRouteService
- Requests driving directions (POST /v2/directions/driving-car)
- Parses JSON and prints time, distance, (optional) fuel usage, and step-by-step instructions
- Lets user type 'quit' or 'q' to exit
"""

import os
import sys
import json
from typing import Optional, Tuple
import requests

# Try to load .env if available
try:
    from dotenv import load_dotenv
    load_dotenv()
except Exception:
    pass

DIRECTIONS_API = "https://api.openrouteservice.org/v2/directions/driving-car"
GEOCODE_API = "https://api.openrouteservice.org/geocode/search"

API_KEY = os.getenv("ORS_API_KEY")

def err_exit_if_no_key():
    if not API_KEY:
        print("ERROR: ORS_API_KEY not set. Create a .env file with ORS_API_KEY=\"your_key\" or export it in your system.")
        sys.exit(1)

def meters_to_km(m: float) -> float:
    return m / 1000.0

def seconds_to_hms(sec: float) -> str:
    sec = int(round(sec))
    h = sec // 3600
    m = (sec % 3600) // 60
    s = sec % 60
    if h > 0:
        return f"{h}h {m}m {s}s"
    elif m > 0:
        return f"{m}m {s}s"
    return f"{s}s"

def estimate_fuel_liters(distance_km: float, l_per_100km: Optional[float]) -> Optional[float]:
    if l_per_100km is None:
        return None
    return (distance_km * l_per_100km) / 100.0

def geocode_address(address: str) -> Optional[Tuple[float, float]]:
    """Return (lon, lat) for an address using ORS Geocode API."""
    url = f"{GEOCODE_API}?api_key={API_KEY}&text={requests.utils.quote(address)}"
    try:
        r = requests.get(url, timeout=20)
        r.raise_for_status()
    except requests.RequestException as e:
        print(f"Error while geocoding '{address}': {e}")
        return None

    data = r.json()
    feats = data.get("features", [])
    if not feats:
        print(f"No results for '{address}'.")
        return None

    coords = feats[0].get("geometry", {}).get("coordinates")
    if not coords:
        print(f"Invalid coordinates for '{address}'.")
        return None

    lon, lat = coords[0], coords[1]
    return (lon, lat)

def get_route(orig: Tuple[float, float], dest: Tuple[float, float]) -> Optional[dict]:
    headers = {"Authorization": API_KEY, "Content-Type": "application/json"}
    body = {"coordinates": [list(orig), list(dest)]}
    try:
        r = requests.post(DIRECTIONS_API, headers=headers, json=body, timeout=30)
        r.raise_for_status()
    except requests.RequestException as e:
        print(f"Routing error: {e}")
        return None
    return r.json()

def print_directions(orig_text: str, dest_text: str, route_json: dict, l_per_100km: Optional[float]) -> None:
    routes = route_json.get("routes", [])
    if not routes:
        print("No routes found.")
        return
    route = routes[0]
    seg = route.get("segments", [])[0]

    duration_sec = float(seg.get("duration", 0.0))
    distance_m = float(seg.get("distance", 0.0))
    duration_str = seconds_to_hms(duration_sec)
    distance_km = meters_to_km(distance_m)
    fuel_liters = estimate_fuel_liters(distance_km, l_per_100km)

    print("\nAPI Status: Successful route call.\n")
    print("=============================================")
    print(f"Directions from {orig_text} to {dest_text}")
    print(f"Trip Duration: {duration_str} ({int(round(duration_sec))} seconds)")
    print(f"Distance: {distance_km:.2f} km ({int(round(distance_m))} meters)")
    if fuel_liters is not None:
        print(f"Estimated Fuel Used: {fuel_liters:.2f} L (at {l_per_100km:.1f} L/100km)")
    print("=============================================")

    steps = seg.get("steps", [])
    if steps:
        for i, step in enumerate(steps, start=1):
            instr = step.get("instruction", "No instruction")
            step_dist_m = step.get("distance", 0)
            print(f"{i:02d}. {instr} ({int(round(step_dist_m))} m)")
    else:
        print("No step-by-step directions available.")
    print("=============================================\n")

def ask_consumption() -> Optional[float]:
    while True:
        raw = input("Enter your vehicle's fuel consumption in L/100km (press Enter to skip): ").strip()
        if raw == "":
            return None
        try:
            val = float(raw)
            if val <= 0 or val > 50:
                print("Enter a reasonable value (e.g., 7.5).")
                continue
            return val
        except ValueError:
            print("Please enter a number (e.g., 6.8) or leave blank.")

def main():
    err_exit_if_no_key()
    print("OpenRouteService Directions (type 'quit' or 'q' to exit)")
    l_per_100km = ask_consumption()

    while True:
        orig = input("\nStarting Location: ").strip()
        if orig.lower() in ("quit", "q"):
            print("Bye!")
            break
        dest = input("Destination: ").strip()
        if dest.lower() in ("quit", "q"):
            print("Bye!")
            break

        orig_coords = geocode_address(orig)
        dest_coords = geocode_address(dest)
        if not orig_coords or not dest_coords:
            print("Unable to geocode one or both addresses. Try again.")
            continue

        route_json = get_route(orig_coords, dest_coords)
        if not route_json:
            print("No route returned. Try again.")
            continue

        print_directions(orig, dest, route_json, l_per_100km)

if __name__ == "__main__":
    main()
