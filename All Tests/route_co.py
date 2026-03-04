<<<<<<< HEAD
import requests
import pandas as pd
import polyline
import math

# ============================================
# YOUR API KEY (Already working!)
# ============================================
API_KEY = 'eyJvcmciOiI1YjNjZTM1OTc4NTExMTAwMDFjZjYyNDgiLCJpZCI6IjE3MjZiNzQ3ZjAxOTQzOWQ5M2QzY2QyNWYzNTZmYjA4IiwiaCI6Im11cm11cjY0In0='

# ============================================
# HELPER FUNCTIONS
# ============================================

def haversine_distance(lat1, lon1, lat2, lon2):
    """Calculate distance between two points in meters"""
    R = 6371000
    lat1_rad = math.radians(lat1)
    lat2_rad = math.radians(lat2)
    delta_lat = math.radians(lat2 - lat1)
    delta_lon = math.radians(lon2 - lon1)
    
    a = (math.sin(delta_lat/2)**2 + 
         math.cos(lat1_rad) * math.cos(lat2_rad) * math.sin(delta_lon/2)**2)
    c = 2 * math.atan2(math.sqrt(a), math.sqrt(1-a))
    return R * c

def interpolate_point(lat1, lon1, lat2, lon2, fraction):
    """Get a point between two coordinates"""
    lat = lat1 + (lat2 - lat1) * fraction
    lon = lon1 + (lon2 - lon1) * fraction
    return lat, lon

def get_route_and_save(start_lat, start_lon, end_lat, end_lon, interval_cm=100, filename='route.csv'):
    """Get route coordinates and save to CSV"""
    
    print("\n" + "="*60)
    print("PROCESSING ROUTE")
    print("="*60)
    
    # Call API
    url = 'https://api.openrouteservice.org/v2/directions/foot-walking'
    
    headers = {
        'Authorization': API_KEY,
        'Content-Type': 'application/json'
    }
    
    body = {
        'coordinates': [
            [start_lon, start_lat],
            [end_lon, end_lat]
        ]
    }
    
    print("\n[1/3] Fetching route from OpenRouteService...")
    
    try:
        response = requests.post(url, json=body, headers=headers, timeout=10)
        
        if response.status_code != 200:
            print(f"\n❌ HTTP Error {response.status_code}")
            print(f"Response: {response.text[:500]}")
            return False
        
        data = response.json()
        
        if 'routes' not in data or not data['routes']:
            print("\n❌ No route found!")
            print(f"Response: {data}")
            return False
        
        print("     ✓ Route received!")
        
        # Extract and decode the geometry polyline
        encoded_polyline = data['routes'][0]['geometry']
        route_points = polyline.decode(encoded_polyline)
        
        total_distance = data['routes'][0]['summary']['distance']
        total_duration = data['routes'][0]['summary']['duration']
        
        print(f"     ✓ Distance: {total_distance:.2f} meters")
        print(f"     ✓ Duration: {total_duration/60:.1f} minutes")
        print(f"     ✓ Route has {len(route_points)} original points")
        
        # Interpolate points
        print(f"\n[2/3] Creating points every {interval_cm}cm...")
        
        interval_m = interval_cm / 100.0
        coordinates = []
        point_index = 0
        
        # Starting point
        coordinates.append({
            'index': point_index,
            'latitude': route_points[0][0],
            'longitude': route_points[0][1]
        })
        point_index += 1
        
        # Process each segment
        for i in range(len(route_points) - 1):
            lat1, lon1 = route_points[i]
            lat2, lon2 = route_points[i + 1]
            
            segment_distance = haversine_distance(lat1, lon1, lat2, lon2)
            distance_into_segment = 0.0
            
            while distance_into_segment + interval_m <= segment_distance:
                distance_into_segment += interval_m
                
                fraction = distance_into_segment / segment_distance
                lat, lon = interpolate_point(lat1, lon1, lat2, lon2, fraction)
                
                coordinates.append({
                    'index': point_index,
                    'latitude': lat,
                    'longitude': lon
                })
                point_index += 1
        
        # Final point
        coordinates.append({
            'index': point_index,
            'latitude': route_points[-1][0],
            'longitude': route_points[-1][1]
        })
        
        print(f"     ✓ Generated {len(coordinates)} points")
        
        # Save to CSV
        print(f"\n[3/3] Saving to '{filename}'...")
        df = pd.DataFrame(coordinates)
        df.to_csv(filename, index=False)
        
        print(f"     ✓ File saved successfully!")
        
        # Summary
        print("\n" + "="*60)
        print("✅ SUCCESS!")
        print("="*60)
        print(f"📊 Total points: {len(coordinates)}")
        print(f"📏 Total distance: {total_distance:.2f} meters")
        print(f"📁 File saved: {filename}")
        print("="*60)
        
        # Show preview
        print("\n📍 First 5 points:")
        print(df.head().to_string(index=False))
        
        print("\n📍 Last 5 points:")
        print(df.tail().to_string(index=False))
        
        return True
        
    except requests.exceptions.ConnectionError:
        print("\n❌ CONNECTION ERROR! Check internet connection.")
        return False
    except Exception as e:
        print(f"\n❌ ERROR: {e}")
        import traceback
        print(traceback.format_exc())
        return False

