<<<<<<< HEAD
import csv
import time
import requests
import math

# --- Configuration ---
CSV_FILE_PATH = r"C:\Users\nayan\Desktop\HolyTrails\Navigation\route.csv" 
ESP32_IP = '10.188.162.218' 

def calculate_distance_and_bearing(lat1, lon1, lat2, lon2):
    # Radius of the Earth in meters
    R = 6371000
    phi1, phi2 = math.radians(lat1), math.radians(lat2)
    delta_phi = math.radians(lat2 - lat1)
    delta_lambda = math.radians(lon2 - lon1)

    # Haversine formula for distance
    a = math.sin(delta_phi / 2)**2 + math.cos(phi1) * math.cos(phi2) * math.sin(delta_lambda / 2)**2
    c = 2 * math.atan2(math.sqrt(a), math.sqrt(1 - a))
    distance = R * c

    # Bearing formula
    y = math.sin(delta_lambda) * math.cos(phi2)
    x = math.cos(phi1) * math.sin(phi2) - math.sin(phi1) * math.cos(phi2) * math.cos(delta_lambda)
    bearing = (math.degrees(math.atan2(y, x)) + 360) % 360
    
    return distance, bearing

def send_to_esp32(angle):
    # Adjusting so 90 is center. Assuming angle is a relative turn.
    # We constrain it between 0 and 180 for the servo safety.
    servo_pos = max(0, min(180, 90 + angle))
    url = f"http://{ESP32_IP}/setAngle?angle={angle}"
    try:
        requests.get(url, timeout=0.5)
        print(f">> Servo moved to {servo_pos}°")
    except:
        print(">> ESP32 Connection Error")

def main():
    speed = float(input("Enter speed (m/s): ") or 1.0)
    
    with open(CSV_FILE_PATH, mode='r') as file:
        reader = list(csv.DictReader(file))
        print(f"Route loaded: {len(reader)} points found.")

        last_bearing = None

        for i in range(len(reader) - 1):
            p1 = reader[i]
            p2 = reader[i+1]

            dist, bearing = calculate_distance_and_bearing(
                float(p1['latitude']), float(p1['longitude']),
                float(p2['latitude']), float(p2['longitude'])
            )

            # Calculate turn (deviation) based on change in bearing
            if last_bearing is None:
                deviation = 0
            else:
                deviation = bearing - last_bearing
                # Adjust for 360-degree wrap around
                if deviation > 180: deviation -= 360
                if deviation < -180: deviation += 360

            last_bearing = bearing
            wait_time = dist / speed

            print(f"\nLeg {i}: Dist {dist:.2f}m | Turn {deviation:.2f}°")
            print(f"Waiting {wait_time:.2f}s...")
            
            time.sleep(wait_time)
            send_to_esp32(deviation)

    print("\nMission Complete.")

if __name__ == "__main__":
=======
import csv
import time
import requests
import math

# --- Configuration ---
CSV_FILE_PATH = r"C:\Users\nayan\Desktop\HolyTrails\Navigation\route.csv" 
ESP32_IP = '10.188.162.218' 

def calculate_distance_and_bearing(lat1, lon1, lat2, lon2):
    # Radius of the Earth in meters
    R = 6371000
    phi1, phi2 = math.radians(lat1), math.radians(lat2)
    delta_phi = math.radians(lat2 - lat1)
    delta_lambda = math.radians(lon2 - lon1)

    # Haversine formula for distance
    a = math.sin(delta_phi / 2)**2 + math.cos(phi1) * math.cos(phi2) * math.sin(delta_lambda / 2)**2
    c = 2 * math.atan2(math.sqrt(a), math.sqrt(1 - a))
    distance = R * c

    # Bearing formula
    y = math.sin(delta_lambda) * math.cos(phi2)
    x = math.cos(phi1) * math.sin(phi2) - math.sin(phi1) * math.cos(phi2) * math.cos(delta_lambda)
    bearing = (math.degrees(math.atan2(y, x)) + 360) % 360
    
    return distance, bearing

def send_to_esp32(angle):
    # Adjusting so 90 is center. Assuming angle is a relative turn.
    # We constrain it between 0 and 180 for the servo safety.
    servo_pos = max(0, min(180, 90 + angle))
    url = f"http://{ESP32_IP}/setAngle?angle={angle}"
    try:
        requests.get(url, timeout=0.5)
        print(f">> Servo moved to {servo_pos}°")
    except:
        print(">> ESP32 Connection Error")

def main():
    speed = float(input("Enter speed (m/s): ") or 1.0)
    
    with open(CSV_FILE_PATH, mode='r') as file:
        reader = list(csv.DictReader(file))
        print(f"Route loaded: {len(reader)} points found.")

        last_bearing = None

        for i in range(len(reader) - 1):
            p1 = reader[i]
            p2 = reader[i+1]

            dist, bearing = calculate_distance_and_bearing(
                float(p1['latitude']), float(p1['longitude']),
                float(p2['latitude']), float(p2['longitude'])
            )

            # Calculate turn (deviation) based on change in bearing
            if last_bearing is None:
                deviation = 0
            else:
                deviation = bearing - last_bearing
                # Adjust for 360-degree wrap around
                if deviation > 180: deviation -= 360
                if deviation < -180: deviation += 360

            last_bearing = bearing
            wait_time = dist / speed

            print(f"\nLeg {i}: Dist {dist:.2f}m | Turn {deviation:.2f}°")
            print(f"Waiting {wait_time:.2f}s...")
            
            time.sleep(wait_time)
            send_to_esp32(deviation)

    print("\nMission Complete.")

if __name__ == "__main__":
>>>>>>> e9323a13843326f1fdfd7bb4801c81967b0c2b9e
    main()