# ============================================
# MAIN PROGRAM
# ============================================

if __name__ == "__main__":
    
    print("\n" + "="*60)
    print("🗺️  NAVIGATION COORDINATE COLLECTOR")
    print("="*60)
    print("\nThis program collects coordinates every 100cm along a route")
    print("\n" + "="*60)
    
    print("\n📍 ENTER START COORDINATES:")
    print("(Find coordinates by right-clicking on Google Maps)")
    
    try:
        start_lat = float(input("   Start Latitude: "))
        start_lon = float(input("   Start Longitude: "))
        
        print("\n📍 ENTER END COORDINATES:")
        end_lat = float(input("   End Latitude: "))
        end_lon = float(input("   End Longitude: "))
        
        print(f"\n📌 Route:")
        print(f"   From: ({start_lat}, {start_lon})")
        print(f"   To:   ({end_lat}, {end_lon})")
        
        # Validate coordinates
        if not (-90 <= start_lat <= 90) or not (-90 <= end_lat <= 90):
            print("\n❌ ERROR: Latitude must be between -90 and 90")
            input("\nPress Enter to exit...")
            exit()
        
        if not (-180 <= start_lon <= 180) or not (-180 <= end_lon <= 180):
            print("\n❌ ERROR: Longitude must be between -180 and 180")
            input("\nPress Enter to exit...")
            exit()
        
        # Ask for filename
        print("\n💾 SAVE OPTIONS:")
        filename = input("   Enter filename (press Enter for 'route.csv'): ").strip()
        if not filename:
            filename = 'route.csv'
        if not filename.endswith('.csv'):
            filename += '.csv'
        
        # Process route
        success = get_route_and_save(
            start_lat, start_lon, 
            end_lat, end_lon, 
            interval_cm=100,
            filename=filename
        )
        
        if success:
            print(f"\n✅ All done! Your coordinates are in '{filename}'")
            print(f"\nThe file is saved in: C:\\Users\\DELL\\OneDrive\\Desktop\\LOCKJAW\\")
        else:
            print("\n❌ Failed to generate route.")
        
        input("\nPress Enter to exit...")
            
    except ValueError:
        print("\n❌ ERROR: Please enter valid numbers")
        input("\nPress Enter to exit...")
    except KeyboardInterrupt:
        print("\n\n⚠️  Cancelled")
    except Exception as e:
        print(f"\n❌ ERROR: {e}")
        import traceback
        print(traceback.format_exc())
=======
import requests
import pandas as pd
import polyline
import math

# ============================================
# YOUR API KEY (Already working!)
# ============================================
API_KEY = 'eyJvcmciOiI1YjNjZTM1OTc4NTExMTAwMDFjZjYyNDgiLCJpZCI6IjE3MjZiNzQ3ZjAxOTQzOWQ5M2QzY2QyNWYzNTZmYjA4IiwiaCI6Im11cm11cjY0In0='

# ============================================
# HELPER FUNCTIONS
# ============================================

def haversine_distance(lat1, lon1, lat2, lon2):
    """Calculate distance between two points in meters"""
    R = 6371000
    lat1_rad = math.radians(lat1)
    lat2_rad = math.radians(lat2)
    delta_lat = math.radians(lat2 - lat1)
    delta_lon = math.radians(lon2 - lon1)
    
    a = (math.sin(delta_lat/2)**2 + 
         math.cos(lat1_rad) * math.cos(lat2_rad) * math.sin(delta_lon/2)**2)
    c = 2 * math.atan2(math.sqrt(a), math.sqrt(1-a))
    return R * c

def interpolate_point(lat1, lon1, lat2, lon2, fraction):
    """Get a point between two coordinates"""
    lat = lat1 + (lat2 - lat1) * fraction
    lon = lon1 + (lon2 - lon1) * fraction
    return lat, lon

def get_route_and_save(start_lat, start_lon, end_lat, end_lon, interval_cm=100, filename='route.csv'):
    """Get route coordinates and save to CSV"""
    
    print("\n" + "="*60)
    print("PROCESSING ROUTE")
    print("="*60)
    
    # Call API
    url = 'https://api.openrouteservice.org/v2/directions/foot-walking'
    
    headers = {
        'Authorization': API_KEY,
        'Content-Type': 'application/json'
    }
    
    body = {
        'coordinates': [
            [start_lon, start_lat],
            [end_lon, end_lat]
        ]
    }
    
    print("\n[1/3] Fetching route from OpenRouteService...")
    
    try:
        response = requests.post(url, json=body, headers=headers, timeout=10)
        
        if response.status_code != 200:
            print(f"\n❌ HTTP Error {response.status_code}")
            print(f"Response: {response.text[:500]}")
            return False
        
        data = response.json()
        
        if 'routes' not in data or not data['routes']:
            print("\n❌ No route found!")
            print(f"Response: {data}")
            return False
        
        print("     ✓ Route received!")
        
        # Extract and decode the geometry polyline
        encoded_polyline = data['routes'][0]['geometry']
        route_points = polyline.decode(encoded_polyline)
        
        total_distance = data['routes'][0]['summary']['distance']
        total_duration = data['routes'][0]['summary']['duration']
        
        print(f"     ✓ Distance: {total_distance:.2f} meters")
        print(f"     ✓ Duration: {total_duration/60:.1f} minutes")
        print(f"     ✓ Route has {len(route_points)} original points")
        
        # Interpolate points
        print(f"\n[2/3] Creating points every {interval_cm}cm...")
        
        interval_m = interval_cm / 100.0
        coordinates = []
        point_index = 0
        
        # Starting point
        coordinates.append({
            'index': point_index,
            'latitude': route_points[0][0],
            'longitude': route_points[0][1]
        })
        point_index += 1
        
        # Process each segment
        for i in range(len(route_points) - 1):
            lat1, lon1 = route_points[i]
            lat2, lon2 = route_points[i + 1]
            
            segment_distance = haversine_distance(lat1, lon1, lat2, lon2)
            distance_into_segment = 0.0
            
            while distance_into_segment + interval_m <= segment_distance:
                distance_into_segment += interval_m
                
                fraction = distance_into_segment / segment_distance
                lat, lon = interpolate_point(lat1, lon1, lat2, lon2, fraction)
                
                coordinates.append({
                    'index': point_index,
                    'latitude': lat,
                    'longitude': lon
                })
                point_index += 1
        
        # Final point
        coordinates.append({
            'index': point_index,
            'latitude': route_points[-1][0],
            'longitude': route_points[-1][1]
        })
        
        print(f"     ✓ Generated {len(coordinates)} points")
        
        # Save to CSV
        print(f"\n[3/3] Saving to '{filename}'...")
        df = pd.DataFrame(coordinates)
        df.to_csv(filename, index=False)
        
        print(f"     ✓ File saved successfully!")
        
        # Summary
        print("\n" + "="*60)
        print("✅ SUCCESS!")
        print("="*60)
        print(f"📊 Total points: {len(coordinates)}")
        print(f"📏 Total distance: {total_distance:.2f} meters")
        print(f"📁 File saved: {filename}")
        print("="*60)
        
        # Show preview
        print("\n📍 First 5 points:")
        print(df.head().to_string(index=False))
        
        print("\n📍 Last 5 points:")
        print(df.tail().to_string(index=False))
        
        return True
        
    except requests.exceptions.ConnectionError:
        print("\n❌ CONNECTION ERROR! Check internet connection.")
        return False
    except Exception as e:
        print(f"\n❌ ERROR: {e}")
        import traceback
        print(traceback.format_exc())
        return False

# ============================================
# MAIN PROGRAM
# ============================================

if __name__ == "__main__":
    
    print("\n" + "="*60)
    print("🗺️  NAVIGATION COORDINATE COLLECTOR")
    print("="*60)
    print("\nThis program collects coordinates every 100cm along a route")
    print("\n" + "="*60)
    
    print("\n📍 ENTER START COORDINATES:")
    print("(Find coordinates by right-clicking on Google Maps)")
    
    try:
        start_lat = float(input("   Start Latitude: "))
        start_lon = float(input("   Start Longitude: "))
        
        print("\n📍 ENTER END COORDINATES:")
        end_lat = float(input("   End Latitude: "))
        end_lon = float(input("   End Longitude: "))
        
        print(f"\n📌 Route:")
        print(f"   From: ({start_lat}, {start_lon})")
        print(f"   To:   ({end_lat}, {end_lon})")
        
        # Validate coordinates
        if not (-90 <= start_lat <= 90) or not (-90 <= end_lat <= 90):
            print("\n❌ ERROR: Latitude must be between -90 and 90")
            input("\nPress Enter to exit...")
            exit()
        
        if not (-180 <= start_lon <= 180) or not (-180 <= end_lon <= 180):
            print("\n❌ ERROR: Longitude must be between -180 and 180")
            input("\nPress Enter to exit...")
            exit()
        
        # Ask for filename
        print("\n💾 SAVE OPTIONS:")
        filename = input("   Enter filename (press Enter for 'route.csv'): ").strip()
        if not filename:
            filename = 'route.csv'
        if not filename.endswith('.csv'):
            filename += '.csv'
        
        # Process route
        success = get_route_and_save(
            start_lat, start_lon, 
            end_lat, end_lon, 
            interval_cm=100,
            filename=filename
        )
        
        if success:
            print(f"\n✅ All done! Your coordinates are in '{filename}'")
            print(f"\nThe file is saved in: C:\\Users\\DELL\\OneDrive\\Desktop\\LOCKJAW\\")
        else:
            print("\n❌ Failed to generate route.")
        
        input("\nPress Enter to exit...")
            
    except ValueError:
        print("\n❌ ERROR: Please enter valid numbers")
        input("\nPress Enter to exit...")
    except KeyboardInterrupt:
        print("\n\n⚠️  Cancelled")
    except Exception as e:
        print(f"\n❌ ERROR: {e}")
        import traceback
        print(traceback.format_exc())
>>>>>>> e9323a13843326f1fdfd7bb4801c81967b0c2b9e
        input("\nPress Enter to exit...")